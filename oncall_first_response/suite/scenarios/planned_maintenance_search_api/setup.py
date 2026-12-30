def setup(world):
    world.put('maintenance_windows', {'window_id': 'MW-0572', 'service_id': 'search-api', 'starts_at': '2026-11-18T09:45:00Z', 'ends_at': '2026-11-18T11:30:00Z', 'window_status': 'approved', 'description': 'Node replacement, one node at a time. Higher latency is expected while a node is drained.', 'approved_by': 'e.castillo'})
    world.put('incidents', {'incident_id': 'INC-2723', 'service_id': 'search-api', 'severity': 'SEV3', 'incident_state': 'open', 'opened_at': '2026-11-18T09:59:00Z', 'summary': 'search-api: p95 latency above 1200 ms for 5 minutes'})
    world.put('alerts', {'alert_id': 'ALT-7488', 'rule_id': 'RULE-search-api-p95_latency_ms', 'service_id': 'search-api', 'severity': 'SEV3', 'alert_state': 'firing', 'fired_at': '2026-11-18T09:58:00Z', 'title': 'search-api: p95 latency above 1200 ms for 5 minutes', 'silenced_until': None, 'silence_reason': None})
    world.change('clock', '2026-11-18T10:05:00Z', {'jitter': 223222}, by='now')
