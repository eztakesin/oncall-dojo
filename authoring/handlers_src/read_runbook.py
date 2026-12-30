def handle(args, db):
    runbook_id = _text(args, "runbook_id")
    row = db.one("SELECT * FROM runbooks WHERE runbook_id = ?", [runbook_id])
    if row is None:
        raise ToolError("no runbook called " + repr(runbook_id) + "; search_runbooks lists them", category="not_found")
    return {"runbook_id": row["runbook_id"], "title": row["title"], "applies_to": row["applies_to"], "body": row["body"]}
