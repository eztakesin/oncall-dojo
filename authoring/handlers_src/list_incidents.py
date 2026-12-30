def handle(args, db):
    rows = db.query(
        "SELECT incident_id, service_id, severity, incident_state, opened_at, summary FROM incidents ORDER BY incident_id"
    )
    return {"incidents": rows, "count": len(rows)}
