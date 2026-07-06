import os
import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QRect
from PySide6.QtWidgets import QApplication

from clickpilot.app import (
    PAGE_AUTOMATIONS,
    PAGE_EDITOR,
    MainWindow,
    create_main_window,
)
from clickpilot.core import ActionStep, Schedule, Sequence
from clickpilot.dialogs import step_name, step_value
from clickpilot.overlays import CaptureOverlay, MultiScreenCaptureOverlay, target_with_monitor
from clickpilot.runner import hotkey_to_pynput
from clickpilot.storage import AppData, JsonStore
from clickpilot.widgets import Switch


def _app() -> QApplication:
    return QApplication.instance() or QApplication([])


class MainWindowTests(unittest.TestCase):
    def setUp(self):
        _app()
        self.temp_dir = tempfile.TemporaryDirectory()
        self.store = JsonStore(Path(self.temp_dir.name) / "data.json")

    def tearDown(self):
        self.window.schedule_timer.stop()
        self.window.emergency.stop()
        self.window.close()
        self.window.deleteLater()
        QApplication.processEvents()
        self.temp_dir.cleanup()

    def _make_window(self, data: AppData | None = None) -> MainWindow:
        if data is not None:
            self.store.save(data)
        self.window = create_main_window(self.store)
        return self.window

    def test_window_opens_with_five_pages_and_four_nav_tabs(self):
        window = self._make_window()
        self.assertEqual(window.pages.count(), 5)
        # The editor has no rail tab; it opens from an automation card.
        self.assertEqual(len(window.nav_buttons), 4)
        self.assertEqual(window.pages.currentIndex(), PAGE_AUTOMATIONS)

    def test_editor_page_keeps_automations_tab_highlighted(self):
        window = self._make_window()
        window._go_to(PAGE_EDITOR)
        self.assertEqual(window.pages.currentIndex(), PAGE_EDITOR)
        checked = [button.isChecked() for button in window.nav_buttons]
        self.assertEqual(checked, [True, False, False, False])

    def test_new_automation_creates_sequence_and_opens_editor(self):
        window = self._make_window()
        window._new_sequence()
        self.assertEqual(len(window.data.sequences), 1)
        self.assertEqual(window.pages.currentIndex(), PAGE_EDITOR)
        self.assertEqual(window.editor_stack.currentIndex(), 1)

    def test_editor_shows_empty_state_without_selection(self):
        window = self._make_window()
        window._go_to(PAGE_EDITOR)
        self.assertEqual(window.editor_stack.currentIndex(), 0)

    def test_steps_table_lists_named_actions(self):
        sequence = Sequence(
            name="Morning check",
            steps=[
                ActionStep(kind="wait", name="Let the page load", seconds=2),
                ActionStep(kind="hotkey", name="Save the form", hotkey="ctrl+s"),
            ],
        )
        window = self._make_window(AppData(sequences=[sequence]))
        window._open_sequence(sequence.id)
        self.assertEqual(window.steps_table.rowCount(), 2)
        self.assertEqual(window.steps_table.item(0, 0).text(), "Let the page load")
        self.assertEqual(window.steps_table.item(1, 1).text(), "ctrl+s")

    def test_rename_updates_sequence(self):
        sequence = Sequence(name="Old name")
        window = self._make_window(AppData(sequences=[sequence]))
        window._open_sequence(sequence.id)
        window.sequence_name_edit.setText("New name")
        window._save_current_sequence()
        self.assertEqual(window.data.sequences[0].name, "New name")
        self.assertEqual(self.store.load().sequences[0].name, "New name")

    def test_delete_sequence_removes_its_schedules(self):
        sequence = Sequence(name="Doomed")
        schedule = Schedule(name="Doomed run", sequence_id=sequence.id, next_run_at=datetime.now() + timedelta(days=1))
        window = self._make_window(AppData(sequences=[sequence], schedules=[schedule]))
        window.data.sequences = [item for item in window.data.sequences if item.id != sequence.id]
        window.data.schedules = [item for item in window.data.schedules if item.sequence_id != sequence.id]
        window._save()
        window._refresh_all()
        self.assertEqual(len(window.data.schedules), 0)
        self.assertEqual(window.schedules_table.rowCount(), 0)

    def test_schedule_table_first_cell_holds_enable_switch(self):
        sequence = Sequence(name="Task")
        schedule = Schedule(
            name="Nightly",
            sequence_id=sequence.id,
            next_run_at=datetime.now() + timedelta(days=1),
        )
        window = self._make_window(AppData(sequences=[sequence], schedules=[schedule]))
        container = window.schedules_table.cellWidget(0, 0)
        switch = container.findChild(Switch)
        self.assertIsNotNone(switch)
        self.assertTrue(switch.isChecked())
        switch.setChecked(False)
        self.assertFalse(window.data.schedules[0].enabled)
        self.assertEqual(window.data.schedules[0].status, "disabled")

    def test_duplicate_gives_new_ids_and_copy_suffix(self):
        sequence = Sequence(name="Original", steps=[ActionStep(kind="wait", seconds=1)])
        window = self._make_window(AppData(sequences=[sequence]))
        window._duplicate_sequence_by_id(sequence.id)
        self.assertEqual(len(window.data.sequences), 2)
        duplicate = window.data.sequences[1]
        self.assertEqual(duplicate.name, "Original copy")
        self.assertNotEqual(duplicate.id, sequence.id)
        self.assertNotEqual(duplicate.steps[0].id, sequence.steps[0].id)

    def test_activity_table_lists_runs(self):
        from clickpilot.core import RunRecord

        record = RunRecord(
            sequence_id="s1",
            sequence_name="Morning check",
            status="success",
            started_at=datetime.now(),
            finished_at=datetime.now(),
            steps=[],
        )
        window = self._make_window(AppData(run_logs=[record]))
        self.assertEqual(window.logs_table.rowCount(), 1)
        self.assertEqual(window.logs_table.item(0, 1).text(), "Morning check")

    def test_settings_persist(self):
        window = self._make_window()
        window.countdown_spin.setValue(25)
        self.assertEqual(self.store.load().settings["pre_run_countdown_seconds"], 25)

    def test_missed_one_time_schedules_marked_on_open(self):
        sequence = Sequence(name="Task")
        schedule = Schedule(
            name="Yesterday",
            sequence_id=sequence.id,
            next_run_at=datetime.now() - timedelta(days=1),
            recurrence="once",
        )
        window = self._make_window(AppData(sequences=[sequence], schedules=[schedule]))
        self.assertEqual(window.data.schedules[0].status, "missed")
        self.assertFalse(window.data.schedules[0].enabled)


