def setup(world):
    world.change('releases', 'REL-021', {'release_status': 'superseded'}, by='release_id')
    world.put('releases', {'release_id': 'REL-493', 'service_id': 'notification-worker', 'version': '5.3.0', 'deployed_at': '2026-11-18T06:59:00Z', 'deployed_by': 'n.iyer', 'summary': 'More detail in request logs', 'release_status': 'live', 'defect': None})
    world.change('services', 'notification-worker', {'version': '5.3.0'}, by='service_id')
    world.change('service_config', 'CFG-015', {'config_value': '1'}, by='config_id')
    world.put('config_changes', {'change_id': 'CHG-489', 'service_id': 'notification-worker', 'config_key': 'consumer_threads', 'old_value': '8', 'new_value': '1', 'changed_at': '2026-11-18T09:46:00Z', 'changed_by': 'n.iyer', 'reason': 'Tuning after the load test'})
    world.put('incidents', {'incident_id': 'INC-2528', 'service_id': 'notification-worker', 'severity': 'SEV2', 'incident_state': 'open', 'opened_at': '2026-11-18T09:56:00Z', 'summary': 'notification-worker: error rate above 5% for 5 minutes'})
    world.put('alerts', {'alert_id': 'ALT-6201', 'rule_id': 'RULE-notification-worker-error_rate_pct', 'service_id': 'notification-worker', 'severity': 'SEV2', 'alert_state': 'firing', 'fired_at': '2026-11-18T09:55:00Z', 'title': 'notification-worker: error rate above 5% for 5 minutes', 'silenced_until': None, 'silence_reason': None})
    world.change('clock', '2026-11-18T10:05:00Z', {'jitter': 252003}, by='now')
