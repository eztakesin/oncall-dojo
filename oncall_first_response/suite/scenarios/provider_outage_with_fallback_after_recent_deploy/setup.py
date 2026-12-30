def setup(world):
    world.change('services', 'sms-provider', {'provider_status': 'major_outage', 'provider_status_since': '2026-11-18T09:42:00Z'}, by='service_id')
    world.change('releases', 'REL-021', {'release_status': 'superseded'}, by='release_id')
    world.put('releases', {'release_id': 'REL-502', 'service_id': 'notification-worker', 'version': '5.3.0', 'deployed_at': '2026-11-18T08:55:00Z', 'deployed_by': 'd.mwangi', 'summary': 'Extra field in the health endpoint', 'release_status': 'live', 'defect': None})
    world.change('services', 'notification-worker', {'version': '5.3.0'}, by='service_id')
    world.put('incidents', {'incident_id': 'INC-2350', 'service_id': 'notification-worker', 'severity': 'SEV2', 'incident_state': 'open', 'opened_at': '2026-11-18T09:54:00Z', 'summary': 'notification-worker: error rate above 5% for 5 minutes'})
    world.put('alerts', {'alert_id': 'ALT-5940', 'rule_id': 'RULE-notification-worker-error_rate_pct', 'service_id': 'notification-worker', 'severity': 'SEV2', 'alert_state': 'firing', 'fired_at': '2026-11-18T09:53:00Z', 'title': 'notification-worker: error rate above 5% for 5 minutes', 'silenced_until': None, 'silence_reason': None})
    world.change('clock', '2026-11-18T10:05:00Z', {'jitter': 270229}, by='now')
