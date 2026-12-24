"""Persistent settings shared by the API and offline maintenance."""
import os
import time
from pydantic import BaseModel, ConfigDict, Field, field_validator


class Policy(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, validate_default=True)
    revision: int = Field(default=0, ge=0)
    coaching_enabled: bool = True
    active_llm_model: str = Field(
        default_factory=lambda: os.getenv("AJNA_LLM_MODEL", "qwen2.5:3b"),
        max_length=100, pattern=r"^[A-Za-z0-9_.-]+:[A-Za-z0-9_.-]+$")
    retention_days: int | None = Field(default=None, ge=1, le=3650)

    @field_validator("active_llm_model")
    @classmethod
    def local_only(cls, value):
        if "cloud" in value.lower():
            raise ValueError("Select a local model.")
        return value


async def policy(db):
    return Policy.model_validate(await db.admin_settings.find_one({"_id": "policy"}, {"_id": 0}) or {})


def expired(config):
    if not config.retention_days:
        return {"_id": {"$in": []}}
    cutoff = time.time() - config.retention_days * 86400
    return {"status": "published", "published": {"$lt": cutoff},
            "$or": [{"corrected": {"$exists": False}}, {"corrected": {"$lt": cutoff}}]}
