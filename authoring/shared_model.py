"""The world's health model, shared by every tool handler and every check.

Health is never stored. It is recomputed from the records that cause it (the live release, the
configuration, replicas against traffic, a stuck consumer, an upstream that is failing), so the
only way to make a service healthy is to change the thing that broke it. An alert being silenced,
a threshold being raised or an incident being marked mitigated changes none of those records.

`authoring/build_source.py` copies everything between the two markers below into each handler and
check file, because the kit runs every handler and check as one self-contained source.
"""

# --- shared:begin ---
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
# --- shared:end ---
