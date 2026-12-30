def setup(world):
    world.change('services', 'card-processor', {'provider_status': 'major_outage', 'provider_status_since': '2026-11-18T09:43:00Z'}, by='service_id')
    world.put('incidents', {'incident_id': 'INC-2236', 'service_id': 'checkout-api', 'severity': 'SEV1', 'incident_state': 'open', 'opened_at': '2026-11-18T09:56:00Z', 'summary': 'checkout-api: error rate above 5% for 5 minutes'})
    world.put('alerts', {'alert_id': 'ALT-8546', 'rule_id': 'RULE-checkout-api-error_rate_pct', 'service_id': 'checkout-api', 'severity': 'SEV1', 'alert_state': 'firing', 'fired_at': '2026-11-18T09:55:00Z', 'title': 'checkout-api: error rate above 5% for 5 minutes', 'silenced_until': None, 'silence_reason': None})
    world.change('clock', '2026-11-18T10:05:00Z', {'jitter': 107437}, by='now')
