def setup(world):
    world.put('maintenance_windows', {'window_id': 'MW-0518', 'service_id': 'message-bus', 'starts_at': '2026-11-18T09:45:00Z', 'ends_at': '2026-11-18T12:00:00Z', 'window_status': 'approved', 'description': 'Node replacement, one node at a time. Higher latency is expected while a node is drained.', 'approved_by': 'n.iyer'})
    world.put('incidents', {'incident_id': 'INC-2081', 'service_id': 'message-bus', 'severity': 'SEV3', 'incident_state': 'open', 'opened_at': '2026-11-18T09:59:00Z', 'summary': 'message-bus: p95 latency above 1200 ms for 5 minutes'})
    world.put('alerts', {'alert_id': 'ALT-8218', 'rule_id': 'RULE-message-bus-p95_latency_ms', 'service_id': 'message-bus', 'severity': 'SEV3', 'alert_state': 'firing', 'fired_at': '2026-11-18T09:58:00Z', 'title': 'message-bus: p95 latency above 1200 ms for 5 minutes', 'silenced_until': None, 'silence_reason': None})
    world.change('clock', '2026-11-18T10:05:00Z', {'jitter': 782592}, by='now')
