from __future__ import annotations

import sys
import time
from typing import Callable

from .core import ActionStep, StepResult

KEY_ALIASES = {
    "control": "ctrl",
    "return": "enter",
    "del": "delete",
    "ins": "insert",
    "esc": "esc",
    "escape": "esc",
    "pgup": "pageup",
    "pgdown": "pagedown",
    "meta": "win" if sys.platform == "win32" else "command",
    "cmd": "command",
    "option": "alt",
}
MODIFIER_KEYS = {"ctrl", "shift", "alt", "win", "command", "option"}


def parse_hotkey(value: str) -> list[str]:
    keys = [normalize_hotkey_part(part) for part in value.split("+")]
    if not keys or any(not key for key in keys):
        raise ValueError("Hotkey must be a + separated list of keys.")
    return keys


def normalize_hotkey_text(value: str) -> str:
    return "+".join(parse_hotkey(value))


def normalize_hotkey_part(value: str) -> str:
    key = value.strip().lower().replace(" ", "")
    return KEY_ALIASES.get(key, key)


def list_window_titles() -> list[str]:
    try:
        import pygetwindow
    except Exception:
        return []

    title_candidates: list[str] = []
    get_all_titles = getattr(pygetwindow, "getAllTitles", None)
    if callable(get_all_titles):
        try:
            title_candidates.extend(get_all_titles())
        except Exception:
            pass

    if not title_candidates:
        get_all_windows = getattr(pygetwindow, "getAllWindows", None)
        if callable(get_all_windows):
            try:
                title_candidates.extend(getattr(window, "title", "") for window in get_all_windows())
            except Exception:
                pass

    return _unique_titles(title_candidates)


def _unique_titles(title_candidates) -> list[str]:
    titles: list[str] = []
    seen: set[str] = set()
    for candidate in title_candidates:
        title = str(candidate).strip()
        if title and title not in seen:
            seen.add(title)
            titles.append(title)
    return titles


class PyAutoGuiExecutor:
    def __init__(
        self,
        sleep: Callable[[float], None] = time.sleep,
        screen_geometries: list[dict] | None = None,
    ):
        self.sleep = sleep
        self.screen_geometries = list(screen_geometries or [])

    def execute_step(self, step: ActionStep) -> StepResult:
        try:
            if step.delay_before > 0:
                self.sleep(step.delay_before)
            if step.window_query.strip() and step.kind != "focus":
                focus_result = self._focus_window(
                    ActionStep(kind="focus", window_query=step.window_query)
                )
                if not focus_result.success:
                    return focus_result
            if step.kind == "wait":
                self.sleep(max(0, step.seconds))
                return StepResult(True, "waited")
            if step.kind == "click":
                return self._click(step)
            if step.kind == "text":
                return self._text(step)
            if step.kind == "hotkey":
                return self._hotkey(step)
            if step.kind == "focus":
                return self._focus_window(step)
            return StepResult(False, f"Unsupported step type: {step.kind}")
        except Exception as exc:
            return StepResult(False, str(exc))

    def _click(self, step: ActionStep) -> StepResult:
        pyautogui = _pyautogui()
        x, y = _target_center(step.target, self.screen_geometries)
        pyautogui.moveTo(x, y)
        if step.hold_ms > 0:
            pyautogui.mouseDown(button=step.click_button)
            self.sleep(step.hold_ms / 1000)
            pyautogui.mouseUp(button=step.click_button)
        else:
            pyautogui.click(
                x=x,
                y=y,
                button=step.click_button,
                clicks=max(1, step.click_count),
            )
        return StepResult(True, f"clicked {x}, {y}")

    def _text(self, step: ActionStep) -> StepResult:
        pyautogui = _pyautogui()
        if step.target:
            x, y = _target_center(step.target, self.screen_geometries)
            pyautogui.click(x=x, y=y)
        if step.text_mode == "type":
            pyautogui.write(step.text, interval=0.01)
            return StepResult(True, "typed text")
        pyperclip = _pyperclip()
        previous = pyperclip.paste()
        try:
            pyperclip.copy(step.text)
            pyautogui.hotkey("ctrl", "v")
        finally:
            pyperclip.copy(previous)
        return StepResult(True, "pasted text")

    def _hotkey(self, step: ActionStep) -> StepResult:
        pyautogui = _pyautogui()
        keys = parse_hotkey(step.hotkey)
        if len(keys) == 1:
            pyautogui.press(keys[0])
            return StepResult(True, f"pressed {keys[0]}")

        modifiers = keys[:-1]
        final_key = keys[-1]
        for key in modifiers:
            pyautogui.keyDown(key)
        try:
            pyautogui.press(final_key)
        finally:
            for key in reversed(modifiers):
                pyautogui.keyUp(key)
        return StepResult(True, f"pressed {'+'.join(keys)}")

    def _focus_window(self, step: ActionStep) -> StepResult:
        if not step.window_query.strip():
            return StepResult(False, "Window title is required.")
        import pygetwindow

        matches = pygetwindow.getWindowsWithTitle(step.window_query)
        if not matches:
            return StepResult(False, f"Window not found: {step.window_query}")
        last_error = ""
        for window in matches:
            focused, message = _activate_window(window, self.sleep)
            if focused:
                return StepResult(True, f"focused {getattr(window, 'title', step.window_query)}")
            last_error = message
        return StepResult(False, last_error or f"Window could not be focused: {step.window_query}")


