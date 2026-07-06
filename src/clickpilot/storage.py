from __future__ import annotations

import json
import os
from dataclasses import asdict, dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any

from .core import ActionStep, RunRecord, RunStepRecord, Schedule, Sequence


DEFAULT_SETTINGS = {
    "pre_run_countdown_seconds": 10,
    "failure_screenshots": False,
    "emergency_hotkey": "ctrl+alt+esc",
}


@dataclass
class AppData:
    sequences: list[Sequence] = field(default_factory=list)
    schedules: list[Schedule] = field(default_factory=list)
    run_logs: list[RunRecord] = field(default_factory=list)
    settings: dict[str, Any] = field(default_factory=lambda: dict(DEFAULT_SETTINGS))


class JsonStore:
    def __init__(self, path: Path):
        self.path = path

    def load(self) -> AppData:
        if not self.path.exists():
            return AppData()
        with self.path.open("r", encoding="utf-8") as file:
            payload = json.load(file)
        settings = dict(DEFAULT_SETTINGS)
        settings.update(payload.get("settings", {}))
        return AppData(
            sequences=[_sequence_from_dict(item) for item in payload.get("sequences", [])],
            schedules=[_schedule_from_dict(item) for item in payload.get("schedules", [])],
            run_logs=[_run_record_from_dict(item) for item in payload.get("run_logs", [])],
            settings=settings,
        )

    def save(self, data: AppData) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "sequences": [_sequence_to_dict(item) for item in data.sequences],
            "schedules": [_schedule_to_dict(item) for item in data.schedules],
            "run_logs": [_run_record_to_dict(item) for item in data.run_logs[-200:]],
            "settings": data.settings,
        }
        with self.path.open("w", encoding="utf-8") as file:
            json.dump(payload, file, indent=2)


def default_data_dir() -> Path:
    root = os.environ.get("APPDATA")
    if root:
        return Path(root) / "ClickPilot"
    return Path.home() / ".clickpilot"


def default_store() -> JsonStore:
    return JsonStore(default_data_dir() / "data.json")


def _sequence_to_dict(sequence: Sequence) -> dict[str, Any]:
    return {
        "id": sequence.id,
        "name": sequence.name,
        "tags": sequence.tags,
        "steps": [asdict(step) for step in sequence.steps],
    }


def _sequence_from_dict(payload: dict[str, Any]) -> Sequence:
    return Sequence(
        id=payload.get("id", ""),
        name=payload.get("name", "Untitled sequence"),
        tags=list(payload.get("tags", [])),
        steps=[ActionStep(**step) for step in payload.get("steps", [])],
    )


def _schedule_to_dict(schedule: Schedule) -> dict[str, Any]:
    payload = asdict(schedule)
    payload["next_run_at"] = _datetime_to_text(schedule.next_run_at)
    payload["last_run_at"] = _datetime_to_text(schedule.last_run_at)
    return payload


def _schedule_from_dict(payload: dict[str, Any]) -> Schedule:
    data = dict(payload)
    data["next_run_at"] = _datetime_from_text(data.get("next_run_at"))
    data["last_run_at"] = _datetime_from_text(data.get("last_run_at"))
    return Schedule(**data)


def _run_record_to_dict(record: RunRecord) -> dict[str, Any]:
    payload = asdict(record)
    payload["started_at"] = _datetime_to_text(record.started_at)
    payload["finished_at"] = _datetime_to_text(record.finished_at)
    return payload


def _run_record_from_dict(payload: dict[str, Any]) -> RunRecord:
    data = dict(payload)
    data["started_at"] = _datetime_from_text(data.get("started_at")) or datetime.now()
    data["finished_at"] = _datetime_from_text(data.get("finished_at")) or data["started_at"]
    data["steps"] = [RunStepRecord(**step) for step in data.get("steps", [])]
    return RunRecord(**data)


def _datetime_to_text(value: datetime | None) -> str | None:
    return value.isoformat(timespec="seconds") if value else None


def _datetime_from_text(value: str | None) -> datetime | None:
    if not value:
        return None
    return datetime.fromisoformat(value)
