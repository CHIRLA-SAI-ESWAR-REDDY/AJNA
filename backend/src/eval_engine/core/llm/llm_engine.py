"""Reserved for phase 10. Never produce fabricated feedback or evidence IDs."""
from typing import Any
from eval_engine.core import BaseEngine
from .prompt_builder import PromptBuilder


class LLMEngine(BaseEngine):
    def __init__(self, api_key: str | None = None, event_bus=None, config=None):
        super().__init__(event_bus=event_bus, config=config)
        self.api_key = api_key
        self.prompt_builder = PromptBuilder()

    def generate_feedback(self, context: str, evidence: list[Any], report_type: str = "interview") -> dict:
        return {"status": "unavailable", "reason": "No verified LLM provider is connected."}

    async def initialize(self):
        raise RuntimeError("No verified LLM provider is connected.")

    async def process(self, data):
        return self.generate_feedback("", [])

    async def shutdown(self):
        self._initialized = False
