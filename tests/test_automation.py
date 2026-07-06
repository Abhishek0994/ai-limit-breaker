import sys
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from clickpilot.automation import PyAutoGuiExecutor, list_window_titles, parse_hotkey
from clickpilot.core import ActionStep, Sequence, run_sequence


class AutomationTests(unittest.TestCase):
    def test_parse_hotkey_trims_and_splits_keys(self):
        self.assertEqual(parse_hotkey(" Ctrl + Alt + Esc "), ["ctrl", "alt", "esc"])

    def test_parse_hotkey_rejects_empty_values(self):
        with self.assertRaises(ValueError):
            parse_hotkey("ctrl + + esc")

    def test_parse_hotkey_normalizes_common_recorded_key_names(self):
        self.assertEqual(parse_hotkey("Ctrl+Return"), ["ctrl", "enter"])

    def test_focus_window_restores_and_activates_matching_window(self):
        class FakeWindow:
            title = "Report - Chrome"
            isMinimized = True

            def __init__(self):
                self.restored = False
                self.activated = False

            def restore(self):
                self.restored = True

            def activate(self):
                self.activated = True

        window = FakeWindow()
        fake_pygetwindow = SimpleNamespace(getWindowsWithTitle=lambda query: [window])

        with patch.dict(sys.modules, {"pygetwindow": fake_pygetwindow}):
            result = PyAutoGuiExecutor().execute_step(
                ActionStep(kind="focus", window_query="Report")
            )

        self.assertTrue(result.success)
        self.assertTrue(window.restored)
        self.assertTrue(window.activated)

    def test_hotkey_executor_presses_keys_with_down_and_up_events(self):
        class FakeKeyboard:
            def __init__(self):
                self.events = []

            def keyDown(self, key):
                self.events.append(("down", key))

            def press(self, key):
                self.events.append(("press", key))

            def keyUp(self, key):
                self.events.append(("up", key))

        keyboard = FakeKeyboard()

        with patch("clickpilot.automation._pyautogui", return_value=keyboard):
            result = PyAutoGuiExecutor(sleep=lambda seconds: None).execute_step(
                ActionStep(kind="hotkey", hotkey="ctrl+s")
            )

        self.assertTrue(result.success)
        self.assertEqual(keyboard.events, [("down", "ctrl"), ("press", "s"), ("up", "ctrl")])

    def test_sequence_continues_when_later_focus_uses_windows_fallback(self):
        class FakeKeyboard:
            def __init__(self):
                self.events = []

            def hotkey(self, *keys):
                self.events.append(("hotkey", keys))

            def keyDown(self, key):
                self.events.append(("down", key))

            def press(self, key):
                self.events.append(("press", key))

            def keyUp(self, key):
                self.events.append(("up", key))

        class FakeWindow:
            title = "Report - Chrome"
            isMinimized = False
            _hWnd = 123

            def activate(self):
                raise RuntimeError("Windows refused foreground activation")

        keyboard = FakeKeyboard()
        fake_pygetwindow = SimpleNamespace(getWindowsWithTitle=lambda query: [FakeWindow()])
        sequence = Sequence(
            id="sequence-1",
            name="Longer flow",
            steps=[
                ActionStep(id="step-1", kind="wait", seconds=0),
                ActionStep(id="step-2", kind="wait", seconds=0),
                ActionStep(id="step-3", kind="wait", seconds=0),
                ActionStep(id="step-4", kind="hotkey", hotkey="ctrl+s"),
                ActionStep(id="step-5", kind="focus", window_query="Report"),
                ActionStep(id="step-6", kind="wait", seconds=0),
            ],
        )

        with (
            patch("clickpilot.automation._pyautogui", return_value=keyboard),
            patch.dict(sys.modules, {"pygetwindow": fake_pygetwindow}),
            patch("clickpilot.automation._activate_window_by_handle", return_value=True, create=True),
        ):
            record = run_sequence(sequence, PyAutoGuiExecutor(sleep=lambda seconds: None))

        self.assertEqual(record.status, "success")
        self.assertEqual(len(record.steps), 6)

    def test_list_window_titles_uses_open_window_titles_for_dropdown(self):
        fake_pygetwindow = SimpleNamespace(
            getAllTitles=lambda: ["", "Codex", "Browser", "Codex"],
        )

        with patch.dict(sys.modules, {"pygetwindow": fake_pygetwindow}):
            titles = list_window_titles()

        self.assertEqual(titles, ["Codex", "Browser"])

    def test_non_focus_step_with_window_query_focuses_window_before_action(self):
        class FakeMouse:
            def __init__(self):
                self.events = []

            def moveTo(self, x, y):
                self.events.append(("move", x, y))

            def click(self, **kwargs):
                self.events.append(("click", kwargs["x"], kwargs["y"]))

        class FakeWindow:
            title = "Browser"
            isMinimized = False

            def __init__(self, events):
                self.events = events

            def activate(self):
                self.events.append(("focus", self.title))

        mouse = FakeMouse()
        window = FakeWindow(mouse.events)
        fake_pygetwindow = SimpleNamespace(getWindowsWithTitle=lambda query: [window])

        with (
            patch("clickpilot.automation._pyautogui", return_value=mouse),
            patch.dict(sys.modules, {"pygetwindow": fake_pygetwindow}),
        ):
            result = PyAutoGuiExecutor(sleep=lambda seconds: None).execute_step(
                ActionStep(
                    kind="click",
                    window_query="Browser",
                    target={"type": "point", "x": 10, "y": 20},
                )
            )

        self.assertTrue(result.success)
        self.assertEqual(mouse.events[0], ("focus", "Browser"))
        self.assertEqual(mouse.events[-1], ("click", 10, 20))

    def test_click_uses_monitor_local_coordinates_scaled_to_current_screen(self):
        class FakeMouse:
            def __init__(self):
                self.events = []

            def moveTo(self, x, y):
                self.events.append(("move", x, y))

            def click(self, **kwargs):
                self.events.append(("click", kwargs["x"], kwargs["y"]))

        mouse = FakeMouse()
        target = {
            "type": "point",
            "x": 768,
            "y": 432,
            "monitor_index": 0,
            "monitor_x": 0,
            "monitor_y": 0,
            "monitor_width": 1536,
            "monitor_height": 864,
            "local_x": 768,
            "local_y": 432,
        }

        with patch("clickpilot.automation._pyautogui", return_value=mouse):
            result = PyAutoGuiExecutor(
                sleep=lambda seconds: None,
                screen_geometries=[{"x": 0, "y": 0, "width": 1920, "height": 1080}],
            ).execute_step(ActionStep(kind="click", target=target))

        self.assertTrue(result.success)
        self.assertEqual(mouse.events, [("move", 960, 540), ("click", 960, 540)])

    def test_area_click_uses_scaled_monitor_local_center(self):
        class FakeMouse:
            def __init__(self):
                self.events = []

            def click(self, **kwargs):
                self.events.append(("click", kwargs["x"], kwargs["y"]))

            def moveTo(self, x, y):
                self.events.append(("move", x, y))

        mouse = FakeMouse()
        target = {
            "type": "area",
            "x": 100,
            "y": 100,
            "width": 100,
            "height": 50,
            "monitor_index": 0,
            "monitor_x": 0,
            "monitor_y": 0,
            "monitor_width": 1536,
            "monitor_height": 864,
            "local_x": 100,
            "local_y": 100,
            "local_width": 100,
            "local_height": 50,
        }

        with patch("clickpilot.automation._pyautogui", return_value=mouse):
            result = PyAutoGuiExecutor(
                sleep=lambda seconds: None,
                screen_geometries=[{"x": 0, "y": 0, "width": 1920, "height": 1080}],
            ).execute_step(ActionStep(kind="click", target=target))

        self.assertTrue(result.success)
        self.assertEqual(mouse.events[-1], ("click", 188, 156))


if __name__ == "__main__":
    unittest.main()
