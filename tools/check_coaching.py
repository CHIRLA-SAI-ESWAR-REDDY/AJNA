"""Check the configured local Ollama model using synthetic content only."""
import asyncio
import sys
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"backend/src"))
from eval_engine.core.llm.llm_engine import LLMEngine, InvalidDraft, ProviderUnavailable


async def check():
    engine = LLMEngine()
    try:
        for language in ("English","Hindi","Telugu"):
            await engine.process(dict(language=language,question="What does FIFO mean?",
                evidence=[dict(id="Q1-example",text="A queue removes the first item added first.")]))
            print(language, "structured response and evidence checks passed")
    except ProviderUnavailable:
        raise SystemExit(f"Local Ollama unavailable or model missing: {engine.model}")
    except InvalidDraft:
        raise SystemExit(f"{language} response failed validation.")
    finally:
        await engine.shutdown()


if __name__ == "__main__":
    asyncio.run(check())
