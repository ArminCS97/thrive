import time
from abc import ABC, abstractmethod
from typing import Dict, Any

from dotenv import load_dotenv

# WE MUST read it right before traceable
load_dotenv()

from langsmith import traceable
from telemetry.logger import log_telemetry


class LLMProvider(ABC):
    def __init__(self, provider_name: str):
        self.provider_name = provider_name

    @abstractmethod
    def _call_llm(self, prompt: str, config: Dict[str, Any]) -> Dict[str, Any]:
        """Provider-specific LLM call (mocked)."""
        pass

    @traceable
    def run_llm(self, prompt: str, config: Dict[str, Any], request_id: str) -> str:
        start = time.time()
        error_type = None

        try:
            response = self._call_llm(prompt, config)
            output = response["output"]
            tokens_in = response["tokens_in"]
            tokens_out = response["tokens_out"]
        except Exception as e:
            error_type = type(e).__name__
            raise
        finally:
            latency_ms = int((time.time() - start) * 1000)

            log_telemetry({
                "request_id": request_id,
                "provider": self.provider_name,
                "model": config["model"],
                "prompt_version": config["prompt_version"],
                "latency_ms": latency_ms,
                "tokens_in": tokens_in if not error_type else 0,
                "tokens_out": tokens_out if not error_type else 0,
                "cost_usd": (tokens_in + tokens_out) / 1000 * config["cost_per_1k_tokens"],
                "error_type": error_type
            })

        return output
