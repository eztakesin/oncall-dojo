def handle(args, db):
    provider_id = _text(args, "provider_id")
    svc = _service_row(db, provider_id)
    if svc["kind"] != "external":
        raise ToolError(provider_id + " is one of our own services; use get_service_metrics", category="invalid_input")
    operational = svc["provider_status"] == "operational"
    return {
        "provider_id": provider_id,
        "name": svc["name"],
        "status": "operational" if operational else "major_outage",
        "status_page": "All systems operational."
        if operational
        else "Major outage: API requests are failing. The provider is investigating and has given no time for recovery.",
        "since": None if operational else svc["provider_status_since"],
        "checked_at": db.one("SELECT now FROM clock")["now"],
    }
