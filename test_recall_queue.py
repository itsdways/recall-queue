from datetime import date
import tempfile
from pathlib import Path
import unittest
from uuid import uuid4

from recall_queue import merge, new_event, read_events, replay, save


class RecallQueueTest(unittest.TestCase):
    def setUp(self):
        self.key = str(uuid4())

    def event(self, day, rating="confident-right"):
        return new_event(self.key, date(2027, 1, day), rating, "Astronomy", "Contrast a star and a planet.")

    def test_all_intervals_and_completion(self):
        events = [self.event(1, "wrong"), self.event(2), self.event(5), self.event(12)]
        self.assertEqual([replay(events[:i])[self.key]["due"] for i in range(1, 5)],
                         [date(2027, 1, 2), date(2027, 1, 5), date(2027, 1, 12), None])

    def test_early_confidence_does_not_advance_and_guess_resets(self):
        events = [self.event(1), self.event(1), self.event(2), self.event(3, "guessed-right")]
        self.assertEqual(replay(events[:2])[self.key]["due"], date(2027, 1, 2))
        self.assertEqual(replay(events)[self.key]["due"], date(2027, 1, 4))

    def test_backup_merge_is_idempotent_and_rejects_conflicts(self):
        e = self.event(1)
        self.assertEqual(merge([], [e]), ([e], 1))
        self.assertEqual(merge([e], [e]), ([e], 0))
        with self.assertRaisesRegex(ValueError, "duplicate"):
            merge([e], [dict(e, rating="wrong")])

    def test_rejects_backdated_history(self):
        with self.assertRaisesRegex(ValueError, "chronology"):
            replay([self.event(4), self.event(3)])

    def test_local_store_round_trip(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "queue.json"
            self.assertEqual(read_events(path, missing_ok=True), [])
            events = [self.event(1), self.event(2)]
            save(path, events)
            self.assertEqual(read_events(path), events)


if __name__ == "__main__":
    unittest.main()
