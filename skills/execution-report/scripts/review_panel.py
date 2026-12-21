"""Project independently returned opinions. Only progress is outside the material digest."""
from html import escape, unescape
import re

from ui_test_core.strict_json import loads_strict
from ui_test_core.suite import selected_suite
from .business_review import digest, encoded, review_version

ROLES = {"business": "业务判定", "appearance": "报告格式"}
STATES = {"pending": "待校验", "unavailable": "不可用", "incomplete": "未完成",
          "checked": "已校验", "issues": "有问题"}
KIND = {"false_pass": "疑似误通过", "false_fail": "疑似误失败", "missing_evidence": "证据不足",
        "other": "其他差异", "agree": "一致"}
DECISION = {"defect": "确认缺陷", "unrelated": "维持原判", "confirm_pass": "裁定通过",
            "confirm_fail": "裁定失败", "defer": "暂缓", "request_evidence": "请求补证"}
OPEN = {None, "defer", "request_evidence"}
BLOCK = re.compile(r"<!--review:(top|end)-->.*?<!--/review:\1-->", re.S)
STAMP = re.compile(r'<!--decisions:[0-9a-f]{64}-->')
RECORD = re.compile(r'<pre id="review-record">([^<]*)</pre>')


def strip_progress(document):
    return BLOCK.sub("", document)


def journal(document):
    match = RECORD.search(document)
    return loads_strict(unescape(match[1])) if match else {"events": [], "history": []}


def bind_decisions(document, log):
    # User decisions change the material. Unavailable notices and receipts never do.
    text = STAMP.sub("", strip_progress(document))
    if log["history"]:
        stamp = digest(encoded(log["history"]))
        text = text.replace("</main>", f"<!--decisions:{stamp}--></main>", 1)
    return text


def disputes(receipt, material):
    if not receipt.get("comparison"):
        return []
    cases = {row["anchor"]: row for row in material["cases"]}
    steps = {row["anchor"]: row for row in material["steps"]}
    original = {row["anchor"]: row for row in receipt["original"]}
    members = []
    for kind in ("steps", "cases"):
        first = {item["anchor"]: item for item in receipt["initial"][kind]}
        for row in receipt["comparison"][kind]:
            ref = row["anchor"]
            delta = row["difference"]
            if delta == "agree":
                if first[ref]["verdict"] != "insufficient":
                    continue
                delta = "missing_evidence"
            owner = steps[ref]["owner"] if ref in steps else ref
            detail = cases[owner]
            issue = digest(encoded([detail, ref, delta, original[ref]]))[:24]
            # An aggregate and its only disputed step are one occurrence, not two votes.
            if ref == owner and any(m["owner"] == owner and m["difference"] == delta for m in members):
                continue
            anchor = ref if ref in steps else next((s for s in steps if steps[s]["owner"] == ref), ref)
            labels = dict(source="业务复判", impact=KIND[delta], recommendation=first[ref]["verdict"])
            members.append(dict(occurrence_id=issue, case_id=detail["case_id"], owner=owner, anchor=anchor,
                                ref=ref, difference=delta, labels=labels, original=original[ref],
                                basis=row["basis"], recommendation=first[ref]["basis"]))
    return members


def correction_constraints(cases, view):
    """A verdict correction cannot waive another failure, missing evidence or an unresolved side effect."""
    effective = (view or {}).get("effective", {})
    result = {}
    for i, case in enumerate(cases, 1):
        owner = f"case-{i}"
        failed = []
        blocked = case.get("attempt_progress") in {"interrupted", "not_started"}
        for j, step in enumerate(case["steps"], 1):
            if step.get("reference_only"):
                continue
            if step.get("status") == "failed":
                failed.append(f"{owner}-step-{j}")
            elif step.get("status") != "passed":
                blocked = True
            if (step.get("monitoring") or {}).get("verdict") == "insufficient":
                blocked = True
            if step.get("write_result") or step.get("write_state"):
                blocked |= selected_suite().load_package("review").write_outcome_unknown(step)
            for row in step.get("findings", []):
                blocked |= not (row["status"] == "note" or row["status"] == "pending"
                                and effective.get(row.get("occurrence_id"), {}).get("decision") == "unrelated")
        if failed and not blocked:
            result[owner] = failed
    return result


