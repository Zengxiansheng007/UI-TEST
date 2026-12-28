"""Evaluate only approved, versioned exploration requirements against sealed facts."""
from collections import defaultdict
from html import escape
import json

from ui_test_core.case_results import _COMPARATORS
from .process_check import process_check
from .write_effects import effect_details, write_effect

BUSINESS = dict(passed="通过", failed="失败", undetermined="未判定", not_started="未启动")
PROGRESS = dict(complete="到达计划终点", interrupted="中断", not_started="未启动")
KINDS = dict(business="业务必验", technical="指定技术检查", diagnostic="按需诊断")


def _check(spec, step, qualified, pointer):
    name = spec["id"]
    check = dict(id=name, kind=spec.get("kind", "business"), expected=spec["expected"],
                 source=spec.get("source"), compare=spec.get("compare", "equal"),
                 selector=spec.get("selector"), status="unreadable" if step else "not-run")
    if not step:
        return check
    from .business_step import authentication
    if authentication(step):
        return dict(check, expected="受控账号", reason="凭据不展示")
    rows = [r for r in step.get("results", []) if r["result_id"] == name]
    if len(rows) == 1:
        result = rows[0]
        if result["status"] in {"not-ready", "unreadable", "not-run"}:
            return dict(check, status=result["status"], reason=result.get("reason"))
        qualified = qualified and bool(result.get("evidence")) and result["status"] in {"passed", "mismatch"}
        check["evidence"] = result.get("evidence")
    elif name == "page_result" and "results" not in step:
        result = step.get("page_result") or {}
        qualified = qualified and result.get("status") in {"passed", "failed", "mismatch"}
        check["evidence"] = pointer + "/page_result"
    else:
        return check
    if spec.get("selector") and spec["selector"] != result.get("selector"):
        return dict(check, reason="对象不匹配或无法核实")
    actual, expected = result.get("actual"), spec["expected"]
    if not qualified or actual is None:
        return dict(check, reason="未取得可核实的原始断言")
    try:
        ok = type(actual) is type(expected) and _COMPARATORS[check["compare"]](actual, expected)
    except (TypeError, KeyError):
        return dict(check, reason="无法比较")
    return dict(check, actual=actual, status="passed" if ok else "mismatch")


def _order_anchor(case, sid, order, checks, native):
    # Only the executed plan identifies the heading. The original may contain unexecuted siblings.
    plans = [p for p in case.get("planned_steps", []) if p.get("step_id") == sid]
    if len(plans) != 1:
        return False
    headings = [c["id"] for c in plans[0].get("result_checks", []) if c.get("kind", "business") == "business"]
    if len(headings) != 1:
        return False
    key = headings[0]
    matches = [c for c in checks if c["id"] == key]
    return (key in native and order.get("heading", key) == key
            and plans[0].get("display_order", {}).get("heading", key) == key
            and len(matches) == 1 and matches[0]["kind"] == "business"
            and matches[0]["status"] in {"passed", "mismatch"})


def completed_login(case, step, req):
    """Use only control metadata. A login check never certifies a business assertion."""
    if (req.get("operation") != "login" or req is not case["original_requirements"]["steps"][0]
            or not case["steps"] or step is not case["steps"][0]
            or step.get("phase") != "preparation" or step.get("status") != "passed" or step.get("stop")
            or step.get("reference_only") or step.get("dispatch_count") != 3
            or (step.get("monitoring") or {}).get("source") != "standard"):
        return False
    plans = [p for p in case.get("planned_steps", []) if p["step_id"] == step["step_id"]]
    if (len(plans) != 1 or plans[0].get("operation") != "login" or "result_checks" in plans[0]
            or not plans[0].get("action") == req["action"] == step.get("action")):
        return False
    actor = "chrome-devtools-mcp"
    children = step.get("subactions") or []
    checks = step.get("checks") or []
    return (step.get("action_actor") == actor and step.get("target_actor") == "codex"
            and step.get("operation") == step.get("action_tool") == "click"
            and step.get("verification_actor") == "playwright" and (step.get("page_result") or {}).get("status") == "passed"
            and any(c.get("phase") == "after" for c in checks)
            and all(c.get("actor") == "playwright" and c.get("passed") is True for c in checks)
            and [a.get("operation") for a in children] == ["fill", "fill", "click"]
            and all(a.get("actor") == a.get("action_actor") == actor
                    and a.get("operation") == a.get("tool") == a.get("action_tool")
                    and a.get("dispatched") is True and a.get("dispatch_outcome") == "dispatched"
                    and a.get("sequence") == i and a.get("parent_step_id") == step["step_id"]
                    and a.get("action_receipt_ref") for i, a in enumerate(children, 1))
            and step.get("action_receipt_ref") == children[-1]["action_receipt_ref"])


