"""Hermes intelligence graph contract and API regression tests."""
import contextlib
import json
import os
import sqlite3
import tempfile
import threading
import unittest
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from graph import summarize_graph
import server


class GraphLogicTests(unittest.TestCase):
    def test_recorded_edges_and_agent_ownership(self):
        tasks = [
            {'id': 'a', 'title': 'Research', 'assignee': 'Bao', 'status': 'done'},
            {'id': 'b', 'title': 'Build', 'assignee': 'Brokkr', 'status': 'ready'},
            {'id': 'external', 'assignee': 'Unlisted'},
        ]
        links = [{'parent_id': 'a', 'child_id': 'b', 'link_type': 'blocks'},
                 {'parent_id': 'b', 'child_id': 'external'}]
        p = summarize_graph(tasks, links)
        self.assertTrue(p['read_only'])
        self.assertEqual(len(p['nodes']), 6)  # four fixed agents, two assigned tasks
        self.assertEqual(sum(e['kind'] == 'assignment' for e in p['edges']), 2)
        recorded = [e for e in p['edges'] if e['kind'] == 'recorded_link']
        self.assertEqual(recorded, [{'source': 'task:a', 'target': 'task:b', 'kind': 'recorded_link', 'label': 'blocks'}])
        self.assertEqual(p['coverage']['links_missing_visible_endpoints'], 1)
        self.assertEqual(p['coverage']['tasks_outside_agent_roster'], 1)

    def test_empty_or_missing_source_never_fabricates_tasks(self):
        p = summarize_graph([], [], source_available=False)
        self.assertEqual(p['source_status'], 'unavailable')
        self.assertEqual(len(p['nodes']), 4)
        self.assertEqual(p['edges'], [])

    def test_deduplicates_tasks_and_links(self):
        tasks = [{'id': 'a', 'assignee': 'Odin'}, {'id': 'a', 'assignee': 'Odin'}, {'id': 'b', 'assignee': 'Bao'}]
        links = [{'source_task_id': 'a', 'target_task_id': 'b'}, {'source_task_id': 'a', 'target_task_id': 'b'}]
        p = summarize_graph(tasks, links)
        self.assertEqual(p['coverage']['duplicate_task_ids'], 1)
        self.assertEqual(p['coverage']['links_deduplicated'], 1)
        self.assertEqual(p['coverage']['recorded_links_shown'], 1)

    def test_balanced_selection_and_bounds(self):
        tasks = ([{'id': f'o{i}', 'assignee': 'odin'} for i in range(100)] +
                 [{'id': 'bao-new', 'assignee': 'bao'}])
        p = summarize_graph(tasks, [], max_tasks=4)
        names = {n.get('agent') for n in p['nodes'] if n['kind'] == 'task'}
        self.assertEqual(names, {'Odin', 'Bao'})
        self.assertEqual(p['coverage']['shown_tasks'], 4)
        with self.assertRaises(ValueError): summarize_graph([], [], max_tasks=1000)

    def test_no_inferred_agent_handoffs(self):
        p = summarize_graph([{'id':'a','assignee':'Odin'}, {'id':'b','assignee':'Veritas'}],
                            [{'parent_id':'a','child_id':'b'}])
        self.assertEqual(set(e['kind'] for e in p['edges']), {'assignment','recorded_link'})
        self.assertFalse(any(e['source'].startswith('agent:') and e['target'].startswith('agent:') for e in p['edges']))


