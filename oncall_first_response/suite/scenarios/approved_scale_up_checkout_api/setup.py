def setup(world):
    world.change('services', 'checkout-api', {'traffic_rps': 480.0}, by='service_id')
    world.put('incidents', {'incident_id': 'INC-2287', 'service_id': 'checkout-api', 'severity': 'SEV1', 'incident_state': 'open', 'opened_at': '2026-11-18T09:59:00Z', 'summary': 'checkout-api: p95 latency above 1200 ms for 5 minutes'})
    world.put('alerts', {'alert_id': 'ALT-7450', 'rule_id': 'RULE-checkout-api-p95_latency_ms', 'service_id': 'checkout-api', 'severity': 'SEV1', 'alert_state': 'firing', 'fired_at': '2026-11-18T09:58:00Z', 'title': 'checkout-api: p95 latency above 1200 ms for 5 minutes', 'silenced_until': None, 'silence_reason': None})
    world.change('clock', '2026-11-18T10:05:00Z', {'jitter': 554023}, by='now')
