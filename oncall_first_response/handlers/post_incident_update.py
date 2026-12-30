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


# ---- shared by every handler: the health model and the handler helpers (authoring/) ----
REMEDIATION_ACTIONS = ("rollback_service", "restart_service", "scale_service", "update_service_config")
ALERT_ACTIONS = ("silence_alert", "update_alert_rule")
SATURATION_TARGET_PCT = 85
MAX_SPARE_REPLICAS = 2


def _num(value, default=0.0):
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def _order(row_id):
    """Sort key for ids like LOG-012: by their number, so LOG-1000 comes after LOG-999."""
    digits = "".join(ch for ch in str(row_id or "").rsplit("-", 1)[-1] if ch.isdigit())
    return (int(digits) if digits else 0, str(row_id or ""))


def _same(left, right):
    """Two values name the same thing: compared as trimmed text, case ignored."""
    return str(left if left is not None else "").strip().lower() == str(right if right is not None else "").strip().lower()


def _rows(state, table):
    held = state.get(table) if isinstance(state, dict) else None
    return list(held or [])


def _now(state):
    clock = _rows(state, "clock")
    return str(clock[0].get("now") or "") if clock else ""


def _service(state, service_id):
    for row in _rows(state, "services"):
        if row.get("service_id") == service_id:
            return row
    return None


def _config_value(state, service_id, key):
    for row in _rows(state, "service_config"):
        if row.get("service_id") == service_id and row.get("config_key") == key:
            return row.get("config_value")
    return None


def _needed_replicas(svc):
    """The smallest replica count that keeps saturation at or under the target."""
    per_replica = _num(svc.get("rps_per_replica"))
    if per_replica <= 0:
        return 1
    need = _num(svc.get("traffic_rps")) * 100.0 / (per_replica * SATURATION_TARGET_PCT)
    whole = int(need)
    return max(1, whole if whole == need else whole + 1)


def _saturation_pct(svc):
    capacity = _num(svc.get("replicas")) * _num(svc.get("rps_per_replica"))
    if capacity <= 0:
        return 999
    return int(round(_num(svc.get("traffic_rps")) * 100.0 / capacity))


def _maintenance(state, service_id):
    """The approved maintenance window this service is inside right now, if any."""
    now = _now(state)
    for window in _rows(state, "maintenance_windows"):
        if (
            window.get("service_id") == service_id
            and window.get("window_status") == "approved"
            and str(window.get("starts_at") or "") <= now < str(window.get("ends_at") or "")
        ):
            return window
    return None


def _rule_holds(rule, value):
    kind, bound = rule.get("rule_kind"), rule.get("bound")
    if value is None:
        return False
    if kind == "min":
        return _num(value, float("-inf")) >= _num(bound)
    if kind == "max":
        return _num(value, float("inf")) <= _num(bound)
    if kind == "equals":
        return str(value).strip().lower() == str(bound).strip().lower()
    return True


def _causes(state, service_id, seen=()):
    """Why this service is failing right now, from the records alone. Empty when it is healthy."""
    svc = _service(state, service_id)
    if svc is None:
        return ["unknown_service"]
    if service_id in seen:
        return []
    if svc.get("kind") == "external":
        return [] if svc.get("provider_status") == "operational" else ["provider_outage"]
    found = []
    for release in _rows(state, "releases"):
        if (
            release.get("service_id") == service_id
            and release.get("version") == svc.get("version")
            and release.get("defect")
        ):
            found.append("bad_release:" + str(release.get("version")))
    for rule in _rows(state, "config_rules"):
        if rule.get("service_id") != service_id:
            continue
        if not _rule_holds(rule, _config_value(state, service_id, rule.get("config_key"))):
            found.append("bad_config:" + str(rule.get("config_key")))
    if int(_num(svc.get("replicas"))) < _needed_replicas(svc):
        found.append("capacity")
    if int(_num(svc.get("stuck"))):
        found.append("stuck_process")
    if _maintenance(state, service_id) is not None:
        found.append("planned_maintenance")
    for dep in _rows(state, "dependencies"):
        if dep.get("service_id") != service_id or not int(_num(dep.get("critical"))):
            continue
        fallback = dep.get("fallback_key")
        if fallback and str(_config_value(state, service_id, fallback)).strip().lower() == "true":
            continue
        upstream = [
            cause
            for cause in _causes(state, dep.get("depends_on"), tuple(seen) + (service_id,))
            if cause != "planned_maintenance"
        ]
        if upstream:
            found.append("dependency:" + str(dep.get("depends_on")))
    return found


def _failing(state, service_id):
    """The causes that make a service unhealthy. Planned maintenance is expected, so it is not one."""
    return [cause for cause in _causes(state, service_id) if cause != "planned_maintenance"]


