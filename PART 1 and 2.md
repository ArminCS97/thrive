# Part 1: The Application

This section describes the internal LLM application that receives requests from the Rails application and orchestrates
prompt selection, provider execution, retries, and telemetry emission. The Rails application is intentionally kept
unaware of LLM-specific logic.

---

## 1) Request Normalizer Node

**Purpose:** prepare each request for LLM execution while enforcing system configuration.

The Request Normalizer Node is the first component in the LLM application. Its responsibilities are:

* **Configuration management**

    * Periodically loads versioned configuration files from the Control Plane (S3)
    * Caches the active configuration in memory
    * Refreshes configuration every *N* minutes to allow prompt/provider updates without redeployment

* **Request preparation**

    * Validates and normalizes incoming request payloads
    * Attaches request metadata (e.g. `request_id`, feature name)
    * Enriches the request with user profile context

* **Context enrichment**

    * Retrieves additional domain context (e.g. job market data)
    * This data is assumed to be **pre-ingested or cached** (not scraped synchronously in the request path)

The Normalizer does **not** decide which LLM to call. It ensures that each request is well-formed, enriched, and aligned
with the currently active configuration before passing it downstream.

---

## 2) Planner / Router Node

**Purpose:** apply routing policy, execute LLM calls, and handle failures.

The Planner is responsible for all execution-time decision-making defined by configuration:

* **Provider selection**

    * Selects the primary provider and prompt version according to the active config
    * Supports A/B routing when enabled

* **Execution control**

    * Applies timeouts and retry policies
    * Retries the primary provider up to the configured limit
    * Automatically fails over to the fallback provider on timeout or error

* **Error handling**

    * Captures provider errors, retry attempts, and fallback events
    * Optionally flags requests for human review (out of band, not in the critical path)

The Planner node encapsulates all LLM-specific execution logic, ensuring consistent behavior across requests.

---

## 3) LLM Provider Execution

**Purpose:** interact with external LLM APIs.

* Executes requests against the selected LLM provider (e.g. GPT-4 or Claude 3.5 Sonnet)
* Returns raw model output and usage metadata (tokens, latency, errors)
* Provider-specific details are abstracted away from upstream components

---

## 4) Response Assembly & Telemetry Emission

Once an answer is generated:

* The final response is returned to the Rails application
* A **single telemetry record** is emitted per request, containing:

    * execution metadata
    * performance metrics
    * configuration and prompt versions used

This telemetry record is written to the **Data Plane** (JSONL logs in S3) and traced via **LangSmith**.

---

### Key Design Principles

* Rails sends **intent**, not configuration
* LLM behavior is **config-driven**
* Configuration changes do **not** require redeployments
* Telemetry is emitted once per request and stored durably
* Decision-making is centralized in the Planner Node, not spread across the system

> The application cleanly separates request preparation, execution policy, and provider interaction, while enabling
> continuous improvement through configuration-driven control and telemetry-based feedback.

---

# Part 1: Observability Infrastructure

## 1) **Data Plane**

**Purpose:** store *what happened*.

* Receives **one telemetry record per request**
* Stores data durably for later analysis
* **No logic, no decisions, no dashboards**

**Typical contents (per request):**

* `request_id`
* `feature`
* `config_version`, `prompt_version`
* `provider`, `model`
* `latency_ms`, `tokens_in/out`, `cost_usd`
* `retry_count`, `fallback_used`, `error_type`

**Stack:**

* S3 (JSONL logs, rotated hourly/daily)
* LangSmith (LLM traces & evaluations)

**Access pattern:**

* Runtime → **write**
* Humans / tools → **never directly**

---

### 2) **Observability Layer**

**Purpose:** understand *how the system is behaving*.

* Reads telemetry **from the Data Plane**
* Aggregates, queries, visualizes
* This is where **HUMANS see problems**

**Typical questions answered:**

* Which prompt version performs worse?
* Is cost/day exceeding budget?
* Is fallback rate increasing?
* Is p95 latency above 3 seconds?

**Stack:**

* Athena OR Databricks (query S3 JSONL)
* Grafana or Databricks dashboards
* Optional: LangSmith UI for trace-level inspection

**Access pattern:**

* Read-only from Data Plane
* Produces **insights**, not config changes

---

### 3) **Control Plane**

**Purpose:** decide *how the system should behave next*.

