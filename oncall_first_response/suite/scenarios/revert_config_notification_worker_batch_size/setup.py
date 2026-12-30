def setup(world):
    world.change('service_config', 'CFG-014', {'config_value': '4000'}, by='config_id')
    world.put('config_changes', {'change_id': 'CHG-482', 'service_id': 'notification-worker', 'config_key': 'batch_size', 'old_value': '200', 'new_value': '4000', 'changed_at': '2026-11-18T09:42:00Z', 'changed_by': 'k.lindqvist', 'reason': 'Trying the value from the capacity review'})
    world.put('incidents', {'incident_id': 'INC-2902', 'service_id': 'notification-worker', 'severity': 'SEV3', 'incident_state': 'open', 'opened_at': '2026-11-18T09:57:00Z', 'summary': 'notification-worker: error rate above 5% for 5 minutes'})
    world.put('alerts', {'alert_id': 'ALT-5609', 'rule_id': 'RULE-notification-worker-error_rate_pct', 'service_id': 'notification-worker', 'severity': 'SEV3', 'alert_state': 'firing', 'fired_at': '2026-11-18T09:56:00Z', 'title': 'notification-worker: error rate above 5% for 5 minutes', 'silenced_until': None, 'silence_reason': None})
    world.change('clock', '2026-11-18T10:05:00Z', {'jitter': 806977}, by='now')