def project(version, summary, index, log):
    material = index["review_material"]
    active, members, initial = {}, {}, {}
    for event in log["events"]:
        result = event["result"]
        if result["version"] == version:
            active[event["role"]] = result
        if event["role"] == "business":
            for row in event.get("disputes", []):
                members[row["occurrence_id"]] = row
            if result["version"] == version and "initial" in result:
                initial = {r["anchor"]: r["verdict"] for k in ("cases", "steps") for r in result["initial"][k]}
    history = log["history"]
    effective = {key: answer for answer in history for key in answer["selected"]}
    original, pending = [], []
    if members:
        review = selected_suite().load_package("review")
        original = review.dispute_groups(summary["run_id"], members.values())
        for group in original:
            rows = [m for m in group["members"]
                    if effective.get(m["occurrence_id"], {}).get("decision") in OPEN]
            if rows:
                pending.append(dict(group, count=len(rows), members=rows, representative=rows[0],
                                    case_ids=list(dict.fromkeys(m["case_id"] for m in rows))))
    states = {role: active.get(role, {}).get("state", "pending") for role in ROLES}
    missing = [role for role, state in states.items() if state not in ("checked", "issues")
               or active[role].get("unseen")]
    totals = dict(cases=len(material["cases"]), steps=len(material["steps"]), images=sum(bool(i.get("href")) for i in index["images"]))
    quality = summary.get("page_quality", {})
    eligible, verified = {}, {}
    for case, detail in zip(summary["cases"], material["cases"], strict=True):
        owner = detail["anchor"]
        key = (detail["case_id"], detail.get("branch_id"))
        passed = case.get("final_passed", case["status"] == "passed")
        refs = [step["anchor"] for step in material["steps"] if step["owner"] == owner
                and step.get("recorded") is not False and not step.get("reference_only")]
        failures = summary.get("correctable_steps", {}).get(owner, [])
        corrected = {m["ref"] for m in members.values() if m["difference"] == "false_fail"
                     and effective.get(m["occurrence_id"], {}).get("decision") == "confirm_pass"}
        if failures and set(failures) <= corrected:
            passed = True
        for m in members.values():
            if m["owner"] != owner:
                continue
            decision = effective.get(m["occurrence_id"], {}).get("decision")
            if decision in OPEN or decision in {"defect", "confirm_fail"}:
                passed = False
        eligible[key] = eligible.get(key, True) and passed
        checked = initial.get(owner) == "passed" and bool(refs) and all(initial.get(ref) == "passed" for ref in refs)
        verified[key] = verified.get(key, True) and passed and checked
    qualified = all(state == "checked" for state in states.values()) and not pending and not quality.get("missing_cases")
    return dict(version=version, run_id=summary["run_id"], states=states, results=active, pending=missing,
                qualified=qualified, totals=totals, page_quality=quality,
                effective_passed=sum(eligible.values()), verified_passed=sum(verified.values()),
                groups=pending, original_groups=original, group_count=len(pending),
                occurrence_count=sum(g["count"] for g in pending), revision=len(history), history=history,
                effective=effective, source_sha256=digest(encoded([version, list(members)])))


def show(document, index, summary, log):
    text = bind_decisions(document, log)
    version = review_version(text, index, summary)
    state = project(version, summary, index, log)
    labels = []
    top = [f'<p>业务复判裁决 {len(log["history"])} 次</p>']
    for role, name in ROLES.items():
        result = state["results"].get(role, {})
        labels.append(name + STATES[state["states"][role]])
        keys = ("cases", "steps", "images") if role == "appearance" else ("cases", "steps")
        coverage = [f'{label} {result.get("coverage", {}).get(key, 0)}/{state["totals"][key]}'
                    for key, label in zip(keys, ("用例尝试", "步骤", "图片"))]
        notes = escape(result.get("reason", ""))
        if role == "appearance" and result.get("reviewed_repairs"):
            notes += f' · 历史补拍关联 {len(result["reviewed_repairs"])} · 被拒原图 {len(result.get("reviewed_rejected", []))}'
        if role == "appearance" and result.get("unseen"):
            notes += f' · 未查 {len(result["unseen"])} 项'
        if role == "business":
            notes += f' · 差异 {len(result.get("issues", []))} 项 · 缺证 {len(result.get("gaps", []))} 项'
        top.append(f'<p>{name} · {" · ".join(coverage)} {notes}</p>')
        if role == "appearance":
            for ref in dict.fromkeys(result.get("issues", []) + result.get("gaps", [])):
                anchor = ref.split("-image-")[0] if ref.startswith("case-") else "acceptance"
                top.append(f'<p><a href="#{anchor}">格式问题或未查 · {escape(ref)}</a></p>')
    badge = " · ".join(labels)
    conclusion = "双检合格" if state["qualified"] else "双检未完成" if state["pending"] else "双检未通过"
    top.append(f'<p>裁决后可计通过 {state["effective_passed"]} · 本版已核实通过 {state["verified_passed"]}'
               f' · 业务争议待审 {state["occurrence_count"]} 次 · '
               f'{conclusion} · '
               '<a href="#review-detail">完整意见与历次处理</a></p>')
    for group in state["original_groups"]:
        for member in group["members"]:
            decision = state["effective"].get(member["occurrence_id"], {}).get("decision")
            label = DECISION.get(decision, "待确认")
            original = member["original"]
            judgement = original.get("status", "未知")
            if "final_passed" in original:
                judgement = "通过" if original["final_passed"] else "未通过"
            judgement = {"passed": "通过", "failed": "失败"}.get(judgement, judgement)
            top.append(f'<p><a href="#{member["anchor"]}">{escape(member["case_id"])} · {group["impact"]}</a>'
                       f' · 原判 {escape(str(judgement))} · {label}'
                       f'<br>依据 {escape(member["basis"])} · 建议 {escape(group["recommendation"])}，{escape(member["recommendation"])}</p>')
    text = re.sub(r'<strong id="validation-status">[^<]*</strong>',
                  f'<strong id="validation-status">{badge}</strong>', text, count=1)
    marker = '</strong></header>'
    begin = text.index(marker, text.index('id="validation-status"')) + len(marker)
    text = text[:begin] + '<!--review:top-->' + "".join(top) + '<!--/review:top-->' + text[begin:]
    rows = []
    for answer, counts in zip(log["history"], log.get("statistics", []), strict=True):
        rows.append(f'<li>{DECISION[answer["decision"]]} · {escape(answer["basis"])} · '
                    f'{escape("、".join(answer["selected"]))} · 可计通过 {counts["before"]} → {counts["after"]}'
                    f' · 待确认 {counts["pending_before"]} → {counts["pending_after"]}</li>')
    end = (f'<!--review:end--><section id="review-detail"><h2>独立校验 · 完整意见</h2>'
           f'<p>本版 {version}</p><ol>{"".join(rows)}</ol>'
           '<details><summary>按版本查看逐项原判、独立判断、依据及用户答复</summary>'
           f'<pre id="review-record">{escape(encoded(log).decode())}</pre></details></section><!--/review:end-->')
    return text.replace("</main>", end + "</main>", 1), state