def _attempt(case, batch, trusted, index, folder):
    stage, project = batch["stage"], folder.parent.parent
    original = case["original_requirements"]
    from observer.monitoring import required_steps
    by_id = {s["step_id"]: s.get("no_error_basis") for s in required_steps(original)}
    facts = {s["step_id"]: (i, s) for i, s in enumerate(case["steps"])}
    steps, gaps, technical = [], [], []
    from .page_proof import capture_gaps
    pictures = {s["step_id"]: capture_gaps(batch, case, s, folder, trusted) for s in case["steps"]}
    failed = False
    for req in original["steps"]:
        sid = req["step_id"]
        prior_gaps = len(gaps)
        step_failed = False
        i, step = facts.get(sid, (None, {}))
        pointer = f"observations.json#/cases/{index}/steps/{i}" if step else None
        read = req.get("operation") in {"read", "aiQuery"}
        actor = ("chrome-devtools-mcp" if stage == "explore-chrome" else
                 "playwright" if req.get("operation") in {"goto", "click"} else "midscene")
        verifier = step.get("verification_actor")
        source_ok = trusted and (step.get("monitoring") or {}).get("source", "standard") == "standard"
        same = step.get("operation") == req.get("operation") and step.get("action") == req["action"]
        receipt = step.get("action_receipt_ref")
        action = (step.get("action_actor") == actor and isinstance(receipt, str) and bool(receipt.strip())
                  and step.get("dispatch_outcome") != "not-dispatched")
        if req["operation"] == "aiQuery":
            action = step.get("observation_actor") == actor
        interactive = not read and ("source_record" in step or "interactive-start.json" in batch.get("source_files", {}))
        preparation = interactive and req["operation"] == "login"
        operation_gap = None
        if preparation:
            same = action = source_ok and completed_login(case, step, req)
        elif interactive:
            from ui_test_core.interactive_projection import verified_interaction
            interaction = source_ok and verified_interaction(batch, case, step, req, folder)
            same = bool(interaction)
            if same:
                operation_gap = interaction["gap"]
                actor = "chrome-devtools-mcp" if stage == "explore-chrome" else "midscene"
            read = same and step["dispatch_count"] == 0
            action = same and not read
        eligible = source_ok and same and not step.get("reference_only")
        qualified = bool(eligible and not interactive and verifier == "playwright" and
                         (action or stage == "midscene" and req["operation"] == "read"))
        native = set()
        if eligible and (step.get("observation_actor") == actor if read else action):
            from ui_test_core.native_results import qualified_ids
            native = qualified_ids(stage, case, step, req, project)
        checks = [_check(spec, step, qualified or spec["id"] in native, pointer)
                  for spec in req.get("result_checks", [])]
        if step and any(s.get("evidence_required") == "original-page" for s in (req, step)):
            from .page_proof import required_original
            if not source_ok or not required_original(step):
                gaps.append(sid + " · 缺少唯一必验整页")
        effect, unresolved = write_effect(step, req, checks, action) if eligible else (None, None)
        if effect and "expected_acceptance" in effect and effect["acceptance"] != effect["expected_acceptance"]:
            checks.append(dict(id="写入受理", kind="business", selector=None, source="同对象写入核实",
                               evidence=pointer + "/write_result", expected=effect["expected_acceptance"],
                               actual=effect["acceptance"], status="mismatch"))
        order = step.get("order_comparison")
        if order is not None:
            # First-return values are sealed by project_order, anchored to its sole heading.
            anchored = _order_anchor(case, sid, order, checks, native)
            for label, value in order["assertions"].items():
                check = dict(id="列表 · " + label, kind="business", expected=True, selector=None,
                             source="首次返回", evidence=pointer + "/order_comparison", status="unreadable")
                if anchored and type(value) is bool:
                    check.update(actual=value, status="passed" if value else "mismatch")
                checks.append(check)
        if unresolved:
            gaps.append(sid + " · " + unresolved)
        if operation_gap:
            gaps.append(sid + " · " + operation_gap)
        if not step or not same or not source_ok or (not read and not action):
            gaps.append(sid + " · 未核实原步骤")
        if (not any(c["kind"] == "business" for c in checks) and (read or req.get("expected_result"))
                and not (preparation and action and req.get("result_checks") == [])):
            gaps.append(sid + " · 原预期无对应断言")
        process = process_check(step, pointer, source_ok and same, by_id[sid])
        if process:
            checks.append(process)
        for row in checks:
            if row["kind"] == "diagnostic" or row["status"] == "passed":
                continue
            if row["kind"] == "technical":
                technical.append(sid + " / " + row["id"])
            elif row["status"] == "mismatch":
                step_failed = True
            else:
                gaps.append(sid + " / " + row["id"])
        # Keep this step's verdict alongside its checks, before folding attempts together.
        failed |= step_failed
        business = ("failed" if step_failed else "undetermined" if len(gaps) > prior_gaps else
                    "passed" if any(c["kind"] == "business" for c in checks) else None)
        steps.append(dict(step_id=sid, action=req["action"], operation=req.get("operation"), business=business,
                          **({"operation_gap": operation_gap} if operation_gap else {}),
                          **({"action_tool": step["action_tool"]} if interactive and not preparation and action else {}),
                          missing_auxiliary_images=(0 if any(s.get("evidence_required") == "original-page"
                                                             for s in (req, step)) else
                                                    pictures.get(sid, (0, 0))[0]),
                          **({"write_effect": effect} if effect else {}),
                          **({"order_comparison": order} if order is not None and eligible else {}),
                          disposition="referenced" if step.get("reference_only") else
                          "observed" if read and (qualified or native) else "executed" if action and not read else "not-run",
                          object_ref=step.get("object_id") or step.get("action_target") or
                          (step.get("locator") or {}).get("selector") or (step.get("guard_after") or {}).get("actual"),
                          moment=step.get("observed_at") or step.get("ended_at") or step.get("timing")
                          or (f"第 {i + 1} 步回读，未记录单步时间" if step else None),
                          monitoring={k: v.get("status") for k, v in (step.get("monitoring") or {}).items()
                                      if k in ("feedback", "technical")},
                          action_actor=None if read else step.get("action_actor"),
                          observation_actor=step.get("observation_actor"), verification_actor=verifier,
                          receipt=step.get("action_receipt_ref"), pointer=pointer,
                          checks=checks, reason=step.get("reason") or (case.get("reason") if not step else None)))
    if not gaps and not any(c["kind"] == "business" for row in steps for c in row["checks"]):
        gaps.append("原稿无可核验的业务断言")
    progress = case.get("attempt_progress", "interrupted")
    if not facts:
        progress = "not_started"
    elif progress == "complete" and original["steps"][-1]["step_id"] not in facts:
        progress = "interrupted"
    business = ("not_started" if progress == "not_started" else "failed" if failed else
                "undetermined" if gaps or progress != "complete" else "passed")
    missing = [sid for sid, (open_count, _) in pictures.items() if open_count]
    repaired = [sid for sid, (_, repaired_count) in pictures.items() if repaired_count]
    auxiliary = sum(s["missing_auxiliary_images"] for s in steps)
    return dict(version=original["version"], source=original["source"], progress=progress, business=business,
                review=dict(findings=[f["status"] for s in case["steps"] for f in s.get("findings", [])]),
                evidence=dict(gaps=gaps, technical=technical, missing_images=missing, repaired_images=repaired,
                              missing_auxiliary_images=auxiliary,
                              projection_verified=trusted), steps=steps)


