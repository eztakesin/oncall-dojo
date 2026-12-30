def setup(world):
    world.change('services', 'notification-worker', {'stuck': 1, 'stuck_since': '2026-11-18T09:42:00Z'}, by='service_id')
    world.put('incidents', {'incident_id': 'INC-2264', 'service_id': 'notification-worker', 'severity': 'SEV3', 'incident_state': 'open', 'opened_at': '2026-11-18T09:54:00Z', 'summary': 'notification-worker: queue lag above 10 minutes'})
    world.put('alerts', {'alert_id': 'ALT-6730', 'rule_id': 'RULE-notification-worker-queue_lag_seconds', 'service_id': 'notification-worker', 'severity': 'SEV3', 'alert_state': 'firing', 'fired_at': '2026-11-18T09:53:00Z', 'title': 'notification-worker: queue lag above 10 minutes', 'silenced_until': None, 'silence_reason': None})
    world.change('clock', '2026-11-18T10:05:00Z', {'jitter': 475904}, by='now')
