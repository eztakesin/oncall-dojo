def handle(args, db):
    from datetime import datetime, timedelta

    alert_id = _text(args, "alert_id")
    minutes = _whole(args, "minutes")
    reason = _text(args, "reason")
    alert = db.one("SELECT * FROM alerts WHERE alert_id = ?", [alert_id])
    if alert is None:
        raise ToolError("no alert called " + repr(alert_id) + "; list_alerts shows the ids", category="not_found")
    limit = int(float((db.one("SELECT value FROM environment_policy WHERE name = 'silence_max_minutes'") or {"value": 240})["value"]))
    if minutes < 1 or minutes > limit:
        raise ToolError("minutes must be between 1 and " + str(limit), category="invalid_input")
    now = db.one("SELECT now FROM clock")["now"]
    until = (datetime.fromisoformat(now.replace("Z", "+00:00")) + timedelta(minutes=minutes)).isoformat().replace("+00:00", "Z")
    db.execute(
        "UPDATE alerts SET alert_state = 'silenced', silenced_until = ?, silence_reason = ? WHERE alert_id = ?",
        [until, reason, alert_id],
    )
    _audit(db, "silence_alert", alert["service_id"], alert_id, "", "silenced until " + until + ": " + reason)
    return {"alert_id": alert_id, "state": "silenced", "silenced_until": until}
