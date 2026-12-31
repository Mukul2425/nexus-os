"""Combine one voluntary project summary per participant without loading workspaces."""
import argparse
from collections import Counter
import json
from pathlib import Path
from statistics import median
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator

Count = Annotated[int, Field(ge=0)]
Impact = Literal["helpful", "ignored", "conflict", "irrelevant"]


class Summary(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid", allow_inf_nan=False)
    version: Literal[1] = Field(alias="schema")
    reviews: Count
    excluded_samples: Count
    evaluations: Count
    ratings: dict[Literal["helpful", "mixed", "unhelpful"], Count]
    evidence: dict[Literal["supported", "insufficient", "contradicted"], Count]
    decisions: dict[Impact, Count]
    memories: dict[Impact, Count]
    actions_reported: Count
    later_review_with_action_14d: bool
    pairs: Count
    median_saved_pct: float | None = Field(ge=-143900, le=100)

    @model_validator(mode="after")
    def valid_totals(self):
        if (sum(self.ratings.values()) != self.evaluations or self.evaluations > self.reviews
                or max(self.actions_reported, self.pairs) > self.evaluations
                or bool(self.pairs) != (self.median_saved_pct is not None)
                or (self.later_review_with_action_14d and (not self.actions_reported or self.reviews < 2))
                or sum(self.evidence.values()) > 8 * self.evaluations
                or max(sum(self.decisions.values()), sum(self.memories.values())) > 5 * self.evaluations):
            raise ValueError("Invalid summary counts")
        return self


def combine(inputs):
    counts = {key: Counter() for key in ("ratings", "evidence", "decisions", "memories")}
    times = []
    for item in inputs:
        for key, counter in counts.items():
            counter.update(getattr(item, key))
        if item.median_saved_pct is not None:
            times.append(item.median_saved_pct)
    return dict(participants=len(inputs), evaluations=sum(r.evaluations for r in inputs),
                participants_with_timing=len(times),
                median_of_participant_medians_pct=median(times) if times else None,
                participants_with_return_action=sum(r.later_review_with_action_14d for r in inputs),
                **counts)


def read(paths):
    if len(set(p.resolve() for p in paths)) != len(paths):
        raise ValueError("Duplicate file path")
    return [Summary.model_validate_json(p.read_bytes()) for p in paths]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("files", nargs="+", type=Path)
    try:
        result = combine(read(parser.parse_args().files))
    except (OSError, ValidationError, ValueError):
        parser.error("Supply distinct, readable v1 pilot summary files with consistent counts.")
    print(json.dumps(result, indent=2))
