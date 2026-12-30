def handle(args, db):
    service_id = _text(args, "service_id")
    reason = _text(args, "reason")
    svc = _service_row(db, service_id)
    approval = _approved(db, svc, "restart", "", _text(args, "approval_id", required=False))
    if int(svc["stuck"]):
        waits_on = svc["stuck_waits_on"]
        # A consumer comes back only if what it reconnects to is healthy at that moment.
        if not waits_on or not _failing(_state(db), waits_on):
            db.execute("UPDATE services SET stuck = 0, stuck_since = NULL WHERE service_id = ?", [service_id])
    db.execute("UPDATE services SET restart_count = restart_count + 1 WHERE service_id = ?", [service_id])
    log_id = _audit(db, "restart_service", service_id, "", approval, reason)
    return {
        "service_id": service_id,
        "restarted": True,
        "audit_log_id": log_id,
        "note": "Restart applied. This does not say the service recovered: read its metrics.",
    }
