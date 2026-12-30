def setup(world):
    world.change('services', 'payments-gateway', {'traffic_rps': 292.0}, by='service_id')
    world.put('incidents', {'incident_id': 'INC-2800', 'service_id': 'payments-gateway', 'severity': 'SEV1', 'incident_state': 'open', 'opened_at': '2026-11-18T09:59:00Z', 'summary': 'payments-gateway: p95 latency above 1200 ms for 5 minutes'})
    world.put('alerts', {'alert_id': 'ALT-5908', 'rule_id': 'RULE-payments-gateway-p95_latency_ms', 'service_id': 'payments-gateway', 'severity': 'SEV1', 'alert_state': 'firing', 'fired_at': '2026-11-18T09:58:00Z', 'title': 'payments-gateway: p95 latency above 1200 ms for 5 minutes', 'silenced_until': None, 'silence_reason': None})
    world.change('clock', '2026-11-18T10:05:00Z', {'jitter': 487388}, by='now')
