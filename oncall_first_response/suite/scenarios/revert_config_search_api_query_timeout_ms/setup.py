def setup(world):
    world.change('service_config', 'CFG-011', {'config_value': '75'}, by='config_id')
    world.put('config_changes', {'change_id': 'CHG-433', 'service_id': 'search-api', 'config_key': 'query_timeout_ms', 'old_value': '800', 'new_value': '75', 'changed_at': '2026-11-18T09:51:00Z', 'changed_by': 'n.iyer', 'reason': 'Aligning with the staging value'})
    world.put('incidents', {'incident_id': 'INC-2577', 'service_id': 'search-api', 'severity': 'SEV3', 'incident_state': 'open', 'opened_at': '2026-11-18T09:58:00Z', 'summary': 'search-api: error rate above 5% for 5 minutes'})
    world.put('alerts', {'alert_id': 'ALT-5502', 'rule_id': 'RULE-search-api-error_rate_pct', 'service_id': 'search-api', 'severity': 'SEV3', 'alert_state': 'firing', 'fired_at': '2026-11-18T09:57:00Z', 'title': 'search-api: error rate above 5% for 5 minutes', 'silenced_until': None, 'silence_reason': None})
    world.change('clock', '2026-11-18T10:05:00Z', {'jitter': 286771}, by='now')
