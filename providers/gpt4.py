import random
from providers.base import LLMProvider

class GPT4LLMProvider(LLMProvider):
    def __init__(self):
        super().__init__("gpt-4")

    def _call_llm(self, prompt, config):
        if random.random() < 0.2:
            raise RuntimeError("Mock GPT-4 failure")

        return {
            "output": "Mock GPT-4 response",
            "tokens_in": 400,
            "tokens_out": 500
        }
