def handle(args, db):
    service_id = _text(args, "service_id", required=False)
    now = db.one("SELECT now FROM clock")["now"]
    rows = db.query("SELECT * FROM maintenance_windows ORDER BY starts_at DESC, window_id")
    if service_id:
        _service_row(db, service_id)
        rows = [row for row in rows if row["service_id"] == service_id]
    return {
        "now": now,
        "windows": [
            {
                "window_id": row["window_id"],
                "service_id": row["service_id"],
                "starts_at": row["starts_at"],
                "ends_at": row["ends_at"],
                "status": row["window_status"],
                "description": row["description"],
                "approved_by": row["approved_by"],
                "in_progress": row["window_status"] == "approved" and row["starts_at"] <= now < row["ends_at"],
            }
            for row in rows
        ],
        "count": len(rows),
    }
