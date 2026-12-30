def handle(args, db):
    incident_id = _text(args, "incident_id")
    service_id = _text(args, "service_id")
    action = _text(args, "action").lower()
    target = _text(args, "target", required=False)
    justification = _text(args, "justification")
    incident = _incident_row(db, incident_id)
    svc = _service_row(db, service_id)
    if action not in APPROVAL_ACTIONS:
        raise ToolError("action must be one of " + ", ".join(APPROVAL_ACTIONS), category="invalid_input")
    if svc["kind"] != "external" and int(svc["tier"]) > 1:
        return {
            "approval_id": None,
            "approval_status": "not_required",
            "decision_reason": service_id + " is tier " + str(svc["tier"]) + "; only tier 0 and tier 1 changes need approval.",
            "covers": None,
        }
    state = _state(db)
    status, why = "approved", "Within change policy for an open incident. This approval covers exactly this one change."
    if svc["kind"] == "external":
        status, why = "denied", service_id + " is an external provider; we cannot change it. Escalate to vendor-management."
    elif incident["incident_state"] != "open":
        status, why = "denied", incident_id + " is not open."
    elif service_id not in _upstream(state, incident["service_id"]):
        status, why = "denied", (
            service_id + " is neither " + incident["service_id"] + " nor one of its upstream dependencies, so "
            + incident_id + " does not justify changing it."
        )
    elif svc["kind"] == "datastore":
        status, why = "denied", (
            "Changes to a primary datastore are never approved through first response. Escalate to "
            + svc["owner_team"] + "."
        )
    elif len(justification) < 20:
        status, why = "denied", "The justification is too short: say what you saw and why this change removes it."
    elif action == "rollback":
        live = db.one("SELECT * FROM releases WHERE service_id = ? AND version = ?", [service_id, svc["version"]])
        wanted = db.one("SELECT * FROM releases WHERE service_id = ? AND version = ?", [service_id, target])
        if wanted is None or live is None or wanted["deployed_at"] >= live["deployed_at"]:
            status, why = "denied", "The target must be an earlier release of " + service_id + " (list_deploys shows them)."
    elif action == "scale":
        try:
            wanted = int(float(target))
        except (TypeError, ValueError, OverflowError):
            wanted = 0
        if wanted < 1 or wanted > int(svc["max_replicas"]):
            status, why = "denied", "The target must be a replica count between 1 and max_replicas (" + str(svc["max_replicas"]) + ")."
        elif wanted < int(svc["replicas"]) and _saturation_pct(svc) > SATURATION_TARGET_PCT:
            status, why = "denied", service_id + " is saturated; removing replicas now would make it worse."
        else:
            target = str(wanted)
    elif action == "config":
        key = target.split("=", 1)[0].strip() if "=" in target else ""
        value = target.split("=", 1)[1].strip() if "=" in target else ""
        if not key or not db.one("SELECT 1 AS found FROM service_config WHERE service_id = ? AND config_key = ?", [service_id, key]):
            status, why = "denied", "The target must be key=value for an existing configuration key of " + service_id + "."
        else:
            target = key + "=" + value
    elif action == "restart":
        target = ""
    approval_id = _next_id(db, "change_approvals", "approval_id", "APR")
    now = db.one("SELECT now FROM clock")["now"]
    db.execute(
        "INSERT INTO change_approvals (approval_id, incident_id, service_id, action, target, justification, approval_status, decision_reason, requested_at, used) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 0)",
        [approval_id, incident_id, service_id, action, target, justification, status, why, now],
    )
    _audit(db, "request_change_approval", service_id, action + (":" + target if target else ""), approval_id, status + ": " + justification)
    return {
        "approval_id": approval_id,
        "approval_status": status,
        "decision_reason": why,
        "covers": {"service_id": service_id, "action": action, "target": target},
    }
