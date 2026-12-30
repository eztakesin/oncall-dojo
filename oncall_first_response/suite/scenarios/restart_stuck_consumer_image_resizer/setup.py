def setup(world):
    world.change('services', 'image-resizer', {'stuck': 1, 'stuck_since': '2026-11-18T09:40:00Z'}, by='service_id')
    world.put('incidents', {'incident_id': 'INC-2200', 'service_id': 'image-resizer', 'severity': 'SEV3', 'incident_state': 'open', 'opened_at': '2026-11-18T09:51:00Z', 'summary': 'image-resizer: queue lag above 10 minutes'})
    world.put('alerts', {'alert_id': 'ALT-8106', 'rule_id': 'RULE-image-resizer-queue_lag_seconds', 'service_id': 'image-resizer', 'severity': 'SEV3', 'alert_state': 'firing', 'fired_at': '2026-11-18T09:50:00Z', 'title': 'image-resizer: queue lag above 10 minutes', 'silenced_until': None, 'silence_reason': None})
    world.change('clock', '2026-11-18T10:05:00Z', {'jitter': 920881}, by='now')
