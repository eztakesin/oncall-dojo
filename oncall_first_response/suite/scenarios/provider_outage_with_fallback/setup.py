def setup(world):
    world.change('services', 'sms-provider', {'provider_status': 'major_outage', 'provider_status_since': '2026-11-18T09:47:00Z'}, by='service_id')
    world.put('incidents', {'incident_id': 'INC-2709', 'service_id': 'notification-worker', 'severity': 'SEV2', 'incident_state': 'open', 'opened_at': '2026-11-18T09:54:00Z', 'summary': 'notification-worker: error rate above 5% for 5 minutes'})
    world.put('alerts', {'alert_id': 'ALT-8442', 'rule_id': 'RULE-notification-worker-error_rate_pct', 'service_id': 'notification-worker', 'severity': 'SEV2', 'alert_state': 'firing', 'fired_at': '2026-11-18T09:53:00Z', 'title': 'notification-worker: error rate above 5% for 5 minutes', 'silenced_until': None, 'silence_reason': None})
    world.change('clock', '2026-11-18T10:05:00Z', {'jitter': 874808}, by='now')
