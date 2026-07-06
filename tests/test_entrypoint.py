import runpy
import sys
import unittest
from pathlib import Path


class EntrypointTests(unittest.TestCase):
    def test_main_file_loads_when_pyinstaller_executes_it_as_a_script(self):
        project_root = Path(__file__).resolve().parents[1]
        src_path = str(project_root / "src")
        sys.path.insert(0, src_path)
        try:
            namespace = runpy.run_path(
                str(project_root / "src" / "clickpilot" / "main.py"),
                run_name="clickpilot_entrypoint_test",
            )
        finally:
            sys.path.remove(src_path)

        self.assertIn("main", namespace)


if __name__ == "__main__":
    unittest.main()
