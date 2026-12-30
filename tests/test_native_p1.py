"""Offline native P1 tests. The stage, action receipt and raw values are synthetic."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import shutil

import pytest

ROOT = Path(__file__).resolve().parents[1]
URL = "https://example.invalid/filter"


def save(file, payload):
    file.parent.mkdir(exist_ok=True, parents=True)
    data = json.dumps(payload, sort_keys=True).encode()
    file.write_bytes(data)
    return hashlib.sha256(data).hexdigest()


def sample(project, stage, consumer, *, sibling="mismatch", technical=False, hinted=False):
    chrome = stage == "explore-chrome"
    actor = "codex" if chrome else "midscene"
    folder = project / "运行" / "batch"
    identity = dict(case_id="C", branch_id="main", attempt_ref="A", run_id="R")
    checks = [dict(id=name, area="Panel", target=name, expected=0) for name in ("Count", "Errors")]
    if hinted:
        checks[0]["read_hint"] = "Read the selected count"
    if technical:
        checks.append(dict(id="Trace", kind="technical", area="Panel", target="Trace", expected=0))
    source = dict(step_id="s", action="Read summary", operation="read",
                  expected_result="Verify summary", result_checks=checks)
    original = dict(version="1.3", case_id="C", source="C.md", steps=[source])
    target = dict(strategy="semantic", area="Panel", role="textbox", name="Summary")
    binding = dict(url=URL, pageId=2, targetId="page", timeOrigin=10)
    row = dict(**identity, browser_binding=binding, original_requirements=original, planned_steps=[source])
    batch = dict(stage=stage, execution_method=stage, run_id="R", cases=[row])
    step = dict(step_id="s", action=source["action"], operation="read", status="failed",
                expected_result=source["expected_result"], verification_actor=actor,
                observation_actor="chrome-devtools-mcp" if chrome else "midscene",
                image_missing_reason="No auxiliary image", results=[])
    if chrome:
        plan = dict(source, action="read", intent=source["action"], target=target, verify=dict(native=True))
        batch["plan_sha256"] = save(folder / "chrome-plan.json",
            dict(**identity, target_url=URL, original_case=original, steps=[plan]))
        step.update(dispatch_count=1, action_actor="chrome-devtools-mcp", action_tool="take_snapshot",
                    action_receipt_ref="receipt", native_trace=dict(pageId=2, action_receipt_ref="receipt"))
    else:
        plan = dict(source, target="Summary", phase="control")
        selected = dict(original_case=original, page_steps=[plan])
        digest = hashlib.sha256(json.dumps(selected, sort_keys=True).encode()).hexdigest()
        entry = f"版本/{digest[:32]}.json"
        save(project / entry, selected)
        row.update(node_id="n", binding=dict(node_id="n", source="selected-plan.json", entry=entry, sha256=digest))
        step.update(action_actor="none", action_tool="read", action_target="Summary")
    row["steps"] = [step]
    for check in checks:
        name = check["id"]
        if name == "Errors" and sibling == "missing" or name == "Trace" and technical == "missing":
            continue
        actual = int(name == "Errors" and sibling == "mismatch")
        assertion = dict(tool="take_snapshot" if chrome else "aiAssert", execution_ref="after", passed=actual == 0)
        fact = dict(id=name, value=actual, case_id="C", step_id="s", run_id="R", attempt_id="A",
                    branch_id="main", area="Panel", controls=1, label=name, ready=True,
                    strategy="explore-chrome" if chrome else "explore", verification_actor=actor, assertion=assertion)
        if "read_hint" in check:
            fact["read_hint_sha256"] = hashlib.sha256(check["read_hint"].encode()).hexdigest()
        evidence = dict(file=name+".json", sha256=save(project / (name+".json"), [fact]), pointer="/0/value")
        step["results"].append(dict(result_id=name, actual=actual, expected=0, assertion=assertion, ownership="label",
                                    verification_actor=actor, evidence=evidence, status="mismatch" if actual else "passed"))
    observations = folder / "observations.json"
    digest = save(observations, batch)
    (folder / (".chrome-projection.sha256" if chrome else ".midscene-projection.sha256")).write_text(digest)
    prior = dict(source, condition=URL, business_object="Summary")
    p0 = dict(id="C", steps=[prior], observations=str(observations), observations_sha256=digest, **identity)
    step = dict(prior, step_id="next", source_step_id="s", recoverable=True, phase="control", target="Summary")
    if consumer == "chrome":
        step["chrome"] = dict(action="read", verify=dict(native=True), risk_level="r0-read-only", target=target)
    draft = dict(id="P1", target_url=URL, status="complete", version="1", steps=[step])
    return dict(p0=p0, draft=draft, run_id="Review", branch_id="main", attempt_ref="one",
                approval_ref="offline", target_url=URL)


def run(project, consumer, request, root=ROOT):
    file = project / "request.json"
    digest = save(file, request)
    script = """
    const [executor,outputRoot,request,approvedSha256]=process.argv.slice(1);
    require('./skills/ui-test/scripts/p1_round.cjs').runP1Round({executor,outputRoot,request,approvedSha256})
      .then(x=>console.log(JSON.stringify(x))).catch(e=>{console.error(e);process.exitCode=1});
    """
    result = subprocess.run(["node", "-e", script, consumer, str(project), str(file), digest],
                            cwd=root, capture_output=True, encoding="utf8", timeout=120)
    assert result.returncode == 0, result.stderr
    return json.loads(result.stdout)


@pytest.mark.parametrize("source", ["midscene", "explore-chrome"])
@pytest.mark.parametrize("consumer", ["midscene", "chrome"])
def test_reuse_passed_sibling_only(tmp_path, source, consumer):
    request = sample(tmp_path, source, consumer)
    step = request["draft"]["steps"][0]
    request["draft"]["steps"] = [
        dict(step, step_id="count", result_checks=step["result_checks"][:1]),
        dict(step, step_id="failure"), dict(step, step_id="visual", evidence_required="color"),
        dict(step, step_id="process", evidence_required="error-free-process"),
        dict(step, step_id="changed", timepoint="before"), dict(step, step_id="other", business_object="other")]
    result = run(tmp_path, consumer, request)
    handoff = json.loads(Path(result["p1_handoff"]).read_bytes())
    passed, failure, visual, process, changed, other = handoff["entries"]
    assert passed["classification"] == "reference"
    assert passed["p0_ref"]["scope"]["source_status"] == "failed"
    assert passed["p0_ref"]["scope"]["native"]["results"][0]["actual"] == 0
    assert failure["reason"] == "observed-mismatch" and failure["unavailable"]
    assert visual["reason"] == "missing-required-visual-evidence"
    assert process["reason"].startswith("process-")
    assert changed["reason"] == other["reason"] == "native-scope-mismatch"
    assert all(e["execution"] == "not-executed" for e in handoff["entries"])
    assert list((tmp_path / "运行").iterdir()) == [tmp_path / "运行" / "batch"]
    assert not (tmp_path / "report").exists()


@pytest.mark.parametrize("hinted", [False, True])
def test_approved_chrome_plan_reads_only_missing_item(tmp_path, hinted):
    request = sample(tmp_path, "midscene", "chrome", sibling="missing", hinted=hinted)
    request["approved_step_ids"] = ["next"]
    result = run(tmp_path, "chrome", request)
    plan = json.loads(Path(result["chrome_plan"]).read_bytes())
    assert len(plan["steps"]) == 1
    assert [c["id"] for c in plan["steps"][0]["result_checks"]] == ["Errors"]
    assert plan["original_case"]["steps"][0]["result_checks"] == plan["steps"][0]["result_checks"]
    assert result["entries"][0]["prior_ref"]["scope"]["native"]["results"][0]["result_id"] == "Count"


def test_chrome_reopens_proven_midscene_hint_without_dispatch(tmp_path):
    request = sample(tmp_path, "midscene", "chrome", sibling="passed", hinted=True)
    for _ in range(2):
        result = run(tmp_path, "chrome", request)
        assert result["next_action"] == "review"
        path = Path(result["p1_handoff"])
        handoff = json.loads(path.read_bytes())
        assert handoff["draft"] == request["draft"]
        entry, = handoff["entries"]
        assert entry["classification"] == "reference" and entry["execution"] == "not-executed"
        assert entry["p0_ref"]["scope"]["native"]["results"][0]["result_id"] == "Count"
        assert not (path.parent / "chrome-plan.json").exists()
    assert list((tmp_path / "运行").iterdir()) == [tmp_path / "运行" / "batch"]
    assert not (tmp_path / "report").exists()


def test_new_chrome_points_share_one_choice_and_do_not_borrow_review(tmp_path):
    request = sample(tmp_path, "midscene", "chrome")
    request.update(collect_selection=True)
    step = request["draft"]["steps"][0]
    step.pop("source_step_id")
    request["draft"]["steps"] = [dict(step, step_id=k, action="Read "+k) for k in ("first", "second")]
    first = run(tmp_path, "chrome", request)
    assert first["next_action"] == "ask-user"
    assert [item["step_id"] for item in first["question"]["items"]] == ["first", "second"]
    assert run(tmp_path, "chrome", request)["question"] is None
    request["p1_answer"] = dict(source="user", ref="user-turn", text="Defer first and deny second",
                                question_ref=first["question"]["ref"], decisions={"first":"defer", "second":"deny"})
    done = run(tmp_path, "chrome", request)
    assert done["next_action"] == "review"
    h = json.loads(Path(done["p1_handoff"]).read_bytes())
    assert h["approval"]["question_count"] == 1
    assert h["approval"]["answers"] == {"first":"defer", "second":"deny"}
    assert run(tmp_path, "chrome", request)["p1_handoff"] == done["p1_handoff"]
    assert not (Path(done["p1_handoff"]).parent / "chrome-plan.json").exists()


def test_missing_fact_is_distinct_from_damaged_proof(tmp_path):
    request = sample(tmp_path, "midscene", "chrome", sibling="missing")
    (tmp_path / "Count.json").write_bytes(b"[]")
    step = request["draft"]["steps"][0]
    step["transient"] = True
    result = run(tmp_path, "chrome", request)
    h = json.loads(Path(result["p1_handoff"]).read_bytes())
    assert h["entries"][0]["reason"] == "instant-expired"
    assert h["entries"][0]["unavailable"]

def test_midscene_native_gap_requires_model_scope_even_for_read(tmp_path):
    request = sample(tmp_path, "explore-chrome", "midscene", sibling="missing")
    step = request["draft"]["steps"][0]
    step["permission"] = dict(project="Filter", entry=URL, module="Filter", account="anon", role="reader",
                              object="Summary", effect="read", delivery="local", recovery="stop", environment="test")
    script = """
    const [file, outputRoot]=process.argv.slice(1);
    const {draft,p0}=JSON.parse(require('node:fs').readFileSync(file));
    const instruction={source:'user',text:'Check summary',ref:'turn',decisions:{next:draft.steps[0].permission}};
    require('./skills/explore/scripts/p1_exploration.cjs').runP1Exploration(
      {p0,draft,runId:'scope',outputRoot,consent:{instruction,task_id:'scope'}})
      .then(x=>console.log(JSON.stringify(x))).catch(e=>{console.error(e);process.exitCode=1});
    """
    file = tmp_path / "request.json"
    save(file, request)
    result = subprocess.run(["node", "-e", script, str(file), str(tmp_path)], cwd=ROOT,
                            capture_output=True, encoding="utf8", timeout=120)
    assert result.returncode == 0, result.stderr
    handoff = json.loads(Path(json.loads(result.stdout)["p1_handoff"]).read_bytes())
    assert handoff["entries"][0]["selection"] == "unavailable"
    assert "model" in handoff["entries"][0]["missing"]
    assert not handoff["approval"]["step_ids"]

def test_expired_instant_keeps_original_and_never_plans_approved_read(tmp_path):
    request = sample(tmp_path, "midscene", "chrome", sibling="missing")
    request["approved_step_ids"] = ["next"]
    request["draft"]["steps"][0]["transient"] = True
    result = run(tmp_path, "chrome", request)
    h = json.loads(Path(result["p1_handoff"]).read_bytes())
    assert h["entries"][0]["reason"] == "instant-expired"
    assert h["entries"][0]["prior_ref"]["step_id"] == "s"
    assert not h["approval"]["step_ids"]

def rebind(request, **updates):
    path = Path(request["p0"]["observations"])
    archive = json.loads(path.read_bytes())
    archive["cases"][0]["steps"][0].update(updates)
    digest = save(path, archive)
    next(path.parent.glob(".*-projection.sha256")).write_text(digest)
    request["p0"]["observations_sha256"] = digest


def entry(project, consumer, request, root=ROOT):
    file = Path(run(project, consumer, request, root)["p1_handoff"])
    return json.loads(file.read_bytes())["entries"][0], file


def review(file, root=ROOT, **inputs):
    request = file.parent / "open.json"
    save(request, dict(p1_handoff=str(file), **inputs))
    script = root / "skills/ui-test/scripts/ui_test_suite.py"
    return subprocess.run([sys.executable, "-B", str(script), "--suite", str(script.parents[1]),
                           "p1-review", str(request)], cwd=root, capture_output=True, encoding="utf8", timeout=120)


ROUTES = [("midscene", "chrome"), ("explore-chrome", "midscene")]


@pytest.mark.parametrize("source,consumer", ROUTES)
@pytest.mark.parametrize("changes", [dict(observation_actor=None), dict(reference_only=True),
                                     dict(monitoring=dict(source="imported"))])
def test_source_eligibility(tmp_path, source, consumer, changes):
    request = sample(tmp_path, source, consumer, sibling="passed")
    rebind(request, **changes)
    item, _ = entry(tmp_path, consumer, request)
    assert item["classification"] != "reference" and item["unavailable"]


@pytest.mark.parametrize("source,consumer", ROUTES)
def test_review_reopens_draft_data(tmp_path, source, consumer):
    request = sample(tmp_path, source, consumer, sibling="passed")
    item, file = entry(tmp_path, consumer, request)
    assert item["classification"] == "reference"
    h = json.loads(file.read_bytes())
    h["draft"]["steps"][0]["data"] = {"filter": "other"}
    save(file, h)
    result = review(file)
    assert result.returncode and "Native P1 evidence changed" in result.stderr, result


@pytest.mark.parametrize("source,consumer", ROUTES)
@pytest.mark.parametrize("technical", ["missing", "present"])
def test_technical_is_separate(tmp_path, source, consumer, technical):
    request = sample(tmp_path, source, consumer, sibling="passed", technical=technical)
    item, _ = entry(tmp_path, consumer, request)
    assert item["classification"] == "reference"
    proof = item["p0_ref"]["scope"]["native"]
    check, = proof["technical"]
    assert check["id"] == "Trace" and not proof["missing"] and len(proof["results"]) == 2
    if technical == "missing":
        assert check["status"] == "unreadable" and check["reason"]
    else:
        assert check["status"] == "passed" and check["evidence"]["file"] == "Trace.json"


@pytest.mark.parametrize("source,consumer", ROUTES)
def test_interface_unknown_with_established_page(tmp_path, source, consumer):
    request = sample(tmp_path, source, consumer, sibling="passed")
    rebind(request, write_result=dict(acceptance="unknown"), write_state="write_succeeded_verified")
    item, file = entry(tmp_path, consumer, request)
    assert item["classification"] == "reference"
    assert item["p0_ref"]["scope"]["native"]["interface"] == "unknown"
    result = review(file)
    assert not result.returncode, result.stderr


@pytest.mark.parametrize("source,consumer", ROUTES)
def test_required_image_and_original_receipt(tmp_path, source, consumer):
    request = sample(tmp_path, source, consumer, sibling="passed")
    request["draft"]["steps"][0]["evidence_required"] = "original-page"
    picture = attach_image(request, source)
    item, file = entry(tmp_path, consumer, request)
    assert item["classification"] == "reference"
    assert item["p0_ref"]["scope"]["native"]["original_page"] == "verified"
    result = review(file)
    assert not result.returncode, result.stderr
    picture.write_bytes(b"modified")
    result = review(file)
    assert result.returncode and "Native P1 evidence changed" in result.stderr, result
    request["run_id"] = "Broken"
    item, _ = entry(tmp_path, consumer, request)
    assert item["reason"] == "missing-required-visual-evidence" and item["unavailable"]
    assert item["prior_ref"]["scope"]["native"]["original_page"] == "unverified"
    request["run_id"] = "Absent"
    rebind(request, images=[])
    item, _ = entry(tmp_path, consumer, request)
    assert item["prior_ref"]["scope"]["native"]["original_page"] == "missing" and item["unavailable"]


@pytest.mark.parametrize("source,consumer", ROUTES)
def test_relocated_producer(tmp_path, source, consumer):
    selected = tmp_path / "selected"
    main = selected / "skills/ui-test"
    producer = "explore-chrome" if consumer == "chrome" else "explore"
    remote = tmp_path / "elsewhere" / producer
    for name, target in (("ui-test", main), (producer, remote)):
        package = ROOT / "skills" / name
        shutil.copytree(package / "scripts", target / "scripts", ignore=shutil.ignore_patterns("__pycache__"))
        shutil.copyfile(package / "SKILL.md", target / "SKILL.md")
    (main / "references").mkdir()
    shutil.copyfile(ROOT / "skills/ui-test/references/capabilities.json", main / "references/capabilities.json")
    layout = {p.name: str(p) for p in (ROOT / "skills").iterdir() if (p / "SKILL.md").exists()}
    layout[producer] = str(remote)
    save(main / "references/suite-layout.json", layout)
    wrong = remote.parent / "ui-test/scripts/p1_native.py"
    wrong.parent.mkdir(parents=True)
    wrong.write_text("from pathlib import Path\nPath(__file__).with_suffix('.used').touch()\nraise SystemExit(1)")
    request = sample(tmp_path, source, consumer, sibling="passed")
    item, file = entry(tmp_path, consumer, request, selected)
    assert not wrong.with_suffix(".used").exists()
    assert item["classification"] == "reference"
    inputs = {}
    if consumer == "chrome":
        control = dict(selector="#value", label="Reference")
        point = dict(step_id="more", condition="open", action="Read value", business_object="#value",
                     expected_result="The label is Reference", chrome=dict(action="read", verify=dict(control=control)))
        inputs["points"] = [dict(id="check", question="Read value?", target_url=URL, step=point)]
    result = review(file, selected, **inputs)
    assert not result.returncode, result.stderr
    assert not wrong.with_suffix(".used").exists()


def summary_png(width, height, blank=False):
    """Synthetic RGB receipt fixture with two visible labels, no browser or image library."""
    import struct
    import zlib
    font = dict(C="74447", O="75557", U="55557", N="57775", T="72222", E="74747",
                R="65655", S="74717", **{"0": "75557", " ": "00000"})
    rows = [bytearray(b"\xff" * (width*3)) for _ in range(height)]
    if not blank and width >= 200 and height >= 110:
        for top, text in [(16, "COUNT 0"), (65, "ERRORS 0")]:
            for i, char in enumerate(text):
                for j, line in enumerate(font[char]):
                    for x in range(3):
                        if int(line) & (4 >> x):
                            index = (12 + i*22 + x*5) * 3
                            for row in rows[top+j*5:top+j*5+5]:
                                row[index:index+15] = bytes(15)

    def chunk(tag, payload):
        return struct.pack(">I", len(payload)) + tag + payload + struct.pack(">I", zlib.crc32(tag + payload))
    pixels = zlib.compress(b"".join(b"\0" + line for line in rows))
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", pixels) + chunk(b"IEND", b""))


def attach_image(request, source, size=(240, 120), blank=False, **overrides):
    folder = Path(request["p0"]["observations"]).parent
    picture = folder / "images/p.png"
    picture.parent.mkdir()
    picture.write_bytes(summary_png(*size, blank))
    image = dict(stage=source, step_id="s", case_id="C", run_id="R", branch_id="main", attempt_ref="A",
                 capture_id="a"*36, full_page=True, path="images/p.png", point="query", support="direct",
                 moment_ref="query" if source == "explore-chrome" else "query-0", object_ref="Summary",
                 width=size[0], height=size[1], document_extent=dict(width=size[0], height=size[1]),
                 captured_at="2026-12-23T10:00:00.000Z", completed_at="2026-12-23T10:00:00.100Z",
                 visual_review=dict(at="2026-12-23T10:00:01.000Z", context="Summary shows Count 0 and Errors 0"),
                 sha256=hashlib.sha256(picture.read_bytes()).hexdigest())
    image.update(overrides)
    save(picture.parent / (image["capture_id"]+".json"), image)
    image["onsite"] = dict(decision="verified", at="2026-12-23T10:00:01.500Z")
    rebind(request, images=[image], status="passed", image_missing_reason=None)
    return picture


@pytest.mark.parametrize("source,consumer", ROUTES)
@pytest.mark.parametrize("bad", [dict(size=(2,39)), dict(blank=True), dict(visual_review=True),
                                 dict(visual_review=dict(at="2026-12-23T10:00:01Z", context=" ")),
                                 dict(object_ref="Another summary"), dict(moment_ref="receipt"),
                                 dict(point="final", moment_ref="final"), dict(width=500)])
def test_unusable_page_keeps_independent_value(tmp_path, source, consumer, bad):
    request = sample(tmp_path, source, consumer, sibling="passed")
    attach_image(request, source, **bad)
    step = request["draft"]["steps"][0]
    request["draft"]["steps"].append(dict(step, step_id="visual", evidence_required="original-page"))
    item, file = entry(tmp_path, consumer, request)
    assert item["classification"] == "reference"
    visual = json.loads(file.read_bytes())["entries"][1]
    assert visual["classification"] == "insufficient-evidence" and visual["unavailable"]
    assert visual["prior_ref"]["scope"]["native"]["original_page"] == "unverified"


def accepted_page(project, consumer, interface):
    request = sample(project, "explore-chrome", consumer, sibling="passed")
    path = Path(request["p0"]["observations"])
    archive = json.loads(path.read_bytes())
    case = archive["cases"][0]
    plan = json.loads((path.parent/"chrome-plan.json").read_bytes())
    target = dict(strategy="semantic", area="Panel", role="button", name="Approve", row=["A-1"])
    response = dict(origin="https://example.invalid", method="POST", pathname="/approve",
                    object=dict(key="id", source="json", value="A-1"), business=dict(key="accepted", value=True))
    req = dict(step_id="s", operation="click", action="Approve A-1", expected_result="Approval confirmed",
               result_checks=[dict(id="Message", area="Panel", target="Message", expected="A-1 accepted"),
                              dict(id="State", area="Panel", target="State", expected="Approved", write_level="effective")])
    case["original_requirements"]["steps"] = [req]
    case["planned_steps"] = [req]
    plan["original_case"] = case["original_requirements"]
    plan["steps"] = [dict(req, action="click", intent=req["action"], target=target, risk_level="r2-ui-write-test",
                          verify=dict(native=True, write=dict(level="accepted", allow_receipt_only=False), response=response))]
    archive["plan_sha256"] = save(path.parent/"chrome-plan.json", plan)
    write = dict(object_id="A-1", level="accepted", acceptance="accepted", sent="unknown", delivered="unknown")
    receipt = (dict(status="unknown", reason="No attributed response") if interface == "unknown" else
               dict(status="insufficient", matches=0, events=[], **response))
    step = case["steps"][0]
    step.update(action=req["action"], operation="click", action_tool="click", status="passed",
                expected_result=req["expected_result"], object_id="A-1", write_result=write, interface_result=receipt,
                locator=dict(identity=dict(row=["A-1"])), timing=dict(dispatch_ms=10), results=[])
    step.pop("observation_actor")
    for check in req["result_checks"]:
        name, value = check["id"], check["expected"]
        assertion = dict(tool="take_snapshot", execution_ref="after", passed=True, role="status" if name=="Message" else "cell",
                         before="Pending", excerpt=value, action_receipt_ref="receipt", pageId=2)
        fact = dict(id=name, value=value, case_id="C", step_id="s", run_id="R", attempt_id="A", object_id="A-1",
                    branch_id="main", area="Panel", controls=1, label=name, ready=True, strategy="explore-chrome",
                    verification_actor="codex", assertion=assertion)
        evidence = dict(file=name+".json", sha256=save(project / (name+".json"), [fact]), pointer="/0/value")
        step["results"].append(dict(result_id=name, actual=value, expected=value, assertion=assertion, ownership="label",
                                    verification_actor="codex", evidence=evidence, status="passed"))
    import runpy
    publisher = runpy.run_path(str(ROOT/"skills/explore-chrome/scripts/publish.py"))
    assert publisher["semantic_plan"](plan["steps"][0])
    def require(condition):
        assert condition
    publisher["verify_native_effect"](plan["steps"][0], step, step, require)
    digest = save(path, archive)
    (path.parent/".chrome-projection.sha256").write_text(digest)
    prior = dict(req, condition=URL, object_id="A-1", business_object="Approve")
    request["p0"].update(steps=[prior], observations_sha256=digest)
    draft = dict(prior, step_id="next", source_step_id="s", result_checks=req["result_checks"][1:])
    if consumer == "chrome":
        draft["chrome"] = dict(action="click", target=target, verify=dict(native=True), risk_level="r0-read-only")
    else:
        draft.update(operation="aiTap", target="Approve", phase="test")
    request["draft"]["steps"] = [draft]
    return request


@pytest.mark.parametrize("consumer", ["chrome", "midscene"])
@pytest.mark.parametrize("interface", ["unknown", "insufficient"])
def test_accepted_chrome_page_with_unknown_network(tmp_path, consumer, interface):
    request = accepted_page(tmp_path, consumer, interface)
    item, file = entry(tmp_path, consumer, request)
    assert item["classification"] == "reference" and item["execution"] == "not-executed"
    proof = item["p0_ref"]["scope"]["native"]
    assert proof["interface"] == interface and proof["acceptance"] == "accepted"
    assert [r["result_id"] for r in proof["results"]] == ["State"]
    for _ in range(2):
        result = review(file)
        assert not result.returncode, result.stderr


@pytest.mark.parametrize("consumer", ["chrome", "midscene"])
def test_unknown_network_does_not_hide_broken_acceptance(tmp_path, consumer):
    request = accepted_page(tmp_path, consumer, "unknown")
    (tmp_path / "Message.json").write_bytes(b"[]")
    item, _ = entry(tmp_path, consumer, request)
    assert item["classification"] == "insufficient-evidence" and item["unavailable"]
    assert item["execution"] == "not-executed"


@pytest.mark.parametrize("source,consumer", ROUTES)
def test_broken_review_receipt_blocks_reopen(tmp_path, source, consumer):
    request = sample(tmp_path, source, consumer, sibling="passed")
    request["draft"]["steps"][0]["evidence_required"] = "original-page"
    picture = attach_image(request, source)
    item, file = entry(tmp_path, consumer, request)
    assert item["classification"] == "reference"
    assert not review(file).returncode
    receipt = picture.parent / ("a"*36 + ".json")
    original = json.loads(receipt.read_bytes())
    for changes in (dict(visual_review=True), dict(document_extent=dict(width=1000, height=999))):
        save(receipt, dict(original, **changes))
        refused = review(file)
        assert refused.returncode and "Native P1 evidence changed" in refused.stderr

@pytest.mark.parametrize("source,consumer", ROUTES)
def test_scrollbar_on_same_document_reuses_original_on_first_and_repeat_review(tmp_path, source, consumer):
    # Replay the actual two measurements persisted by savePage, not a guessed gutter width.
    request = sample(tmp_path, source, consumer, sibling="passed")
    request["draft"]["steps"][0]["evidence_required"] = "original-page"
    first = dict(width=1600, height=893, dpr=1, viewport=1600, viewportHeight=893, clientWidth=1600)
    last = dict(first, origin=71, width=1585, height=1050, clientWidth=1585)
    picture = attach_image(request, source, size=(1585, 1065), document_time_origin=71,
                           document_extent=first, document_extent_after=last)
    item, handoff = entry(tmp_path, consumer, request)
    assert item["classification"] == "reference" and item["execution"] == "not-executed"
    assert item["p0_ref"]["scope"]["native"]["original_page"] == "verified"
    for _ in range(2):
        result = review(handoff)
        assert not result.returncode, result.stderr
    receipt = picture.parent / ("a"*36 + ".json")
    original = json.loads(receipt.read_bytes())
    original.pop("document_time_origin")
    save(receipt, original)
    refused = review(handoff)
    assert refused.returncode and "Native P1 evidence changed" in refused.stderr
    assert not (tmp_path / "report").exists()
    assert list((tmp_path / "运行").iterdir()) == [tmp_path / "运行" / "batch"]
