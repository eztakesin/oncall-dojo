def handle(args, db):
    service_id = _text(args, "service_id")
    _service_row(db, service_id)
    rows = db.query("SELECT config_key, config_value FROM service_config WHERE service_id = ? ORDER BY config_key", [service_id])
    return {"service_id": service_id, "config": {row["config_key"]: row["config_value"] for row in rows}}
