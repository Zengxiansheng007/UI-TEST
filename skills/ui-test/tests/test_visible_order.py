"""W035. Both native actors keep first-return comparison separate from write identity."""
from copy import deepcopy
import pytest

from ui_test_core.display_order import allowed, project_order


@pytest.fixture(params=[("midscene", "midscene"), ("explore-chrome", "codex")])
def sample(request):
    stage, actor = request.param
    stamp = "2025-01-01 00:00"
    def record(title):
        return [title, stamp, "Post", "Group"]
    baseline = [record(title) for title in ("B", "X", "Y", "X", "Q", "R", "S", "T", "U", "V")]
    returned = [record("A"), *deepcopy(baseline[:-1])]
    page = dict(page=1, size=10, filters=dict(title="", group="", type="", origin=""))
    facts = dict(before=baseline, after=returned, baseline=deepcopy(page), **page,
                 capture="first-return", interference=False, server=1735689600000)
    policy = dict(heading="title", columns=["Title", "Time", "Type", "Group"], match=[2,3],
                  page=1, size=10, filters={k:[""] for k in page["filters"]}, edit=False,
                  offset_minutes=0, tolerance_ms=60000, check_notice=False,
                  visible_order=dict(individual=False, peer="B"))
    step = dict(operation="read", actions=[], checks=["title"], required_for_next=["title"],
                result_checks=[dict(id="title", expected="A")], display_order=policy)
    result = dict(result_id="title", actual="A", expected="A", status="passed")
    check = dict(phase="after", kind="native", id="title", private=False, actor=actor,
                 actual="A", expected="A", passed=True)
    row = dict(checks=[check], native_readback=dict(verification_actor=actor, results=[result]),
               stage=stage, object_ref="A", stop=None, display_order=facts)
    return row, step


def project(sample):
    row, step = sample
    result = dict(status="passed", **deepcopy(row["native_readback"]))
    project_order(row, step, result)
    assert result["results"] == row["native_readback"]["results"]
    assert "page_result" not in result
    return result["order_comparison"]


def test_distinct_positions_of_same_visible_rows_are_preserved(sample):
    row, step = sample
    assert allowed(step, {"poc": True})
    comparison = project(sample)
    assert comparison["status"] == "passed"
    assert comparison["visible"]["groups"] == [dict(positions=[3,5], count=2)]
    assert "组内个体先后不可辨" in comparison["visible"]["limitation"]
    assert comparison["observed"] == row["display_order"]


@pytest.mark.parametrize("change,positions", [
    ("remove", [5, 6, 7, 8, 9, 10]), ("cross", [4, 5]), ("swap", [2, 4]), ("field", [3]),
])
def test_proven_difference_is_not_a_gap(sample, change, positions):
    rows = sample[0]["display_order"]["after"]
    if change == "remove":
        rows.pop(4)
    elif change == "cross":
        rows[3], rows[4] = rows[4], rows[3]
    elif change == "swap":
        rows[1], rows[3] = rows[3], rows[1]
    else:
        rows[2][3] = "Other"
    result = project(sample)
    assert result["status"] == "failed"
    assert result["visible"]["differences"] == positions


def test_edit_promotes_a_removes_old_position_and_shifts_b(sample):
    row, step = sample
    step["display_order"].update(edit=True)
    facts = row["display_order"]
    facts["before"].pop()
    old = ["Old", "2025-01-01 00:00", "Post", "Group"]
    facts["before"].insert(3, old)
    row["object_ref"] = "Old"
    facts["original_time"] = old[1]
    assert project(sample)["status"] == "passed"
    facts["after"][0][3] = "Changed"
    result = project(sample)
    assert result["status"] == "failed" and result["visible"]["differences"] == [1]


@pytest.mark.parametrize("change", ["no-baseline", "invalid-baseline", "interference", "individual", "partial"])
def test_gap_does_not_discard_other_checks(sample, change):
    row, step = sample
    facts = row["display_order"]
    if change == "no-baseline":
        del facts["before"]
    elif change == "invalid-baseline":
        facts["baseline"]["filters"]["group"] = "selected"
    elif change == "interference":
        facts.update(interference=True)
        facts["after"].pop()
    elif change == "individual":
        step["display_order"]["visible_order"]["individual"] = True
    else:
        facts["after"][4][3] = None
    result = project(sample)
    assert result["status"] == "blocked"
    assert result["assertions"]["相对行序"] is None
    for key in ("时间", "筛选条件", "页码和条数"):
        assert result["assertions"][key] is True


