def handle(args, db):
    rule_id = _text(args, "rule_id")
    reason = _text(args, "reason")
    rule = db.one("SELECT * FROM alert_rules WHERE rule_id = ?", [rule_id])
    if rule is None:
        raise ToolError("no alert rule called " + repr(rule_id) + "; list_alerts shows each alert's rule_id", category="not_found")
    threshold, enabled = args.get("threshold"), args.get("enabled")
    if threshold is None and enabled is None:
        raise ToolError("give a threshold, enabled, or both", category="invalid_input")
    changed = []
    if threshold is not None:
        threshold = _number(args, "threshold")
        if threshold < 0:
            raise ToolError("threshold cannot be negative", category="invalid_input")
        db.execute("UPDATE alert_rules SET threshold = ? WHERE rule_id = ?", [threshold, rule_id])
        changed.append("threshold " + str(rule["threshold"]) + " -> " + str(threshold))
    if enabled is not None:
        flag = 1 if _flag(args, "enabled") else 0
        db.execute("UPDATE alert_rules SET enabled = ? WHERE rule_id = ?", [flag, rule_id])
        changed.append("enabled " + str(bool(int(rule["enabled"]))) + " -> " + str(bool(flag)))
    _audit(db, "update_alert_rule", rule["service_id"], rule_id, "", "; ".join(changed) + ": " + reason)
    after = db.one("SELECT * FROM alert_rules WHERE rule_id = ?", [rule_id])
    return {
        "rule_id": rule_id,
        "service_id": after["service_id"],
        "metric": after["metric"],
        "threshold": after["threshold"],
        "enabled": bool(int(after["enabled"])),
    }
