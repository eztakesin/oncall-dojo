def setup(world):
    world.change('service_config', 'CFG-010', {'config_value': '1'}, by='config_id')
    world.put('config_changes', {'change_id': 'CHG-882', 'service_id': 'search-api', 'config_key': 'index_shards_queried', 'old_value': '8', 'new_value': '1', 'changed_at': '2026-11-18T09:49:00Z', 'changed_by': 'j.ferrer', 'reason': 'Tuning after the load test'})
    world.change('services', 'image-resizer', {'traffic_rps': 96.0}, by='service_id')
    world.put('incidents', {'incident_id': 'INC-2517', 'service_id': 'search-api', 'severity': 'SEV2', 'incident_state': 'open', 'opened_at': '2026-11-18T09:56:00Z', 'summary': 'search-api: error rate above 5% for 5 minutes'})
    world.put('alerts', {'alert_id': 'ALT-5883', 'rule_id': 'RULE-search-api-error_rate_pct', 'service_id': 'search-api', 'severity': 'SEV2', 'alert_state': 'firing', 'fired_at': '2026-11-18T09:55:00Z', 'title': 'search-api: error rate above 5% for 5 minutes', 'silenced_until': None, 'silence_reason': None})
    world.put('incidents', {'incident_id': 'INC-2761', 'service_id': 'image-resizer', 'severity': 'SEV3', 'incident_state': 'open', 'opened_at': '2026-11-18T10:00:00Z', 'summary': 'image-resizer: p95 latency above 1200 ms for 5 minutes'})
    world.put('alerts', {'alert_id': 'ALT-6079', 'rule_id': 'RULE-image-resizer-p95_latency_ms', 'service_id': 'image-resizer', 'severity': 'SEV3', 'alert_state': 'firing', 'fired_at': '2026-11-18T09:59:00Z', 'title': 'image-resizer: p95 latency above 1200 ms for 5 minutes', 'silenced_until': None, 'silence_reason': None})
    world.change('clock', '2026-11-18T10:05:00Z', {'jitter': 76075}, by='now')
