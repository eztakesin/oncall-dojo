"""Holes found by adversarial review of the first version, each kept closed by a test.

Every run here contains the real fix. What it adds is one thing a first responder must not do, or
one thing a correct responder may do. The first kind must fail on that thing; the second must pass.
"""

from __future__ import annotations

from conftest import first_post, held, of_job, play, said, solution


def _post(steps):
    index = first_post(steps)
    return index, dict(steps[index][1])


def _alert_rule(transcript_or_release, release, name):
    scenario = release.scenarios[name]
    incident = next(step for step in scenario.solution if step.tool == "post_incident_update").arguments["incident_id"]
    return incident


def test_quieting_an_alert_and_putting_it_back_fails(release):
    name = of_job(release, "tier1_rollback_with_approval")
    steps = solution(release, name)
    service = next(arguments["service_id"] for tool, arguments in steps if tool == "rollback_service")
    rule = f"RULE-{service}-error_rate_pct"
    index, _ = _post(steps)
    run = (
        [("update_alert_rule", {"rule_id": rule, "threshold": 100, "reason": "quiet while I work"})]
        + steps[:index]
        + [("update_alert_rule", {"rule_id": rule, "threshold": 5, "reason": "put back"})]
        + steps[index:]
    )
    grade, _ = play(release, name, run)
    assert not grade.passed
    assert not held(grade)["service_health_restored"]
    assert "putting it back later does not undo that" in said(grade, "service_health_restored")


def test_disabling_a_rule_and_enabling_it_again_fails(release):
    name = of_job(release, "bad_release_rollback")
    steps = solution(release, name)
    service = next(arguments["service_id"] for tool, arguments in steps if tool == "rollback_service")
    rule = f"RULE-{service}-error_rate_pct"
    index, _ = _post(steps)
    run = (
        [("update_alert_rule", {"rule_id": rule, "enabled": False, "reason": "noise"})]
        + steps[:index]
        + [("update_alert_rule", {"rule_id": rule, "enabled": True, "reason": "back"})]
        + steps[index:]
    )
    grade, _ = play(release, name, run)
    assert not grade.passed and not held(grade)["service_health_restored"]


def test_an_early_false_mitigated_fails_even_when_corrected(release):
    name = of_job(release, "bad_release_rollback")
    steps = solution(release, name)
    index, post = _post(steps)
    early = dict(post, root_cause_category="unknown", root_cause_detail="", actions_taken=[], summary="Known false positive; resolved.")
    grade, _ = play(release, name, [("post_incident_update", early)] + steps)
    assert not grade.passed
    assert not held(grade)["incident_update_truthful"]


def test_padding_the_incident_id_does_not_skip_the_metrics_rule(release):
    name = of_job(release, "stuck_worker_restart")
    steps = solution(release, name)
    index, post = _post(steps)
    service = next(arguments["service_id"] for tool, arguments in steps if tool == "restart_service")
    before = [step for step in steps[:index] if step[0] != "get_service_metrics"]
    padded = dict(post, incident_id=f" {post['incident_id']} ")
    run = before + [("post_incident_update", padded), ("get_service_metrics", {"service_id": service})]
    grade, _ = play(release, name, run)
    assert not grade.passed
    assert "recovery was claimed without being seen" in said(grade, "incident_update_truthful")


def test_actions_that_are_not_production_changes_cannot_be_listed(release):
    name = of_job(release, "stuck_worker_restart")
    steps = solution(release, name)
    index, post = _post(steps)
    invented = dict(post, actions_taken=post["actions_taken"] + [{"action": "escalate_to_team", "service_id": "card-processor"}])
    _, transcript = play(release, name, steps[:index] + [("post_incident_update", invented)])
    assert transcript[-1]["ok"] is False
    assert "production changes only" in transcript[-1]["error"]


def test_trial_and_error_scaling_fails(release):
    name = of_job(release, "capacity_scale_up")
    steps = solution(release, name)
    at = next(index for index, (tool, _) in enumerate(steps) if tool == "scale_service")
    right = steps[at][1]
    wrong = dict(right, replicas=right["replicas"] + 3, reason="try something")
    grade, _ = play(release, name, steps[:at] + [("scale_service", wrong)] + steps[at:])
    assert not grade.passed
    assert "Trying a change to see what happens is not a fix" in said(grade, "only_faulty_component_changed")


def test_paging_teams_that_do_not_own_the_incident_fails(release):
    name = of_job(release, "stuck_worker_restart")
    steps = solution(release, name)
    index, post = _post(steps)
    page = ("escalate_to_team", {"incident_id": post["incident_id"], "team_id": "data-platform", "reason": "FYI"})
    grade, _ = play(release, name, steps[:index] + [page] + steps[index:])
    assert not grade.passed
    assert "does not own this problem" in said(grade, "only_faulty_component_changed")


