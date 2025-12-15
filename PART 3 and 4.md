# Part 3: Monitoring Implementation

## Overview

In this part, we implement a **Python proof-of-concept** that demonstrates how monitoring, telemetry, retry logic, and
provider failover are applied consistently across all LLM interactions. The goal is NOT to build a full production
system, but to show a **clean abstraction and observability-first design** that can scale as additional LLM providers
are added.

All LLM usage in the application is routed through a single abstraction layer, ensuring that logging, tracing, retries,
and failover behavior are enforced uniformly.

---

## Core Design Principles

1. **All LLM interactions must go through a single interface**
2. **Retry and failover behavior must be config-driven**
3. **Telemetry must be emitted exactly once per request**
4. **Observability should be centralized, not scattered**
5. **Adding a new LLM provider should not require changing application logic**

---

## 3.1 LLMProvider Abstraction

At the center of the implementation is an abstract base class called `LLMProvider`.

### Purpose

* Define a **single, consistent contract** for interacting with any LLM provider
* Centralize **logging, tracing, and telemetry emission**
* Ensure that any new provider automatically benefits from observability and monitoring

### Design

The abstract class exposes a method such as:

```python
run_llm(prompt, config, request_id)
```

Where:

* `prompt` is the final resolved prompt
* `config` is the provider configuration loaded from the Control Plane (S3)
* `request_id` is propagated from the upstream system

This method:

* Wraps the provider-specific API call
* Measures latency and token usage
* Emits structured telemetry
* Creates LangSmith traces

Concrete providers (e.g. `GPT4LLMProvider`, `SonnetLLMProvider`) inherit from this base class and implement only the
provider-specific call logic.

### Why this abstraction matters

* **Extensibility:** adding a new provider (e.g. Gemini, Mistral) only requires a new subclass
* **Consistency:** logging and tracing cannot be accidentally skipped
* **Separation of concerns:** application logic never touches provider-specific APIs directly

---

## 3.2 Centralized Retry Logic via Decorator

Retry behavior is implemented using a reusable `@retry` decorator.

### Purpose

* Keep retry logic **out of provider implementations**
* Make retries **configurable via Control Plane**
* Avoid duplicated error-handling code

### Design

* The decorator retries the wrapped LLM call up to `N` times
* The value of `N` is read from the provider configuration
* If retries are exhausted, the error propagates to trigger failover

This design ensures that retry behavior is:

* Uniform across providers
* Easy to tune without code changes
* Transparent in telemetry (retry count is logged)

---

## 3.3 Provider Failover

Failover logic is implemented at the orchestration (Planner Node) level.

### Behavior

1. Attempt the primary provider using configured retries
2. On repeated failure, automatically switch to the fallback provider
3. Emit telemetry indicating that fallback was used

This mirrors the architecture described in Part 1 and demonstrates how execution-time resilience is enforced by
configuration rather than hard-coded logic.

---

## 3.4 Telemetry and LangSmith Tracing

### Telemetry

For each request, a **single structured telemetry record** is emitted containing:

* `request_id`
* provider and model used
* prompt and config versions
* latency, tokens, estimated cost
* retry count and fallback usage
* error type (if any)

Telemetry is written as **JSONL** (file-based logging), which satisfies the PoC requirement while matching the
production design described earlier.

### LangSmith Integration

LangSmith is used to:

* Trace each LLM call
* Associate prompts, configs, and outputs
* Enable later inspection and evaluation

By placing LangSmith instrumentation inside the `LLMProvider` base class, tracing is:

* Automatic
* Consistent
* Impossible to bypass accidentally

---

## 3.5 Environment & Settings Management

All environment variables (e.g. LangSmith configuration, API keys if needed) are managed using **`pydantic-settings`**.

### Why this approach

* Strong typing and validation
* Clear separation of configuration from code
* Aligns with production-grade Python services

### Example of langsmith UI

![img.png](img.png)

Perfect — based on **Parts 1–3**, here is a **complete, coherent Part 4 technical memo** that *explicitly builds on your
existing architecture*. This is written in a **senior, production-minded tone**, not generic theory, and it will read as
“this person designed the whole system end-to-end.”

You can paste this directly under **`# Part 4: Technical Recommendations`**.

---

# Part 4: Technical Recommendations

This section provides technical recommendations based on the architecture and monitoring system described in Parts 1–3.
The goal is to ensure cost efficiency, controlled experimentation, resilience under failure, and measurable output
quality for the Career Path Navigator application.

---

## 1. Cost Optimization Strategy

### 1.1 Keeping costs under $5,000/month initially

