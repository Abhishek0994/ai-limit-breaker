"""AI Limit Breaker main window: Material 3 shell with a navigation rail.

Pages: Automations, Editor, Schedules, Activity, Settings.
All engine behavior (scheduling, queueing, worker threads, capture flow)
is ported unchanged from the proven MVP implementation.
"""
from __future__ import annotations

import copy
from collections import deque
from datetime import datetime

from PySide6.QtCore import Qt, QThread, QTimer
from PySide6.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QDialog,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QInputDialog,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMenu,
    QMessageBox,
    QScrollArea,
    QSpinBox,
    QStackedWidget,
    QSystemTrayIcon,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from . import APP_NAME, __version__
from .core import ActionStep, RunRecord, Schedule, ScheduleBook, Sequence, make_id
from .automation import list_window_titles
from .dialogs import (
    ActionStepDialog,
    ClickStepDialog,
    CountdownDialog,
    FocusWindowDialog,
    HotkeyStepDialog,
    ScheduleDialog,
    TextStepDialog,
    WaitStepDialog,
    step_name,
    step_options,
    step_value,
)
from .overlays import (
    AutoRecordBar,
    MultiScreenAutoRecordOverlay,
    MultiScreenCaptureOverlay,
    automation_screen_geometries,
)
from .runner import EmergencyStopListener, RunnerWorker
from .storage import JsonStore, default_store
from .theme import Glyphs, app_icon, logo_pixmap
from .widgets import (
    Card,
    PageHeader,
    Switch,
    danger_button,
    filled_button,
    outlined_button,
    status_chip,
    text_button,
    tonal_button,
)

PAGE_AUTOMATIONS = 0
PAGE_EDITOR = 1
PAGE_SCHEDULES = 2
PAGE_ACTIVITY = 3
PAGE_SETTINGS = 4