def test_reliable_ids_are_compared_and_cannot_be_silently_dropped(sample):
    row, step = sample
    step["display_order"]["visible_order"]["individual"] = True
    facts = row["display_order"]
    facts.update(before_ids=list("BXCYQRSTUV"), after_ids=list("ABXCYQRSTU"))
    result = project(sample)
    assert result["status"] == "passed" and not result["visible"]["groups"]
    facts["after_ids"][2], facts["after_ids"][4] = "Y", "X"
    assert project(sample)["visible"]["differences"] == [3, 5]
    facts["after_ids"][2], facts["after_ids"][4] = None, "Y"
    assert project(sample)["status"] == "blocked"


def test_later_query_and_auxiliary_only_cannot_prove_first_return(sample):
    row, step = sample
    row["display_order"]["capture"] = "after-query"
    result = project(sample)
    assert result["status"] == "blocked"
    assert all(value is None for value in result["assertions"].values())
    row["display_order"]["capture"] = "first-return"
    row["checks"] = []
    assert project(sample)["status"] == "blocked"


@pytest.mark.parametrize("edit", [False, True])
def test_plan_requires_the_read_immediately_after_the_same_write(tmp_path, sample, edit):
    from test_interactive import serial_items
    from ui_test_core.interactive_flow import authorized

    row, listing = sample
    plan, packets, scope = serial_items(tmp_path)
    executor = plan["executor"] = "chrome" if row["stage"] == "explore-chrome" else "midscene"
    if executor == "midscene":
        scope.pop("model_calls")
    poc = {k: packets[0]["scope"][k] for k in ("project_group", "product", "system", "environment")}
    scope["poc"] = dict(poc, source="confirmed-test-data")
    indexes = [0, 2, 4, 5] if edit else [0, 4, 5]
    plan["cases"] = [plan["cases"][i] for i in indexes]
    packets = [packets[i] for i in indexes]
    for packet in packets:
        packet["scope"]["poc"] = scope["poc"]
        packet["evidence_policy"] = dict(business_values="poc-original", credential_isolation=True,
                                         screenshot_on_ui_change=True)
    scope["writes"] = ["create-A", "edit-A"] if edit else ["create-A"]
    scope["write_targets"] = {k:scope["write_targets"][k] for k in scope["writes"]}
    plan["order"] = [c["steps"][0]["step_id"] for c in plan["cases"]]
    for case in plan["cases"]:
        step = case["steps"][0]
        step.setdefault("permission", dict(effect="read"))
        if step["actions"]:
            step.update(effect_guard=dict(state="Ready"))
            step["permission"].update(entry="https://example.invalid/", project="sample")
    listing["display_order"]["edit"] = edit

    def place_order(case):
        step = case["steps"][0]
        step.update(listing)
        req = dict(step_id=step["step_id"], action=step["intent"], operation="read",
                   expected_result=step["expected_result"], result_checks=[dict(
                       id="title", expected="A", area="list", target="First title")])
        step["result_checks"] = deepcopy(req["result_checks"])
        case["original_case"] = dict(version="1.3", source="approved.md", case_id=case["case_id"], steps=[req])

    place_order(plan["cases"][-2])
    assert authorized(plan, packets, scope, executor, plan["run_id"])
    place_order(plan["cases"][-1])
    with pytest.raises(ValueError, match="ORDER_SCOPE"):
        authorized(plan, packets, scope, executor, plan["run_id"])


def test_off_page_duplicate_cannot_prove_individual_order(sample):
    row, step = sample
    step["display_order"]["visible_order"]["individual"] = True
    facts = row["display_order"]
    facts["before"][9] = facts["before"][2].copy()
    facts["before"][3][0] = facts["after"][4][0] = "Distinct"
    assert project(sample)["status"] == "blocked"


def test_dependency_stop_keeps_actual_wrong_heading_and_differences(sample):
    row, step = sample
    row["stop"] = "E_INTERACTIVE_DEPENDENCY"
    row["checks"][0].update(actual="Wrong", passed=False)
    row["native_readback"]["results"][0].update(actual="Wrong", status="mismatch")
    row["display_order"]["after"][0][0] = "Wrong"
    comparison = project(sample)
    assert comparison["status"] == "failed"
    assert comparison["visible"]["differences"] == [1]


def test_initial_empty_list_is_distinct_from_no_baseline(sample):
    row, step = sample
    del step["display_order"]["visible_order"]["peer"]
    facts = row["display_order"]
    facts["before"].clear()
    del facts["after"][1:]
    assert project(sample)["status"] == "passed"
    del facts["before"]
    assert project(sample)["status"] == "blocked"


