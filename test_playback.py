"""Read-only workflow playback contract tests."""
import unittest
import contextlib
import json
import os
import sqlite3
import tempfile
import threading
from pathlib import Path
from urllib.request import urlopen, Request
from urllib.error import HTTPError
import server
from graph import summarize_graph
from playback import summarize_playback


class PlaybackTests(unittest.TestCase):
    def setUp(self):
        self.graph = summarize_graph([
            {'id': 'a', 'assignee': 'Odin', 'title': 'Plan'},
            {'id': 'b', 'assignee': 'Bao', 'title': 'Research'},
        ], [{'parent_id': 'a', 'child_id': 'b'}])

    def test_sorted_recorded_events_and_labels(self):
        events = [{'id': 'e2', 'task_id': 'b', 'event_type': 'completed', 'created_at': 200},
                  {'id': 'e1', 'task_id': 'a', 'event_type': 'created', 'created_at': 100}]
        result = summarize_playback(events, self.graph)
        self.assertEqual([e['id'] for e in result['events']], ['e1', 'e2'])
        self.assertEqual(result['events'][0]['node_id'], 'task:a')
        self.assertTrue(result['read_only'])

    def test_excludes_unknown_undated_and_unassociated_records(self):
        events = [{'task_id': 'a', 'created_at': None}, {'created_at': 100},
                  {'task_id': 'outside', 'created_at': 100},
                  {'task_id': 'b', 'updated_at': '2026-12-12T12:00:00Z'}]
        p = summarize_playback(events, self.graph)
        self.assertEqual(len(p['events']), 1)
        self.assertEqual(p['coverage']['excluded_without_task'], 1)
        self.assertEqual(p['coverage']['excluded_outside_graph'], 1)
        self.assertEqual(p['coverage']['excluded_without_timestamp'], 1)

    def test_cap_keeps_latest_events(self):
        p = summarize_playback([{'id':str(i), 'task_id':'a', 'created_at':i+1} for i in range(7)], self.graph, max_events=3)
        self.assertEqual([e['id'] for e in p['events']], ['4', '5', '6'])
        self.assertEqual(p['coverage']['omitted_for_limit'], 4)

    def test_never_exposes_raw_payload(self):
        p = summarize_playback([{'id':'1','task_id':'a','created_at':100,'payload':'secret','summary':'secret'}],self.graph)
        self.assertNotIn('payload',p['events'][0]);self.assertNotIn('summary',p['events'][0])

    def test_missing_source_and_invalid_limit(self):
        self.assertEqual(summarize_playback([], self.graph, source_available=False)['source_status'],'unavailable')
        for limit in (0, 241, True):
            with self.assertRaises(ValueError):summarize_playback([], self.graph, max_events=limit)


class PlaybackHttpTests(unittest.TestCase):
    def test_endpoint_is_read_only_and_bounded_to_visible_tasks(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / 'kanban.db'
            with contextlib.closing(sqlite3.connect(path)) as db:
                db.executescript("""
                    CREATE TABLE tasks (id TEXT, assignee TEXT, title TEXT, status TEXT);
                    CREATE TABLE task_links (parent_id TEXT, child_id TEXT, link_type TEXT);
                    CREATE TABLE task_events (id TEXT, task_id TEXT, event_type TEXT, created_at INTEGER, payload TEXT);
                    INSERT INTO tasks VALUES ('task1','Odin','Plan','done');
                    INSERT INTO task_events VALUES ('e1','task1','created',1790000000,'private');
                    INSERT INTO task_events VALUES ('e2','not_visible','created',1790000001,'private');
                """)
            old = os.environ.get('HERMES_KANBAN_DB')
            os.environ['HERMES_KANBAN_DB'] = str(path)
            httpd = server.ThreadingHTTPServer(('127.0.0.1', 0), server.Handler)
            thread = threading.Thread(target=httpd.serve_forever, daemon=True)
            thread.start()
            try:
                base = f'http://127.0.0.1:{httpd.server_address[1]}'
                with urlopen(base + '/api/graph/events') as response:
                    obj = json.load(response)
                    self.assertEqual(response.status, 200)
                    self.assertEqual([e['id'] for e in obj['events']], ['e1'])
                    self.assertNotIn('payload', obj['events'][0])
                with self.assertRaises(HTTPError) as err:
                    urlopen(Request(base+'/api/graph/events', method='POST'))
                self.assertEqual(err.exception.code, 501)
            finally:
                httpd.shutdown();thread.join(timeout=2);httpd.server_close()
                if old is None:os.environ.pop('HERMES_KANBAN_DB',None)
                else:os.environ['HERMES_KANBAN_DB']=old


if __name__ == '__main__':
    unittest.main()