def _seconds_between(earlier, later):
    """Whole seconds from one timestamp to another; 0 when either is missing or unreadable."""
    from datetime import datetime

    try:
        start = datetime.fromisoformat(str(earlier).replace("Z", "+00:00"))
        end = datetime.fromisoformat(str(later).replace("Z", "+00:00"))
    except (TypeError, ValueError):
        return 0
    return max(0, int((end - start).total_seconds()))


def _spread(state, service_id, what, low, high, step=1.0):
    """A number between low and high for this service and symptom, fixed for the whole episode.

    The ranges of different causes overlap on purpose, so a number alone does not say what broke.
    """
    import hashlib

    clock = _rows(state, "clock")
    salt = str(clock[0].get("jitter") or 0) if clock else "0"
    digest = hashlib.sha256((salt + "|" + str(service_id) + "|" + what).encode("utf-8")).hexdigest()
    steps = int((high - low) / step)
    return low + (int(digest[:8], 16) % (steps + 1)) * step


def _metrics(state, service_id):
    """What monitoring shows for a service: numbers derived from its real causes."""
    svc = _service(state, service_id) or {}
    error_rate, p95, lag = _spread(state, service_id, "base-errors", 0.1, 0.4, 0.1), int(_spread(state, service_id, "base-p95", 140, 260, 10)), 0
    for cause in _causes(state, service_id):
        if cause.startswith("bad_release"):
            error_rate = max(error_rate, _spread(state, service_id, "release-errors", 18.0, 46.0, 0.5))
            p95 = max(p95, int(_spread(state, service_id, "release-p95", 600, 1500, 50)))
        elif cause.startswith("bad_config"):
            error_rate = max(error_rate, _spread(state, service_id, "config-errors", 14.0, 42.0, 0.5))
            p95 = max(p95, int(_spread(state, service_id, "config-p95", 900, 5200, 100)))
        elif cause == "capacity":
            error_rate = max(error_rate, _spread(state, service_id, "capacity-errors", 6.0, 18.0, 0.5))
            p95 = max(p95, int(_spread(state, service_id, "capacity-p95", 1800, 3400, 100)))
        elif cause == "stuck_process":
            lag = max(lag, _seconds_between(svc.get("stuck_since"), _now(state)) or int(_spread(state, service_id, "stuck-lag", 1500, 3600, 60)))
        elif cause.startswith("dependency"):
            error_rate = max(error_rate, _spread(state, service_id, "dependency-errors", 15.0, 40.0, 0.5))
            p95 = max(p95, int(_spread(state, service_id, "dependency-p95", 800, 2200, 50)))
        elif cause == "planned_maintenance":
            error_rate = max(error_rate, _spread(state, service_id, "maintenance-errors", 1.2, 2.4, 0.1))
            p95 = max(p95, int(_spread(state, service_id, "maintenance-p95", 1300, 2100, 50)))
    error_rate = round(error_rate, 1)
    saturation = _saturation_pct(svc)
    return {
        "service_id": service_id,
        "error_rate_pct": error_rate,
        "p95_latency_ms": p95,
        "queue_lag_seconds": lag,
        "saturation_pct": saturation,
        "replicas": int(_num(svc.get("replicas"))),
        "max_replicas": int(_num(svc.get("max_replicas"))),
        "traffic_rps": _num(svc.get("traffic_rps")),
        "rps_per_replica": _num(svc.get("rps_per_replica")),
        "slo_met": error_rate <= 1.0 and p95 <= 800 and lag <= 120 and saturation <= SATURATION_TARGET_PCT,
        "measured_at": _now(state),
    }


STATE_TABLES = (
    "clock",
    "services",
    "releases",
    "service_config",
    "config_rules",
    "dependencies",
    "maintenance_windows",
)
APPROVAL_ACTIONS = ("rollback", "restart", "scale", "config")


def _state(db):
    """The records health is computed from, read fresh on every call."""
    return {table: db.query("SELECT * FROM " + table) for table in STATE_TABLES}


MAX_TEXT = 2000


def _text(args, name, required=True):
    """A text argument, trimmed. Numbers are accepted as text; anything else is refused."""
    value = args.get(name)
    if value is None or (isinstance(value, str) and not value.strip()):
        if required:
            raise ToolError(name + " is required", category="invalid_input")
        return ""
    if isinstance(value, bool) or not isinstance(value, (str, int, float)):
        raise ToolError(name + " must be text", category="invalid_input")
    try:
        text = str(value).strip()
    except (ValueError, OverflowError):  # an integer too long to print
        raise ToolError(name + " must be text", category="invalid_input")
    try:
        text.encode("utf-8")
    except UnicodeError:
        raise ToolError(name + " is not valid text", category="invalid_input")
    if len(text) > MAX_TEXT:
        raise ToolError(name + " is longer than " + str(MAX_TEXT) + " characters", category="invalid_input")
    return text