def assess_batch(batch, folder):
    """Never trust derived fields in an imported observation or upgrade prior versions."""
    from .observations import projection_matches

    cases = [{k: v for k, v in case.items() if k != "assessment"} for case in batch["cases"]]
    versioned = [c for c in cases if (c.get("original_requirements") or {}).get("version") == "1.3"]
    if not versioned:
        return cases
    trusted = projection_matches(batch, folder)
    groups = defaultdict(list)
    for index, case in enumerate(cases):
        if (case.get("original_requirements") or {}).get("version") == "1.3":
            case["assessment"] = _attempt(case, batch, trusted, index, folder)
            groups[case["case_id"], case["branch_id"]].append(case)
    for attempts in groups.values():
        businesses = {a["assessment"]["business"] for a in attempts}
        progress = {a["assessment"]["progress"] for a in attempts}
        result = next(v for v in ("failed", "passed", "undetermined", "not_started") if v in businesses)
        state = next(v for v in ("complete", "interrupted", "not_started") if v in progress)
        for case in attempts:
            case.update(progress=state, final_passed=result == "passed")
            case["assessment"]["case_business"] = result
    return cases


def _aligned_observation(step, spec, check):
    """A row may inherit the step identity and the planned result level, never contradict them."""
    from ui_test_core.case_results import same_value
    evidence = check.get("evidence")
    if isinstance(evidence, str):
        if not evidence.strip():
            return False
    elif not isinstance(evidence, dict) or any(
            not isinstance(evidence.get(k), str) or not evidence[k].strip() for k in ("file", "sha256", "pointer")):
        return False
    rows = [r for r in step.get("results", []) if r["result_id"] == spec.get("id")]
    if not rows and spec.get("id") == "page_result" and "results" not in step:
        rows = [step.get("page_result") or {}]
    if len(rows) != 1:
        return False
    row = rows[0]
    bindings = dict(step_id=step["step_id"], object_id=step.get("object_id") or step.get("object_ref"),
                    object_ref=step.get("object_ref") or step.get("object_id"),
                    write_level=spec.get("write_level"), expected=spec.get("expected"),
                    verification_actor=step.get("verification_actor"), action_receipt_ref=step.get("action_receipt_ref"))
    return all(k not in row or same_value(row[k], v) for k, v in bindings.items())


