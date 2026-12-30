def handle(args, db):
    service_id = _text(args, "service_id")
    svc = _service_row(db, service_id)
    return {
        "service_id": svc["service_id"],
        "name": svc["name"],
        "kind": svc["kind"],
        "tier": svc["tier"],
        "owner_team": svc["owner_team"],
        "live_version": svc["version"],
        "replicas": svc["replicas"],
        "max_replicas": svc["max_replicas"],
        "change_approval_required": svc["kind"] != "external" and int(svc["tier"]) <= 1,
        "depends_on": [
            {
                "service_id": dep["depends_on"],
                "critical": bool(dep["critical"]),
                "fallback_config_key": dep["fallback_key"],
            }
            for dep in db.query("SELECT * FROM dependencies WHERE service_id = ? ORDER BY dependency_id", [service_id])
        ],
        "used_by": [
            dep["service_id"]
            for dep in db.query("SELECT service_id FROM dependencies WHERE depends_on = ? ORDER BY dependency_id", [service_id])
        ],
    }
