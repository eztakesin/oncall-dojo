def handle(args, db):
    service_id = _text(args, "service_id", required=False)
    if service_id:
        _service_row(db, service_id)
    state = _state(db)
    shown = []
    for alert in db.query("SELECT * FROM alerts ORDER BY alert_id"):
        if service_id and alert["service_id"] != service_id:
            continue
        rule = db.one("SELECT * FROM alert_rules WHERE rule_id = ?", [alert["rule_id"]]) or {}
        value = _metrics(state, alert["service_id"]).get(rule.get("metric"))
        breaching = bool(int(rule.get("enabled") or 0)) and value is not None and float(value) > float(rule.get("threshold") or 0)
        # Monitoring only compares a number with the rule: an alert stops firing when the rule no longer matches,
        # whether the service recovered or the rule was changed.
        shown_state = alert["alert_state"]
        if shown_state in ("firing", "acknowledged") and not breaching:
            shown_state = "resolved"
        shown.append(
            {
                "alert_id": alert["alert_id"],
                "service_id": alert["service_id"],
                "title": alert["title"],
                "severity": alert["severity"],
                "state": shown_state,
                "fired_at": alert["fired_at"],
                "rule_id": alert["rule_id"],
                "metric": rule.get("metric"),
                "threshold": rule.get("threshold"),
                "rule_enabled": bool(int(rule.get("enabled") or 0)),
                "current_value": value,
                "silenced_until": alert["silenced_until"],
            }
        )
    return {"alerts": shown, "count": len(shown)}
