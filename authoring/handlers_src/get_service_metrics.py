def handle(args, db):
    service_id = _text(args, "service_id")
    svc = _service_row(db, service_id)
    if svc["kind"] == "external":
        raise ToolError(
            service_id + " is an external provider and has no metrics of ours; use get_provider_status",
            category="invalid_input",
        )
    return _metrics(_state(db), service_id)