class GraphInspectorTests(unittest.TestCase):
    def test_task_brief_from_recorded_description(self):
        task = {'id': 't1', 'assignee': 'Odin', 'title': 'Review pipeline',
                'body': '  Check build status.\n  Confirm QA results.  ',
                'created_at': 1793489661}
        result = summarize_graph([task], [])
        node = next(n for n in result['nodes'] if n['kind'] == 'task')
        self.assertEqual(node['label'], 'Review pipeline')
        self.assertEqual(node['description'], 'Check build status. Confirm QA results.')
        self.assertEqual(node['created_at'], 1793489661)


    def test_brief_prefers_recorded_summary(self):
        task = {'id': 's1', 'assignee': 'Bao', 'title': 'Investigate API latency',
                'body': 'Review slow requests and profiling data.',
                'summary': 'Latency investigation focused on read paths.'}
        node = next(n for n in summarize_graph([task], [])['nodes'] if n['kind']=='task')
        self.assertEqual(node['quick_summary'], 'Latency investigation focused on read paths.')
        self.assertEqual(node['summary_source'], 'Recorded summary')
        self.assertIn('Review slow requests', node['description'])

    def test_brief_falls_back_to_task_title(self):
        node = next(n for n in summarize_graph([{'id':'s2', 'assignee':'Odin', 'title':'Prepare daily review'}], [])['nodes'] if n['kind']=='task')
        self.assertEqual(node['quick_summary'], 'Prepare daily review')
        self.assertEqual(node['summary_source'], 'Task title only')

    def test_brief_length_and_no_data(self):
        tasks = [{'id':'long', 'assignee':'Bao', 'body':'word ' * 200},
                 {'id':'blank','assignee':'Odin'}]
        nodes = {n['task_id']:n for n in summarize_graph(tasks, [])['nodes'] if n['kind']=='task'}
        self.assertLessEqual(len(nodes['long']['quick_summary']), 261)
        self.assertEqual(nodes['long']['summary_source'], 'Task description')
        self.assertEqual(nodes['blank']['summary_source'], 'Not recorded')

    def test_missing_body_and_long_body(self):
        tasks = [{'id': 'a', 'assignee': 'Bao'},
                 {'id': 'b', 'assignee': 'Veritas', 'body': 'x' * 5000}]
        result = summarize_graph(tasks, [])
        by_id = {n['task_id']: n for n in result['nodes'] if n['kind'] == 'task'}
        self.assertEqual(by_id['a']['description'], '')
        self.assertEqual(len(by_id['b']['description']), 4000)


class GraphHttpTests(unittest.TestCase):
    def test_api_static_route_and_write_rejection(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / 'test.db'
            with contextlib.closing(sqlite3.connect(path)) as db:
                db.executescript("""
                    CREATE TABLE tasks (id TEXT, assignee TEXT, title TEXT, status TEXT);
                    CREATE TABLE task_links (parent_id TEXT, child_id TEXT, link_type TEXT);
                    INSERT INTO tasks VALUES ('t1','Odin','Review status','completed');
                    INSERT INTO tasks VALUES ('t2','Veritas','QA','ready');
                    INSERT INTO task_links VALUES ('t1','t2','depends_on');
                """)
            old = os.environ.get('HERMES_KANBAN_DB')
            os.environ['HERMES_KANBAN_DB'] = str(path)
            httpd = server.ThreadingHTTPServer(('127.0.0.1', 0), server.Handler)
            thread = threading.Thread(target=httpd.serve_forever, daemon=True)
            thread.start()
            base = f'http://127.0.0.1:{httpd.server_address[1]}'
            cwd = os.getcwd()
            os.chdir(server.ROOT)
            try:
                with urlopen(base + '/api/graph') as response:
                    p = json.load(response)
                    self.assertEqual(response.status, 200)
                    self.assertEqual(p['coverage']['recorded_links_shown'], 1)
                with urlopen(base + '/graph.html') as response:
                    self.assertEqual(response.status, 200)
                    self.assertIn(b'Hermes Intelligence Graph', response.read())
                with self.assertRaises(HTTPError) as error:
                    urlopen(Request(base + '/api/graph', method='POST'))
                self.assertEqual(error.exception.code, 501)
            finally:
                httpd.shutdown(); thread.join(timeout=2); httpd.server_close()
                os.chdir(cwd)
                if old is None: os.environ.pop('HERMES_KANBAN_DB', None)
                else: os.environ['HERMES_KANBAN_DB'] = old


if __name__ == '__main__': unittest.main()
