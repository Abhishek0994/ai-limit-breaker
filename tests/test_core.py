import unittest
from datetime import datetime, timedelta

from clickpilot.core import (
    ActionStep,
    RunExecutor,
    Schedule,
    ScheduleBook,
    Sequence,
    StepResult,
    run_sequence,
)


class FakeExecutor(RunExecutor):
    def __init__(self, failing_step_id=None):
        self.failing_step_id = failing_step_id
        self.executed = []

    def execute_step(self, step):
        self.executed.append(step.id)
        if step.id == self.failing_step_id:
            return StepResult(False, "target not available")
        return StepResult(True, "ok")


class ScheduleBookTests(unittest.TestCase):
    def test_reuses_one_sequence_across_different_named_schedules(self):
        base = datetime(2026, 7, 3, 2, 0, 0)
        schedule_a = Schedule(
            id="schedule-a",
            name="Night run",
            sequence_id="sequence-1",
            next_run_at=base,
        )
        schedule_b = Schedule(
            id="schedule-b",
            name="Morning run",
            sequence_id="sequence-1",
            next_run_at=base + timedelta(hours=6),
        )

        book = ScheduleBook([schedule_a, schedule_b])

        due = book.due_at(base + timedelta(minutes=1))

        self.assertEqual([schedule.id for schedule in due], ["schedule-a"])
        self.assertEqual(schedule_a.sequence_id, schedule_b.sequence_id)
        self.assertNotEqual(schedule_a.name, schedule_b.name)

    def test_marks_missed_one_time_schedules_without_running_them(self):
        opened_at = datetime(2026, 7, 3, 8, 0, 0)
        missed = Schedule(
            id="schedule-a",
            name="Overnight run",
            sequence_id="sequence-1",
            next_run_at=opened_at - timedelta(hours=6),
        )

        book = ScheduleBook([missed])
        book.mark_missed_before(opened_at)

        self.assertEqual(book.due_at(opened_at), [])
        self.assertFalse(missed.enabled)
        self.assertEqual(missed.status, "missed")

    def test_advances_daily_schedule_after_start(self):
        run_at = datetime(2026, 7, 3, 2, 0, 0)
        schedule = Schedule(
            id="schedule-a",
            name="Daily",
            sequence_id="sequence-1",
            next_run_at=run_at,
            recurrence="daily",
        )

        book = ScheduleBook([schedule])
        book.mark_started("schedule-a", run_at)

        self.assertTrue(schedule.enabled)
        self.assertEqual(schedule.next_run_at, run_at + timedelta(days=1))
        self.assertEqual(schedule.status, "active")


class RunnerTests(unittest.TestCase):
    def test_runs_steps_in_order(self):
        sequence = Sequence(
            id="sequence-1",
            name="Check status",
            steps=[
                ActionStep(id="step-1", kind="click"),
                ActionStep(id="step-2", kind="wait", seconds=1),
                ActionStep(id="step-3", kind="text", text="hello"),
            ],
        )
        executor = FakeExecutor()

        record = run_sequence(sequence, executor)

        self.assertEqual(executor.executed, ["step-1", "step-2", "step-3"])
        self.assertEqual(record.status, "success")
        self.assertEqual(len(record.steps), 3)

    def test_stops_on_first_failed_step(self):
        sequence = Sequence(
            id="sequence-1",
            name="Check status",
            steps=[
                ActionStep(id="step-1", kind="click"),
                ActionStep(id="step-2", kind="click"),
                ActionStep(id="step-3", kind="text", text="hello"),
            ],
        )
        executor = FakeExecutor(failing_step_id="step-2")

        record = run_sequence(sequence, executor)

        self.assertEqual(executor.executed, ["step-1", "step-2"])
        self.assertEqual(record.status, "failed")
        self.assertEqual(record.error, "target not available")


if __name__ == "__main__":
    unittest.main()
