from providers.base import LLMProvider


class SonnetLLMProvider(LLMProvider):
    def __init__(self):
        super().__init__("claude-3.5-sonnet")

    def _call_llm(self, prompt, config):
        return {
            "output": "Mock Sonnet fallback response",
            "tokens_in": 380,
            "tokens_out": 420
        }