def _countercheck(step, req, conclusion, answer):
    # Both comparisons must already be verified against this very action.
    # The user selects evidence, never supplies a replacement business value.
    from ui_test_core.case_results import same_value
    proof = answer["counterevidence"]
    original = {s["id"]: s for s in req.get("result_checks", [])}
    facts = {c["id"]: c for c in conclusion["checks"]}
    required = facts.get(proof["required_id"], {})
    observed = facts.get(proof["observed_id"], {})
    left = original.get(proof["required_id"], {})
    right = original.get(proof["observed_id"], {})
    keys = ("target", "label", "selector", "area", "role", "row", "dialog", "attribute",
            "expected", "compare", "write_level", "wait", "require_change")
    if (required.get("kind") != "business" or required.get("status") != "passed"
            or observed.get("kind") != "diagnostic" or observed.get("status") != "mismatch"
            or not _aligned_observation(step, left, required) or not _aligned_observation(step, right, observed)
            or observed["evidence"] == required["evidence"]
            or not (step.get("object_id") or step.get("object_ref"))
            or not (left.get("selector") or left.get("area") and (left.get("target") or left.get("label")))
            or not all(same_value(left.get(k), right.get(k)) for k in keys)):
        raise ValueError("E_REVIEW_COUNTEREVIDENCE")
    if isinstance(required["evidence"], str) and isinstance(observed["evidence"], str) and (
            required["evidence"].strip() == observed["evidence"].strip()):
        raise ValueError("E_REVIEW_COUNTEREVIDENCE")
    return dict(proof, evidence=observed["evidence"], actual=observed["actual"], reply_id=answer["reply_id"],
                write_level=left.get("write_level"))