def test_creation_clock_split_queries():
    stamp, now = "2025-01-01 00:00:00", 1735689600000
    policy = dict(columns=["Name", "Time", "Type", "Source"], check_notice=True, heading="title",
                  tolerance_ms=60000, offset_minutes=0, edit=False, match=[2], size=10, page=1,
                  filters={"category": [""]}, local_clock=dict(queries=2, fields=dict(type=2, source=3)),
                  visible_order=dict(individual=False))
    before = [[name, stamp, "Post", "Local"] for name in ("X", "Y")]
    base = dict(filters={"category": ""}, page=1, size=10)
    facts = dict(**base, before=before, after=[["Top", stamp, "Post", "Local"], *before],
                 baseline=base, server=None, notice=True, capture="first-return", interference=False)
    check = dict(phase="after", id="title", kind="native", private=False, actor="midscene",
                 expected="Top", actual="Top", passed=True)
    native = dict(verification_actor="midscene", results=[dict(result_id="title", actual="Top")])
    row = dict(step_id="A12", stage="midscene", stop=None, object_ref="Top", checks=[check],
               display_order=facts, native_readback=native)
    request = dict(title="Top", steps=["A12", "A13", "A13-source"],
                   expected=dict(query_steps=["A13", "A13-source"]))
    source = dict(step_id="A11", write=dict(pending_readback=request), reconciliation={"object_id": "7"})
    hit = dict(title="Top", published=stamp, type="Post", source="Local")
    queries = [dict(step_id=key, title="Top", rows=[hit], ids=["7"], complete=True)
               for key in ("A13", "A13-source")]
    clock = dict(submit_ms=now-60000, return_ms=now+60000, identity=stamp)
    pending = dict(target=dict(effect="create"), source=source, clock=clock, queries=queries)

    def project(**changes):
        result = dict(status="passed", **native)
        project_order(row, dict(display_order=policy), result, dict(pending, **changes))
        return result

    assert project()["status"] == "passed"
    assert project()["order_comparison"]["local_clock"]["deltas_ms"] == [60000, 60000]
    assert project(clock=dict(clock, return_ms=now+60001))["status"] == "failed"
    for change in (queries[::-1], queries[:1], queries[1:]*2, queries[:1]*2):
        assert project(queries=change)["status"] == "blocked"
    for i in range(2):
        for delta in (dict(step_id="other"), dict(complete=False), dict(ids=["8"]),
                      dict(rows=[hit, hit]), dict(rows=[dict(hit, source="Other")])):
            broken = deepcopy(queries)
            broken[i].update(delta)
            assert project(queries=broken)["status"] == "blocked"
    for keys in (["A13-source", "A13"], ["A13-source"]*2, ["A13", "other"]):
        bad = deepcopy(source)
        bad["write"]["pending_readback"]["expected"]["query_steps"] = keys
        assert project(source=bad)["status"] == "blocked"
    # Declaring the same query twice does not supply the other planned observation.
    bad = deepcopy(source)
    bad["write"]["pending_readback"]["expected"]["query_steps"] = ["A13-source"]*2
    assert project(source=bad, queries=queries[1:]*2)["status"] == "blocked"
    missing_plan = deepcopy(source)
    del missing_plan["write"]["pending_readback"]["expected"]
    assert project(source=missing_plan)["status"] == "blocked"
    facts.update(server=now+60001)
    assert project()["status"] == "failed"


def test_edit_same_title_time_uses_stable_identity_in_both_lists(sample):
    row, step = sample
    step["display_order"]["edit"] = True
    facts = row["display_order"]
    old = ["Old", "2025-01-01 00:00", "Post", "Group"]
    new, peer = facts["after"][:2]
    facts.update(before=[old, peer, old], after=[new, peer, old], original_time=old[1],
                 before_ids=["1", "B", "2"], after_ids=["1", "B", "2"])
    row.update(object_ref="Old", step_id="First")
    receipt = dict(object_id="1", title="A", steps=["First", "Query"])
    pending = dict(target=dict(effect="edit"),
                   source=dict(write=dict(pending_readback=receipt)))

    def check():
        result = dict(status="passed", **deepcopy(row["native_readback"]))
        project_order(row, step, result, pending)
        return result["order_comparison"]

    result = check()
    assert result["status"] == "passed"
    assert result["visible"]["removed_position"] == 1
    assert project(sample)["status"] == "passed"
    receipt["object_id"] = "not-present"
    assert check()["status"] == "blocked"
    receipt["object_id"] = "1"
    facts.update(after=[new, old, peer], after_ids=["1", "2", "B"])
    assert check()["visible"]["differences"] == [2, 3]
    facts.update(after_ids=["2", "1", "B"])
    assert 1 in check()["visible"]["differences"]
    facts.update(before_ids=[None, "B", None], after_ids=[None, None, "B"])
    assert check()["status"] == "blocked"
