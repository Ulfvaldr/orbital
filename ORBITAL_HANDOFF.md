# Orbital — Development Handoff

**Project:** Hermes Project 2 — Next Workflow / Orbital  
**Checkpoint prepared:** 2026-12-25  
**Current focus:** Phase 4.2 — Recorded Workflow Playback and UI polish  
**Status:** Working application and visuals demonstrated; final local regression run, Phase 4.2 commit, and remote push have **not yet been confirmed**.

## 1. What Orbital is

Orbital is a local-first, **read-only** observability dashboard for the Hermes four-agent team:

| Agent | Responsibility |
| --- | --- |
| Odin | Orchestration and coordination |
| Bao | Research |
| Brokkr | Implementation |
| Veritas | Independent QA / validation |

It uses a Python standard-library HTTP backend, local SQLite reads, and HTML/CSS/JavaScript/SVG dashboards. It does not control agents or write to their databases. Preserve the four-agent architecture, local-first operation, low overhead, and independent QA.

**Local repository:** `C:\Users\rvanb\Projects\orbital`  
**GitHub:** `https://github.com/Ulfvaldr/orbital`  
**Typical development URL:** `http://127.0.0.1:8767/` (port 8766 was previously served by an outdated process).  
**Server start:** `python server.py --port 8767` from the repository directory.

## 2. Main screens and data sources

| Screen / endpoint | Purpose |
| --- | --- |
| `/` or `/index.html` | Fleet overview, inspector, recent activity |
| `/stats.html` and `/api/usage` | Usage, estimated costs, time filters, agent/model charts |
| `/operations.html` and `/api/operations` | Task outcomes, workload, operational trends |
| `/graph.html` and `/api/graph` | Interactive agent/task network, recorded task ownership and task links |
| `/api/graph/events` | Recorded event sequence for workflow playback |

Hermes kanban records come from the local `kanban.db` (previously located at `%LOCALAPPDATA%\hermes\kanban.db`). Usage comes from each agent's local profile `state.db` within `%LOCALAPPDATA%\hermes\profiles\<agent>\`. Cost estimates are **not verified provider charges**; subscription-included and unclassified records must remain distinguished. Use read-only SQLite connections and reject write operations.

## 3. Milestones and evidence

- **Phase 1 — Fleet monitoring:** working fixed four-agent roster, read-only inspector, heartbeat/activity metadata, existing endpoint tests.
- **Phase 2 — Usage analytics:** lifetime and period-filtered usage, model breakdown, interactive 3D-style charts. Local commit `7b9da6d` was confirmed earlier.
- **Phase 3 — Operations analytics:** operations page and API, trends and workload; 22 tests were confirmed at the time.
- **Phase 4 — Intelligence Graph:** agent/task nodes, relationships, agent filtering, zoom/pan, Node Inspector with task descriptions. 33 tests confirmed during QA. Phase 4 repository tracking and synchronization confirmed.
- **Phase 4.1a — Live Activity:** recorded running/recently-completed/failed/historical classification and Activity/Relationships modes.
- **Phase 4.1b — Contextual relationships:** dimmed background links, task/agent focus, inspector relationship navigation. GitHub screenshot showed commit `786ec2e` titled “Add contextual relationship highlighting to Hermes graph”.
- **Phase 4.2 — Recorded Workflow Playback:** UI and API with Play/Pause, Previous/Next, event slider, speed, event details and graph focus. Browser screenshots confirm an event sequence of up to **240** and working task selection. This is **recorded observation playback**, not an exact reconstruction of historical task state or inferred handoffs.
- **Recent UI fix:** repeated `unspecified` labels on highlighted recorded task links were suppressed. A later screenshot shows highlighted directional edges without the unwanted text, while the Node Inspector remains intact.

## 4. Where work stopped

**Most recent visually verified state:** `/graph.html` displays recorded workflow playback, an interactive four-agent graph, contextual highlighting, and task Quick Brief. The `unspecified` link-label clutter is gone in the last screenshot.

**Still unverified:**
1. Run the current full regression suite and record its actual test count (**49 was the expected count**, not a newly verified result).
2. Check `git diff --check` and `git status --short` to identify tracked/untracked Phase 4.2 changes.
3. Verify playback API HTTP 200 and basic browser controls (play, pause, step, seek, speed, task inspector).
4. Optionally implement compact hover previews for task nodes; this is **proposed, not implemented**.
5. Update `PROJECT_STATUS.md` and `CHANGELOG.md` only after reviewing their current text; do not overwrite existing documentation blindly.
6. Commit and push Phase 4.2 once validation passes, then consider Phase 4.3 (execution and recorded-handoff analytics).

## 5. Immediate verification commands (PowerShell)

```powershell
cd C:\Users\rvanb\Projects\orbital

git log -1 --oneline
git status --short

python -m unittest discover -q
if ($LASTEXITCODE -ne 0) { throw "Tests failed" }

python -m compileall -q server.py graph.py playback.py test_graph.py test_playback.py
if ($LASTEXITCODE -ne 0) { throw "Compilation failed" }

git diff --check
if ($LASTEXITCODE -ne 0) { throw "Diff check failed" }
```

Run the server from the repository directory in one PowerShell window:

```powershell
cd C:\Users\rvanb\Projects\orbital
python server.py --port 8767
```

Then in a **second** PowerShell window:

```powershell
foreach ($path in @('/graph.html', '/api/graph', '/api/graph/events')) {
    try {
        $r = Invoke-WebRequest -Uri "http://127.0.0.1:8767$path" -UseBasicParsing
        Write-Host "$path : $($r.StatusCode)"
    } catch {
        Write-Host "$path : $($_.Exception.Message)"
    }
}
```

Expected for a healthy running server: HTTP `200` on all three requests. If port 8767 is already in use, identify its owner rather than blindly killing processes.

## 6. Git release discipline

- **Do not** run `git add .` indiscriminately; ZIP installers, backups, and test logs have been untracked in prior sessions.
- Inspect `git status --short` and stage only relevant source, tests, and reviewed documentation.
- Confirm `git diff --cached --stat` and `git diff --cached --check` before committing.
- Avoid saying GitHub is current until `git push origin main` and `git status -sb` confirm synchronization.
- Earlier GitHub Release shown in screenshots was `v0.2.0`; repository release/version documents may need updates to reflect later features. Do not invent a new release tag.

## 7. Design and accuracy rules

1. Keep all Hermes access **read-only**. Never fabricate task state, heartbeat liveness, handoffs, or task summaries.
2. Preserve recorded task/link directions and provenance. Missing link type should be unlabeled, not interpreted as a meaningful relationship.
3. Playback represents **dated stored events only**. Records excluded by display caps or missing timestamps must be disclosed.
4. Preserve the Node Inspector Quick Brief, Activity/Relationships modes, agent focus, and existing dashboards.
5. Prefer lightweight HTML/SVG/CSS/JS and Python standard library over heavyweight frameworks.
6. Use focused regression tests and browser screenshots before every Git commit.
7. Keep project docs, status, and changelog synchronized with confirmed behavior.

## 8. Suggested continuation prompt

> Continue Orbital development from `ORBITAL_HANDOFF.md`. First verify the current Phase 4.2 working tree and full regression suite. Confirm that workflow playback works and the `unspecified` relationship labels stay hidden. Then implement compact task-node hover previews if the source supports it, test, update docs, and prepare a clean Phase 4.2 Git commit. Preserve the existing four-agent Hermes architecture and read-only SQLite design. Do not assume source or Git status without the current command output.
