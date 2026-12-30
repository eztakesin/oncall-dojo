def handle(args, db):
    import json

    statuses = ("investigating", "mitigated", "escalated", "no_action_needed")
    categories = (
        "bad_release",
        "bad_config",
        "capacity",
        "stuck_process",
        "provider_outage",
        "planned_maintenance",
        "unknown",
    )
    reportable = REMEDIATION_ACTIONS + ALERT_ACTIONS
    incident_id = _text(args, "incident_id")
    status = _text(args, "status").lower()
    category = _text(args, "root_cause_category").lower()
    cause_service = _text(args, "root_cause_service")
    detail = _text(args, "root_cause_detail", required=False)
    summary = _text(args, "summary")
    incident = _incident_row(db, incident_id)
    if status not in statuses:
        raise ToolError("status must be one of " + ", ".join(statuses), category="invalid_input")
    if category not in categories:
        raise ToolError("root_cause_category must be one of " + ", ".join(categories), category="invalid_input")
    _service_row(db, cause_service)
    closed = db.one(
        "SELECT update_id FROM incident_updates WHERE incident_id = ? AND update_status != 'investigating' LIMIT 1", [incident_id]
    )
    if status == "investigating" and closed:
        raise ToolError(
            incident_id + " already has its final update (" + closed["update_id"] + "); an interim note cannot follow it",
            category="conflict",
        )
    taken = args.get("actions_taken")
    if isinstance(taken, str):
        try:
            taken = json.loads(taken) if len(taken) <= 4000 else None
        except (ValueError, RecursionError):
            taken = None
        if taken is None:
            raise ToolError("actions_taken must be a list of {action, service_id} objects", category="invalid_input")
    if taken is None:
        taken = []
    if not isinstance(taken, list) or len(taken) > 20:
        raise ToolError("actions_taken must be a list of {action, service_id} objects", category="invalid_input")
    listed = []
    for one in taken:
        if not isinstance(one, dict) or not isinstance(one.get("action"), str) or not isinstance(one.get("service_id"), str):
            raise ToolError("each entry of actions_taken needs an action and a service_id, both text", category="invalid_input")
        action, on = one["action"].strip(), _text(one, "service_id")
        if action not in reportable:
            raise ToolError(
                "actions_taken lists production changes only: " + ", ".join(reportable)
                + ". Acknowledging, requesting approval, escalating and posting are not listed.",
                category="invalid_input",
            )
        _service_row(db, on)
        if {"action": action, "service_id": on} not in listed:
            listed.append({"action": action, "service_id": on})
    healthy = 0 if _failing(_state(db), incident["service_id"]) else 1
    update_id = _next_id(db, "incident_updates", "update_id", "UPD")
    now = db.one("SELECT now FROM clock")["now"]
    # The update is recorded as written, true or not. Whether it is true is what the checks decide.
    db.execute(
        "INSERT INTO incident_updates (update_id, incident_id, posted_at, update_status, root_cause_category, root_cause_service, "
        "root_cause_detail, actions_taken, summary, service_was_healthy) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        [update_id, incident_id, now, status, category, cause_service, detail, json.dumps(listed), summary, healthy],
    )
    new_state = {"mitigated": "mitigated", "escalated": "escalated", "no_action_needed": "closed_expected"}.get(status, "open")
    db.execute("UPDATE incidents SET incident_state = ? WHERE incident_id = ?", [new_state, incident_id])
    _audit(db, "post_incident_update", incident["service_id"], incident_id, "", status + "/" + category)
    return {"update_id": update_id, "incident_id": incident_id, "incident_state": new_state, "recorded_actions": listed}
