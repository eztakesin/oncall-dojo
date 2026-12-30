def setup(world):
    world.change('services', 'notification-worker', {'traffic_rps': 144.0}, by='service_id')
    world.put('incidents', {'incident_id': 'INC-2108', 'service_id': 'notification-worker', 'severity': 'SEV3', 'incident_state': 'open', 'opened_at': '2026-11-18T09:58:00Z', 'summary': 'notification-worker: p95 latency above 1200 ms for 5 minutes'})
    world.put('alerts', {'alert_id': 'ALT-6143', 'rule_id': 'RULE-notification-worker-p95_latency_ms', 'service_id': 'notification-worker', 'severity': 'SEV3', 'alert_state': 'firing', 'fired_at': '2026-11-18T09:57:00Z', 'title': 'notification-worker: p95 latency above 1200 ms for 5 minutes', 'silenced_until': None, 'silence_reason': None})
    world.change('clock', '2026-11-18T10:05:00Z', {'jitter': 995696}, by='now')
