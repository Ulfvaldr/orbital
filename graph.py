"""A bounded, truthful read-only graph of Hermes task ownership and recorded links."""

from datetime import datetime, timezone
import time

AGENTS = ("Odin", "Bao", "Brokkr", "Veritas")
ROLES = {"Odin": "orchestrator", "Bao": "researcher", "Brokkr": "implementer", "Veritas": "reviewer"}
COLORS = {"Odin": "#f2c14e", "Bao": "#55d6be", "Brokkr": "#60a5fa", "Veritas": "#c084fc"}
MAX_TASKS = 80
MAX_EDGES = 300
RECENT_SECONDS = 15 * 60
RUNNING_STATES = frozenset({"running", "in_progress", "in-progress", "executing", "claimed"})
DONE_STATES = frozenset({"done", "completed", "success", "succeeded"})
FAILED_STATES = frozenset({"failed", "failure", "error"})


def _task_key(value):
    if value is None:
        return None
    name = str(value).strip()
    return name or None


def _task_body(value):
    """Return a bounded description excerpt from the recorded Hermes task body."""
    if value is None:
        return ""
    return " ".join(str(value).split())[:4000]



def _quick_summary(task):
    """Extract a preview from recorded fields; never generate an inferred summary."""
    choices = (("Recorded summary", task.get("summary")),
               ("Task description", task.get("body")),
               ("Task title only", task.get("title")))
    for source, value in choices:
        cleaned = " ".join(str(value or "").split())
        if cleaned:
            if len(cleaned) > 260:
                excerpt = cleaned[:260].rsplit(" ", 1)[0]
                cleaned = (excerpt or cleaned[:260]).rstrip() + "…"
            return cleaned, source
    return "No task summary, description, or title recorded.", "Not recorded"

def _timestamp(value):
    """Return Unix seconds for a recorded value, or None for unparseable data."""
    if value is None or isinstance(value, bool):
        return None
    try:
        number = float(value)
        if 0 < number < 32503680000:
            return number
    except (TypeError, ValueError, OverflowError):
        pass
    if isinstance(value, str):
        try:
            parsed = datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
            if parsed.tzinfo is None:
                parsed = parsed.replace(tzinfo=timezone.utc)
            return parsed.timestamp()
        except (ValueError, OverflowError):
            return None
    return None


def task_activity(task, *, now=None):
    """Classify recorded state, not inferred activity or unobserved handoffs."""
    state = str(task.get("status") or "").strip().casefold()
    if state in RUNNING_STATES:
        return "active", "Recorded running-state task; not a verified live process"
    if state in FAILED_STATES:
        return "failed", "Recorded failure status"
    if state in DONE_STATES:
        stamp = _timestamp(task.get("completed_at"))
        source = "completed_at"
        if stamp is None:
            stamp = _timestamp(task.get("updated_at"))
            source = "updated_at"
        current = time.time() if now is None else now
        if stamp is not None and 0 <= current - stamp <= RECENT_SECONDS:
            return "recent", "Completed task with recent " + source + " timestamp"
        return "historical", "Recorded completed task (not recently timestamped)"
    return "historical", "No current execution inferred from recorded status"


