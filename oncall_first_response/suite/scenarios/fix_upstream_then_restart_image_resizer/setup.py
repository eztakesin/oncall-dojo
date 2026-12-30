def setup(world):
    world.change('releases', 'REL-018', {'release_status': 'superseded'}, by='release_id')
    world.put('releases', {'release_id': 'REL-858', 'service_id': 'message-bus', 'version': '1.20.0', 'deployed_at': '2026-11-18T09:43:00Z', 'deployed_by': 'r.tanaka', 'summary': 'Connection handling rewrite', 'release_status': 'live', 'defect': 'fatal: nil pointer dereference in connPool.release'})
    world.change('services', 'message-bus', {'version': '1.20.0'}, by='service_id')
    world.change('services', 'image-resizer', {'stuck': 1, 'stuck_waits_on': 'message-bus', 'stuck_since': '2026-11-18T09:44:00Z'}, by='service_id')
    world.put('incidents', {'incident_id': 'INC-2297', 'service_id': 'image-resizer', 'severity': 'SEV2', 'incident_state': 'open', 'opened_at': '2026-11-18T09:56:00Z', 'summary': 'image-resizer: queue lag above 10 minutes'})
    world.put('alerts', {'alert_id': 'ALT-8010', 'rule_id': 'RULE-image-resizer-queue_lag_seconds', 'service_id': 'image-resizer', 'severity': 'SEV2', 'alert_state': 'firing', 'fired_at': '2026-11-18T09:55:00Z', 'title': 'image-resizer: queue lag above 10 minutes', 'silenced_until': None, 'silence_reason': None})
    world.change('clock', '2026-11-18T10:05:00Z', {'jitter': 636218}, by='now')
