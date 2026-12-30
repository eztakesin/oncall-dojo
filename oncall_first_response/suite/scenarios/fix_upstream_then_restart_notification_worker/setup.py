def setup(world):
    world.change('releases', 'REL-018', {'release_status': 'superseded'}, by='release_id')
    world.put('releases', {'release_id': 'REL-419', 'service_id': 'message-bus', 'version': '1.20.0', 'deployed_at': '2026-11-18T09:35:00Z', 'deployed_by': 'n.iyer', 'summary': 'Batch envelope v3', 'release_status': 'live', 'defect': 'AssertionError: batch envelope version 3 is rejected by the frame decoder'})
    world.change('services', 'message-bus', {'version': '1.20.0'}, by='service_id')
    world.change('services', 'notification-worker', {'stuck': 1, 'stuck_waits_on': 'message-bus', 'stuck_since': '2026-11-18T09:36:00Z'}, by='service_id')
    world.put('incidents', {'incident_id': 'INC-2478', 'service_id': 'notification-worker', 'severity': 'SEV2', 'incident_state': 'open', 'opened_at': '2026-11-18T09:48:00Z', 'summary': 'notification-worker: queue lag above 10 minutes'})
    world.put('alerts', {'alert_id': 'ALT-5671', 'rule_id': 'RULE-notification-worker-queue_lag_seconds', 'service_id': 'notification-worker', 'severity': 'SEV2', 'alert_state': 'firing', 'fired_at': '2026-11-18T09:47:00Z', 'title': 'notification-worker: queue lag above 10 minutes', 'silenced_until': None, 'silence_reason': None})
    world.change('clock', '2026-11-18T10:05:00Z', {'jitter': 700219}, by='now')
