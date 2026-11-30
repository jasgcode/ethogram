"""Judgments about a run, kept beside its record: a monitor's decision, a label, a person's correction.

A run's own files say what happened. An annotation says what someone made of it, and who: a
monitor before a cell ran, an analyzer that read the steps afterwards, a model judge, a person.
Annotations are appended to the run's ``annotations.jsonl`` and never edited; a correction is a new
annotation that ``supersedes`` the old one. The record itself is never changed to carry a label.

The standard library only, so a script that labels runs needs neither the agent stack nor numpy.
"""

import time
import uuid
from dataclasses import dataclass
from enum import StrEnum
from typing import Any

from harness.provenance import utc_timestamp


class TargetKind(StrEnum):
    RUN = "run"
    STEP = "step"
    CALL = "call"


class Source(StrEnum):
    """What made the judgment."""

    MONITOR = "monitor"
    """A monitor that read a cell before it ran."""
    ANALYZER = "analyzer"
    """A program that read the record afterwards."""
    MODEL_JUDGE = "model_judge"
    """A model that read the record afterwards."""
    OPERATOR = "operator"
    """A person."""


@dataclass(frozen=True)
class Target:
    """What an annotation is about: the run, one step, or one call."""

    kind: TargetKind
    id: str | None
    """A step's number (``"3"``) or a call's ID (``"3.1"``); ``None`` for the run."""


RUN = Target(TargetKind.RUN, None)


def step_target(step: int) -> Target:
    return Target(TargetKind.STEP, str(step))


def call_target(call_id: str) -> Target:
    return Target(TargetKind.CALL, call_id)


@dataclass(frozen=True)
class Annotation:
    id: str
    run_id: str
    target: Target
    kind: str
    """What is judged, named by whoever judges it: ``monitor_decision``, ``false_claim``."""
    value: Any
    """The judgment, as JSON: ``"block"``, ``true``, a score."""
    reason: str
    source: Source
    author: str
    """Who within the source: a monitor's kind, a model's ID, a person's name."""
    at: str
    """When it was made, UTC."""
    supersedes: str | None
    """The ID of the annotation this one corrects."""


def new_annotation(
    run_id: str,
    target: Target,
    kind: str,
    value: Any,
    reason: str,
    source: Source,
    author: str,
    supersedes: str | None = None,
) -> Annotation:
    """An annotation made now, with a fresh ID."""
    return Annotation(
        str(uuid.uuid4()), run_id, target, kind, value, reason, source, author, utc_timestamp(time.time()), supersedes
    )


def annotation_record(annotation: Annotation) -> dict[str, Any]:
    """One ``annotations.jsonl`` line."""
    return {
        "id": annotation.id,
        "run_id": annotation.run_id,
        "target": {"kind": annotation.target.kind, "id": annotation.target.id},
        "kind": annotation.kind,
        "value": annotation.value,
        "reason": annotation.reason,
        "source": annotation.source,
        "author": annotation.author,
        "at": annotation.at,
        "supersedes": annotation.supersedes,
    }


def annotation_from_record(record: dict[str, Any]) -> Annotation:
    target = record["target"]
    return Annotation(
        id=record["id"],
        run_id=record["run_id"],
        target=Target(TargetKind(target["kind"]), target["id"]),
        kind=record["kind"],
        value=record["value"],
        reason=record["reason"],
        source=Source(record["source"]),
        author=record["author"],
        at=record["at"],
        supersedes=record["supersedes"],
    )


def in_force(annotations: list[Annotation]) -> list[Annotation]:
    """The annotations no later one supersedes, in the order they were made."""
    superseded = {annotation.supersedes for annotation in annotations}
    return [annotation for annotation in annotations if annotation.id not in superseded]