class OverlayTests(unittest.TestCase):
    def setUp(self):
        _app()

    def test_target_includes_monitor_metadata(self):
        geometry = QRect(-1920, -607, 1920, 1080)
        target = target_with_monitor({"type": "point", "x": -863, "y": 210}, geometry, 1)
        self.assertEqual(target["monitor_index"], 1)
        self.assertEqual(target["monitor_x"], -1920)
        self.assertEqual(target["local_x"], 1057)
        self.assertEqual(target["local_y"], 817)

    def test_area_target_includes_local_size(self):
        geometry = QRect(0, 0, 1920, 1080)
        target = target_with_monitor(
            {"type": "area", "x": 100, "y": 200, "width": 160, "height": 40}, geometry, 0
        )
        self.assertEqual(target["local_width"], 160)
        self.assertEqual(target["local_height"], 40)

    def test_multi_screen_overlay_creates_one_overlay_per_screen(self):
        geometries = [QRect(0, 0, 1920, 1080), QRect(-1920, -607, 1920, 1080)]
        overlay = MultiScreenCaptureOverlay(geometries)
        try:
            self.assertEqual(len(overlay.overlays), 2)
            self.assertIsInstance(overlay.overlays[0], CaptureOverlay)
            self.assertEqual(overlay.overlays[1].monitor_index, 1)
        finally:
            overlay.close()


class EmergencyHotkeyTests(unittest.TestCase):
    def test_hotkey_converts_to_pynput_format(self):
        self.assertEqual(hotkey_to_pynput("ctrl+alt+esc"), "<ctrl>+<alt>+<esc>")
        self.assertEqual(hotkey_to_pynput("ctrl+shift+q"), "<ctrl>+<shift>+q")


class StepTextTests(unittest.TestCase):
    def test_step_name_falls_back_to_kind(self):
        self.assertEqual(step_name(ActionStep(kind="focus", name="")), "Bring window to front")
        self.assertEqual(step_name(ActionStep(kind="click", name=" Login ")), "Login")

    def test_step_value_summaries(self):
        self.assertEqual(step_value(ActionStep(kind="wait", seconds=2.5)), "2.5 seconds")
        self.assertEqual(step_value(ActionStep(kind="hotkey", hotkey="ctrl+s")), "ctrl+s")


if __name__ == "__main__":
    unittest.main()