* Humans act **based on insights** from the Observability layer
* Publishes **new configuration versions**
* Never touches per-request data

**Typical actions:**

* Change active `prompt_version`
* Adjust provider routing / weights
* Modify retries / timeouts
* Roll back to a previous config

**Stack:**

* Git (reviewable config changes)
* CI pipeline (to push the config files to S3)
* S3 Config Bucket (versioned, immutable configs are placed in here)

**Access pattern:**

* Humans → Control Plane (write)
* Runtime → Control Plane (read configs)

# Part 2: Configuration & Versioning Strategy

## Overview

We use a **config-driven LLM system** where prompt versions, provider routing, retries, and A/B experiments are defined
in **versioned JSON configuration files**, stored outside application code. This allows rapid iteration,
experimentation, and rollback without redeploying Rails or backend services.

---

## 2.1 JSON Configuration Schema (Example)

```json
{
  "feature": "career_path_navigator",
  "config_version": "v12",
  "created_at": "2025-12-14",
  "description": "Provider A/B test with updated career guidance prompt",
  "prompts": {
    "p7": {
      "template": "Given the following user profile and job market context, suggest a personalized career path...",
      "max_tokens": 300
    },
    "p8": {
      "template": "Analyze the user's background and recommend 2-3 career paths with justification...",
      "max_tokens": 300
    }
  },
  "providers": {
    "gpt-4": {
      "type": "openai",
      "model": "gpt-4",
      "timeout_ms": 2200,
      "max_retries": 2,
      "cost_per_1k_tokens": 0.03
    },
    "claude-3.5-sonnet": {
      "type": "anthropic",
      "model": "claude-3.5-sonnet",
      "timeout_ms": 2200,
      "max_retries": 1,
      "cost_per_1k_tokens": 0.015
    }
  },
  "routing": {
    "strategy": "ab_test",
    "experiment_id": "exp_2025_12_13",
    "variants": {
      "A": {
        "provider": "gpt-4",
        "prompt_version": "p7",
        "traffic_percentage": 50
      },
      "B": {
        "provider": "claude-3.5-sonnet",
        "prompt_version": "p8",
        "traffic_percentage": 50
      }
    },
    "fallback_provider": "claude-3.5-sonnet"
  },
  "telemetry": {
    "log_prompt_inputs": false,
    "log_outputs": true,
    "log_token_usage": true
  }
}
```

---

## 2.2 How Rails Consumes These Configs

1. Rails does **not** directly consume LLM configuration files. Instead, Rails forwards request intent (feature name,
   user
   context, and a generated request ID) to our Normalizer Node.
2. The Normalizer node is responsible for loading and caching versioned JSON configurations from the Control Plane (
   stored in S3). These configurations define prompt versions, provider routing, retry and timeout
   policies, and A/B testing behavior.
3. At runtime, the Normalizer layer applies the active configuration to each request, selecting the appropriate prompt
   and provider without exposing these details to the Rails application. This design decouples application code from
   LLM-specific logic while allowing configuration updates and rollbacks without redeploying Rails.

---

## 2.3 Versioning Strategy

* **Config versions** use a monotonic identifier (`v11`, `v12`, `v13`) and are immutable once deployed.
* **Prompt versions** (`p7`, `p8`) are versioned independently and referenced by config.
* Configs are reviewed via Git and deployed to S3 via CI, enabling auditability and collaboration.

This decouples prompt iteration and provider experiments from application deployments.

---

## 2.4 Rollback Process

Rollback is instant and does not require code changes:

1. Update the “active config version” pointer (or environment variable) to a previous version (e.g. `v11`)
2. Rails reloads the config on the next refresh cycle
3. All subsequent requests immediately use the previous prompt/provider configuration

Because configs are immutable and versioned, rollback is safe and deterministic.

---

## 2.5 Tracking Which Version Generated Which Output

Each request emits a telemetry record containing:

* `request_id`
* `feature`
* `config_version`
* `prompt_version`
* `provider`
* `model`
* `latency`, `tokens`, `cost`, `retries`, `fallback_used`

Telemetry is stored as:

* **LangSmith traces** (for LLM-level inspection and evaluation)
* **JSONL logs in S3** (for long-term analytics via Athena or Databricks)

This guarantees full traceability from output back to config and prompt versions.
