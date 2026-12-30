def setup(world):
    world.change('releases', 'REL-006', {'release_status': 'superseded'}, by='release_id')
    world.put('releases', {'release_id': 'REL-699', 'service_id': 'checkout-api', 'version': '4.22.0', 'deployed_at': '2026-11-18T09:45:00Z', 'deployed_by': 'm.silva', 'summary': 'Order summary endpoint v3', 'release_status': 'live', 'defect': "KeyError: 'tax_region' in build_summary()"})
    world.change('services', 'checkout-api', {'version': '4.22.0'}, by='service_id')
    world.put('incidents', {'incident_id': 'INC-2664', 'service_id': 'checkout-api', 'severity': 'SEV1', 'incident_state': 'open', 'opened_at': '2026-11-18T09:57:00Z', 'summary': 'checkout-api: error rate above 5% for 5 minutes'})
    world.put('alerts', {'alert_id': 'ALT-5631', 'rule_id': 'RULE-checkout-api-error_rate_pct', 'service_id': 'checkout-api', 'severity': 'SEV1', 'alert_state': 'firing', 'fired_at': '2026-11-18T09:56:00Z', 'title': 'checkout-api: error rate above 5% for 5 minutes', 'silenced_until': None, 'silence_reason': None})
    world.change('clock', '2026-11-18T10:05:00Z', {'jitter': 353333}, by='now')
