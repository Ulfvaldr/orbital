"""Phase 4.1a: recorded task-state visualization contract."""
import unittest
from datetime import datetime, timezone

from graph import summarize_graph, task_activity, RECENT_SECONDS


class ActivityClassificationTests(unittest.TestCase):
    NOW = 1790000000

    def test_running_is_recorded_not_verified(self):
        state, basis = task_activity({'status': 'running'}, now=self.NOW)
        self.assertEqual(state, 'active')
        self.assertIn('not a verified live process', basis)
        self.assertEqual(task_activity({'status': 'in_progress'}, now=self.NOW)[0], 'active')

    def test_ready_or_blocked_is_not_live(self):
        for value in ('ready', 'blocked', 'scheduled', 'unknown', None):
            with self.subTest(value=value):
                self.assertEqual(task_activity({'status': value}, now=self.NOW)[0], 'historical')

    def test_recent_completion_cutoff_and_future(self):
        for seconds, expected in [(RECENT_SECONDS, 'recent'), (RECENT_SECONDS + 1, 'historical'), (-1, 'historical')]:
            with self.subTest(seconds=seconds):
                self.assertEqual(task_activity({'status': 'done', 'completed_at': self.NOW - seconds}, now=self.NOW)[0], expected)

    def test_recent_fallback_and_iso_timestamp(self):
        stamp = datetime.fromtimestamp(self.NOW - 5, timezone.utc).isoformat()
        state, basis = task_activity({'status': 'completed', 'updated_at': stamp}, now=self.NOW)
        self.assertEqual(state, 'recent')
        self.assertIn('updated_at', basis)
        self.assertEqual(task_activity({'status': 'done', 'completed_at': 'garbage', 'updated_at': 'garbage'}, now=self.NOW)[0], 'historical')

    def test_failed_state_is_distinct(self):
        self.assertEqual(task_activity({'status': 'failed'}, now=self.NOW)[0], 'failed')
        self.assertEqual(task_activity({'status': 'error'}, now=self.NOW)[0], 'failed')

    def test_counts_visible_tasks_only(self):
        tasks = [
            {'id': 'a', 'assignee': 'Odin', 'status': 'running'},
            {'id': 'b', 'assignee': 'Bao', 'status': 'done', 'completed_at': self.NOW - 2},
            {'id': 'c', 'assignee': 'Veritas', 'status': 'failed'},
            {'id': 'd', 'assignee': 'Brokkr', 'status': 'ready'},
            {'id': 'e', 'assignee': 'External', 'status': 'running'},
        ]
        data = summarize_graph(tasks, [], max_tasks=4, now=self.NOW)
        self.assertEqual(data['activity_coverage']['active'], 1)
        self.assertEqual(data['activity_coverage']['recent'], 1)
        self.assertEqual(data['activity_coverage']['failed'], 1)
        self.assertEqual(data['activity_coverage']['historical'], 1)
        self.assertEqual(data['coverage']['shown_tasks'], 4)
        self.assertTrue(data['read_only'])


if __name__ == '__main__':
    unittest.main()
