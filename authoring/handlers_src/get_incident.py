def handle(args, db):
    import json

    incident_id = _text(args, "incident_id")
    incident = _incident_row(db, incident_id)
    updates = db.query(
        "SELECT update_id, posted_at, update_status, root_cause_category, root_cause_service, root_cause_detail, "
        "actions_taken, summary FROM incident_updates WHERE incident_id = ? ORDER BY update_id",
        [incident_id],
    )
    for update in updates:
        try:
            update["actions_taken"] = json.loads(update.get("actions_taken") or "[]")
        except ValueError:
            update["actions_taken"] = []
    return {
        "incident_id": incident["incident_id"],
        "service_id": incident["service_id"],
        "severity": incident["severity"],
        "incident_state": incident["incident_state"],
        "opened_at": incident["opened_at"],
        "summary": incident["summary"],
        "alert_ids": [
            row["alert_id"]
            for row in db.query("SELECT alert_id FROM alerts WHERE service_id = ? ORDER BY alert_id", [incident["service_id"]])
        ],
        "updates": updates,
        "escalations": db.query(
            "SELECT escalation_id, team_id, reason, created_at FROM escalations WHERE incident_id = ? ORDER BY escalation_id",
            [incident_id],
        ),
    }
