"""Owner-only observations, separate from report exports and provider context."""
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.core.exceptions import NexusException


Impact = Literal["helpful", "ignored", "conflict", "irrelevant"]
Evidence = Literal["supported", "insufficient", "contradicted"]


class Observation(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True, strict=True)
    rating: Literal["helpful", "mixed", "unhelpful"]
    note: str = Field(default="", max_length=1000)

    evidence: dict[str, Evidence] = Field(default_factory=dict, max_length=8)

    context: dict[str, Impact] = Field(default_factory=dict, max_length=10)

    usual_minutes: int | None = Field(default=None, ge=1, le=1440)
    nexus_minutes: int | None = Field(default=None, ge=1, le=1440)
    acted: bool = False

    def checked(self, report):
        if (self.usual_minutes is None) != (self.nexus_minutes is None):
            raise NexusException("INCOMPLETE_PAIR", "Provide both times or leave both blank.", 422)
        available = {"decision-" + d["id"] for d in report.get("engineering_decisions", [])}
        available.update(f"memory-{i}" for i, _ in enumerate(report.get("decisions", [])))
        if self.context.keys() - available:
            raise NexusException("INVALID_CONTEXT", "Choose context saved with this report.", 422)
        cited = {str(row["line"]) for row in report["findings"] if row["evidence"]}
        if self.evidence.keys() - cited:
            raise NexusException("INVALID_CITATION", "Choose a finding with saved evidence.", 422)
        return self.model_dump()


def baseline(db, current):
    """Nearest earlier review of the same sources and milestones without selected context."""
    from app.services.continuity import related

    report = current.report
    if not (report.get("engineering_decisions") or report.get("decisions")):
        return None

    def matches(other):
        return (not other.get("engineering_decisions") and not other.get("decisions")
                and other["roadmap"] == report["roadmap"]
                and other["snapshot"] == report["snapshot"]
                and {r["line"]: r["milestone"] for r in other["findings"]}
                == {r["line"]: r["milestone"] for r in report["findings"]})

    for prior in related(db, current):
        if matches(prior.report):
            return {"id": prior.id, "steps": {str(r["line"]): r["next_step"]
                                              for r in prior.report["findings"]}}
    return None
