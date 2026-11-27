"""Persona spec (owner: Taha)."""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

Level = Literal["low", "medium", "high"]


class PersonaSpec(BaseModel):
    persona_id: str | None = None
    role: str
    literacy: Level
    digital_skill: Level
    constraints: list[str] = Field(default_factory=list)
    narrative: str = ""
    confirmed_by_owner: bool = False
    dashboard: str | None = None