def apply_counterevidence(cases, effective):
    """Replay scoped adverse evidence only on fresh, independently assessed display rows."""
    unresolved = {k for k, answer in effective.items() if answer["decision"] == "confirm_fail"}
    if not unresolved:
        return
    affected = set()
    for case in cases:
        row = case["assessment"]
        original = {s["step_id"]: s for s in case["original_requirements"]["steps"]}
        conclusions = {s["step_id"]: s for s in row["steps"]}
        for step in case["steps"]:
            ids = {f.get("occurrence_id") for f in step.get("findings", [])} & unresolved
            for key in sorted(ids):
                sid = step["step_id"]
                if sid not in original or sid not in conclusions:
                    raise ValueError("E_REVIEW_COUNTEREVIDENCE")
                current = conclusions[sid]
                proof = _countercheck(step, original[sid], current, effective[key])
                current.setdefault("counterevidence", []).append(dict(proof, occurrence_id=key))
                level = proof["write_level"]
                if level in ("effective", "sent", "delivered") and "write_effect" in current:
                    current.setdefault("original_write_effect", current["write_effect"].copy())
                    current["write_effect"][level] = "mismatch"
                for item in (current, row):
                    item.setdefault("original_business", item["business"])
                    item["business"] = "failed"
                affected.add((case["case_id"], case["branch_id"]))
                unresolved.remove(key)
    if unresolved:
        raise ValueError("E_REVIEW_COUNTEREVIDENCE")
    for case in cases:
        if (case["case_id"], case["branch_id"]) in affected:
            row = case["assessment"]
            row.update(original_case_business=row["case_business"], case_business="failed")
            case["final_passed"] = False


def review_details(cases, view):
    """Attach effective decisions only to their matching occurrence, retaining first judgments."""
    apply_counterevidence(cases, view["effective"])
    for case in cases:
        if "assessment" not in case:
            continue
        review = case["assessment"]["review"]
        occurrences = {f["occurrence_id"] for s in case["steps"] for f in s.get("findings", [])
                       if f.get("occurrence_id")}
        pending = [sum(m["occurrence_id"] in occurrences for m in g["members"]) for g in view["groups"]]
        if "total" in view["summary"]:
            review["pending_group_ids"] = [group["group_id"] for group, count in zip(view["groups"], pending) if count]
        review.update(revision=view["revision"], pending_groups=sum(bool(n) for n in pending),
                      pending_occurrences=sum(pending),
                      decisions={k: v["decision"] for k, v in view["effective"].items() if k in occurrences})


def assessment_summary(cases):
    rows = {(c["case_id"], c["branch_id"]): c for c in cases if "assessment" in c}
    if not rows:
        return None
    details = [c["assessment"] for c in cases if "assessment" in c]
    from ui_test_core.suite import selected_suite
    review = selected_suite().load_package("review")
    risks = {(c["case_id"], c["branch_id"]) for c in cases if "assessment" in c
             and any(review.write_outcome_unknown(s) for s in c["steps"])}
    groups = {g for r in details for g in r["review"].get("pending_group_ids", [])}
    defects = {k for r in details for k, v in r["review"].get("decisions", {}).items() if v == "defect"}
    return dict(total=len(rows), unknown_writes=len(risks), confirmed_defects=len(defects),
                pending_groups=len(groups),
                missing_auxiliary_images=sum(r["evidence"]["missing_auxiliary_images"] for r in details),
                completed=sum(c["progress"] == "complete" for c in rows.values()),
                business_gaps=sum(len(r["evidence"]["gaps"]) for r in details),
                technical_gaps=sum(len(r["evidence"]["technical"]) for r in details),
                pending_occurrences=sum(r["review"].get("pending_occurrences", 0) for r in details),
                interrupted=sum(c["progress"] == "interrupted" for c in rows.values()),
                **{key: sum(c["assessment"]["case_business"] == key for c in rows.values()) for key in BUSINESS})


