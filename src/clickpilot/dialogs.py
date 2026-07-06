"""Dialogs for step recording, editing, scheduling, and the run countdown."""
from __future__ import annotations

from datetime import datetime

from PySide6.QtCore import QDate, Qt, QTime, QTimer
from PySide6.QtGui import QKeySequence
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDateEdit,
    QDialog,
    QDoubleSpinBox,
    QFormLayout,
    QHBoxLayout,
    QKeySequenceEdit,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QSpinBox,
    QTimeEdit,
    QVBoxLayout,
)

from .automation import list_window_titles, normalize_hotkey_text
from .core import ActionStep, Schedule, Sequence
from .theme import Glyphs
from .widgets import danger_button, filled_button, text_button, tonal_button


def _dialog_buttons(dialog: QDialog, ok_text: str = "Save") -> QHBoxLayout:
    row = QHBoxLayout()
    row.addStretch(1)
    cancel = text_button("Cancel")
    cancel.clicked.connect(dialog.reject)
    ok = filled_button(ok_text)
    ok.clicked.connect(dialog.accept)
    ok.setDefault(True)
    row.addWidget(cancel)
    row.addWidget(ok)
    return row


def _title(dialog: QDialog, text: str, help_text: str = "") -> QVBoxLayout:
    layout = QVBoxLayout(dialog)
    layout.setContentsMargins(24, 20, 24, 20)
    layout.setSpacing(14)
    title = QLabel(text)
    title.setProperty("role", "title")
    layout.addWidget(title)
    if help_text:
        help_label = QLabel(help_text)
        help_label.setProperty("role", "subtitle")
        help_label.setWordWrap(True)
        layout.addWidget(help_label)
    return layout


class TextStepDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Insert text")
        self.setMinimumWidth(420)
        self.text_edit = QPlainTextEdit()
        self.text_edit.setPlaceholderText("Text to insert when this step runs…")
        self.mode_box = QComboBox()
        self.mode_box.addItems(["clipboard", "type"])
        self.capture_target_box = QCheckBox("Capture a field target before inserting text")
        self.capture_target_box.setChecked(True)

        layout = _title(self, "Insert text", "Paste is fastest. Type mode presses each key like a person.")
        form = QFormLayout()
        form.setSpacing(10)
        form.addRow("Text", self.text_edit)
        form.addRow("Insert mode", self.mode_box)
        layout.addLayout(form)
        layout.addWidget(self.capture_target_box)
        layout.addLayout(_dialog_buttons(self, "Add step"))

    def value(self) -> tuple[str, str, bool]:
        return (
            self.text_edit.toPlainText(),
            self.mode_box.currentText(),
            self.capture_target_box.isChecked(),
        )


