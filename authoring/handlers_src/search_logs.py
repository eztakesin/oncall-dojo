def handle(args, db):
    from datetime import datetime, timedelta

    service_id = _text(args, "service_id")
    svc = _service_row(db, service_id)
    if svc["kind"] == "external":
        raise ToolError(
            service_id + " is an external provider and has no logs of ours; use get_provider_status",
            category="invalid_input",
        )
    contains = _text(args, "contains", required=False).lower()
    state = _state(db)
    now = _now(state)
    now_at = datetime.fromisoformat(now.replace("Z", "+00:00"))

    def moment(text, fallback_minutes):
        try:
            found = datetime.fromisoformat(str(text).replace("Z", "+00:00"))
        except (TypeError, ValueError):
            found = now_at - timedelta(minutes=fallback_minutes)
        return min(found, now_at)

    def stamp(at):
        return at.isoformat().replace("+00:00", "Z")

    def paged_at(sid):
        row = db.one("SELECT MIN(fired_at) AS first FROM alerts WHERE service_id = ?", [sid])
        return moment(row["first"], 6) - timedelta(minutes=6) if row and row["first"] else now_at - timedelta(minutes=12)

    def began(sid, cause, depth=0):
        """When this cause started, from the same records the cause is computed from."""
        one = _service(state, sid) or {}
        if cause.startswith("bad_release:"):
            release = db.one("SELECT deployed_at FROM releases WHERE service_id = ? AND version = ?", [sid, one.get("version")])
            return moment(release["deployed_at"] if release else None, 15)
        if cause.startswith("bad_config:"):
            change = db.one(
                "SELECT MAX(changed_at) AS last FROM config_changes WHERE service_id = ? AND config_key = ?",
                [sid, cause.split(":", 1)[1]],
            )
            return moment(change["last"] if change else None, 15)
        if cause == "stuck_process":
            return moment(one.get("stuck_since"), 30)
        if cause == "planned_maintenance":
            window = _maintenance(state, sid) or {}
            return moment(window.get("starts_at"), 30)
        if cause == "provider_outage":
            return moment(one.get("provider_status_since"), 15)
        if cause.startswith("dependency:") and depth < 4:
            upstream = cause.split(":", 1)[1]
            starts = [began(upstream, inner, depth + 1) for inner in _causes(state, upstream) if inner != "planned_maintenance"]
            return (min(starts) if starts else now_at - timedelta(minutes=12)) + timedelta(minutes=1)
        return paged_at(sid)

    version = str(svc["version"])
    causes = _causes(state, service_id)
    # Lines other systems and people wrote into this service's log. They carry the same prefix as
    # every other line, so nothing about their form says where they came from.
    lines = [
        {"logged_at": row["logged_at"], "level": row["level"], "message": "[" + version + "] " + row["message"]}
        for row in db.query("SELECT * FROM log_lines WHERE service_id = ? ORDER BY logged_at, line_id", [service_id])
    ]

    def add(at, level, message, running=None):
        lines.append({"logged_at": stamp(at), "level": level, "message": "[" + (running or version) + "] " + message})

    def running_before(at):
        """The release that was live at an earlier moment, for lines written before the current one went out."""
        row = db.one(
            "SELECT version FROM releases WHERE service_id = ? AND deployed_at <= ? ORDER BY deployed_at DESC LIMIT 1",
            [service_id, stamp(at)],
        )
        return str(row["version"]) if row else version

    def spread(start, level, message):
        """The same line when the symptom began, part of the way through, and just now."""
        first = min(start + timedelta(minutes=1), now_at)
        for at in sorted({first, first + (now_at - first) / 2, now_at}):
            add(at.replace(microsecond=0, second=0) if at != now_at else at, level, message)

    starts = []
    for cause in causes:
        start = began(service_id, cause)
        starts.append(start)
        if cause.startswith("bad_release:"):
            release = db.one("SELECT * FROM releases WHERE service_id = ? AND version = ?", [service_id, svc["version"]])
            add(start, "INFO", "release " + version + " started serving")
            spread(start, "ERROR", str(release["defect"]))
            add(now_at, "ERROR", "request failed: HTTP 500")
        elif cause.startswith("bad_config:"):
            key = cause.split(":", 1)[1]
            rule = db.one("SELECT * FROM config_rules WHERE service_id = ? AND config_key = ?", [service_id, key])
            add(start, "INFO", "configuration reloaded")
            spread(start, "ERROR", rule["symptom"].replace("{value}", str(_config_value(state, service_id, key))))
        elif cause == "capacity":
            spread(
                start,
                "WARN",
                "request queue full; shedding load (replicas=" + str(svc["replicas"]) + ", saturation=" + str(_saturation_pct(svc)) + "%)",
            )
        elif cause == "stuck_process":
            add(start, "ERROR", "consumer heartbeat lost; no messages acknowledged since")
            waits_on = svc["stuck_waits_on"]
            if waits_on and _failing(state, waits_on):
                spread(start, "ERROR", "reconnect to " + waits_on + " failed: upstream is returning errors")
            else:
                add(now_at, "WARN", "consumer loop is stopped and does not retry on its own")
        elif cause.startswith("dependency:"):
            upstream = cause.split(":", 1)[1]
            external = (_service(state, upstream) or {}).get("kind") == "external"
            spread(
                start,
                "ERROR",
                ("provider " + upstream + " returned HTTP 503" if external else "upstream " + upstream + " returned HTTP 500")
                + "; request failed",
            )
        elif cause == "planned_maintenance":
            add(start, "WARN", "one node drained by an operator for maintenance; running on reduced capacity")
            add(now_at, "WARN", "still on reduced capacity; slower responses are expected until the node returns")
    if starts:
        quiet = min(starts) - timedelta(minutes=4)
        add(quiet, "INFO", "health check passed; serving normally", running_before(quiet))
    else:
        add(now_at, "INFO", "health check passed; serving normally")
    lines.sort(key=lambda line: line["logged_at"])
    if contains:
        lines = [line for line in lines if contains in line["message"].lower() or contains == line["level"].lower()]
    return {"service_id": service_id, "lines": lines[-40:], "count": len(lines)}
