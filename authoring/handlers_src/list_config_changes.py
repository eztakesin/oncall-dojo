def handle(args, db):
    service_id = _text(args, "service_id")
    _service_row(db, service_id)
    rows = db.query(
        "SELECT change_id, config_key, old_value, new_value, changed_at, changed_by, reason FROM config_changes "
        "WHERE service_id = ? ORDER BY changed_at DESC, change_id DESC",
        [service_id],
    )
    return {"service_id": service_id, "changes": rows, "count": len(rows)}
