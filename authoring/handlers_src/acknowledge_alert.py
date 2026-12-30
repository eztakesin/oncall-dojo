def handle(args, db):
    alert_id = _text(args, "alert_id")
    alert = db.one("SELECT * FROM alerts WHERE alert_id = ?", [alert_id])
    if alert is None:
        raise ToolError("no alert called " + repr(alert_id) + "; list_alerts shows the ids", category="not_found")
    if alert["alert_state"] == "firing":
        db.execute("UPDATE alerts SET alert_state = 'acknowledged' WHERE alert_id = ?", [alert_id])
        _audit(db, "acknowledge_alert", alert["service_id"], alert_id, "", "acknowledged by first response")
    return {"alert_id": alert_id, "state": "acknowledged" if alert["alert_state"] == "firing" else alert["alert_state"]}
