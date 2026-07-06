"""Worker-thread sequence execution plus the global emergency-stop hotkey."""
from __future__ import annotations

import copy
from datetime import datetime

from PySide6.QtCore import QObject, QThread, Signal

from .automation import PyAutoGuiExecutor, normalize_hotkey_text
from .core import ActionStep, Sequence, StepResult, run_sequence


class StoppableExecutor:
    def __init__(self, screen_geometries: list[dict] | None = None):
        self.stop_requested = False
        self.delegate = PyAutoGuiExecutor(self._sleep, screen_geometries)

    def stop(self):
        self.stop_requested = True

    def execute_step(self, step: ActionStep) -> StepResult:
        if self.stop_requested:
            return StepResult(False, "Stopped by user")
        return self.delegate.execute_step(step)

    def _sleep(self, seconds: float):
        end_at = datetime.now().timestamp() + seconds
        while datetime.now().timestamp() < end_at:
            if self.stop_requested:
                raise RuntimeError("Stopped by user")
            QThread.msleep(100)


class RunnerWorker(QObject):
    finished = Signal(object)

    def __init__(self, sequence: Sequence, screen_geometries: list[dict] | None = None):
        super().__init__()
        self.sequence = copy.deepcopy(sequence)
        self.executor = StoppableExecutor(screen_geometries)

    def run(self):
        record = run_sequence(self.sequence, self.executor)
        self.finished.emit(record)

    def stop(self):
        self.executor.stop()


def hotkey_to_pynput(combo: str) -> str:
    """Convert 'ctrl+alt+esc' into pynput's '<ctrl>+<alt>+<esc>' format."""
    keys = normalize_hotkey_text(combo).split("+")
    return "+".join(f"<{key}>" if len(key) > 1 else key for key in keys)


class EmergencyStopListener(QObject):
    """Global hotkey that stops the running automation from anywhere.

    Uses pynput so it works even when ClickPilot is not the focused app.
    Emits `triggered` on the listener thread; connect with a queued
    connection (the default across threads) to act on the UI thread.
    """

    triggered = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._listener = None
        self._combo = ""

    @property
    def active(self) -> bool:
        return self._listener is not None

    @property
    def combo(self) -> str:
        return self._combo

    def start(self, combo: str) -> bool:
        self.stop()
        combo = (combo or "").strip()
        if not combo:
            return False
        try:
            from pynput import keyboard

            mapping = {hotkey_to_pynput(combo): self.triggered.emit}
            self._listener = keyboard.GlobalHotKeys(mapping)
            self._listener.start()
            self._combo = combo
            return True
        except Exception:
            self._listener = None
            self._combo = ""
            return False

    def stop(self):
        if self._listener is not None:
            try:
                self._listener.stop()
            except Exception:
                pass
            self._listener = None
        self._combo = ""