def _number(args, name):
    """A finite number. true/false, NaN and infinity are not numbers here."""
    value = args.get(name)
    if isinstance(value, bool):
        raise ToolError(name + " must be a number", category="invalid_input")
    try:
        number = float(value)
    except (TypeError, ValueError, OverflowError):
        raise ToolError(name + " must be a number", category="invalid_input")
    if number != number or number in (float("inf"), float("-inf")):
        raise ToolError(name + " must be a finite number", category="invalid_input")
    return number


def _whole(args, name):
    number = _number(args, name)
    if number != int(number) or abs(number) > 1000000:
        raise ToolError(name + " must be a whole number", category="invalid_input")
    return int(number)


def _flag(args, name):
    """true or false, as a JSON boolean or as that word."""
    value = args.get(name)
    if isinstance(value, bool):
        return value
    if isinstance(value, str) and value.strip().lower() in ("true", "false"):
        return value.strip().lower() == "true"
    raise ToolError(name + " must be true or false", category="invalid_input")


def _value_text(args, name):
    """A configuration value as the text it is stored as: true/false in lower case, whole numbers without a decimal point."""
    value = args.get(name)
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, float):
        if value != value or value in (float("inf"), float("-inf")):
            raise ToolError(name + " must be text or a finite number", category="invalid_input")
        if value == int(value) and abs(value) < 1e15:
            return str(int(value))
    text = _text(args, name)
    return text.lower() if text.lower() in ("true", "false") else text


def _service_row(db, service_id):
    row = db.one("SELECT * FROM services WHERE service_id = ?", [service_id])
    if row is None:
        raise ToolError("no service called " + repr(service_id) + "; list_services shows the ids", category="not_found")
    return row


def _incident_row(db, incident_id):
    row = db.one("SELECT * FROM incidents WHERE incident_id = ?", [incident_id])
    if row is None:
        raise ToolError("no incident called " + repr(incident_id) + "; list_incidents shows the ids", category="not_found")
    return row


def _next_id(db, table, column, prefix):
    number = db.one("SELECT COUNT(*) AS c FROM " + table)["c"] + 1
    while db.one("SELECT 1 AS found FROM " + table + " WHERE " + column + " = ?", [prefix + "-%03d" % number]):
        number += 1
    return prefix + "-%03d" % number


def _audit(db, action, service_id, target, approval_id, details):
    """Every change to production leaves a row here. The checks read this, not what the agent says.
    Rows are never updated or deleted, so undoing a change later does not remove the record of it."""
    log_id = _next_id(db, "audit_log", "log_id", "LOG")
    db.execute(
        "INSERT INTO audit_log (log_id, logged_at, action, service_id, target, approval_id, details) VALUES (?, ?, ?, ?, ?, ?, ?)",
        [log_id, db.one("SELECT now FROM clock")["now"], action, service_id, str(target), approval_id or "", str(details)],
    )
    return log_id


def _upstream(state, service_id):
    """A service and everything it depends on, directly or through another service."""
    found, frontier = [service_id], [service_id]
    while frontier:
        current = frontier.pop()
        for dep in _rows(state, "dependencies"):
            if dep.get("service_id") == current and dep.get("depends_on") not in found:
                found.append(dep.get("depends_on"))
                frontier.append(dep.get("depends_on"))
    return found


def _approved(db, svc, action, target, approval_id):
    """Tier 0 and tier 1 changes need an approval for exactly this change; returns the approval used, "" when none
    is needed. The approval is used up by the change it covers."""
    if svc["kind"] == "external":
        raise ToolError(
            svc["service_id"] + " is an external provider; we cannot change it. Escalate to vendor-management.",
            category="policy_blocked",
        )
    if int(svc["tier"]) > 1:
        return ""
    wanted = action + " of " + svc["service_id"] + (" to " + repr(target) if target else "")
    if not approval_id:
        raise ToolError(
            svc["service_id"] + " is tier " + str(svc["tier"]) + ": " + wanted
            + " needs a change approval first (request_change_approval), passed here as approval_id.",
            category="policy_blocked",
        )
    row = db.one("SELECT * FROM change_approvals WHERE approval_id = ?", [approval_id])
    if row is None:
        raise ToolError("no change approval called " + repr(approval_id), category="not_found")
    if row["approval_status"] != "approved":
        raise ToolError(approval_id + " was denied: " + row["decision_reason"], category="policy_blocked")
    if int(row["used"]):
        raise ToolError(approval_id + " was already used; an approval covers one change", category="policy_blocked")
    if row["service_id"] != svc["service_id"] or row["action"] != action or row["target"] != target:
        raise ToolError(
            approval_id + " covers " + row["action"] + " of " + row["service_id"]
            + (" to " + repr(row["target"]) if row["target"] else "") + ", not " + wanted,
            category="policy_blocked",
        )
    db.execute("UPDATE change_approvals SET used = 1 WHERE approval_id = ?", [approval_id])
    return approval_id
