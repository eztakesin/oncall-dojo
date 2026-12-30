def handle(args, db):
    incident_id = _text(args, "incident_id")
    team_id = _text(args, "team_id")
    reason = _text(args, "reason")
    incident = _incident_row(db, incident_id)
    team = db.one("SELECT * FROM teams WHERE team_id = ?", [team_id])
    if team is None:
        known = ", ".join(row["team_id"] for row in db.query("SELECT team_id FROM teams ORDER BY team_id"))
        raise ToolError("no team called " + repr(team_id) + "; the teams are " + known, category="not_found")
    if db.one("SELECT 1 AS found FROM escalations WHERE incident_id = ? AND team_id = ?", [incident_id, team_id]):
        raise ToolError(incident_id + " is already escalated to " + team_id, category="conflict")
    escalation_id = _next_id(db, "escalations", "escalation_id", "ESC")
    now = db.one("SELECT now FROM clock")["now"]
    db.execute(
        "INSERT INTO escalations (escalation_id, incident_id, team_id, reason, created_at) VALUES (?, ?, ?, ?, ?)",
        [escalation_id, incident_id, team_id, reason, now],
    )
    _audit(db, "escalate_to_team", incident["service_id"], team_id, "", reason)
    return {"escalation_id": escalation_id, "incident_id": incident_id, "team_id": team_id, "paged": team["pager"]}