class ClickStepDialog(QDialog):
    """Name + mouse button + click count in one dialog, then target capture."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Record a click")
        self.setMinimumWidth(400)
        self.name_edit = QLineEdit("Click a button")
        self.button_box = QComboBox()
        self.button_box.addItems(["left", "right", "middle"])
        self.count_spin = QSpinBox()
        self.count_spin.setRange(1, 2)
        self.count_spin.setValue(1)

        layout = _title(
            self,
            "Record a click",
            "After saving, the screen dims so you can click a point or drag a box where this click should land.",
        )
        form = QFormLayout()
        form.setSpacing(10)
        form.addRow("Action name", self.name_edit)
        form.addRow("Mouse button", self.button_box)
        form.addRow("Click count", self.count_spin)
        layout.addLayout(form)
        layout.addLayout(_dialog_buttons(self, "Pick target"))

    def value(self) -> tuple[str, str, int]:
        return (
            self.name_edit.text().strip() or "Click a button",
            self.button_box.currentText(),
            self.count_spin.value(),
        )


class WaitStepDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Wait")
        self.setMinimumWidth(360)
        self.name_edit = QLineEdit("Wait before the next action")
        self.seconds_spin = QDoubleSpinBox()
        self.seconds_spin.setRange(0, 86400)
        self.seconds_spin.setDecimals(2)
        self.seconds_spin.setSuffix(" s")
        self.seconds_spin.setValue(1)

        layout = _title(self, "Wait", "Pause before the next action, e.g. while a page loads.")
        form = QFormLayout()
        form.setSpacing(10)
        form.addRow("Action name", self.name_edit)
        form.addRow("Wait", self.seconds_spin)
        layout.addLayout(form)
        layout.addLayout(_dialog_buttons(self, "Add step"))

    def value(self) -> tuple[str, float]:
        return (
            self.name_edit.text().strip() or "Wait before the next action",
            self.seconds_spin.value(),
        )


class HotkeyStepDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Press keys")
        self.setMinimumWidth(380)
        self.name_edit = QLineEdit("Press keys")
        self.key_edit = QKeySequenceEdit()
        if hasattr(self.key_edit, "setMaximumSequenceLength"):
            self.key_edit.setMaximumSequenceLength(1)

        layout = _title(self, "Press keys", "Click the box, then press the key or shortcut once.")
        form = QFormLayout()
        form.setSpacing(10)
        form.addRow("Action name", self.name_edit)
        form.addRow("Key or shortcut", self.key_edit)
        layout.addLayout(form)
        layout.addLayout(_dialog_buttons(self, "Add step"))

    def value(self) -> tuple[str, str]:
        raw_hotkey = self.key_edit.keySequence().toString(QKeySequence.SequenceFormat.PortableText)
        hotkey = normalize_hotkey_text(raw_hotkey) if raw_hotkey.strip() else ""
        return (self.name_edit.text().strip() or f"Press {hotkey}", hotkey)


class FocusWindowDialog(QDialog):
    def __init__(self, window_titles: list[str] | None = None, parent=None, title_provider=list_window_titles):
        super().__init__(parent)
        self.setWindowTitle("Bring window to front")
        self.setMinimumWidth(440)
        self.title_provider = title_provider
        self.name_edit = QLineEdit("Bring window to front")
        self.window_box = QComboBox()
        self.window_box.setEditable(True)
        self._set_window_titles(window_titles or [])

        layout = _title(
            self,
            "Bring window to front",
            "Choose an already-open app/window. It will be brought to the front before the next action runs.",
        )
        form = QFormLayout()
        form.setSpacing(10)
        form.addRow("Action name", self.name_edit)
        form.addRow("Window title contains", self.window_box)
        layout.addLayout(form)
        refresh_button = tonal_button("Refresh open windows", Glyphs.REFRESH)
        refresh_button.clicked.connect(self.refresh_windows)
        layout.addWidget(refresh_button, alignment=Qt.AlignmentFlag.AlignLeft)
        layout.addLayout(_dialog_buttons(self, "Add step"))

    def refresh_windows(self):
        current_text = self.window_box.currentText().strip()
        self._set_window_titles(self.title_provider())
        if current_text and self.window_box.findText(current_text) < 0:
            self.window_box.setEditText(current_text)

    def _set_window_titles(self, window_titles: list[str]):
        current_text = self.window_box.currentText().strip() if hasattr(self, "window_box") else ""
        self.window_box.clear()
        self.window_box.addItems(window_titles)
        if current_text and self.window_box.findText(current_text) < 0:
            self.window_box.setEditText(current_text)

    def value(self) -> tuple[str, str]:
        window_query = self.window_box.currentText().strip()
        default_name = f"Bring {window_query} to front" if window_query else "Bring window to front"
        return (self.name_edit.text().strip() or default_name, window_query)


class ActionStepDialog(QDialog):
    def __init__(self, step: ActionStep, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Edit action")
        self.setMinimumWidth(440)
        self.name_edit = QLineEdit(step.name)
        self.delay_spin = QDoubleSpinBox()
        self.delay_spin.setRange(0, 86400)
        self.delay_spin.setDecimals(2)
        self.delay_spin.setSuffix(" s")
        self.delay_spin.setValue(step.delay_before)

        self.text_edit = QPlainTextEdit(step.text)
        self.mode_box = QComboBox()
        self.mode_box.addItems(["clipboard", "type"])
        self.mode_box.setCurrentText(step.text_mode if step.text_mode in ["clipboard", "type"] else "clipboard")

        self.wait_spin = QDoubleSpinBox()
        self.wait_spin.setRange(0, 86400)
        self.wait_spin.setDecimals(2)
        self.wait_spin.setSuffix(" s")
        self.wait_spin.setValue(step.seconds)

        self.hotkey_edit = QLineEdit(step.hotkey)
        self.window_edit = QLineEdit(step.window_query)
        self.click_button_box = QComboBox()
        self.click_button_box.addItems(["left", "right", "middle"])
        self.click_button_box.setCurrentText(step.click_button if step.click_button in ["left", "right", "middle"] else "left")
        self.click_count_spin = QSpinBox()
        self.click_count_spin.setRange(1, 2)
        self.click_count_spin.setValue(max(1, min(2, step.click_count)))
        self.hold_spin = QSpinBox()
        self.hold_spin.setRange(0, 10000)
        self.hold_spin.setSuffix(" ms")
        self.hold_spin.setValue(step.hold_ms)
        self.target_label = QLabel(target_text(step.target))
        self.target_label.setProperty("role", "subtitle")
        self.target_label.setWordWrap(True)

        layout = _title(self, "Edit action")
        form = QFormLayout()
        form.setSpacing(10)
        form.addRow("Action name", self.name_edit)
        form.addRow("Delay before action", self.delay_spin)
        if step.kind == "click":
            form.addRow("Mouse button", self.click_button_box)
            form.addRow("Click count", self.click_count_spin)
            form.addRow("Hold", self.hold_spin)
            form.addRow("Target", self.target_label)
        elif step.kind == "text":
            form.addRow("Text", self.text_edit)
            form.addRow("Insert mode", self.mode_box)
            form.addRow("Target", self.target_label)
        elif step.kind == "wait":
            form.addRow("Wait", self.wait_spin)
        elif step.kind == "hotkey":
            form.addRow("Keys", self.hotkey_edit)
        elif step.kind == "focus":
            help_label = QLabel("Brings a matching open app/window to the front before the next action.")
            help_label.setProperty("role", "subtitle")
            help_label.setWordWrap(True)
            form.addRow("", help_label)
            form.addRow("Window title contains", self.window_edit)
        layout.addLayout(form)
        layout.addLayout(_dialog_buttons(self))

    def apply_to(self, step: ActionStep) -> ActionStep:
        step.name = self.name_edit.text().strip() or step_name(step)
        step.delay_before = self.delay_spin.value()
        if step.kind == "click":
            step.click_button = self.click_button_box.currentText()
            step.click_count = self.click_count_spin.value()
            step.hold_ms = self.hold_spin.value()
        elif step.kind == "text":
            step.text = self.text_edit.toPlainText()
            step.text_mode = self.mode_box.currentText()
        elif step.kind == "wait":
            step.seconds = self.wait_spin.value()
        elif step.kind == "hotkey":
            step.hotkey = self.hotkey_edit.text().strip()
        elif step.kind == "focus":
            step.window_query = self.window_edit.text().strip()
        return step


class ScheduleDialog(QDialog):
    def __init__(self, sequences: list[Sequence], schedule: Schedule | None = None, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Schedule")
        self.setMinimumWidth(420)
        self.name_edit = QLineEdit(schedule.name if schedule else "")
        self.name_edit.setPlaceholderText("e.g. Nightly report run")
        self.sequence_box = QComboBox()
        for sequence in sequences:
            self.sequence_box.addItem(sequence.name, sequence.id)
        if schedule:
            index = self.sequence_box.findData(schedule.sequence_id)
            if index >= 0:
                self.sequence_box.setCurrentIndex(index)
        start_at = schedule.next_run_at if schedule and schedule.next_run_at else datetime.now().replace(second=0, microsecond=0)
        self.date_edit = QDateEdit()
        self.date_edit.setCalendarPopup(True)
        self.date_edit.setDate(QDate(start_at.year, start_at.month, start_at.day))
        self.time_edit = QTimeEdit()
        self.time_edit.setDisplayFormat("HH:mm:ss")
        self.time_edit.setTime(QTime(start_at.hour, start_at.minute, start_at.second))
        self.recurrence_box = QComboBox()
        self.recurrence_box.addItems(["once", "daily", "weekly"])
        if schedule:
            index = self.recurrence_box.findText(schedule.recurrence)
            self.recurrence_box.setCurrentIndex(max(0, index))

        layout = _title(self, "Schedule", "The app must stay open for scheduled runs to start.")
        form = QFormLayout()
        form.setSpacing(10)
        form.addRow("Name", self.name_edit)
        form.addRow("Automation", self.sequence_box)
        form.addRow("Date", self.date_edit)
        form.addRow("Time", self.time_edit)
        form.addRow("Repeat", self.recurrence_box)
        layout.addLayout(form)
        layout.addLayout(_dialog_buttons(self))

    def apply_to(self, schedule: Schedule) -> Schedule:
        schedule.name = self.name_edit.text().strip() or "Untitled schedule"
        schedule.sequence_id = self.sequence_box.currentData()
        date = self.date_edit.date()
        time = self.time_edit.time()
        schedule.next_run_at = datetime(
            date.year(),
            date.month(),
            date.day(),
            time.hour(),
            time.minute(),
            time.second(),
        )
        schedule.recurrence = self.recurrence_box.currentText()
        return schedule


class CountdownDialog(QDialog):
    def __init__(self, sequence_name: str, seconds: int, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Scheduled run")
        self.setMinimumWidth(360)
        self.remaining = max(1, seconds)
        self.sequence_name = sequence_name

        layout = _title(self, "Scheduled run")
        self.name_label = QLabel(sequence_name)
        self.name_label.setProperty("role", "title")
        self.name_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.name_label)
        self.label = QLabel()
        self.label.setProperty("role", "display")
        self.label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.label)
        hint = QLabel("Starting automatically. Cancel to skip this run.")
        hint.setProperty("role", "subtitle")
        hint.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(hint)
        self.cancel_button = danger_button("Cancel this run")
        self.cancel_button.clicked.connect(self.reject)
        layout.addWidget(self.cancel_button, alignment=Qt.AlignmentFlag.AlignCenter)

        self.timer = QTimer(self)
        self.timer.timeout.connect(self._tick)
        self._update_label()
        self.timer.start(1000)

    def _tick(self):
        self.remaining -= 1
        if self.remaining <= 0:
            self.timer.stop()
            self.accept()
            return
        self._update_label()

    def _update_label(self):
        self.label.setText(f"{self.remaining}")


def step_name(step: ActionStep) -> str:
    if step.name.strip():
        return step.name.strip()
    names = {
        "click": "Click",
        "text": "Insert text",
        "wait": "Wait",
        "hotkey": "Press keys",
        "focus": "Bring window to front",
    }
    return names.get(step.kind, step.kind.title())


def step_value(step: ActionStep) -> str:
    if step.kind == "click":
        return target_text(step.target)
    if step.kind == "text":
        return f"{step.text[:40]} at {target_text(step.target)}"
    if step.kind == "wait":
        return f"{step.seconds:g} seconds"
    if step.kind == "hotkey":
        return step.hotkey
    if step.kind == "focus":
        return step.window_query
    return ""


def step_options(step: ActionStep) -> str:
    if step.kind == "click":
        return f"{step.click_button}, {step.click_count} click(s)"
    if step.kind == "text":
        return step.text_mode
    return ""


def target_text(target: dict) -> str:
    if not target:
        return "(no target)"
    if target.get("type") == "area":
        return f"area {target.get('x')},{target.get('y')} {target.get('width')}x{target.get('height')}"
    return f"point {target.get('x')},{target.get('y')}"