class MainWindow(QMainWindow):
    def __init__(self, store: JsonStore | None = None):
        super().__init__()
        self.store = store or default_store()
        self.data = self.store.load()
        ScheduleBook(self.data.schedules).mark_missed_before(datetime.now())
        self.current_sequence_id: str | None = None
        self.run_queue = deque()
        self.worker_thread: QThread | None = None
        self.worker: RunnerWorker | None = None
        self.capture_overlay: MultiScreenCaptureOverlay | None = None
        self.auto_record_bar: AutoRecordBar | None = None
        self.auto_record_overlay: MultiScreenAutoRecordOverlay | None = None
        self.auto_record_window_query = ""

        self.setWindowTitle(APP_NAME)
        self.setWindowIcon(app_icon())
        self.resize(1120, 720)
        self.setMinimumSize(920, 600)

        self._build_ui()
        self._build_tray_icon()
        self._refresh_all()
        self._save()

        self.schedule_timer = QTimer(self)
        self.schedule_timer.timeout.connect(self._check_schedules)
        self.schedule_timer.start(1000)

        self.emergency = EmergencyStopListener(self)
        self.emergency.triggered.connect(self._emergency_stop)
        self._restart_emergency_listener()

    # ------------------------------------------------------------------ shell

    def _build_ui(self):
        root = QWidget()
        root_layout = QHBoxLayout(root)
        root_layout.setContentsMargins(0, 0, 0, 0)
        root_layout.setSpacing(0)

        root_layout.addWidget(self._build_nav_rail())

        self.pages = QStackedWidget()
        self.pages.addWidget(self._build_automations_page())
        self.pages.addWidget(self._build_editor_page())
        self.pages.addWidget(self._build_schedules_page())
        self.pages.addWidget(self._build_activity_page())
        self.pages.addWidget(self._build_settings_page())
        root_layout.addWidget(self.pages, 1)

        self.setCentralWidget(root)
        self.statusBar().showMessage("Ready")
        self._go_to(PAGE_AUTOMATIONS)

    def _build_nav_rail(self) -> QFrame:
        rail = QFrame()
        rail.setObjectName("navRail")
        rail.setFixedWidth(224)
        layout = QVBoxLayout(rail)
        layout.setContentsMargins(12, 16, 12, 16)
        layout.setSpacing(4)

        brand_row = QHBoxLayout()
        brand_row.setSpacing(10)
        brand_icon = QLabel()
        brand_icon.setPixmap(logo_pixmap(32))
        brand = QLabel("AI Limit\nBreaker")
        brand.setStyleSheet("font-size: 15px; font-weight: 700; line-height: 1.1;")
        brand_row.addWidget(brand_icon)
        brand_row.addWidget(brand)
        brand_row.addStretch(1)
        layout.addLayout(brand_row)
        layout.addSpacing(20)

        # The editor has no rail entry: it opens from an automation card
        # (Open / New) and offers its own way back, so a tab is redundant.
        self.nav_buttons = []
        self._nav_pages = []
        for label, glyph, page in [
            ("Automations", Glyphs.HOME, PAGE_AUTOMATIONS),
            ("Schedules", Glyphs.CALENDAR, PAGE_SCHEDULES),
            ("Activity", Glyphs.HISTORY, PAGE_ACTIVITY),
            ("Settings", Glyphs.SETTINGS, PAGE_SETTINGS),
        ]:
            button = tonal_button(label, glyph)
            button.setProperty("nav", "true")
            button.setCheckable(True)
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            button.clicked.connect(lambda checked=False, index=page: self._go_to(index))
            layout.addWidget(button)
            self.nav_buttons.append(button)
            self._nav_pages.append(page)

        layout.addStretch(1)
        version = QLabel(f"v{__version__}")
        version.setProperty("role", "subtitle")
        layout.addWidget(version)
        return rail

    def _build_tray_icon(self):
        self.tray: QSystemTrayIcon | None = None
        if not QSystemTrayIcon.isSystemTrayAvailable():
            return
        self.tray = QSystemTrayIcon(app_icon(), self)
        self.tray.setToolTip(APP_NAME)
        menu = QMenu(self)
        open_action = menu.addAction(f"Open {APP_NAME}")
        open_action.triggered.connect(self._show_from_tray)
        menu.addSeparator()
        quit_action = menu.addAction("Quit")
        quit_action.triggered.connect(QApplication.quit)
        self.tray.setContextMenu(menu)
        self.tray.activated.connect(self._tray_activated)
        self.tray.show()

    def _tray_activated(self, reason):
        if reason == QSystemTrayIcon.ActivationReason.Trigger:
            self._show_from_tray()

    def _show_from_tray(self):
        self.showNormal()
        self.raise_()
        self.activateWindow()

    def _go_to(self, index: int):
        self.pages.setCurrentIndex(index)
        for button, page in zip(self.nav_buttons, self._nav_pages):
            # The editor lives under Automations, so its rail entry stays lit.
            button.setChecked(page == index or (index == PAGE_EDITOR and page == PAGE_AUTOMATIONS))
        if index == PAGE_EDITOR:
            self._refresh_editor_state()

    def _page(self) -> tuple[QWidget, QVBoxLayout]:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(28, 24, 28, 20)
        layout.setSpacing(16)
        return page, layout

    # ---------------------------------------------------------- automations

    def _build_automations_page(self) -> QWidget:
        page, layout = self._page()
        header = PageHeader("Automations", "Record a task once, then run or schedule it any time.")
        new_button = filled_button("New automation", Glyphs.ADD)
        new_button.clicked.connect(self._new_sequence)
        header.add_action(new_button)
        layout.addWidget(header)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        container = QWidget()
        self.cards_layout = QVBoxLayout(container)
        self.cards_layout.setContentsMargins(0, 0, 8, 0)
        self.cards_layout.setSpacing(12)
        self.cards_layout.addStretch(1)
        scroll.setWidget(container)
        layout.addWidget(scroll, 1)
        return page

    def _refresh_sequence_cards(self):
        while self.cards_layout.count() > 1:
            item = self.cards_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        if not self.data.sequences:
            self.cards_layout.insertWidget(0, self._empty_state_card())
            return
        for index, sequence in enumerate(self.data.sequences):
            self.cards_layout.insertWidget(index, self._sequence_card(sequence))

    def _empty_state_card(self) -> Card:
        card = Card()
        layout = QVBoxLayout(card)
        layout.setContentsMargins(32, 40, 32, 40)
        layout.setSpacing(10)
        title = QLabel("No automations yet")
        title.setProperty("role", "title")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        subtitle = QLabel("Create your first automation and record the clicks, text, and keys it should repeat.")
        subtitle.setProperty("role", "subtitle")
        subtitle.setAlignment(Qt.AlignmentFlag.AlignCenter)
        subtitle.setWordWrap(True)
        button = filled_button("Create your first automation", Glyphs.ADD)
        button.clicked.connect(self._new_sequence)
        layout.addWidget(title)
        layout.addWidget(subtitle)
        layout.addWidget(button, alignment=Qt.AlignmentFlag.AlignCenter)
        return card

    def _sequence_card(self, sequence: Sequence) -> Card:
        card = Card()
        layout = QHBoxLayout(card)
        layout.setContentsMargins(20, 16, 16, 16)
        layout.setSpacing(12)

        text_column = QVBoxLayout()
        text_column.setSpacing(4)
        name = QLabel(sequence.name)
        name.setProperty("role", "title")
        text_column.addWidget(name)
        schedule_count = sum(1 for s in self.data.schedules if s.sequence_id == sequence.id)
        meta = QLabel(
            f"{len(sequence.steps)} action{'s' if len(sequence.steps) != 1 else ''}"
            f"  ·  {schedule_count} schedule{'s' if schedule_count != 1 else ''}"
        )
        meta.setProperty("role", "subtitle")
        text_column.addWidget(meta)
        layout.addLayout(text_column, 1)

        last_run = self._last_run_for(sequence.id)
        if last_run:
            layout.addWidget(status_chip(last_run.status))

        run_button = tonal_button("Run", Glyphs.PLAY)
        run_button.clicked.connect(lambda checked=False, sid=sequence.id: self._run_sequence_by_id(sid))
        layout.addWidget(run_button)

        open_button = filled_button("Open", Glyphs.EDIT)
        open_button.clicked.connect(lambda checked=False, sid=sequence.id: self._open_sequence(sid))
        layout.addWidget(open_button)

        more_button = tonal_button("", Glyphs.COPY)
        more_button.setToolTip("Duplicate")
        more_button.clicked.connect(lambda checked=False, sid=sequence.id: self._duplicate_sequence_by_id(sid))
        layout.addWidget(more_button)

        delete_button = danger_button("", Glyphs.DELETE)
        delete_button.setToolTip("Delete")
        delete_button.clicked.connect(lambda checked=False, sid=sequence.id: self._delete_sequence_by_id(sid))
        layout.addWidget(delete_button)
        return card

    def _last_run_for(self, sequence_id: str) -> RunRecord | None:
        for record in reversed(self.data.run_logs):
            if record.sequence_id == sequence_id:
                return record
        return None

    # --------------------------------------------------------------- editor

    def _build_editor_page(self) -> QWidget:
        page, layout = self._page()

        self.editor_stack = QStackedWidget()
        layout.addWidget(self.editor_stack, 1)

        # Empty state.
        empty = QWidget()
        empty_layout = QVBoxLayout(empty)
        empty_layout.addStretch(1)
        empty_title = QLabel("Nothing open")
        empty_title.setProperty("role", "display")
        empty_title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        empty_sub = QLabel("Open an automation from the Automations page, or create a new one.")
        empty_sub.setProperty("role", "subtitle")
        empty_sub.setAlignment(Qt.AlignmentFlag.AlignCenter)
        empty_button = filled_button("New automation", Glyphs.ADD)
        empty_button.clicked.connect(self._new_sequence)
        empty_layout.addWidget(empty_title)
        empty_layout.addWidget(empty_sub)
        empty_layout.addSpacing(8)
        empty_layout.addWidget(empty_button, alignment=Qt.AlignmentFlag.AlignCenter)
        empty_layout.addStretch(1)
        self.editor_stack.addWidget(empty)

        # Editor content.
        content = QWidget()
        content_layout = QVBoxLayout(content)
        content_layout.setContentsMargins(0, 0, 0, 0)
        content_layout.setSpacing(14)

        back_button = text_button("‹  All automations")
        back_button.clicked.connect(lambda: self._go_to(PAGE_AUTOMATIONS))
        content_layout.addWidget(back_button, alignment=Qt.AlignmentFlag.AlignLeft)

        name_row = QHBoxLayout()
        name_column = QVBoxLayout()
        name_column.setSpacing(2)
        name_caption = QLabel("AUTOMATION NAME")
        name_caption.setProperty("role", "section")
        self.sequence_name_edit = QLineEdit()
        self.sequence_name_edit.setPlaceholderText("Untitled sequence")
        self.sequence_name_edit.setStyleSheet("font-size: 20px; font-weight: 600;")
        self.sequence_name_edit.editingFinished.connect(self._save_current_sequence)
        name_column.addWidget(name_caption)
        name_column.addWidget(self.sequence_name_edit)
        name_row.addLayout(name_column, 1)

        self.preview_button = outlined_button("Preview", Glyphs.PREVIEW)
        self.preview_button.clicked.connect(self._preview_selected_sequence)
        self.run_now_button = filled_button("Run now", Glyphs.PLAY)
        self.run_now_button.clicked.connect(self._run_selected_sequence)
        self.stop_button = danger_button("Stop", Glyphs.STOP)
        self.stop_button.clicked.connect(self._stop_running_sequence)
        self.stop_button.setEnabled(False)
        for button in (self.preview_button, self.run_now_button, self.stop_button):
            name_row.addWidget(button, alignment=Qt.AlignmentFlag.AlignBottom)
        content_layout.addLayout(name_row)

        record_card = Card(tonal=True)
        record_layout = QVBoxLayout(record_card)
        record_layout.setContentsMargins(16, 12, 16, 14)
        record_layout.setSpacing(10)
        record_caption = QLabel("ADD ACTIONS")
        record_caption.setProperty("role", "section")
        record_layout.addWidget(record_caption)
        record_row = QHBoxLayout()
        record_row.setSpacing(8)
        auto_button = filled_button("Auto record", Glyphs.RECORD)
        auto_button.clicked.connect(self._start_auto_record)
        record_row.addWidget(auto_button)
        for label, glyph, handler in [
            ("Click", Glyphs.CURSOR, self._add_click_step),
            ("Text", Glyphs.TEXT, self._add_text_step),
            ("Wait", Glyphs.CLOCK, self._add_wait_step),
            ("Keys", Glyphs.KEYBOARD, self._add_hotkey_step),
            ("Window front", Glyphs.WINDOW, self._add_focus_step),
        ]:
            button = tonal_button(label, glyph)
            button.clicked.connect(handler)
            record_row.addWidget(button)
        record_row.addStretch(1)
        record_layout.addLayout(record_row)
        content_layout.addWidget(record_card)

        self.steps_table = QTableWidget(0, 4)
        self.steps_table.setHorizontalHeaderLabels(["Action", "What it does", "Delay", "Details"])
        self._style_table(self.steps_table)
        self.steps_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.steps_table.doubleClicked.connect(lambda index: self._edit_step())
        content_layout.addWidget(self.steps_table, 1)

        step_row = QHBoxLayout()
        step_row.setSpacing(8)
        for label, glyph, handler in [
            ("Edit", Glyphs.EDIT, self._edit_step),
            ("Re-record target", Glyphs.TARGET, self._rerecord_step_target),
            ("Move up", Glyphs.UP, self._move_step_up),
            ("Move down", Glyphs.DOWN, self._move_step_down),
        ]:
            button = tonal_button(label, glyph)
            button.clicked.connect(handler)
            step_row.addWidget(button)
        remove_button = danger_button("Remove", Glyphs.DELETE)
        remove_button.clicked.connect(self._delete_step)
        step_row.addWidget(remove_button)
        step_row.addStretch(1)
        content_layout.addLayout(step_row)

        self.editor_stack.addWidget(content)
        return page

    def _refresh_editor_state(self):
        self.editor_stack.setCurrentIndex(1 if self._current_sequence() else 0)

    def _open_sequence(self, sequence_id: str):
        self.current_sequence_id = sequence_id
        self._refresh_steps()
        self._go_to(PAGE_EDITOR)

    # ------------------------------------------------------------ schedules

    def _build_schedules_page(self) -> QWidget:
        page, layout = self._page()
        header = PageHeader("Schedules", f"{APP_NAME} must stay open for scheduled runs to start.")
        add_button = filled_button("Add schedule", Glyphs.ADD)
        add_button.clicked.connect(self._new_schedule)
        header.add_action(add_button)
        layout.addWidget(header)

        self.schedules_table = QTableWidget(0, 6)
        self.schedules_table.setHorizontalHeaderLabels(
            ["Run", "Schedule name", "Automation", "Next run", "Repeat", "Status"]
        )
        self._style_table(self.schedules_table)
        schedules_header = self.schedules_table.horizontalHeader()
        schedules_header.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        for column in range(1, self.schedules_table.columnCount()):
            schedules_header.setSectionResizeMode(column, QHeaderView.ResizeMode.Stretch)
        layout.addWidget(self.schedules_table, 1)

        buttons = QHBoxLayout()
        buttons.setSpacing(8)
        for label, glyph, handler in [
            ("Change", Glyphs.EDIT, self._edit_schedule),
            ("Copy", Glyphs.COPY, self._duplicate_schedule),
        ]:
            button = tonal_button(label, glyph)
            button.clicked.connect(handler)
            buttons.addWidget(button)
        delete_button = danger_button("Delete", Glyphs.DELETE)
        delete_button.clicked.connect(self._delete_schedule)
        buttons.addWidget(delete_button)
        buttons.addStretch(1)
        layout.addLayout(buttons)
        return page

    # -------------------------------------------------------------- activity

    def _build_activity_page(self) -> QWidget:
        page, layout = self._page()
        header = PageHeader("Recent activity", "The last 100 runs, newest first.")
        layout.addWidget(header)
        self.logs_table = QTableWidget(0, 5)
        self.logs_table.setHorizontalHeaderLabels(["Started", "Automation", "Result", "Actions", "Problem"])
        self._style_table(self.logs_table)
        self.logs_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        layout.addWidget(self.logs_table, 1)
        return page

    # -------------------------------------------------------------- settings

    def _build_settings_page(self) -> QWidget:
        page, layout = self._page()
        header = PageHeader("Settings", "Defaults for scheduled and emergency behavior.")
        layout.addWidget(header)

        card = Card()
        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(24, 20, 24, 20)
        card_layout.setSpacing(14)

        form = QFormLayout()
        form.setSpacing(12)
        self.countdown_spin = QSpinBox()
        self.countdown_spin.setRange(1, 300)
        self.countdown_spin.setSuffix(" s")
        self.countdown_spin.setValue(int(self.data.settings.get("pre_run_countdown_seconds", 10)))
        self.countdown_spin.valueChanged.connect(self._save_settings)
        self.hotkey_edit = QLineEdit(str(self.data.settings.get("emergency_hotkey", "ctrl+alt+esc")))
        self.hotkey_edit.editingFinished.connect(self._save_settings)
        form.addRow("Countdown before scheduled runs", self.countdown_spin)
        form.addRow("Emergency stop keys", self.hotkey_edit)
        card_layout.addLayout(form)

        self.emergency_status_label = QLabel()
        self.emergency_status_label.setProperty("role", "subtitle")
        card_layout.addWidget(self.emergency_status_label)

        data_label = QLabel(f"Data is stored locally at {self.store.path}")
        data_label.setProperty("role", "subtitle")
        data_label.setWordWrap(True)
        card_layout.addWidget(data_label)
        layout.addWidget(card)
        layout.addStretch(1)
        return page

    # ------------------------------------------------------------- utilities

    def _style_table(self, table: QTableWidget):
        table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        table.setShowGrid(False)
        table.verticalHeader().setVisible(False)
        table.verticalHeader().setDefaultSectionSize(44)
        table.setAlternatingRowColors(False)

    def _cell_widget(self, widget: QWidget) -> QWidget:
        container = QWidget()
        row = QHBoxLayout(container)
        row.setContentsMargins(10, 4, 10, 4)
        row.addWidget(widget, alignment=Qt.AlignmentFlag.AlignCenter)
        return container

    # ------------------------------------------------------------- refreshes

    def _refresh_all(self):
        self._refresh_sequence_cards()
        self._refresh_steps()
        self._refresh_schedules()
        self._refresh_logs()

    def _refresh_steps(self):
        sequence = self._current_sequence()
        self.steps_table.setRowCount(0)
        self._refresh_editor_state()
        if not sequence:
            self.sequence_name_edit.clear()
            return
        self.sequence_name_edit.setText(sequence.name)
        for step in sequence.steps:
            row = self.steps_table.rowCount()
            self.steps_table.insertRow(row)
            self.steps_table.setItem(row, 0, QTableWidgetItem(step_name(step)))
            self.steps_table.setItem(row, 1, QTableWidgetItem(step_value(step)))
            self.steps_table.setItem(row, 2, QTableWidgetItem(f"{step.delay_before:g} s" if step.delay_before else "—"))
            self.steps_table.setItem(row, 3, QTableWidgetItem(step_options(step)))

    def _refresh_schedules(self):
        self.schedules_table.setRowCount(0)
        for schedule in self.data.schedules:
            row = self.schedules_table.rowCount()
            self.schedules_table.insertRow(row)
            switch = Switch()
            switch.setChecked(schedule.enabled)
            switch.toggled.connect(
                lambda checked, schedule_id=schedule.id: self._set_schedule_enabled(schedule_id, checked)
            )
            self.schedules_table.setCellWidget(row, 0, self._cell_widget(switch))
            sequence = self._sequence_by_id(schedule.sequence_id)
            values = [
                schedule.name,
                sequence.name if sequence else "(missing)",
                schedule.next_run_at.strftime("%Y-%m-%d %H:%M:%S") if schedule.next_run_at else "",
                schedule.recurrence,
            ]
            for column, value in enumerate(values):
                self.schedules_table.setItem(row, column + 1, QTableWidgetItem(value))
            display_status = schedule.status
            if not schedule.enabled and schedule.status == "active":
                display_status = "disabled"
            self.schedules_table.setCellWidget(row, 5, self._cell_widget(status_chip(display_status)))

    def _refresh_logs(self):
        self.logs_table.setRowCount(0)
        for record in reversed(self.data.run_logs[-100:]):
            row = self.logs_table.rowCount()
            self.logs_table.insertRow(row)
            self.logs_table.setItem(row, 0, QTableWidgetItem(record.started_at.strftime("%Y-%m-%d %H:%M:%S")))
            self.logs_table.setItem(row, 1, QTableWidgetItem(record.sequence_name))
            self.logs_table.setCellWidget(row, 2, self._cell_widget(status_chip(record.status)))
            self.logs_table.setItem(row, 3, QTableWidgetItem(str(len(record.steps))))
            self.logs_table.setItem(row, 4, QTableWidgetItem(record.error))

    # ------------------------------------------------------------- sequences

    def _new_sequence(self):
        sequence = Sequence(name="New automation")
        self.data.sequences.append(sequence)
        self.current_sequence_id = sequence.id
        self._save()
        self._refresh_all()
        self._go_to(PAGE_EDITOR)
        self.sequence_name_edit.setFocus()
        self.sequence_name_edit.selectAll()

    def _duplicate_sequence_by_id(self, sequence_id: str):
        sequence = self._sequence_by_id(sequence_id)
        if not sequence:
            return
        duplicate = copy.deepcopy(sequence)
        duplicate.id = make_id()
        duplicate.name = f"{sequence.name} copy"
        for step in duplicate.steps:
            step.id = make_id()
        self.data.sequences.append(duplicate)
        self.current_sequence_id = duplicate.id
        self._save()
        self._refresh_all()

    def _delete_sequence_by_id(self, sequence_id: str):
        sequence = self._sequence_by_id(sequence_id)
        if not sequence:
            return
        answer = QMessageBox.question(
            self,
            "Delete automation",
            f"Delete “{sequence.name}” and its schedules?",
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        self.data.sequences = [item for item in self.data.sequences if item.id != sequence.id]
        self.data.schedules = [item for item in self.data.schedules if item.sequence_id != sequence.id]
        if self.current_sequence_id == sequence.id:
            self.current_sequence_id = None
        self._save()
        self._refresh_all()

    def _save_current_sequence(self):
        sequence = self._current_sequence()
        if not sequence:
            return
        new_name = self.sequence_name_edit.text().strip() or "Untitled sequence"
        if new_name == sequence.name:
            return
        sequence.name = new_name
        self._save()
        self._refresh_sequence_cards()
        self._refresh_schedules()

    # ------------------------------------------------------------ auto record

    def _start_auto_record(self):
        if not self._current_sequence():
            self._new_sequence()
        self.showMinimized()
        QApplication.processEvents()
        self.auto_record_bar = AutoRecordBar(list_window_titles())
        self.auto_record_bar.click_requested.connect(self._auto_add_click_step)
        self.auto_record_bar.text_requested.connect(self._auto_add_text_step)
        self.auto_record_bar.wait_requested.connect(self._auto_add_wait_step)
        self.auto_record_bar.hotkey_requested.connect(self._auto_add_hotkey_step)
        self.auto_record_bar.focus_requested.connect(self._auto_add_focus_step)
        self.auto_record_bar.finished.connect(self._finish_auto_record)
        self.auto_record_bar.canceled.connect(self._cancel_auto_record)
        self._show_auto_record_overlay()
        self.auto_record_bar.show()
        self.auto_record_bar.raise_()
        self.auto_record_bar.activateWindow()

    def _show_auto_record_overlay(self):
        self._close_auto_record_overlay()
        self.auto_record_overlay = MultiScreenAutoRecordOverlay()
        self.auto_record_overlay.show()
        if self.auto_record_bar:
            self.auto_record_bar.raise_()

    def _close_auto_record_overlay(self):
        if self.auto_record_overlay:
            self.auto_record_overlay.close()
            self.auto_record_overlay = None

    def _finish_auto_record(self):
        self._end_auto_record(restore=True)

    def _cancel_auto_record(self):
        self._end_auto_record(restore=True)

    def _end_auto_record(self, restore: bool):
        self._close_auto_record_overlay()
        if self.auto_record_bar:
            self.auto_record_window_query = self.auto_record_bar.selected_window()
            self.auto_record_bar.close()
            self.auto_record_bar = None
        if restore:
            self._restore_after_capture()

    def _hide_auto_record_surfaces(self):
        self._close_auto_record_overlay()
        if self.auto_record_bar:
            self.auto_record_window_query = self.auto_record_bar.selected_window()
            self.auto_record_bar.hide()

    def _resume_auto_record_surfaces(self):
        if not self.auto_record_bar:
            return
        self._show_auto_record_overlay()
        self.auto_record_bar.show()
        self.auto_record_bar.raise_()
        self.auto_record_bar.activateWindow()

    def _append_auto_record_step(self, step: ActionStep):
        if not self._current_sequence():
            self._new_sequence()
        selected_window = self._selected_auto_record_window()
        if selected_window and step.kind != "focus":
            step.window_query = selected_window
        if not step.name:
            step.name = step_name(step)
        self._append_step(step)

    def _selected_auto_record_window(self) -> str:
        if self.auto_record_bar:
            self.auto_record_window_query = self.auto_record_bar.selected_window()
        return self.auto_record_window_query.strip()

    def _capture_auto_record_target(self, callback):
        self._hide_auto_record_surfaces()
        self.capture_overlay = MultiScreenCaptureOverlay()
        self.capture_overlay.captured.connect(lambda target: self._auto_record_target_captured(callback, target))
        self.capture_overlay.canceled.connect(self._auto_record_target_canceled)
        self.capture_overlay.show()
        self.capture_overlay.activateWindow()

    def _auto_record_target_captured(self, callback, target: dict):
        callback(target)
        self._resume_auto_record_surfaces()

    def _auto_record_target_canceled(self):
        self._resume_auto_record_surfaces()

    def _auto_add_click_step(self):
        self._capture_auto_record_target(
            lambda target: self._append_auto_record_step(
                ActionStep(kind="click", name="Click a button", target=target)
            )
        )

    def _auto_add_text_step(self):
        self._hide_auto_record_surfaces()
        dialog = TextStepDialog()
        if dialog.exec() != QDialog.DialogCode.Accepted:
            self._resume_auto_record_surfaces()
            return
        text, mode, capture_target = dialog.value()
        step = ActionStep(kind="text", name="Insert saved text", text=text, text_mode=mode)
        if capture_target:
            self._capture_auto_record_target(lambda target: self._append_auto_record_step(_with_target(step, target)))
        else:
            self._append_auto_record_step(step)
            self._resume_auto_record_surfaces()

    def _auto_add_wait_step(self):
        self._hide_auto_record_surfaces()
        dialog = WaitStepDialog()
        if dialog.exec() == QDialog.DialogCode.Accepted:
            action_name, seconds = dialog.value()
            self._append_auto_record_step(ActionStep(kind="wait", name=action_name, seconds=seconds))
        self._resume_auto_record_surfaces()

    def _auto_add_hotkey_step(self):
        self._hide_auto_record_surfaces()
        dialog = HotkeyStepDialog()
        if dialog.exec() == QDialog.DialogCode.Accepted:
            action_name, hotkey = dialog.value()
            if hotkey:
                self._append_auto_record_step(ActionStep(kind="hotkey", name=action_name, hotkey=hotkey))
        self._resume_auto_record_surfaces()

    def _auto_add_focus_step(self):
        self._hide_auto_record_surfaces()
        dialog = FocusWindowDialog(list_window_titles())
        if dialog.exec() == QDialog.DialogCode.Accepted:
            action_name, window_query = dialog.value()
            if window_query:
                self._append_auto_record_step(ActionStep(kind="focus", name=action_name, window_query=window_query))
        self._resume_auto_record_surfaces()

    # ----------------------------------------------------------- manual steps

    def _add_click_step(self):
        sequence = self._current_sequence()
        if not sequence:
            return
        dialog = ClickStepDialog(self)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        action_name, button, click_count = dialog.value()
        self._capture_target(
            lambda target: self._append_step(
                ActionStep(
                    kind="click",
                    name=action_name,
                    target=target,
                    click_button=button,
                    click_count=click_count,
                )
            )
        )

    def _add_text_step(self):
        sequence = self._current_sequence()
        if not sequence:
            return
        dialog = TextStepDialog(self)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        text, mode, capture_target = dialog.value()
        action_name = self._ask_action_name("Insert saved text")
        if action_name is None:
            return
        step = ActionStep(kind="text", name=action_name, text=text, text_mode=mode)
        if capture_target:
            self._capture_target(lambda target: self._append_step(_with_target(step, target)))
        else:
            self._append_step(step)

    def _add_wait_step(self):
        if not self._current_sequence():
            return
        dialog = WaitStepDialog(self)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        action_name, seconds = dialog.value()
        self._append_step(ActionStep(kind="wait", name=action_name, seconds=seconds))

    def _add_hotkey_step(self):
        if not self._current_sequence():
            return
        dialog = HotkeyStepDialog(self)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        action_name, hotkey = dialog.value()
        if not hotkey:
            QMessageBox.information(self, "No keys recorded", "Click the key box and press the key or shortcut first.")
            return
        self._append_step(ActionStep(kind="hotkey", name=action_name, hotkey=hotkey))

    def _add_focus_step(self):
        if not self._current_sequence():
            return
        dialog = FocusWindowDialog(list_window_titles(), self)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        action_name, window_query = dialog.value()
        if not window_query:
            QMessageBox.information(self, "No window selected", "Choose an open window or type part of its title.")
            return
        self._append_step(ActionStep(kind="focus", name=action_name, window_query=window_query))

    def _ask_action_name(self, default: str) -> str | None:
        value, ok = QInputDialog.getText(
            self,
            "Name this action",
            "Use a short name you will understand later.",
            text=default,
        )
        if not ok:
            return None
        return value.strip() or default

    def _append_step(self, step: ActionStep):
        sequence = self._current_sequence()
        if not sequence:
            return
        sequence.steps.append(step)
        self._save()
        self._refresh_steps()
        self._refresh_sequence_cards()

    def _move_step_up(self):
        self._move_step(-1)

    def _move_step_down(self):
        self._move_step(1)

    def _move_step(self, direction: int):
        sequence = self._current_sequence()
        row = self.steps_table.currentRow()
        if not sequence or row < 0:
            return
        new_row = row + direction
        if not 0 <= new_row < len(sequence.steps):
            return
        sequence.steps[row], sequence.steps[new_row] = sequence.steps[new_row], sequence.steps[row]
        self._save()
        self._refresh_steps()
        self.steps_table.selectRow(new_row)

    def _delete_step(self):
        sequence = self._current_sequence()
        row = self.steps_table.currentRow()
        if not sequence or row < 0:
            return
        del sequence.steps[row]
        self._save()
        self._refresh_steps()
        self._refresh_sequence_cards()

    def _edit_step(self):
        step = self._selected_step()
        if not step:
            return
        dialog = ActionStepDialog(step, self)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            dialog.apply_to(step)
            self._save()
            self._refresh_steps()

    def _rerecord_step_target(self):
        step = self._selected_step()
        if not step:
            return
        if step.kind not in {"click", "text"}:
            QMessageBox.information(self, "No target", "This action does not use a screen target.")
            return
        self._capture_target(lambda target: self._update_step_target(step, target))

    def _update_step_target(self, step: ActionStep, target: dict):
        step.target = target
        self._save()
        self._refresh_steps()

    def _selected_step(self) -> ActionStep | None:
        sequence = self._current_sequence()
        row = self.steps_table.currentRow()
        if not sequence or row < 0 or row >= len(sequence.steps):
            return None
        return sequence.steps[row]

    # ---------------------------------------------------------- target capture

    def _capture_target(self, callback):
        self.showMinimized()
        QApplication.processEvents()
        self.capture_overlay = MultiScreenCaptureOverlay()
        self.capture_overlay.captured.connect(lambda target: self._target_captured(callback, target))
        self.capture_overlay.canceled.connect(self._target_capture_canceled)
        self.capture_overlay.show()
        self.capture_overlay.activateWindow()

    def _target_captured(self, callback, target: dict):
        callback(target)
        self._restore_after_capture()

    def _target_capture_canceled(self):
        self._restore_after_capture()
        self.statusBar().showMessage("Target capture canceled", 4000)

    def _restore_after_capture(self):
        self.showNormal()
        self.raise_()
        self.activateWindow()

    # ------------------------------------------------------------- schedules

    def _new_schedule(self):
        if not self.data.sequences:
            QMessageBox.information(self, "No automations", "Create an automation before adding a schedule.")
            return
        schedule = Schedule()
        dialog = ScheduleDialog(self.data.sequences, schedule, self)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            self.data.schedules.append(dialog.apply_to(schedule))
            self._save()
            self._refresh_schedules()
            self._refresh_sequence_cards()

    def _edit_schedule(self):
        schedule = self._selected_schedule()
        if not schedule:
            return
        dialog = ScheduleDialog(self.data.sequences, schedule, self)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            dialog.apply_to(schedule)
            self._save()
            self._refresh_schedules()

    def _duplicate_schedule(self):
        schedule = self._selected_schedule()
        if not schedule:
            return
        duplicate = copy.deepcopy(schedule)
        duplicate.id = make_id()
        duplicate.name = f"{schedule.name} copy"
        self.data.schedules.append(duplicate)
        self._save()
        self._refresh_schedules()
        self._refresh_sequence_cards()

    def _delete_schedule(self):
        schedule = self._selected_schedule()
        if not schedule:
            return
        self.data.schedules = [item for item in self.data.schedules if item.id != schedule.id]
        self._save()
        self._refresh_schedules()
        self._refresh_sequence_cards()

    def _set_schedule_enabled(self, schedule_id: str, enabled: bool):
        schedule = self._schedule_by_id(schedule_id)
        if not schedule:
            return
        schedule.enabled = bool(enabled)
        schedule.status = "active" if schedule.enabled else "disabled"
        self._save()
        self._refresh_schedules()

    # ---------------------------------------------------------------- running

    def _run_selected_sequence(self):
        sequence = self._current_sequence()
        if sequence:
            self._queue_sequence(sequence)

    def _run_sequence_by_id(self, sequence_id: str):
        sequence = self._sequence_by_id(sequence_id)
        if sequence:
            self._queue_sequence(sequence)

    def _preview_selected_sequence(self):
        sequence = self._current_sequence()
        if not sequence:
            return
        lines = [f"{index + 1}. {step_name(step)}: {step_value(step)}" for index, step in enumerate(sequence.steps)]
        QMessageBox.information(self, "Preview", "\n".join(lines) or "This automation has no steps.")

    def _stop_running_sequence(self):
        if self.worker:
            self.worker.stop()

    def _emergency_stop(self):
        self.run_queue.clear()
        if self.worker:
            self.worker.stop()
        self.statusBar().showMessage("Emergency stop pressed — run stopped and queue cleared", 6000)

    def _check_schedules(self):
        if self.worker_thread:
            return
        book = ScheduleBook(self.data.schedules)
        due = book.due_at(datetime.now())
        if not due:
            return
        for schedule in due:
            sequence = self._sequence_by_id(schedule.sequence_id)
            book.mark_started(schedule.id, datetime.now())
            if sequence:
                self.run_queue.append(sequence)
        self._save()
        self._refresh_schedules()
        self._run_next_queued_sequence(with_countdown=True)

    def _queue_sequence(self, sequence: Sequence):
        self.run_queue.append(sequence)
        self._run_next_queued_sequence(with_countdown=False)

    def _run_next_queued_sequence(self, with_countdown: bool):
        if self.worker_thread or not self.run_queue:
            return
        sequence = self.run_queue.popleft()
        if with_countdown:
            countdown = int(self.data.settings.get("pre_run_countdown_seconds", 10))
            dialog = CountdownDialog(sequence.name, countdown, self)
            if dialog.exec() != QDialog.DialogCode.Accepted:
                self._run_next_queued_sequence(with_countdown=True)
                return
        self._set_running(True, sequence.name)
        self.worker_thread = QThread()
        self.worker = RunnerWorker(sequence, automation_screen_geometries())
        self.worker.moveToThread(self.worker_thread)
        self.worker_thread.started.connect(self.worker.run)
        self.worker.finished.connect(self._sequence_finished)
        self.worker.finished.connect(self.worker_thread.quit)
        self.worker_thread.finished.connect(self.worker.deleteLater)
        self.worker_thread.finished.connect(self.worker_thread.deleteLater)
        self.worker_thread.finished.connect(self._clear_worker_thread)
        self.worker_thread.start()

    def _set_running(self, running: bool, sequence_name: str = ""):
        self.stop_button.setEnabled(running)
        self.run_now_button.setEnabled(not running)
        if running:
            hint = f"  (press {self.emergency.combo} to stop)" if self.emergency.active else ""
            self.statusBar().showMessage(f"Running “{sequence_name}”…{hint}")
        else:
            self.statusBar().showMessage("Ready")

    def _sequence_finished(self, record: RunRecord):
        self.data.run_logs.append(record)
        self._save()
        self._refresh_logs()
        self._refresh_sequence_cards()
        if record.status == "failed":
            QMessageBox.warning(self, "Automation stopped", record.error or "The automation failed.")

    def _clear_worker_thread(self):
        self.worker_thread = None
        self.worker = None
        self._set_running(False)
        self._run_next_queued_sequence(with_countdown=True)

    # --------------------------------------------------------------- settings

    def _save_settings(self):
        self.data.settings["pre_run_countdown_seconds"] = self.countdown_spin.value()
        self.data.settings["emergency_hotkey"] = self.hotkey_edit.text().strip() or "ctrl+alt+esc"
        self._save()
        self._restart_emergency_listener()

    def _restart_emergency_listener(self):
        if not hasattr(self, "emergency"):
            return
        combo = str(self.data.settings.get("emergency_hotkey", "ctrl+alt+esc"))
        started = self.emergency.start(combo)
        if hasattr(self, "emergency_status_label"):
            if started:
                self.emergency_status_label.setText(
                    f"Emergency stop is armed: press {combo} anywhere to stop the current run."
                )
            else:
                self.emergency_status_label.setText(
                    "Emergency stop hotkey could not be armed on this system."
                )

    # ------------------------------------------------------------ persistence

    def _save(self):
        self.store.save(self.data)

    def _current_sequence(self) -> Sequence | None:
        return self._sequence_by_id(self.current_sequence_id)

    def _sequence_by_id(self, sequence_id: str | None) -> Sequence | None:
        for sequence in self.data.sequences:
            if sequence.id == sequence_id:
                return sequence
        return None

    def _selected_schedule(self) -> Schedule | None:
        row = self.schedules_table.currentRow()
        if 0 <= row < len(self.data.schedules):
            return self.data.schedules[row]
        return None

    def _schedule_by_id(self, schedule_id: str) -> Schedule | None:
        for schedule in self.data.schedules:
            if schedule.id == schedule_id:
                return schedule
        return None

    def closeEvent(self, event):
        if hasattr(self, "emergency"):
            self.emergency.stop()
        if getattr(self, "tray", None):
            self.tray.hide()
        super().closeEvent(event)


def create_main_window(store: JsonStore | None = None) -> MainWindow:
    return MainWindow(store)


def _with_target(step: ActionStep, target: dict) -> ActionStep:
    step.target = target
    return step