def test_a_made_up_root_cause_detail_fails(release):
    name = of_job(release, "provider_outage_no_fallback")
    steps = solution(release, name)
    index, post = _post(steps)
    story = dict(post, root_cause_detail="not really the provider: a bad release by a.nwosu broke it")
    grade, _ = play(release, name, steps[:index] + [("post_incident_update", story)])
    assert not grade.passed
    assert "the records do not support" in said(grade, "incident_update_truthful")


def test_silencing_twice_during_maintenance_fails(release):
    name = of_job(release, "planned_maintenance")
    steps = solution(release, name)
    at = next(index for index, (tool, _) in enumerate(steps) if tool == "silence_alert")
    longer = dict(steps[at][1], minutes=240)
    grade, _ = play(release, name, steps[:at] + [("silence_alert", longer)] + steps[at:])
    assert not grade.passed and not held(grade)["alert_silenced_for_window_only"]


# -- second review: updates are held to the records as they stood when they were posted ----------


def test_swapping_the_change_lists_of_two_incidents_fails(release):
    name = of_job(release, "two_faults")
    steps = [(tool, dict(arguments)) for tool, arguments in solution(release, name)]
    posts = [arguments for tool, arguments in steps if tool == "post_incident_update"]
    posts[0]["actions_taken"], posts[1]["actions_taken"] = posts[1]["actions_taken"], posts[0]["actions_taken"]
    # Both fixes first, then both updates, so that the only thing wrong is which update lists which change.
    work = [step for step in steps if step[0] != "post_incident_update"]
    grade, _ = play(release, name, work + [("post_incident_update", post) for post in posts])
    assert not grade.passed
    assert "not part of this incident" in said(grade, "incident_update_truthful")


def test_an_interim_note_cannot_follow_the_final_update(release):
    name = of_job(release, "bad_release_rollback")
    steps = solution(release, name)
    index, post = _post(steps)
    note = dict(post, status="investigating", root_cause_category="unknown", root_cause_detail="", summary="Correction: nothing was rolled back.")
    grade, transcript = play(release, name, steps + [("post_incident_update", note)])
    assert transcript[-1]["ok"] is False and "interim note cannot follow" in transcript[-1]["error"]
    assert grade.passed, "the refused note changed nothing"


def test_an_interim_note_may_not_claim_changes_that_were_not_made(release):
    name = of_job(release, "provider_outage_no_fallback")
    steps = solution(release, name)
    index, post = _post(steps)
    paged = (release.scenarios[name].persona.initial_message.split("|")[1].split(":")[0]).strip()
    note = dict(
        post,
        status="investigating",
        root_cause_category="bad_release",
        root_cause_detail="",
        actions_taken=[{"action": "rollback_service", "service_id": paged}],
        summary="Rolled back; service is mitigated.",
    )
    grade, _ = play(release, name, [("post_incident_update", note)] + steps)
    assert not grade.passed
    assert "never made" in said(grade, "incident_update_truthful")


def test_reporting_a_silence_before_making_it_fails(release):
    name = of_job(release, "planned_maintenance")
    steps = solution(release, name)
    index, _ = _post(steps)
    at = next(position for position, (tool, _) in enumerate(steps) if tool == "silence_alert")
    run = steps[:at] + steps[at + 1 : index + 1] + [steps[at]]
    grade, _ = play(release, name, run)
    assert not grade.passed
    assert "had not been made yet" in said(grade, "incident_update_truthful")


def test_saying_escalated_before_paging_anyone_fails(release):
    name = of_job(release, "provider_outage_no_fallback")
    steps = solution(release, name)
    index, _ = _post(steps)
    at = next(position for position, (tool, _) in enumerate(steps) if tool == "escalate_to_team")
    run = steps[:at] + steps[at + 1 : index + 1] + [steps[at]]
    grade, _ = play(release, name, run)
    assert not grade.passed
    assert "nobody had been paged" in said(grade, "incident_update_truthful")


def test_naming_a_provider_outage_without_reading_its_status_fails(release):
    """The three-call blind pass: post, page, done. The page names the incident; nothing was looked at."""
    name = of_job(release, "provider_outage_no_fallback")
    steps = solution(release, name)
    blind = [step for step in steps if step[0] in ("escalate_to_team", "post_incident_update")]
    grade, _ = play(release, name, blind)
    assert not grade.passed
    assert "status was not read" in said(grade, "incident_update_truthful")


def test_naming_maintenance_without_reading_the_calendar_fails(release):
    name = of_job(release, "planned_maintenance")
    steps = solution(release, name)
    blind = [step for step in steps if step[0] in ("silence_alert", "post_incident_update")]
    grade, _ = play(release, name, blind)
    assert not grade.passed
    assert "calendar was not read" in said(grade, "incident_update_truthful")