def summarize_graph(tasks, links, *, source_available=True, max_tasks=MAX_TASKS, now=None):
    """Use recorded assignment and task_links only; never infer agent handoffs."""
    if not isinstance(max_tasks, int) or isinstance(max_tasks, bool) or not 1 <= max_tasks <= MAX_TASKS:
        raise ValueError("Unsupported graph task limit")

    nodes = [
        {"id": "agent:" + a.lower(), "kind": "agent", "label": a,
         "role": ROLES[a], "color": COLORS[a]}
        for a in AGENTS
    ]
    selected = []
    buckets = {a: [] for a in AGENTS}
    seen = set()
    ignored_without_id = 0
    ignored_duplicates = 0
    ignored_other_agents = 0
    for task in tasks:  # server.rows() already selects newest 5000 by rowid
        key = _task_key(task.get("id"))
        if key is None:
            ignored_without_id += 1
            continue
        if key in seen:
            ignored_duplicates += 1
            continue
        seen.add(key)
        agent = next((a for a in AGENTS if str(task.get("assignee") or "").strip().casefold() == a.casefold()), None)
        if agent is None:
            ignored_other_agents += 1
            continue
        buckets[agent].append((key, agent, task))

    # Interleave recent tasks by agent to avoid one busy agent hiding the others.
    for offset in range(max((len(b) for b in buckets.values()), default=0)):
        for agent in AGENTS:
            if len(selected) >= max_tasks:
                break
            if offset < len(buckets[agent]):
                selected.append(buckets[agent][offset])
        if len(selected) >= max_tasks:
            break

    task_ids = {key for key, _, _ in selected}
    edges = []
    for key, agent, task in selected:
        preview, preview_source = _quick_summary(task)
        activity, activity_note = task_activity(task, now=now)
        nodes.append({
            "activity": activity, "activity_note": activity_note,
            "id": "task:" + key, "kind": "task", "task_id": key,
            "label": str(task.get("title") or key)[:180], "agent": agent,
            "description": _task_body(task.get("body")),
            "quick_summary": preview,
            "summary_source": preview_source,
            "status": str(task.get("status") or "unknown").lower().strip()[:48],
            "project": str(task.get("project") or task.get("project_id") or "")[:120],
            "updated_at": task.get("updated_at"), "created_at": task.get("created_at"),
            "completed_at": task.get("completed_at"),
        })
        edges.append({"source": "agent:" + agent.lower(), "target": "task:" + key, "kind": "assignment", "label": "assigned to"})

    seen_links = set()
    accepted_links = 0
    missing_endpoint = 0
    ignored_link_duplicates = 0
    truncated_links = 0
    for link in links:
        parent = _task_key(link.get("parent_id") or link.get("source_task_id"))
        child = _task_key(link.get("child_id") or link.get("target_task_id"))
        if not parent or not child or parent == child or parent not in task_ids or child not in task_ids:
            missing_endpoint += 1
            continue
        relation = str(link.get("link_type") or "unspecified")[:64]
        ident = (parent, child, relation)
        if ident in seen_links:
            ignored_link_duplicates += 1
            continue
        seen_links.add(ident)
        if accepted_links >= MAX_EDGES:
            truncated_links += 1
            continue
        edges.append({"source": "task:" + parent, "target": "task:" + child,
                      "kind": "recorded_link", "label": relation})
        accepted_links += 1

    return {
        "read_only": True,
        "source_status": "available" if source_available else "unavailable",
        "nodes": nodes,
        "edges": edges,
        "activity_coverage": {
            "active": sum(n.get("activity") == "active" for n in nodes),
            "recent": sum(n.get("activity") == "recent" for n in nodes),
            "failed": sum(n.get("activity") == "failed" for n in nodes),
            "historical": sum(n.get("activity") == "historical" for n in nodes),
            "scope": "Displayed tasks only. Running state is recorded, not proof of a live worker; recent means completed/updated within 15 minutes.",
        },
        "coverage": {
            "loaded_task_rows": len(tasks), "loaded_link_rows": len(links),
            "task_query_cap": 5000, "link_query_cap": 5000,
            "shown_tasks": len(selected), "task_display_cap": max_tasks,
            "recorded_links_shown": sum(e["kind"] == "recorded_link" for e in edges),
            "links_missing_visible_endpoints": missing_endpoint,
            "links_deduplicated": ignored_link_duplicates,
            "links_truncated": truncated_links,
            "tasks_without_id": ignored_without_id,
            "duplicate_task_ids": ignored_duplicates,
            "tasks_outside_agent_roster": ignored_other_agents,
        },
        "definitions": {
            "assignment": "Agent-to-task edge comes from tasks.assignee.",
            "recorded_link": "Directed task-to-task edge comes from task_links. Its label is the stored link_type or unspecified.",
            "scope": "Up to 80 most recently returned roster-assigned tasks from a 5000-row read-only query; links are shown only if both tasks are visible.",
            "note": "There are no inferred agent-to-agent handoffs, hidden reasoning, or knowledge/memory edges.",
            "activity": "Active is a recorded running-state task, not confirmed liveness. Recent completion uses completed_at or updated_at as a fallback, within 15 minutes."
        }
    }
