"""Owner-only observations, separate from report exports and provider context."""
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.core.exceptions import NexusException


Evidence = Literal["supported", "insufficient", "contradicted"]


class Observation(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True, strict=True)
    rating: Literal["helpful", "mixed", "unhelpful"]
    note: str = Field(default="", max_length=1000)

    evidence: dict[str, Evidence] = Field(default_factory=dict, max_length=8)

    def checked(self, report):
        cited = {str(row["line"]) for row in report["findings"] if row["evidence"]}
        if self.evidence.keys() - cited:
            raise NexusException("INVALID_CITATION", "Choose a finding with saved evidence.", 422)
        return self.model_dump()
