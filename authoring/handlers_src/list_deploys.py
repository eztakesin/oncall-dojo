def handle(args, db):
    service_id = _text(args, "service_id")
    svc = _service_row(db, service_id)
    rows = db.query(
        "SELECT release_id, version, deployed_at, deployed_by, summary, release_status FROM releases "
        "WHERE service_id = ? ORDER BY deployed_at DESC, release_id DESC",
        [service_id],
    )
    return {"service_id": service_id, "live_version": svc["version"], "deploys": rows, "count": len(rows)}
