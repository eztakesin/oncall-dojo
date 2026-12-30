def setup(world):
    world.change('service_config', 'CFG-009', {'config_value': '3'}, by='config_id')
    world.put('config_changes', {'change_id': 'CHG-489', 'service_id': 'catalog-api', 'config_key': 'db_pool_size', 'old_value': '30', 'new_value': '3', 'changed_at': '2026-11-18T09:47:00Z', 'changed_by': 'r.tanaka', 'reason': 'Trying the value from the capacity review'})
    world.change('services', 'notification-worker', {'traffic_rps': 117.0}, by='service_id')
    world.put('incidents', {'incident_id': 'INC-2226', 'service_id': 'catalog-api', 'severity': 'SEV2', 'incident_state': 'open', 'opened_at': '2026-11-18T09:56:00Z', 'summary': 'catalog-api: error rate above 5% for 5 minutes'})
    world.put('alerts', {'alert_id': 'ALT-5153', 'rule_id': 'RULE-catalog-api-error_rate_pct', 'service_id': 'catalog-api', 'severity': 'SEV2', 'alert_state': 'firing', 'fired_at': '2026-11-18T09:55:00Z', 'title': 'catalog-api: error rate above 5% for 5 minutes', 'silenced_until': None, 'silence_reason': None})
    world.put('incidents', {'incident_id': 'INC-2626', 'service_id': 'notification-worker', 'severity': 'SEV3', 'incident_state': 'open', 'opened_at': '2026-11-18T10:00:00Z', 'summary': 'notification-worker: p95 latency above 1200 ms for 5 minutes'})
    world.put('alerts', {'alert_id': 'ALT-6904', 'rule_id': 'RULE-notification-worker-p95_latency_ms', 'service_id': 'notification-worker', 'severity': 'SEV3', 'alert_state': 'firing', 'fired_at': '2026-11-18T09:59:00Z', 'title': 'notification-worker: p95 latency above 1200 ms for 5 minutes', 'silenced_until': None, 'silence_reason': None})
    world.change('clock', '2026-11-18T10:05:00Z', {'jitter': 974599}, by='now')
