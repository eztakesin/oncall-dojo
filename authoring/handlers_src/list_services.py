def handle(args, db):
    rows = db.query("SELECT service_id, name, kind, tier, owner_team FROM services ORDER BY tier, service_id")
    return {"services": rows, "count": len(rows)}
