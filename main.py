import os

from providers.gpt4 import GPT4LLMProvider
from providers.sonnet import SonnetLLMProvider
from decorators.retry import retry

from settings import env_variables  # loads .env early

import os

CONFIG = {
    "prompt_version": "p7",
    "model": "gpt-4",
    "cost_per_1k_tokens": 0.03,
    "max_retries": 2
}

@retry(max_retries=CONFIG["max_retries"])
def call_primary(provider, prompt, request_id):
    return provider.run_llm(prompt, CONFIG, request_id)


def run_request(request_id: str):
    primary = GPT4LLMProvider()
    fallback = SonnetLLMProvider()

    try:
        return call_primary(primary, "career prompt", request_id)
    except Exception:
        return fallback.run_llm("career prompt", CONFIG, request_id)


if __name__ == "__main__":
    print(run_request("req-123"))
