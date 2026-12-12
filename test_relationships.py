"""Phase 4.1b UI contracts for contextual, read-only graph relationships."""
from pathlib import Path
import unittest

from graph import summarize_graph

PAGE = Path(__file__).with_name('graph.html')


class ContextualRelationshipsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.html = PAGE.read_text(encoding='utf-8-sig')

    def test_context_controls_and_clear_focus(self):
        for token in ('id="clearFocus"', 'id="focusSummary"', 'clearSelection()', "selected===next?null:next"):
            with self.subTest(token=token):
                self.assertIn(token, self.html)

    def test_dim_background_and_emphasize_direct_links(self):
        for token in ('.edge-muted', '.edge-focused', '.node-related', '.node-muted',
                      "focus.focusedEdges.has(e)", 'function focusGraph(nodes,edges,focusId)'):
            with self.subTest(token=token):
                self.assertIn(token, self.html)
        self.assertIn('e.source===focusId||e.target===focusId', self.html)

    def test_directional_inspector_uses_recorded_links_only(self):
        for token in ("e.kind==='recorded_link'", "'Outgoing → '", "'Incoming ← '",
                      "e.label||'unspecified'", 'No recorded links to other visible tasks.'):
            with self.subTest(token=token):
                self.assertIn(token, self.html)

    def test_backend_does_not_invent_agent_handoffs(self):
        graph = summarize_graph(
            [{'id':'research','assignee':'Bao','title':'Research'},
             {'id':'build','assignee':'Brokkr','title':'Build'}],
            [{'parent_id':'research','child_id':'build','link_type':'blocks'}]
        )
        edges = graph['edges']
        self.assertTrue(graph['read_only'])
        self.assertEqual(sum(e['kind']=='assignment' for e in edges), 2)
        self.assertEqual([e['label'] for e in edges if e['kind']=='recorded_link'], ['blocks'])
        self.assertFalse(any(e['source'].startswith('agent:') and e['target'].startswith('agent:') for e in edges))


if __name__ == '__main__':
    unittest.main()
