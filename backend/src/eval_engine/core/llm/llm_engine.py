"""Local Ollama coaching. Never accept a provider URL from a request."""
import asyncio
import os
import re

import httpx
from pydantic import BaseModel, ConfigDict, Field, ValidationError
from eval_engine.core import BaseEngine
from .prompt_builder import PromptBuilder


class Claim(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    evidence_id: str = Field(min_length=1,max_length=100)
    quote: str = Field(min_length=2,max_length=300)
    text: str = Field(min_length=5,max_length=600)


class Draft(BaseModel):
    model_config = ConfigDict(extra="forbid")
    strengths: list[Claim] = Field(max_length=3)
    improvements: list[Claim] = Field(max_length=3)
    follow_ups: list[Claim] = Field(min_length=1,max_length=3)


class ProviderUnavailable(Exception):
    pass


class InvalidDraft(Exception):
    pass


def validate(raw, evidence, language):
    try:
        draft = Draft.model_validate_json(raw)
    except ValidationError as exc:
        raise InvalidDraft from exc
    script = {"English":r"[A-Za-z]", "Telugu":r"[\u0c00-\u0c7f]", "Hindi":r"[\u0900-\u097f]"}[language]
    if not evidence or any(not item.get("text") for item in evidence):
        raise InvalidDraft
    sources = {item["id"]:item["text"] for item in evidence}
    for item in draft.strengths+draft.improvements+draft.follow_ups:
        if (item.quote not in sources.get(item.evidence_id,"") or not any(c.isalnum() for c in item.quote)
                or not re.search(script,item.text)):
            raise InvalidDraft
    return draft.model_dump()


class LLMEngine(BaseEngine):
    def __init__(self, transport=None):
        super().__init__()
        self.transport = transport
        self.model = os.getenv("AJNA_LLM_MODEL","qwen2.5:3b")

    async def initialize(self):
        if not re.fullmatch(r"[A-Za-z0-9_.-]+:[A-Za-z0-9_.-]+",self.model) or "cloud" in self.model.lower():
            raise ProviderUnavailable
        self._initialized = True

    async def process(self,data):
        await self.initialize()
        try:
            return await asyncio.wait_for(self._request(data), timeout=90)
        except (asyncio.TimeoutError,httpx.HTTPError) as exc:
            raise ProviderUnavailable from exc
        except (KeyError,TypeError,ValueError,AttributeError) as exc:
            raise InvalidDraft from exc

    async def _request(self,data):
        async with httpx.AsyncClient(base_url="http://127.0.0.1:11434",transport=self.transport,
                                     trust_env=False,follow_redirects=False,timeout=httpx.Timeout(85,connect=3)) as client:
            # Confirm a locally installed model before transmitting any answer.
            info = (await client.post("/api/show",json={"model":self.model})).raise_for_status().json()
            if info.get("remote_host") or info.get("remote_model") or not info.get("details",{}).get("parameter_size"):
                raise ProviderUnavailable
            payload = {"model":self.model,"stream":False,"format":Draft.model_json_schema(),
                       "messages":PromptBuilder().messages(**data),
                       "options":{"temperature":0.1,"num_ctx":16384,"num_predict":1800}}
            reply = (await client.post("/api/chat",json=payload)).raise_for_status().json()
            if not reply.get("done") or reply.get("done_reason")=="length":
                raise InvalidDraft
            return validate(reply["message"]["content"],data["evidence"],data["language"])

    async def shutdown(self):
        self._initialized = False
