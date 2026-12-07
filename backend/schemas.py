from datetime import datetime, timedelta
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


class EventIn(BaseModel):
    """An event sent by an agent hook to AVYRA."""

    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["1.0"]
    event_id: str = Field(min_length=1, max_length=128)
    request_id: str = Field(min_length=1, max_length=128)
    agent: Literal["claude_code"]
    session_id: str = Field(min_length=1, max_length=128)
    tool_name: str = Field(min_length=1, max_length=64)
    tool_input: dict[str, Any]
    workspace: str = Field(min_length=1, max_length=1024)
    created_at: datetime

    @field_validator("created_at")
    @classmethod
    def must_be_utc(cls, value: datetime) -> datetime:
        if value.utcoffset() is None:
            raise ValueError("created_at must include a timezone")
        if value.utcoffset() != timedelta(0):
            raise ValueError("created_at must be in UTC")
        return value


class DecisionOut(BaseModel):
    """A decision returned by AVYRA to the hook."""

    model_config = ConfigDict(extra="forbid")

    decision: Literal["allow", "ask", "deny"]
    reason: str = Field(min_length=1)
    policy_id: str = Field(min_length=1)
    policy_version: int = Field(ge=1)
    source: Literal["policy", "user", "system"]