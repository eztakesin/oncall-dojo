def setup(world):
    world.change('releases', 'REL-003', {'release_status': 'superseded'}, by='release_id')
    world.put('releases', {'release_id': 'REL-232', 'service_id': 'storefront-web', 'version': '8.15.0', 'deployed_at': '2026-11-18T09:46:00Z', 'deployed_by': 'h.okafor', 'summary': 'New cart drawer', 'release_status': 'live', 'defect': "TypeError: cannot read property 'currency' of undefined in formatTotal()"})
    world.change('services', 'storefront-web', {'version': '8.15.0'}, by='service_id')
    world.put('incidents', {'incident_id': 'INC-2045', 'service_id': 'storefront-web', 'severity': 'SEV1', 'incident_state': 'open', 'opened_at': '2026-11-18T09:57:00Z', 'summary': 'storefront-web: error rate above 5% for 5 minutes'})
    world.put('alerts', {'alert_id': 'ALT-7673', 'rule_id': 'RULE-storefront-web-error_rate_pct', 'service_id': 'storefront-web', 'severity': 'SEV1', 'alert_state': 'firing', 'fired_at': '2026-11-18T09:56:00Z', 'title': 'storefront-web: error rate above 5% for 5 minutes', 'silenced_until': None, 'silence_reason': None})
    world.change('clock', '2026-11-18T10:05:00Z', {'jitter': 351272}, by='now')
