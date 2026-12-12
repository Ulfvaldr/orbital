Orbital Phase 4 — Hermes Intelligence Graph (v1)

Install (PowerShell, from the Orbital project folder):
1. Stop the running Orbital server with Ctrl+C.
2. Keep your existing files backed up.
3. Expand-Archive -LiteralPath .\orbital_phase4_graph_v1.zip -DestinationPath . -Force
4. python -m unittest discover -q
5. python -m compileall -q server.py operations.py usage.py graph.py test_graph.py
6. git diff --check
7. python server.py --port 8767
8. Visit http://127.0.0.1:8767/graph.html

Files in package:
server.py: /api/graph endpoint, /graph.html static route
index.html, stats.html, operations.html: graph navigation links
graph.py: pure read-only graph aggregation
graph.html: interactive SVG network, click inspector, pan/zoom, agent filter
test_graph.py: 6 regression tests, including local HTTP API and write rejection

Coverage/accuracy:
- Four agent roster nodes always shown; task nodes reflect stored tasks.assignee.
- Task-to-task edges reflect stored task_links only, with stored link_type (or unspecified).
- No inferred handoffs, knowledge, or reasoning links.
- At most 80 recent roster-assigned tasks, balanced across agents; server reads at most 5000 task rows and 5000 links.
- Missing DB exposes unavailable source status; no fabricated tasks.
- Existing API endpoints and read-only write rejection remain intact.
- No third-party JavaScript/CSS dependencies.
- Not yet browser-verified on your Windows machine; do not commit before validation.
