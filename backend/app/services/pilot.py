"""Owner-only observations, separate from report exports and provider context."""
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class Observation(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True, strict=True)
    rating: Literal["helpful", "mixed", "unhelpful"]
    note: str = Field(default="", max_length=1000)

    def checked(self, report):
        return self.model_dump()