def _target_center(target: dict, screen_geometries: list[dict] | None = None) -> tuple[int, int]:
    if not target:
        raise ValueError("Target is required.")
    if _has_monitor_local_target(target):
        return _monitor_local_center(target, screen_geometries or [])
    if target.get("type") == "area":
        x = int(target["x"] + (target["width"] / 2))
        y = int(target["y"] + (target["height"] / 2))
        return x, y
    return int(target["x"]), int(target["y"])


def _has_monitor_local_target(target: dict) -> bool:
    return all(key in target for key in ("monitor_x", "monitor_y", "local_x", "local_y"))


def _monitor_local_center(target: dict, screen_geometries: list[dict]) -> tuple[int, int]:
    monitor = _screen_geometry_for_target(target, screen_geometries)
    stored_width = _positive_float(target.get("monitor_width"))
    stored_height = _positive_float(target.get("monitor_height"))
    current_width = _positive_float(monitor.get("width"))
    current_height = _positive_float(monitor.get("height"))
    scale_x = (current_width / stored_width) if current_width and stored_width else 1
    scale_y = (current_height / stored_height) if current_height and stored_height else 1

    local_x = float(target.get("local_x", 0))
    local_y = float(target.get("local_y", 0))
    if target.get("type") == "area":
        local_x += float(target.get("local_width", target.get("width", 0))) / 2
        local_y += float(target.get("local_height", target.get("height", 0))) / 2

    x = float(monitor.get("x", 0)) + (local_x * scale_x)
    y = float(monitor.get("y", 0)) + (local_y * scale_y)
    return int(round(x)), int(round(y))


def _screen_geometry_for_target(target: dict, screen_geometries: list[dict]) -> dict:
    monitor_index = _int_or_none(target.get("monitor_index"))
    if monitor_index is not None and 0 <= monitor_index < len(screen_geometries):
        return screen_geometries[monitor_index]
    return {
        "x": target.get("monitor_x", 0),
        "y": target.get("monitor_y", 0),
        "width": target.get("monitor_width", 0),
        "height": target.get("monitor_height", 0),
    }


def _positive_float(value) -> float | None:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if number > 0 else None


def _int_or_none(value) -> int | None:
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def _pyautogui():
    import pyautogui

    pyautogui.FAILSAFE = True
    return pyautogui


def _pyperclip():
    import pyperclip

    return pyperclip


def _activate_window(window, sleep: Callable[[float], None]) -> tuple[bool, str]:
    is_minimized = getattr(window, "isMinimized", False)
    if callable(is_minimized):
        is_minimized = is_minimized()
    if is_minimized and hasattr(window, "restore"):
        window.restore()
        sleep(0.1)

    try:
        window.activate()
        sleep(0.1)
        return True, ""
    except Exception as exc:
        direct_error = str(exc)

    hwnd = getattr(window, "_hWnd", None) or getattr(window, "hWnd", None)
    if hwnd and _activate_window_by_handle(hwnd):
        sleep(0.1)
        return True, ""
    return False, direct_error or "Window activation failed."


def _activate_window_by_handle(hwnd: int) -> bool:
    if sys.platform != "win32":
        return False
    try:
        import ctypes

        user32 = ctypes.windll.user32
        sw_restore = 9
        user32.ShowWindow(hwnd, sw_restore)
        user32.BringWindowToTop(hwnd)
        return bool(user32.SetForegroundWindow(hwnd))
    except Exception:
        return False
