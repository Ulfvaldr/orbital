"""Bounded, recorded-only task-event playback for the Orbital graph."""
from graph import _timestamp

MAX_EVENTS = 240


def summarize_playback(events, graph_data, *, source_available=True, max_events=MAX_EVENTS):
    """Replay only dated, task-associated records visible in this graph snapshot.

    Events do not reconstruct past task states or prove an agent-to-agent handoff.
    """
    if type(max_events) is not int or not 1 <= max_events <= MAX_EVENTS:
        raise ValueError("Unsupported playback event limit")
    task_nodes = {str(n['task_id']): n for n in graph_data.get('nodes', [])
                  if n.get('kind') == 'task' and n.get('task_id') is not None}
    accepted = []
    without_task = 0
    outside_graph = 0
    undated = 0
    for row in events:
        task_id = str(row.get('task_id') or '').strip()
        if not task_id:
            without_task += 1
            continue
        if task_id not in task_nodes:
            outside_graph += 1
            continue
        stamp = next((stamp for field in ('created_at', 'updated_at')
                      if (stamp := _timestamp(row.get(field))) is not None), None)
        if stamp is None:
            undated += 1
            continue
        node = task_nodes[task_id]
        # Never expose a raw event payload: it may contain arbitrary session data.
        kind = str(row.get('event_type') or row.get('kind') or 'Recorded event')[:90]
        accepted.append({
            'id': str(row.get('id') or '')[:100],
            'task_id': task_id,
            'node_id': node['id'],
            'task_title': node.get('label', task_id),
            'agent': node.get('agent'),
            'type': kind,
            'timestamp': stamp,
        })
    accepted.sort(key=lambda event: (event['timestamp'], event['task_id'], event['id']))
    omitted_for_limit = max(0, len(accepted) - max_events)
    accepted = accepted[-max_events:]
    return {
        'read_only': True,
        'source_status': 'available' if source_available else 'unavailable',
        'events': accepted,
        'coverage': {
            'loaded_event_rows': len(events),
            'visible_task_count': len(task_nodes),
            'excluded_without_task': without_task,
            'excluded_outside_graph': outside_graph,
            'excluded_without_timestamp': undated,
            'omitted_for_limit': omitted_for_limit,
            'event_display_cap': max_events,
            'event_query_cap': 5000,
        },
        'note': 'Playback uses recorded task_events timestamps for currently visible tasks only. It does not reconstruct past state, infer handoffs, or represent a continuous live recording.',
    }
