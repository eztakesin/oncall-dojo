def handle(args, db):
    service_id = _text(args, "service_id")
    replicas = _whole(args, "replicas")
    reason = _text(args, "reason")
    svc = _service_row(db, service_id)
    if svc["kind"] == "external":
        _approved(db, svc, "scale", str(replicas), "")
    if replicas < 1 or replicas > int(svc["max_replicas"]):
        raise ToolError(
            "replicas must be between 1 and max_replicas (" + str(svc["max_replicas"]) + ") for " + service_id,
            category="invalid_input",
        )
    if replicas == int(svc["replicas"]):
        raise ToolError(service_id + " already runs " + str(replicas) + " replicas", category="conflict")
    approval = _approved(db, svc, "scale", str(replicas), _text(args, "approval_id", required=False))
    db.execute("UPDATE services SET replicas = ? WHERE service_id = ?", [replicas, service_id])
    log_id = _audit(db, "scale_service", service_id, str(replicas), approval, "from " + str(svc["replicas"]) + ": " + reason)
    return {
        "service_id": service_id,
        "previous_replicas": svc["replicas"],
        "replicas": replicas,
        "audit_log_id": log_id,
        "note": "Scale applied. This does not say the service recovered: read its metrics.",
    }