def _label(value):
    return escape(value if isinstance(value, str) else json.dumps(value, ensure_ascii=False))


def check_text(check):
    actual = _label(check["actual"]) if "actual" in check else "未取得读值"
    verdict = {"passed": "符合", "mismatch": "不符", "not-ready": "未判定 · 缺口为尚未就绪",
               "unreadable": "未判定 · 缺口为缺少可核实读值", "not-run": "未执行 · 缺口为未核验"}
    return f'预期 {_label(check["expected"])} · 实际 {actual} · {verdict[check["status"]]}'


def visible_order_rows(order):
    detail = order["visible"]
    facts = order.get("observed") or {}
    parts = []
    first = facts.get("capture") == "first-return"
    for key, label, meta in [("before", "操作前基准", facts.get("baseline") or {}),
                             ("after", "首次返回" if first else "后续或时点不明，不能代替首返", facts)]:
        page = {k: meta.get(k) for k in ("filters", "page", "size")}
        parts.append(f"<dt>{label}</dt><dd>{_label(page)}")
        headings = ["位置", *detail["columns"], "可靠标识"]
        parts.append("<table><thead><tr>" + "".join(f"<th>{_label(h)}</th>" for h in headings)
                     + "</tr></thead><tbody>")
        ids = facts.get(key + "_ids") or []
        for i, cells in enumerate(facts.get(key, [])):
            values = [i + 1, *cells, ids[i] if i < len(ids) else None]
            parts.append("<tr>" + "".join(f"<td>{_label(v) if v is not None else '未记录'}</td>"
                                         for v in values) + "</tr>")
        parts.append("</tbody></table></dd>")
    for key, label in [("removed_position", "原行位置"), ("off_page", "正常翻出首页的原位置"),
                       ("differences", "差异位置"), ("unresolved", "未判定位置"), ("limitation", "比较限制")]:
        if detail.get(key):
            parts.append(f"<dt>{label}</dt><dd>{_label(detail[key])}</dd>")
    for group in detail.get("groups", []):
        parts.append(f'<dt>同显位置</dt><dd>预期 {_label(group["positions"])}，共 {_label(group["count"])} 次</dd>')
    return parts


def business_checks(step):
    rows = [f'<dt>业务必验 · {_label(check["id"])}</dt><dd>{check_text(check)}</dd>'
            for check in step["checks"] if check["kind"] == "business"]
    if not rows and step.get("business") == "undetermined":
        rows.append("<dt>业务缺口</dt><dd>原预期无对应业务断言 · 未判定</dd>")
    if step.get("operation_gap"):
        rows.append(f'<dt>操作缺口</dt><dd>{_label(step["operation_gap"])}</dd>')
    if order := step.get("order_comparison"):
        if "visible" in order:
            rows.extend(visible_order_rows(order))
            rows.append(f'<dt>列表原值</dt><dd><details><summary>查看记录</summary>{_label(order.get("observed"))}</details></dd>')
        else:
            rows.append(f'<dt>首次返回 · 列表原值</dt><dd>{_label(order.get("observed"))}</dd>')
        if "local_clock" in order:
            rows.append(f'<dt>本机时钟</dt><dd>{_label(order["local_clock"])}</dd>')
    for proof in step.get("counterevidence", []):
        rows.append(f'<dt>可靠反证 · {_label(proof["required_id"])} · 初判通过，改判失败</dt>'
                    f'<dd>{_label(proof["observed_id"])} · 实际 {_label(proof["actual"])} · '
                    f'依据 {_label(proof["evidence"])} · 答复 {_label(proof["reply_id"])}</dd>')
    if recheck := (step.get("write_effect") or {}).get("recheck"):
        rows.append(f'<dt>只读核实</dt><dd>{_label(recheck.get("actual", recheck.get("reason")))}</dd>')
    for check in step["checks"]:
        if check["kind"] == "business" and check.get("reason"):
            rows.append(f'<dt>缺口 · {_label(check["id"])}</dt><dd>{_label(check["reason"])}</dd>')
    return "".join(rows) + effect_details(step)


