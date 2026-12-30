"""Helpers every tool handler carries, copied in beside the health model by build_source.py."""

# --- shared:begin ---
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
# --- shared:end ---