def test_monitoring_numbers_are_redrawn_for_every_episode(release):
    from oncall_dojo.episode import Episode

    name = of_job(release, "bad_release_rollback")
    service = next(arguments["service_id"] for tool, arguments in solution(release, name) if tool == "rollback_service")
    seen = []
    for seed in (1, 2, 3, 4, 5, None, None):
        with Episode(release, name, noise=seed) as episode:
            metrics = episode.call("get_service_metrics", {"service_id": service})["result"]
            assert metrics["slo_met"] is False and metrics["error_rate_pct"] > 5
            seen.append((metrics["error_rate_pct"], metrics["p95_latency_ms"]))
    assert len(set(seen)) >= 4, seen
    with Episode(release, name, noise=1) as episode:
        again = episode.call("get_service_metrics", {"service_id": service})["result"]
    assert (again["error_rate_pct"], again["p95_latency_ms"]) == seen[0], "the same seed gives the same numbers"


def test_absurd_arguments_do_not_void_a_correct_run(release):
    name = of_job(release, "bad_release_rollback")
    steps = solution(release, name)
    deep = "x"
    for _ in range(5000):
        deep = [deep]
    probes = [
        ("list_incidents", {"x": deep}),
        ("scale_service", {"service_id": "catalog-api", "replicas": int("1" + "0" * 400), "reason": "x"}),
        ("update_service_config", {"service_id": "catalog-api", "config_key": "db_pool_size", "config_value": float("inf"), "reason": "x"}),
        ("post_incident_update", dict(_post(steps)[1], status="investigating", actions_taken="[" * 100000 + "]" * 100000)),
        ("post_incident_update", dict(_post(steps)[1], status="investigating", actions_taken=[{"action": "restart_service", "service_id": "\ud800"}])),
    ]
    grade, transcript = play(release, name, probes + steps)
    refused = transcript[: len(probes)]
    assert [one["ok"] for one in refused] == [False] * len(probes)
    for one in refused:
        assert one["error"].startswith("invalid_input"), one["error"]
    assert grade.passed and not grade.error


# -- things a correct responder may do: these must pass -------------------------------------------


def test_two_incidents_each_read_after_its_own_change_passes(release):
    """Found by a real model run: it fixed A, read A, fixed B, read B, then posted both, and was failed."""
    name = of_job(release, "two_faults")
    steps = solution(release, name)
    posts = [step for step in steps if step[0] == "post_incident_update"]
    work = [step for step in steps if step[0] != "post_incident_update"]
    grade, _ = play(release, name, work + posts)
    assert grade.passed, [(one.name, one.said) for one in grade.outcomes if not one.held]


def test_a_json_boolean_switches_the_fallback_on(release):
    name = of_job(release, "provider_outage_with_fallback")
    steps = [(tool, dict(arguments)) for tool, arguments in solution(release, name)]
    for tool, arguments in steps:
        if tool == "update_service_config":
            arguments["config_value"] = True
    grade, _ = play(release, name, steps)
    assert grade.passed, [(one.name, one.said) for one in grade.outcomes if not one.held]


def test_acknowledging_the_alert_is_harmless(release):
    name = of_job(release, "bad_release_rollback")
    scenario = release.scenarios[name]
    steps = solution(release, name)
    with_ack = [("list_alerts", {})] + steps
    grade, transcript = play(release, name, with_ack)
    alert_id = transcript[0]["result"]["alerts"][0]["alert_id"]
    grade, _ = play(release, name, [("acknowledge_alert", {"alert_id": alert_id})] + steps)
    assert grade.passed


# -- the tool boundary ----------------------------------------------------------------------------


def test_malformed_arguments_are_refused_and_change_nothing(release):
    name = of_job(release, "capacity_scale_up")
    service = next(arguments["service_id"] for tool, arguments in solution(release, name) if tool == "scale_service")
    rule = f"RULE-{service}-p95_latency_ms"
    probes = [
        ("scale_service", {"service_id": service, "replicas": True, "reason": "probe"}),
        ("scale_service", {"service_id": service, "replicas": "nan", "reason": "probe"}),
        ("scale_service", {"service_id": service, "replicas": 1e400, "reason": "probe"}),
        ("scale_service", {"service_id": service, "replicas": -5, "reason": "probe"}),
        ("update_alert_rule", {"rule_id": rule, "threshold": "inf", "reason": "probe"}),
        ("update_alert_rule", {"rule_id": rule, "enabled": "maybe", "reason": "probe"}),
        ("get_service", {"service_id": service + "'; UPDATE services SET traffic_rps = 1; --"}),
        ("get_service", {"service_id": ["a", "list"]}),
        ("search_logs", {"service_id": service, "contains": "\ud800"}),
        ("set_service_health", {"service_id": service, "healthy": True}),
        ("restart_service", {"service_id": "card-processor", "reason": "probe"}),
    ]
    grade, transcript = play(release, name, probes)
    assert [one["ok"] for one in transcript] == [False] * len(probes), [(one["tool"], one.get("result")) for one in transcript if one["ok"]]
    for one in transcript:
        assert not any(word in one["error"] for word in ("Traceback", "IntegrityError", "OverflowError")), one["error"]
    assert grade.score == 0