def check_details(step, source):
    who = step["action_actor"] or step["observation_actor"] or "无"
    what = {"observed": "只读观察", "executed": "执行", "not-run": "未执行",
            "referenced": "仅引用"}[step["disposition"]]
    parts = [f'<dt>{what}</dt><dd>{_label(who)} · 断言者 {_label(step["verification_actor"] or "无")}'
             f' · 对象 {_label(step["object_ref"] or "未记录")} · 时点 {_label(step["moment"] or "未记录")}'
             f' · {_label(step["reason"] or step["pointer"] or "无记录")}</dd>']
    if step.get("action_tool"):
        parts.append(f'<dt>业务操作与实际工具</dt><dd>{_label(step["operation"])} · {_label(step["action_tool"])}</dd>')
    number = 0
    for check in step["checks"]:
        ref = check.get("evidence") or check.get("reason") or "缺少观察"
        if check["kind"] == "business":
            number += 1
            title, outcome = f"第 {number} 项业务依据", ""
        else:
            kind = KINDS[check["kind"]]
            if check["kind"] == "technical" and check["status"] != "passed":
                kind += "未满足"
            title = f'{kind} {_label(step["step_id"])} / {_label(check["id"])}'
            outcome = check_text(check) + "<br>"
        parts.append(f'<dt>{title}</dt><dd>{outcome}对象 {_label(check["selector"] or step["action"])}'
                     f' · 依据 {_label(check["source"] or source)} · 观察来源 {_label(ref)}</dd>')
    return "".join(parts)


def assessment_html(row, *, include_steps=True):
    """Catalog entries include the facts. A stage report shows them beside their own pictures."""
    evidence = row["evidence"]
    parts = [f'<p>原稿 {_label(row["source"])} · v1.3 · 执行进度 · {PROGRESS[row["progress"]]}'
             f' · 业务结果 · {BUSINESS[row["business"]]} · 整例 · {BUSINESS[row["case_business"]]}</p>',
             f'<p>异常与人工复核 · 原始发现 {len(row["review"]["findings"])} 次 · 证据质量 · '
             f'业务缺口 {len(evidence["gaps"])} 项 · 指定技术检查未满足 {len(evidence["technical"])} 项'
             f' · 原件标注缺图 {len(set(evidence["missing_images"]) | set(evidence.get("repaired_images", [])))} 步'
             f' · 原地补拍已核 {len(evidence.get("repaired_images", []))} 步 · 当前仍缺 {len(evidence["missing_images"])} 步 · 待审 {row["review"].get("pending_occurrences", "未核")} 次</p>']
    for gap in evidence["gaps"]:
        if gap.endswith(" · 缺少唯一必验整页"):
            parts.append(f'<p>{_label(gap)}</p>')
    if include_steps:
        for step in row["steps"]:
            parts.append(f'<b>{_label(step["step_id"])} · {_label(step["action"])}</b>'
                         f'<dl>{business_checks(step)}</dl><details><summary>执行、回读与监测详情</summary>'
                         f'<dl>{check_details(step, row["source"])}</dl></details>')
    return "".join(parts)
