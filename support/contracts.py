"""The two public request types and their exact JSON envelopes."""

from typing import Annotated

from pydantic import BaseModel, ConfigDict, StringConstraints, field_validator

Handle = Annotated[str, StringConstraints(min_length=1, max_length=24576)]


class Wire(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid", frozen=True, hide_input_in_errors=True)

    @field_validator("*", mode="after")
    @classmethod
    def clean(cls, v):
        if isinstance(v, str) and (
            not v.strip() or "\x00" in v or any("\ud800" <= c <= "\udfff" for c in v)
        ):
            raise ValueError("Invalid text")
        return v


class Connect(Wire):
    db_url: Annotated[str, StringConstraints(min_length=1, max_length=4096)]


class Connected(Wire):
    source_id: Handle


class Chat(Wire):
    source_id: Handle
    session_id: Annotated[str, StringConstraints(min_length=1, max_length=256)]
    message: Annotated[str, StringConstraints(min_length=1, max_length=4096)]


class Reply(Wire):
    answer: Annotated[str, StringConstraints(min_length=1, max_length=1000)]
    handoff: bool

    @field_validator("answer")
    @classmethod
    def plain(cls, v: str) -> str:
        if len(v.encode("utf-16-le")) > 2000 or any(ord(c) < 32 or c in "<>\x7f" for c in v):
            raise ValueError("Invalid answer")
        return v


REFER = Reply(answer="A team member can check that for you.", handoff=True)
