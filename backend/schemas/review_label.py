"""Review label (owner: Hasan). Written by the review-and-replay page; read by Ali's precision metric."""
from typing import Literal

from pydantic import BaseModel, Field


class ReviewLabel(BaseModel):
    finding_id: str = Field(min_length=1)
    reviewer: str = Field(min_length=1)
    verdict: Literal["valid", "false_positive", "resolved"]
    note: str = ""