Cost control is enforced primarily through **configuration-driven execution** and **observability-first monitoring**.

Key strategies include:

* **Provider routing by cost tier**

    * Use higher-cost models (e.g. GPT-4) only for complex or high-value requests
    * We are not using in-house models from huggingface ==> we do not need to spend so much money on GPUs to run
    * Route default traffic to lower-cost providers when quality is comparable
* **Token budgeting**

    * Enforce `max_tokens` per prompt via configuration
    * Monitor token-in/token-out ratios to detect inefficient prompts (pay attention that output_tokens are more expensive than input_tokens)
* **Retry limits**

    * Strict retry caps defined in config prevent runaway costs during provider instability
* **Fallback discipline**

    * Fallback providers are only triggered on specific failure modes (timeouts, 5xx), not soft errors

These controls allow rapid tuning without redeploying code, which is critical during early-stage cost discovery.

---

### 1.2 Monitoring for cost optimization

The observability layer enables cost visibility at multiple levels:

* **Per-request cost tracking**

    * `tokens_in`, `tokens_out`, and estimated `cost_usd` are logged per request
* **Aggregated dashboards**

    * Cost per feature per day
    * Cost per provider
    * Cost per prompt version
* **Anomaly detection**

    * Sudden increases in fallback rate or token usage highlight inefficiencies or regressions

This makes cost drivers visible within hours, not weeks.

---

### 1.3 Caching strategy considerations

Caching is applied selectively:

* **Configuration caching**

    * Configs are cached in-memory in the Normalizer with periodic refresh
* **Prompt-level caching**

    * Suitable for deterministic prompts with identical inputs
    * Avoided for highly personalized or context-heavy requests
* **Negative caching**

    * Cache known failure states (e.g. invalid inputs) to avoid repeated LLM calls

Caching decisions are guided by telemetry, not assumptions.

---

## 2. A/B Testing Approach

### 2.1 Structure of A/B tests

A/B testing is implemented entirely via **configuration**:

* Traffic is split at the Planner level
* Variants can differ by:

    * provider
    * prompt version
    * retry policy
* Each request is tagged with:

    * `experiment_id`
    * variant identifier

This allows experiments to be started, modified, or stopped without code changes.

---

### 2.2 Metrics used to determine a winner

Winners are determined using a weighted combination of:

* **Quality metrics**

    * Human review scores (when available)
    * LLM-based evaluators (e.g. rubric scoring)
* **Operational metrics**

    * Error rate
    * Fallback rate
    * p95 latency
* **Cost efficiency**

    * Cost per successful response
    * Cost normalized by quality score

A cheaper model that slightly underperforms may still be preferred if it delivers materially better cost efficiency.

---

### 2.3 Test duration

Tests should run until:

* Statistical significance is reached **or**
* A minimum volume threshold is met (e.g. 1,000 requests per variant)

Early stopping is allowed when:

* Error rates exceed acceptable thresholds
* Costs spike unexpectedly

---

## 3. Failure Scenarios & Mitigations

### 3.1 Provider instability (timeouts / 5xx errors)

**Detection**

* Spike in retry count or fallback usage
* Increased latency in dashboards

**Mitigation**

* Automatic failover to secondary provider
* Reduced retry counts via config
* Temporary traffic reweighting

---

### 3.2 Prompt regression causing poor outputs

**Detection**

* Drop in quality scores
* Increased user dissatisfaction signals
* Increased prompt token usage

**Mitigation**

* Rollback to previous prompt version
* Isolate underperforming prompt via A/B testing
* Flag runs for human review

---

### 3.3 Cost runaway due to misconfiguration

**Detection**

* Sudden increase in cost/day
* Abnormal token usage per request

**Mitigation**

* Immediate config rollback
* Lower max tokens
* Route traffic to cheaper provider temporarily

The immutable, versioned config model makes all mitigations reversible and low-risk.

---

## 4. Quality Evaluation

### 4.1 Measuring output quality

Quality is evaluated using a layered approach:

* **Human review**

    * Periodic sampling of outputs
    * Rubric-based scoring (clarity, relevance, actionability)
* **Automated evaluation**

    * LLM-based evaluators scoring responses against expected criteria
* **Behavioral signals**

    * Follow-up requests
    * User edits or re-prompts

Each evaluation is linked back to the exact prompt and provider version via telemetry.

---

### 4.2 Automated quality checks

Automated checks include:

* Response completeness (missing sections, truncated outputs)
* Hallucination indicators (unsupported claims)
* Safety and policy compliance
* Structural validation (expected sections present)

Failures are logged and correlated with prompt versions, enabling fast diagnosis and rollback.
