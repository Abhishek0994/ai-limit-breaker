from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Any, Iterable, Protocol
from uuid import uuid4


def make_id() -> str:
    return uuid4().hex


@dataclass
class ActionStep:
    id: str = field(default_factory=make_id)
    kind: str = "click"
    name: str = ""
    delay_before: float = 0
    seconds: float = 0
    target: dict[str, Any] = field(default_factory=dict)
    click_button: str = "left"
    click_count: int = 1
    hold_ms: int = 0
    text: str = ""
    text_mode: str = "clipboard"
    hotkey: str = ""
    window_query: str = ""


@dataclass
class Sequence:
    id: str = field(default_factory=make_id)
    name: str = "Untitled sequence"
    tags: list[str] = field(default_factory=list)
    steps: list[ActionStep] = field(default_factory=list)


@dataclass
class Schedule:
    id: str = field(default_factory=make_id)
    name: str = "Untitled schedule"
    sequence_id: str = ""
    next_run_at: datetime | None = None
    recurrence: str = "once"
    enabled: bool = True
    status: str = "active"
    tags: list[str] = field(default_factory=list)
    last_run_at: datetime | None = None


class ScheduleBook:
    def __init__(self, schedules: Iterable[Schedule] | None = None):
        self.schedules = list(schedules or [])

    def due_at(self, now: datetime) -> list[Schedule]:
        return [
            schedule
            for schedule in self.schedules
            if schedule.enabled
            and schedule.status == "active"
            and schedule.next_run_at is not None
            and schedule.next_run_at <= now
        ]

    def mark_missed_before(self, opened_at: datetime) -> None:
        for schedule in self.schedules:
            if (
                schedule.enabled
                and schedule.status == "active"
                and schedule.recurrence == "once"
                and schedule.next_run_at is not None
                and schedule.next_run_at < opened_at
            ):
                schedule.enabled = False
                schedule.status = "missed"

    def mark_started(self, schedule_id: str, started_at: datetime) -> None:
        schedule = self._find(schedule_id)
        schedule.last_run_at = started_at
        schedule.status = "active"
        if schedule.recurrence == "once":
            schedule.enabled = False
            return
        if schedule.next_run_at is None:
            return
        step = _recurrence_delta(schedule.recurrence)
        if step is None:
            schedule.enabled = False
            schedule.status = "unsupported_recurrence"
            return
        while schedule.next_run_at <= started_at:
            schedule.next_run_at = schedule.next_run_at + step

    def _find(self, schedule_id: str) -> Schedule:
        for schedule in self.schedules:
            if schedule.id == schedule_id:
                return schedule
        raise KeyError(f"Schedule not found: {schedule_id}")


def _recurrence_delta(recurrence: str) -> timedelta | None:
    if recurrence == "daily":
        return timedelta(days=1)
    if recurrence == "weekly":
        return timedelta(days=7)
    return None


@dataclass
class StepResult:
    success: bool
    message: str = ""


@dataclass
class RunStepRecord:
    step_id: str
    kind: str
    status: str
    message: str


@dataclass
class RunRecord:
    sequence_id: str
    sequence_name: str
    status: str
    started_at: datetime
    finished_at: datetime
    steps: list[RunStepRecord]
    error: str = ""


class RunExecutor(Protocol):
    def execute_step(self, step: ActionStep) -> StepResult:
        ...


def run_sequence(
    sequence: Sequence,
    executor: RunExecutor,
    now: datetime | None = None,
) -> RunRecord:
    started_at = now or datetime.now()
    step_records: list[RunStepRecord] = []
    status = "success"
    error = ""

    for step in sequence.steps:
        result = executor.execute_step(step)
        step_status = "success" if result.success else "failed"
        step_records.append(
            RunStepRecord(
                step_id=step.id,
                kind=step.kind,
                status=step_status,
                message=result.message,
            )
        )
        if not result.success:
            status = "failed"
            error = result.message
            break

    return RunRecord(
        sequence_id=sequence.id,
        sequence_name=sequence.name,
        status=status,
        started_at=started_at,
        finished_at=datetime.now(),
        steps=step_records,
        error=error,
    )
