def setup(world):
    world.change('services', 'card-processor', {'provider_status': 'major_outage', 'provider_status_since': '2026-11-18T09:39:00Z'}, by='service_id')
    world.put('incidents', {'incident_id': 'INC-2300', 'service_id': 'storefront-web', 'severity': 'SEV1', 'incident_state': 'open', 'opened_at': '2026-11-18T09:56:00Z', 'summary': 'storefront-web: error rate above 5% for 5 minutes'})
    world.put('alerts', {'alert_id': 'ALT-7906', 'rule_id': 'RULE-storefront-web-error_rate_pct', 'service_id': 'storefront-web', 'severity': 'SEV1', 'alert_state': 'firing', 'fired_at': '2026-11-18T09:55:00Z', 'title': 'storefront-web: error rate above 5% for 5 minutes', 'silenced_until': None, 'silence_reason': None})
    world.change('clock', '2026-11-18T10:05:00Z', {'jitter': 306819}, by='now')
