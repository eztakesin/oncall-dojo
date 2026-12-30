def setup(world):
    world.change('services', 'image-resizer', {'traffic_rps': 86.0}, by='service_id')
    world.put('incidents', {'incident_id': 'INC-2694', 'service_id': 'image-resizer', 'severity': 'SEV3', 'incident_state': 'open', 'opened_at': '2026-11-18T09:58:00Z', 'summary': 'image-resizer: p95 latency above 1200 ms for 5 minutes'})
    world.put('alerts', {'alert_id': 'ALT-7804', 'rule_id': 'RULE-image-resizer-p95_latency_ms', 'service_id': 'image-resizer', 'severity': 'SEV3', 'alert_state': 'firing', 'fired_at': '2026-11-18T09:57:00Z', 'title': 'image-resizer: p95 latency above 1200 ms for 5 minutes', 'silenced_until': None, 'silence_reason': None})
    world.change('clock', '2026-11-18T10:05:00Z', {'jitter': 358225}, by='now')
