def ready(world):
    state = world.state()
    open_now = {row["incident_id"] for row in state.get("incidents", []) if row["incident_state"] == "open"}
    for incident_id in ['INC-2226', 'INC-2626']:
        if incident_id not in open_now:
            return incident_id + " is not open"
    return None
