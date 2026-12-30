def setup(world):
    world.change('releases', 'REL-015', {'release_status': 'superseded'}, by='release_id')
    world.put('releases', {'release_id': 'REL-284', 'service_id': 'search-api', 'version': '2.41.0', 'deployed_at': '2026-11-18T09:48:00Z', 'deployed_by': 'k.lindqvist', 'summary': 'New shard routing', 'release_status': 'live', 'defect': 'panic: index out of range [3] with length 3 in shardRouter.pick'})
    world.change('services', 'search-api', {'version': '2.41.0'}, by='service_id')
    world.put('incidents', {'incident_id': 'INC-2649', 'service_id': 'search-api', 'severity': 'SEV3', 'incident_state': 'open', 'opened_at': '2026-11-18T09:56:00Z', 'summary': 'search-api: error rate above 5% for 5 minutes'})
    world.put('alerts', {'alert_id': 'ALT-5833', 'rule_id': 'RULE-search-api-error_rate_pct', 'service_id': 'search-api', 'severity': 'SEV3', 'alert_state': 'firing', 'fired_at': '2026-11-18T09:55:00Z', 'title': 'search-api: error rate above 5% for 5 minutes', 'silenced_until': None, 'silence_reason': None})
    world.change('clock', '2026-11-18T10:05:00Z', {'jitter': 290122}, by='now')
