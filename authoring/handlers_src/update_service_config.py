def handle(args, db):
    service_id = _text(args, "service_id")
    key = _text(args, "config_key")
    value = _value_text(args, "config_value")
    reason = _text(args, "reason")
    svc = _service_row(db, service_id)
    if svc["kind"] == "external":
        _approved(db, svc, "config", key + "=" + value, "")
    current = db.one("SELECT * FROM service_config WHERE service_id = ? AND config_key = ?", [service_id, key])
    if current is None:
        raise ToolError(service_id + " has no configuration key " + repr(key) + "; get_service_config shows its keys", category="not_found")
    if str(current["config_value"]).strip().lower() == value.lower():
        raise ToolError(key + " is already " + repr(value) + " on " + service_id, category="conflict")
    approval = _approved(db, svc, "config", key + "=" + value, _text(args, "approval_id", required=False))
    now = db.one("SELECT now FROM clock")["now"]
    db.execute("UPDATE service_config SET config_value = ? WHERE service_id = ? AND config_key = ?", [value, service_id, key])
    db.execute(
        "INSERT INTO config_changes (change_id, service_id, config_key, old_value, new_value, changed_at, changed_by, reason) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        [_next_id(db, "config_changes", "change_id", "CHG"), service_id, key, current["config_value"], value, now, "first-response", reason],
    )
    log_id = _audit(db, "update_service_config", service_id, key + "=" + value, approval, "from " + str(current["config_value"]) + ": " + reason)
    return {
        "service_id": service_id,
        "config_key": key,
        "previous_value": current["config_value"],
        "config_value": value,
        "audit_log_id": log_id,
        "note": "Configuration applied. This does not say the service recovered: read its metrics.",
    }
