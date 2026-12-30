def handle(args, db):
    words = [word for word in _text(args, "query", required=False).lower().split() if len(word) > 2]
    found = []
    for row in db.query("SELECT * FROM runbooks ORDER BY runbook_id"):
        text = (row["title"] + " " + row["applies_to"] + " " + row["body"]).lower()
        score = sum(1 for word in words if word in text)
        if score or not words:
            found.append((score, row))
    found.sort(key=lambda pair: (-pair[0], pair[1]["runbook_id"]))
    return {
        "runbooks": [
            {"runbook_id": row["runbook_id"], "title": row["title"], "applies_to": row["applies_to"]}
            for _score, row in found
        ],
        "count": len(found),
    }
