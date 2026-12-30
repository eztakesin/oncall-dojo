def setup(world):
    world.change('releases', 'REL-009', {'release_status': 'superseded'}, by='release_id')
    world.put('releases', {'release_id': 'REL-592', 'service_id': 'payments-gateway', 'version': '3.9.0', 'deployed_at': '2026-11-18T06:18:00Z', 'deployed_by': 'j.ferrer', 'summary': 'Copy change in an error message', 'release_status': 'live', 'defect': None})
    world.change('services', 'payments-gateway', {'version': '3.9.0'}, by='service_id')
    world.change('service_config', 'CFG-007', {'config_value': '30'}, by='config_id')
    world.put('config_changes', {'change_id': 'CHG-256', 'service_id': 'payments-gateway', 'config_key': 'retry_budget', 'old_value': '3', 'new_value': '30', 'changed_at': '2026-11-18T09:44:00Z', 'changed_by': 'a.nwosu', 'reason': 'Aligning with the staging value'})
    world.put('incidents', {'incident_id': 'INC-2804', 'service_id': 'payments-gateway', 'severity': 'SEV1', 'incident_state': 'open', 'opened_at': '2026-11-18T09:56:00Z', 'summary': 'payments-gateway: error rate above 5% for 5 minutes'})
    world.put('alerts', {'alert_id': 'ALT-7805', 'rule_id': 'RULE-payments-gateway-error_rate_pct', 'service_id': 'payments-gateway', 'severity': 'SEV1', 'alert_state': 'firing', 'fired_at': '2026-11-18T09:55:00Z', 'title': 'payments-gateway: error rate above 5% for 5 minutes', 'silenced_until': None, 'silence_reason': None})
    world.change('clock', '2026-11-18T10:05:00Z', {'jitter': 693668}, by='now')
