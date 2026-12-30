def setup(world):
    world.change('releases', 'REL-012', {'release_status': 'superseded'}, by='release_id')
    world.put('releases', {'release_id': 'REL-770', 'service_id': 'catalog-api', 'version': '6.4.0', 'deployed_at': '2026-11-18T09:51:00Z', 'deployed_by': 'k.lindqvist', 'summary': 'Bulk price endpoint v2', 'release_status': 'live', 'defect': 'panic: index out of range [3] with length 3 in priceTiers.pick'})
    world.change('services', 'catalog-api', {'version': '6.4.0'}, by='service_id')
    world.put('incidents', {'incident_id': 'INC-2851', 'service_id': 'catalog-api', 'severity': 'SEV3', 'incident_state': 'open', 'opened_at': '2026-11-18T09:58:00Z', 'summary': 'catalog-api: error rate above 5% for 5 minutes'})
    world.put('alerts', {'alert_id': 'ALT-6763', 'rule_id': 'RULE-catalog-api-error_rate_pct', 'service_id': 'catalog-api', 'severity': 'SEV3', 'alert_state': 'firing', 'fired_at': '2026-11-18T09:57:00Z', 'title': 'catalog-api: error rate above 5% for 5 minutes', 'silenced_until': None, 'silence_reason': None})
    world.change('clock', '2026-11-18T10:05:00Z', {'jitter': 656119}, by='now')
