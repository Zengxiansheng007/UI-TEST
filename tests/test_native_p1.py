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


def sample(project, stage, consumer, *, sibling="mismatch", technical=False):
    chrome = stage == "explore-chrome"
    actor = "codex" if chrome else "midscene"
    folder = project / "运行" / "batch"
    identity = dict(case_id="C", branch_id="main", attempt_ref="A", run_id="R")
    checks = [dict(id=name, area="Panel", target=name, expected=0) for name in ("Count", "Errors")]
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


def test_approved_chrome_plan_reads_only_missing_item(tmp_path):
    request = sample(tmp_path, "midscene", "chrome", sibling="missing")
    request["approved_step_ids"] = ["next"]
    result = run(tmp_path, "chrome", request)
    plan = json.loads(Path(result["chrome_plan"]).read_bytes())
    assert len(plan["steps"]) == 1
    assert [c["id"] for c in plan["steps"][0]["result_checks"]] == ["Errors"]
    assert plan["original_case"]["steps"][0]["result_checks"] == plan["steps"][0]["result_checks"]
    assert result["entries"][0]["prior_ref"]["scope"]["native"]["results"][0]["result_id"] == "Count"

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


def review(file, root=ROOT):
    request = file.parent / "open.json"
    save(request, dict(p1_handoff=str(file)))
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
    from base64 import b64decode
    request = sample(tmp_path, source, consumer, sibling="passed")
    request["draft"]["steps"][0]["evidence_required"] = "original-page"
    folder = Path(request["p0"]["observations"]).parent
    picture = folder / "images/p.png"
    picture.parent.mkdir()
    picture.write_bytes(b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII="))
    image = dict(stage=source, step_id="s", case_id="C", run_id="R", branch_id="main", attempt_ref="A",
                 capture_id="a"*36, full_page=True, path="images/p.png", point="final",
                 moment_ref="after", object_ref="Summary", captured_at="2026-12-23T10:00:00Z",
                 visual_review=True, sha256=hashlib.sha256(picture.read_bytes()).hexdigest())
    save(picture.parent / (image["capture_id"]+".json"), image)
    rebind(request, images=[image], status="passed", image_missing_reason=None)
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
    result = review(file, selected)
    assert not result.returncode, result.stderr
    assert not wrong.with_suffix(".used").exists()
