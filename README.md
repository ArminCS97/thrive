# LLM Monitoring & Control – Proof of Concept

This repository contains a Python proof-of-concept demonstrating an LLM monitoring, configuration, and observability
architecture. The system is designed to support prompt versioning, provider failover, structured telemetry, and
LangSmith tracing while keeping application logic decoupled from LLM execution details.

---

## How to Run the Code

### Prerequisites

* Python 3.10+
* `pip`

### Setup

1. Install dependencies:

   ```bash
   pip install -r requirements.txt
   ```

2. Create a `.env` file in the project root:

   ```env
   LANGSMITH_TRACING=true
   LANGSMITH_ENDPOINT=https://api.smith.langchain.com
   LANGSMITH_API_KEY=<your_langsmith_api_key>
   LANGSMITH_PROJECT=llm-monitoring-poc

   OPENAI_API_KEY=<optional>
   SONNET_API_KEY=<optional>
   ```

3. Run the demo:

   ```bash
   python main.py
   ```

Running the script will:

* Execute a mock LLM request
* Apply retry and failover logic
* Emit structured telemetry (JSONL)
* Create a trace visible in the LangSmith UI

---

## Assumptions

* The LLM execution service is implemented as a **FastAPI application**, with all endpoints implemented as **async
  coroutines** for concurrency and performance.
* LLM providers (e.g. GPT-4, Claude) are accessed via **external APIs** (OpenAI / Anthropic). No self-hosted or
  GPU-backed models are required.
* Configuration files (prompt versions, routing, retries) are stored externally (e.g. S3) and loaded by the LLM service,
  not by the Rails application.
* Monitoring and tracing are implemented via **LangSmith** and structured JSON telemetry rather than a full production
  observability stack.

---

## What I Would Do Differently With More Time

If this were extended toward a production system, the following improvements would be made:

* **Hardened FastAPI service**

    * Authentication and rate limiting
    * Request validation and schema enforcement
    * Graceful shutdown and backpressure handling

* **Additional pipeline nodes**

    * Guardrail nodes for input validation and output safety checks
    * Policy enforcement (e.g. content moderation, response structure)
    * Human-in-the-loop escalation for low-confidence or failed responses

* **Advanced observability**

    * Prometheus metrics and alerting
    * Automated anomaly detection on cost and latency
    * Quality dashboards combining human and automated evaluations

* **Improved reliability**

    * Circuit breakers per provider
    * Adaptive routing based on live performance
    * Canary deployments for prompt and provider changes

* **Persistence and replay**

    * Durable request replay for debugging and audits
    * Evaluation pipelines using historical telemetry

* **Adopt higher-level LLM orchestration and observability frameworks**

  With more time, I would integrate **LangChain**, **LangGraph**, and **LangFuse** more deeply:

  * **LangChain** to standardize prompt composition, tool calling, and provider abstraction instead of maintaining custom glue code.
  * **LangGraph** to model the LLM pipeline (normalization, planning, retries, guardrails, human-in-the-loop) as an explicit state machine, making complex flows easier to reason about, test, and extend.
  * **LangFuse** to complement LangSmith with production-grade analytics focused on cost tracking, prompt performance comparison, and long-term quality trends.

  This would reduce custom orchestration code, improve debuggability, and make the system more scalable as workflows and decision logic grow in complexity.


