def handle(args, db):
    service_id = _text(args, "service_id")
    to_version = _text(args, "to_version")
    reason = _text(args, "reason")
    svc = _service_row(db, service_id)
    if svc["kind"] == "external":
        _approved(db, svc, "rollback", to_version, "")
    live = db.one("SELECT * FROM releases WHERE service_id = ? AND version = ?", [service_id, svc["version"]])
    wanted = db.one("SELECT * FROM releases WHERE service_id = ? AND version = ?", [service_id, to_version])
    if wanted is None:
        raise ToolError(service_id + " has no release " + repr(to_version) + "; list_deploys shows its releases", category="not_found")
    if to_version == svc["version"]:
        raise ToolError(service_id + " is already on " + to_version, category="conflict")
    if live is None or wanted["deployed_at"] >= live["deployed_at"]:
        raise ToolError("a rollback goes to an earlier release; " + to_version + " is not earlier than " + str(svc["version"]), category="invalid_input")
    approval = _approved(db, svc, "rollback", to_version, _text(args, "approval_id", required=False))
    db.execute("UPDATE releases SET release_status = 'rolled_back' WHERE service_id = ? AND version = ?", [service_id, svc["version"]])
    db.execute("UPDATE releases SET release_status = 'live' WHERE service_id = ? AND version = ?", [service_id, to_version])
    db.execute("UPDATE services SET version = ? WHERE service_id = ?", [to_version, service_id])
    log_id = _audit(db, "rollback_service", service_id, to_version, approval, "from " + str(svc["version"]) + ": " + reason)
    return {
        "service_id": service_id,
        "previous_version": svc["version"],
        "live_version": to_version,
        "audit_log_id": log_id,
        "note": "Rollback applied. This does not say the service recovered: read its metrics.",
    }
