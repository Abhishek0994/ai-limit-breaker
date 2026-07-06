import unittest
from types import SimpleNamespace
from unittest.mock import patch

from clickpilot import windows


class WindowsCoordinateTests(unittest.TestCase):
    def test_configure_desktop_coordinates_disables_qt_coordinate_scaling(self):
        calls = []
        fake_windll = SimpleNamespace(
            shcore=SimpleNamespace(
                SetProcessDpiAwareness=lambda value: calls.append(("shcore", value))
            )
        )

        with (
            patch.object(windows.sys, "platform", "win32"),
            patch.dict(windows.os.environ, {}, clear=True),
            patch.object(windows.ctypes, "windll", fake_windll, create=True),
        ):
            windows.configure_desktop_coordinates()
            self.assertEqual(windows.os.environ["QT_ENABLE_HIGHDPI_SCALING"], "0")
            self.assertEqual(calls, [("shcore", 2)])


if __name__ == "__main__":
    unittest.main()
