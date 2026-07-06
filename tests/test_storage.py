import tempfile
import unittest
from datetime import datetime
from pathlib import Path

from clickpilot.core import ActionStep, Schedule, Sequence
from clickpilot.storage import AppData, JsonStore


class JsonStoreTests(unittest.TestCase):
    def test_saves_and_loads_sequences_schedules_and_settings(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / "data.json"
            store = JsonStore(path)
            original = AppData(
                sequences=[
                    Sequence(
                        id="sequence-1",
                        name="Check status",
                        tags=["work"],
                        steps=[
                            ActionStep(
                                id="step-1",
                                kind="text",
                                text="hello",
                                target={"type": "point", "x": 100, "y": 200},
                            )
                        ],
                    )
                ],
                schedules=[
                    Schedule(
                        id="schedule-1",
                        name="Night check",
                        sequence_id="sequence-1",
                        next_run_at=datetime(2026, 7, 3, 2, 0, 0),
                        recurrence="daily",
                    )
                ],
                settings={"pre_run_countdown_seconds": 7},
            )

            store.save(original)
            loaded = store.load()

            self.assertEqual(loaded.sequences[0].name, "Check status")
            self.assertEqual(loaded.sequences[0].steps[0].target["x"], 100)
            self.assertEqual(loaded.schedules[0].next_run_at, datetime(2026, 7, 3, 2, 0, 0))
            self.assertEqual(loaded.settings["pre_run_countdown_seconds"], 7)


if __name__ == "__main__":
    unittest.main()
