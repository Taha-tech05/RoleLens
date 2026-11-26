"""Fixed action space (A3). The LLM can only emit one of these validated models."""
from __future__ import annotations

from typing import Annotated, Literal, Union

from pydantic import BaseModel, Field, TypeAdapter


class Click(BaseModel):
    name: Literal["click"]
    id: str = Field(min_length=1)


class Type(BaseModel):
    name: Literal["type"]
    id: str = Field(min_length=1)
    text: str = Field(max_length=500)


class Select(BaseModel):
    name: Literal["select"]
    id: str = Field(min_length=1)
    value: str = Field(min_length=1, max_length=200)


class Hover(BaseModel):
    name: Literal["hover"]
    id: str = Field(min_length=1)


class Back(BaseModel):
    name: Literal["back"]


class Finish(BaseModel):
    name: Literal["finish"]


class GiveUp(BaseModel):
    name: Literal["give_up"]
    reason: str = Field(default="", max_length=300)


class ReportIssue(BaseModel):
    name: Literal["report_issue"]
    description: str = Field(min_length=3, max_length=500)


Action = Annotated[Union[Click, Type, Select, Hover, Back, Finish, GiveUp, ReportIssue], Field(discriminator="name")]
ActionAdapter: TypeAdapter = TypeAdapter(Action)

ELEMENT_ACTIONS = {"click", "type", "select", "hover"}
TERMINAL_ACTIONS = {"finish", "give_up"}


class AgentTurn(BaseModel):
    """Full model reply: short reasoning + exactly one action."""
    reasoning: str = Field(default="", max_length=1500)
    action: Action
