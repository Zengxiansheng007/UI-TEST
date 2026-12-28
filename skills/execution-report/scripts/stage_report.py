"""Publish one offline document from the cases already recorded for a stage."""
import html
import json
import os
import re
from pathlib import Path
from tempfile import NamedTemporaryFile

from .daily_images import DailyImages
from .page_proof import classified_images, direct_picture, onsite_history, page_proof, picture_state
from .image_viewer import install_image_viewer, local_io_path, render_image_evidence


def atomic_text(path, value):
    path = local_io_path(path)
    with NamedTemporaryFile(dir=path.parent, prefix=".stage-", delete=False) as stream:
        temporary = Path(stream.name)
    try:
        temporary.write_bytes(value.encode("utf8"))
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


def escaped(value):
    return html.escape(str(value), quote=True)


STATE_LABELS = {"failed": "失败", "blocked": "阻塞", "skipped": "跳过", "unknown": "结果未知",
                "not_executed": "未执行", "not-executed": "未执行", "error": "错误"}


def status_label(status):
    return f"{status} · {STATE_LABELS[status]}" if status in STATE_LABELS else str(status)


def recorded_action(step):
    return step.get("recorded", True) and step.get("status") not in {"not-executed", "not_executed", "skipped"}


def check_image_identity(stage, case, step):
    """Optional legacy metadata must agree with the enclosing, stage-verified record."""
    owner = {field: case.get(field) for field in ("run_id", "case_id", "branch_id", "attempt_ref", "node_id", "session_id")}
    owner.update(stage=stage, step_id=step.get("step_id"))
    from .revisit_evidence import Revisit
    for image in step_images(step):
        if ("revisit_of" in image or "revisit" in image) and not isinstance(image, Revisit):
            raise ValueError("E_REVISIT_UNVERIFIED")
        if any(field in image and image[field] != expected for field, expected in owner.items()):
            raise ValueError("E_STAGE_IMAGE_IDENTITY")
        if not recorded_action(step):
            raise ValueError("E_STAGE_UNEXECUTED_IMAGE")


def step_images(step):
    return step.get("images", []) or ([step["ui_evidence"]] if step.get("ui_evidence") else [])


def without_inline_pixels(value):
    """Keep the archived originals intact even when a legacy metadata copy includes pixels."""
    if isinstance(value, dict):
        return {k: without_inline_pixels(v) for k, v in value.items() if k != "data_uri"}
    if isinstance(value, list):
        return [without_inline_pixels(v) for v in value]
    return value


def case_pictures(stage, case, anchor, images):
    """Select only inside this case attempt. Missing semantic fields keep legacy references independent."""
    from .business_step import authentication
    rows, winners = {}, {}
    for position, step in enumerate(case["steps"], 1):
        check_image_identity(stage, case, step)
        entries = rows[position] = []
        # 登录和恢复步骤的画面不得复制到日常版、打包版或复核索引。
        # 登录后的业务读值和图片由独立业务步骤提供，原件保持不变。
        if stage in {"midscene", "explore-chrome"} and authentication(step):
            continue
        for number, image in enumerate(classified_images(step_images(step)), 1):
            if image.get("locator_only"):
                continue  # Raw locator originals stay local to the verified run, outside the report.
            if image.get("point") in {"pre_submit", "notice", "receipt", "final", "query", "author",
                                      "failure", "blocked", "unknown", "timeout"}:
                image = {**image, "role": "key"}  # Bound to this capture, independent of the verdict recorded later.
            if (image.get("path") or image.get("data_uri")) and not re.fullmatch(
                    r"(?:sha256:)?[0-9a-fA-F]{64}", str(image.get("sha256", ""))):
                raise ValueError("E_STAGE_IMAGE_DIGEST_REQUIRED")
            ref = f"{anchor}-step-{position}-image-{number}"
            caption = image.get("caption") or step.get("action") or step.get("step_id") or "截图"
            group = (image.get("object_ref"), image.get("point"), image.get("moment_ref", position),
                     picture_state(image))
            if ("moment_ref" in image and not isinstance(group[2], str)
                    or not all(isinstance(field, str) and field.strip() for field in (group[0], group[1], group[3]))):
                group = ref
            elif not image.get("state_ref"):
                # A recycled moment name and caption cannot link distinct actions.
                group = (position, *group)
            if image.get("captured_at"):
                kind = "整页" if image.get("full_page") else "辅助视口"
                if image.get("revealed"):
                    kind += "（滚动后）"
                caption = f'{caption} · {kind} · {image["captured_at"]}'
            resolved = images.resolve(case, step, image, ref)
            # Bind the enclosing identity even if the raw image carried no metadata.
            owner = {key: case[key] for key in ("case_id", "branch_id", "attempt_ref", "run_id",
                                                "node_id", "session_id") if key in case}
            view = {**without_inline_pixels(image), **owner, "step_id": step.get("step_id"),
                    "path": resolved[0] or ""}
            picture = render_image_evidence(view, caption, inline_metadata=False, resolved_source=resolved)
            available = resolved[0] is not None
            entries.append((ref, group, image, caption, picture, available))
            # 只在合格业务图中比较指定优先级，旧版缺省类型仍按原记录展示。
            if available and image.get("role") == "key" and direct_picture(image):
                preferred = image.get("preferred") is True
                if group not in winners or preferred > winners[group][0]:
                    winners[group] = (preferred, ref)
    return rows, {group: ref for group, (_, ref) in winners.items()}


def chrome_facts(step, review=None):
    """Use sealed case observations only. Raw network records stay in the index."""
    from .coverage_view import coverage_facts
    yield from coverage_facts(step)
    if step.get("operation") == "read":
        yield "操作类型", "只读观察" if recorded_action(step) else "只读，未执行"
    if step.get("navigation_recovery"):
        rule = step["navigation_recovery"]
        yield "只读恢复", f'首次步骤 {rule["from_step"]} · 对象 {rule["object"]["text"]} · 原计划限一次'
    display = step.get("presentation")
    if display:
        def value(raw):
            return json.dumps(raw, ensure_ascii=False).replace(" ", "␠")
        yield "可读性", {True: "采样未见遮挡、透明或截断", False: "不可完整阅读", None: "证据不足"}[step["readable"]]
        yield "原文格式", "相符" if step["displayed_as_expected"] else "不符"
        yield "展示值（␠ 为空格）", value(display["text"])
        yield "画面采样", (f'{display["at_ms"]} ms · {display["rectangles"]} 个文字区域 · '
                        f'透明 {display["transparent"]} · 遮挡 {display["obscured"]} · 截断 {display["clipped"]}')
        for key, title in (("stored", "保存内容"), ("selection", "下拉文案和编码")):
            if key in display:
                for field in ("label", "value"):
                    if field in display[key]:
                        verdict = ("缺证" if display[key][field] is None else "相符"
                                   if step["presentation_expected"][key][field] == display[key][field] else "不符")
                        yield title, (f'{verdict} · {field} · 应为 {value(step["presentation_expected"][key][field])} · '
                                      f'实为 {value(display[key][field])}')
    feedback = step.get("feedback")
    if feedback:
        coverage = feedback["coverage"]
        document = feedback["frame"] or feedback["document"]
        frame = feedback["frame"]["title"] if feedback["frame"] else "主文档"
        start, end = coverage.get("started_ms"), coverage.get("ended_ms")
        if start is None:
            interval = "时段未记录" if end is None else f"开始时间未记录 · 结束 {end} ms"
        else:
            interval = f"开始 {start} ms · 结束时间未记录" if end is None else f"{start} 至 {end} ms"
        yield "网页提示观察", (f'页面 {feedback["binding"].get("pageId", feedback["binding"].get("page_ref"))} · {frame} · 文档 {document["timeOrigin"]} · '
                             f'{interval} · '
                             + ("要求无报错" if feedback["expectation"] == "no-error" else "观察额外提示"))
        if "image_end_ms" in feedback:
            yield "取图返回", f'{feedback["image_end_ms"]} ms · 以原图可见内容为准'
        yield "结束方式", {"complete": "已收尾", "cancelled": "取消或异常结束", "timeout": "回读超时"}[coverage["termination"]]
        for action in feedback["actions"]:
            yield "提示观察期间的动作", f'{action["tool"]} · {action["at_ms"]} ms'
        changes = {"added": "新增", "removed": "移除", "changed": "变更", "shown": "显示",
                   "hidden": "隐藏", "unmatched": "不再匹配"}
        for event in feedback["baseline"] + feedback["events"]:
            group = feedback["channels"][event["channel"]]["kind"]
            state = changes[event["change"]] + f' · {event["at_ms"]} ms' if "change" in event else "动作前"
            yield f'{group} · 节点 {event["node"]}', state + " · " + (event["text"] if event["visible"] else "不可见")
        if "image_ms" in feedback:
            yield "取图请求", f'{feedback["image_ms"]} ms · 仅证明取图时画面'
    for item in step.get("findings", []):
        label = {"pending": "待确认", "failed": "明确失败", "insufficient": "证据不足", "note": "附注"}
        parts = [item["impact"], item["recommendation"], item.get("image_missing_reason")]
        if item.get("image_receipt_ref"):
            parts.append("提示持续期间取图 " + item["image_receipt_ref"])
        if "duration_ms" in item:
            parts.append(f'可证实持续 {item["duration_ms"]} ms')
        parts.append(item["occurrence_id"])
        from .acceptance import source_label
        origin = source_label(step)
        if origin == "标准自动监测":
            origin = "自动检出"
        verdict = label[item["status"]]
        if review and (answer := review["effective"].get(item["occurrence_id"])):
            from .review_report import LABELS
            verdict = "原判待确认 · 复核" + LABELS[answer["decision"]]
            parts[1] = "原始建议 · " + item["recommendation"]
            origin += " · 用户决定"
        yield origin + " · " + verdict, " · ".join(str(x) for x in parts if x)
    if "review_order" in step:
        order = step["review_order"]
        if order:
            first, second, last = order["refs"]
            yield "查询前行序", f'{order["before"]}（{first}、{second}）'
            yield "查询后行序", f'{order["after"]}（{last}）'
            if order.get("indexed"):
                yield "行序原件", f'末尾「本轮步骤证据」中查看本次尝试的 {step["step_id"]} → row_order.snapshots（原行按 LF 拼接，UTF-8 摘要）'
        else:
            yield "行序证据", "缺少可核对的查询前后快照，无法证明换序"
    source = step.get("source") or {}
    if isinstance(source, dict) and source.get("values"):
        yield "对象来源", source["region"] + " · " + "，".join(
            f'{field["column"]}={value}' for field, value in zip(source["fields"], source["values"]))
    if step.get("from_step"):
        yield "前序步骤", step["from_step"]
    locator = step.get("locator") or {}
    target = (step.get("target_evidence") or {}).get("target") or {}
    if target.get("strategy") == "row":
        yield "行内操作", target["name"]
    if locator.get("basis"):
        yield "定位依据", locator["basis"]
    choice = locator.get("choice")
    if choice and (step.get("monitoring") or {}).get("source") == "standard":
        yield "交互选择", (f'{choice["actor"]} · {choice["name"]} · {choice["basis"]} · '
                         f'UID {choice["uid"]} · {choice["snapshot_receipt_ref"]}')
    if step.get("before_readback") and choice:
        before = step["before_readback"]
        yield "操作前回读", f'{before["verification_actor"]} · {before["actual"]}'
    if locator.get("uid"):
        yield "实际目标", f'页面 {locator["pageId"]} · UID {locator["uid"]} · {locator.get("snapshot_receipt_ref", "")}'
    for i, attempt in enumerate((step.get("target_evidence") or {}).get("attempts", []), 1):
        for values, comparison in zip(attempt.get("rows", []), attempt.get("comparison", [])):
            if comparison["different"]:
                yield f"第 {i} 次定位排除", " / ".join(values) + " · 不同字段 " + "、".join(comparison["different"])
        if attempt.get("reason"):
            yield f"第 {i} 次定位", attempt["reason"]
    for number, item in enumerate(step.get("subactions", []), 1):
        if "action_tool" in item and "action_actor" in item and (step.get("monitoring") or {}).get("source") != "standard":
            yield f'{step["step_id"]} · 子动作 {number}', "来源未核实，不采信自动操作"
            continue
        if "action_tool" in item and "action_actor" in item and "operation" not in item:
            # Early Midscene pairs stored only the actual SDK tool and receipt.
            # Do not infer a parent action or rewrite the original attempt.
            detail = [item.get("target"), item["action_actor"], item["action_tool"],
                      item.get("dispatch_outcome"), item.get("action_receipt_ref")]
            yield f'{step["step_id"]} · 子动作 {number}', " · ".join(str(x) for x in detail if x)
            continue
        readback = item.get("readback") or {}
        actual = readback.get("actual") or {}
        detail = [item["operation"], item["target"], item.get("value"),
                  item["actor"] + "." + item["tool"],
                  "派发 1 次" if item["dispatched"] else "只读观察" if item["actor"] == "playwright" else "未派发",
                  item.get("action_receipt_ref"), item.get("dispatch_outcome"), readback.get("actual_result")]
        if isinstance(actual, dict):
            detail.extend([actual.get("value"), actual.get("condition")])
        yield f'{item["parent_step_id"]} · 子动作 {item["sequence"]}', " · ".join(str(x) for x in detail if x)
    if "dispatch_count" in step or "action_count" in step:
        count = step.get("dispatch_count", step.get("action_count"))
        operation = step.get("operation")
        label = {"read": "业务写入", "click": "业务点击"}.get(operation, "操作")
        yield label, f"派发 {count} 次"
    if step.get("prior_receipt_ref"):
        yield "前序动作回执", step["prior_receipt_ref"]
    guard = step.get("guard_after")
    if (step.get("status") == "unknown" and step.get("operation") == "aiTap"
            and (step.get("monitoring") or {}).get("source") == "standard"
            and isinstance(guard, dict) and guard.get("verification_actor") == "playwright"
            and guard.get("binding") and guard["binding"] == (step.get("readback") or {}).get("binding")):
        actual = guard.get("actual") or {}
        summary = " · ".join(str(actual[k]) for k in ("object", "state") if actual.get(k))
        yield "事后只读对账", "Playwright · " + (summary or "无法核实") + " · 原动作结果未知，禁止重提"
    write = step.get("write_result") or step.get("prior_write")
    if write:
        labels = {"accepted": "已受理", "rejected": "明确拒绝", "conflict": "证据矛盾"}
        yield "前序写入" if step.get("prior_write") else "写入结果", " · ".join([
            write["object_id"], labels.get(write["acceptance"], "受理未知"),
            "发送已核实" if write["sent"] == "verified" else "发送未知",
            "送达已核实" if write["delivered"] == "verified" else "送达未知"])
    receipt = step.get("interface_result") or {}
    technical = step.get("technical") or {}
    if technical:
        coverage = technical["coverage"]
        yield "技术观察", (f'脚本 {coverage["script"]} · 网络 {coverage["network"]} · '
                           f'派发起 {technical["elapsed_ms"]:.1f} ms')
        for index, signal in enumerate(technical["signals"], 1):
            channels = [f"{channel} {offset:.1f} ms" for channel, offset in
                        zip(signal["channels"], signal["offsets_ms"])]
            if "http_status" in signal:
                channels.append(f'HTTP {signal["http_status"]}')
            yield f"技术信号 {index}", " · ".join(channels)
    if write:
        labels = {"attachments": "附件", "audience": "受众", "unchanged": "未写入"}
        for key, result in write.get("required", {}).items():
            yield "必验结果", labels.get(key, key) + " · " + status_label(result)
        for index, event in enumerate(receipt.get("events", []), 1):
            transport = {"pending": "未见完成", "failed": "传输失败", "cancelled": "请求取消", "finished": "已完成"}
            parts = [receipt["method"], write["object_id"], f'开始 {event["start_ms"]:.1f} ms']
            if event["start_ms"] > step.get("timing", {}).get("action_return_ms", float("inf")):
                parts.append("动作返回后发出")
            if "http_status" in event:
                parts.append(f'HTTP {event["http_status"]} · 响应 {event["response_ms"]:.1f} ms')
            if "accepted" in event:
                parts.append("受理为真" if event["accepted"] else "受理为假")
            parts.append(transport[event["transport"]])
            if "end_ms" in event:
                parts.append(f'结束 {event["end_ms"]:.1f} ms')
            yield f"自然请求 {index}", " · ".join(parts)
    if (write and receipt.get("matches") == 1 and receipt.get("status") in {"passed", "failed"}
            and receipt.get("response_object") == write["object_id"] and receipt.get("field") == "accepted"
            and type(receipt.get("actual")) is bool):
        disposition = "已受理" if receipt["actual"] else "明确拒绝"
        yield "同对象回执", f'{write["object_id"]} · {disposition} · 自然响应 1 条'
    if (actual := page_readback(step)) is not None:
        yield "同页核验", actual


def page_readback(step):
    """Project only the same scalar page observation allowed in the evidence index."""
    page = step.get("page_result")
    if not recorded_action(step) or step.get("reference_only") or not isinstance(page, dict):
        return None
    actual = page.get("actual")
    if isinstance(actual, (str, bool, int, float)):
        return actual if isinstance(actual, str) and actual else json.dumps(actual, allow_nan=False)


AUXILIARY_LIMIT = '<p class="evidence-limit">辅助画面，不能证明本步结果。</p>'


def ordinary_priority(image):
    """Rank within this step only. A successful locator capture is still context."""
    if not direct_picture(image):
        return 0
    if image.get("full_page") is True:
        return 3 if image.get("point") in ("ordinary", "after") else 2
    return 1  # Legacy image without full-page metadata.


def viewport_gaps(step):
    """Chrome can seal the reason on the step or on a local-only MCP capture."""
    from .business_step import authentication
    if authentication(step):
        return ()
    reasons = [step.get("viewport_gap")]
    reasons.extend(image.get("missing_reason") for image in step_images(step) if image.get("locator_only"))
    return dict.fromkeys(reason for reason in reasons if isinstance(reason, str) and reason.strip())


def render_step(step, anchor, entries, winners, *, chrome=False, review=None, exploration=False, proof="",
                assessment=None, source=None):
    action = step.get("action") or step.get("step_id") or "步骤"
    title = escaped(action)
    if step.get("step_id") and (chrome or action != step["step_id"]):
        title = escaped(step["step_id"]) + " · " + title
    key_images, ordinary, index, related = [], [], [], set()
    ordinary_priority_max = -1
    preview = None
    has_representative = False
    for ref, group, image, caption, picture, available in entries:
        label = escaped(caption)
        image_source = escaped(image.get("source_ref") or ref)
        index_label = f'{title} · {label} · {image_source}'
        if image.get("role") != "key":
            if exploration and available:
                priority = ordinary_priority(image)
                if priority > ordinary_priority_max:
                    preview, ordinary_priority_max = len(ordinary), priority
                if not priority:
                    picture = AUXILIARY_LIMIT + picture
            ordinary.append(f'<div id="{ref}">{picture}</div>')
        elif not available:
            key_images.append(f'<div id="{ref}">{picture}</div>')
        elif winners.get(group) == ref:
            has_representative = True
            goal = image.get("final_goal") if image.get("point") == "receipt" else None
            if isinstance(goal, str) and goal.strip():
                label += f' · 回执同时证明最终目标「{escaped(goal)}」'
            key_images.append(f'<figure id="{ref}">{picture}<figcaption>{label}</figcaption></figure>')
        else:
            if (image.get("repair_of") or image.get("revisit_of")) and not direct_picture(image):
                index_label += " · 补拍依据不足，仅供参考"
            index.append(f'<li id="{ref}">{index_label}{picture}</li>')
            if winners.get(group):
                related.add(winners[group])
            else:
                key_images.append(f'<p>仅有辅助画面，无法从图中核对该状态。<a href="#{ref}">{label}</a></p>')
            continue
        index.append(f'<li><a href="#{ref}">{index_label}</a></li>')
    for representative in sorted(related):
        if not representative.startswith(anchor + "-image-"):
            key_images.append(f'<p><a href="#{representative}">查看同一状态代表图</a></p>')
    important = key_images or step.get("key_reason") or step.get("status") in {"failed", "blocked", "error", "unknown"}
    navigation = f'<li><a href="#{anchor}">{title}</a></li>' if important else ""
    explanations = "".join(f'<dt>{label}</dt><dd>{escaped(step[field])}</dd>'
                           for field, label in (("expected_result", "预期"), ("actual_result", "实际"),
                                                ("reason", "原因"), ("key_reason", "关键依据")) if step.get(field))
    if exploration:
        # The business facts and reasons are visible above the optional diagnostics.
        explanations = ""
    if step.get("phase"):
        roles = {"preparation": "前置准备", "test": "本轮测试", "control": "对照操作"}
        fields = [("步骤用途", roles.get(step["phase"], step["phase"])), ("动作执行方", step.get("action_actor")),
                  ("定位方", step.get("target_actor")), ("定位来源", step.get("observation_method")),
                  ("模型观察", step.get("observation_actor") if not step.get("target_actor") else None),
                  ("原步骤核验方" if step.get("guard_after") and step.get("operation") == "aiTap"
                   else "核验方", step.get("verification_actor"))]
        if step.get("operation") in {"aiTap", "aiInput", "aiQuery", "goto", "click"} and not chrome:
            if step.get("action_target"):
                fields.append(("操作对象", step["action_target"]))
            if step.get("action_receipt_ref"):
                fields.append(("调用回执", f'{step.get("action_tool", step["operation"])} · {step["action_receipt_ref"]} · {step.get("dispatch_outcome", "")}'))
            if step.get("choice"):
                fields.append(("交互选择", step["choice"]["name"]))
            if "midscene-substitute" in (step.get("action_actor"), step.get("observation_actor")):
                fields.append(("操作来源", "隔离替身，不能证明真实 Midscene 执行"))
        if step.get("decision_reason"):
            fields.append(("执行依据", step["decision_reason"]))
        if "candidates" in step:
            fields.append(("候选依据", "、".join(step["candidates"]) or "本次核对未找到候选"))
        if step.get("candidate_receipt_ref"):
            fields.append(("候选快照回执", step["candidate_receipt_ref"]))
        if step.get("missing_capability"):
            fields.append(("宿主缺少能力", step["missing_capability"]))
        if step.get("read_verified"):
            page = step["page_result"]
            fields.extend((("核对对象", step["guard_after"]["actual"]), ("实际文字", page["actual"])))
            if page["status"] == "failed":
                fields.append(("预期文字", page["expected"]))
        if step.get("action_actor") == "chrome-devtools-mcp":
            tool_label = "MCP 只读观察" if chrome and step.get("operation") == "read" else "MCP 操作"
            fields.extend(((tool_label, step.get("action_tool")), ("调用回执", step.get("action_receipt_ref"))))
            locator = step.get("locator") or {}
            if locator.get("strategy") == "viewport" and all(key in locator for key in ("x", "y", "image_x", "image_y")):
                fields.append(("视口坐标", f"CSS ({locator['x']}, {locator['y']}) · 原图像素 ({locator['image_x']}, {locator['image_y']})"))
            for key, label in (("control_result", "控件断言"), ("page_result", "页面断言"), ("interface_result", "网络断言")):
                result = step.get(key)
                if result and result.get("status") not in {None, "not-required"}:
                    fields.append((label, status_label(result["status"])))
        explanations += "".join(f"<dt>{label}</dt><dd>{escaped(value)}</dd>" for label, value in fields if value)
    if chrome:
        for gap in viewport_gaps(step):
            explanations += f'<dt>视口图缺口</dt><dd>{escaped(gap)}</dd>'
    if chrome or step.get("monitoring") or review and step.get("findings"):
        explanations += "".join(f"<dt>{escaped(label)}</dt><dd>{escaped(value)}</dd>"
                                for label, value in chrome_facts(step, review))
    elif (actual := page_readback(step)) is not None:
        # A plain exploration step can have a readback even without a monitoring projection.
        if actual != step.get("actual_result") and not (step.get("phase") and step.get("read_verified")
                                                       and step["page_result"]["actual"]):
            explanations += f"<dt>页面回读</dt><dd>{escaped(actual)}</dd>"
    if exploration:
        if source is not None and step.get("recorded", True) and step.get("status"):
            explanations += f'<dt>原始执行回执</dt><dd>{escaped(status_label(step["status"]))}</dd>'
        if assessment is not None:
            from .four_results import check_details
            explanations += check_details(assessment, source)
        explanations = f'<dl>{explanations}</dl>' if explanations else ""
    elif chrome and not important and step.get("status") == "passed" and not step.get("findings"):
        explanations = f'<details><summary>执行、回读与监测详情</summary><dl>{explanations}</dl></details>'
    else:
        explanations = f'<dl>{explanations}</dl>'
    first, takeover = step.get("first_attempt"), step.get("takeover")
    if first and takeover:
        facts = [("首次受阻", f'{first.get("action_actor")} · {first.get("status")} · {first.get("reason")}'),
                 ("接手动作", " · ".join(str(takeover[k]) for k in ("action_actor", "operation", "selector", "status") if k in takeover)),
                 ("接手依据", takeover.get("basis"))]
        if first.get("action_receipt_ref") and (step.get("monitoring") or {}).get("source") == "standard":
            facts.extend((("首次操作回执", first["action_receipt_ref"]),
                          ("首次独立回读", json.dumps(first["readback"], ensure_ascii=False)),
                          ("接手操作回执", takeover.get("action_receipt_ref", "未派发"))))
        if takeover.get("status") in {"passed", "failed", "blocked"}:
            facts.append(("接手后回读", f'{step.get("verification_actor")} · {step.get("actual_result")}'))
        explanations += "<dl>" + "".join(f"<dt>{label}</dt><dd>{escaped(value)}</dd>" for label, value in facts if value) + "</dl>"
    if exploration and explanations:
        explanations = ('<details class="step-technical"><summary>执行、回读与监测详情</summary>'
                        + explanations + '</details>')
    if exploration and not has_representative and preview is not None:
        # Lead the collapsed strip with the best business view. Preserve original IDs and index order.
        ordinary.insert(0, ordinary.pop(preview))
    pictures = "".join(key_images)
    if ordinary:
        pictures += (f'<details class="ordinary-images"><summary>查看步骤截图（{len(ordinary)} 张）</summary>'
                     f'<div class="thumbnails">{"".join(ordinary)}</div></details>')
    if not entries and recorded_action(step):
        pictures = '<p class="evidence-limit">本次步骤无可审阅截图，无法从画面核对实际状态。</p>'
    status = escaped(status_label(step.get("status", "")))
    if step.get("status") == "skipped" and step.get("reason") == "predecessor_failed":
        status += " · 前序失败，未执行"
    notice = ""
    if chrome:
        from .coverage_view import late_findings
        late = late_findings(step)
        if late:
            status = "步骤原判 · " + status
            reports = "；".join(escaped(item["impact"]) for item in late)
            stopped = " · 已停止后续依赖写入" if step.get("disposition") == "stop" else ""
            notice = (f'<p class="late-response"><strong>后续观察</strong> · {reports}{stopped}'
                            '。以下实际结果与写入状态保留当时原判。</p>')
    if exploration:
        from .business_step import business_step
        state = escaped(step.get("status", ""))
        if source is not None:
            from .four_results import BUSINESS
            if step.get("reference_only") or state == "referenced":
                state, status = "referenced", "仅引用"
            elif state in {"not_executed", "not-executed", "skipped"}:
                state, status = "not_executed", "未执行"
            elif assessment is None or assessment["business"] is None:
                state, status = "neutral", "本步无业务必验"
            else:
                verdict = assessment["business"]
                state = "unknown" if verdict == "undetermined" else verdict
                status = "本步业务必验 · " + BUSINESS[verdict]
        elif state == "passed":
            status += " · 符合预期"
        grid = business_step(step, pictures, page_readback(step), assessment=assessment)
        return navigation, (f'<li id="{anchor}"><div class="step-head" data-state="{state}">'
                            f'<h3>{title}</h3><span>{status}</span></div>'
                            f'{notice}{grid}{proof}{explanations}</li>'), "".join(index)
    return navigation, (f'<li id="{anchor}"><div class="step-head"><h3>{title}</h3><span>{status}</span></div>'
                        f'{explanations}{proof}{pictures}</li>'), "".join(index)


def chrome_summary(stage, cases):
    if stage not in ("explore-chrome", "midscene") or not cases or any("progress" not in row for row in cases):
        return None
    completed, passed = set(), set()
    for row in cases:
        key = (row["case_id"], row["branch_id"])
        if row["progress"] == "complete":
            completed.add(key)
        if row["final_passed"]:
            passed.add(key)
    return dict(completed=len(completed), passed=len(passed))


def attempt_label_for(case, review=None):
    if case.get("attempt_progress") == "not_started":
        return "未启动"
    if case.get("attempt_progress") == "interrupted":
        return "执行中断"
    if case.get("attempt_progress") == "complete":
        effective = review["effective"] if review else {}
        states = {effective.get(f.get("occurrence_id"), {}).get("decision", f["status"])
                  for step in case["steps"] for f in step.get("findings", [])}
        if states.intersection({"failed", "confirm_fail"}) or any(step["status"] == "failed" for step in case["steps"]):
            return "执行完整，存在失败"
        if "defect" in states:
            return "执行完整，已确认额外缺陷"
        if states.intersection({"reopen", "pending", "defer", "request_evidence"}):
            return "执行完整，存在待确认异常"
        return "执行完整，证据不足" if "insufficient" in states else "执行完整"
    return status_label(case["status"])


def case_reason(case, review):
    """Only replace a stale pending prompt. Keep independent stops and unresolved peers."""
    reason = case.get("reason", "")
    if not review or not reason:
        return reason
    answers = [review["effective"].get(item["occurrence_id"]) for step in case["steps"]
               for item in step.get("findings", []) if item["status"] == "pending"
               and item["recommendation"] == reason]
    if not answers or not all(answers):
        return reason
    from .review_report import LABELS
    return "当前复核 · " + "、".join(dict.fromkeys(LABELS[a["decision"]] for a in answers))


def render_stage_html(stage, run_id, cases, *, folder=None, origin=None, source_root=None, original_folder=None,
                      images=None, stage_folder=None, anomaly_review=None, task_progress=None):
    if images is None and folder is None and any(step_images(step) for case in cases for step in case["steps"]):
        raise ValueError("E_STAGE_IMAGE_FOLDER_REQUIRED")
    if images is None and folder is not None:
        images = DailyImages(folder, original_folder or source_root or folder, folder)
    from .stage_footer import agent_footer
    footer = agent_footer(stage, run_id, cases, folder, origin or {}, source_root, original_folder, stage_folder)
    title = {"playwright": "Playwright 正式执行报告", "midscene": "Midscene 探索报告",
             "explore-chrome": "Chrome DevTools MCP 探索报告"}[stage]
    from .timeline import render_timeline, filters
    from .four_results import assessment_html
    from .acceptance import acceptance
    contents, sections, diagnostics, labels, bodies = [], [], [], [], []
    gaps = {}
    ordered = bool(cases) and all("chronology" in c for c in cases)
    for index, case in enumerate(cases, 1):
        label = escaped(case.get("case_id") or case["node_id"])
        if case.get("branch_id") and case["branch_id"] != case.get("case_id"):
            label += " / " + escaped(case["branch_id"])
        anchor = f"case-{index}"
        links, rows, image_index = [], [], []
        entries, winners = case_pictures(stage, case, anchor, images)
        assessment = case.get("assessment") if stage != "playwright" else None
        checks = {s["step_id"]: s for s in assessment["steps"]} if assessment else {}
        for position, step in enumerate(case["steps"], 1):
            owner = (case.get("case_id") or case.get("node_id"), case.get("branch_id"))
            proof = page_proof(step, entries[position], gaps=gaps.setdefault(owner, [])) + onsite_history(entries[position])
            link, row, step_index = render_step(step, f"{anchor}-step-{position}", entries[position], winners,
                                                chrome=stage == "explore-chrome", review=anomaly_review,
                                                exploration=stage != "playwright", proof=proof,
                                                assessment=checks.get(step.get("step_id")),
                                                source=assessment["source"] if assessment else None)
            links.append(link)
            rows.append(row)
            image_index.append(step_index)
        attempt = "" if case.get("attempt_progress") == "not_started" or case["status"] in {"not-executed", "not_executed"} else escaped(case.get("attempt_ref", ""))
        attempt_label = f" · 尝试 {attempt}" if attempt else ""
        node_label = " · " + escaped(case["node_id"]) if case.get("node_id") else ""
        contents.append(f'<li><a href="#{anchor}">{label}{node_label}{attempt_label}</a>'
                        f'<ul>{"".join(links)}</ul></li>')
        identity = " · ".join(escaped(case[k]) for k in ("node_id", "session_id", "run_id") if case.get(k))
        identity += attempt_label
        if "dispatch_count" in case:
            identity += f' · 实际派发 {escaped(case["dispatch_count"])} 次'
        if "assessment" in case:
            identity += " · v1.3"
        elif "final_passed" in case:
            identity += " · 整例通过" if case["final_passed"] else " · 整例未通过"
        actions = (step for step in reversed(case["steps"]) if recorded_action(step))
        if stage == "explore-chrome":
            last = next((step for step in actions if step.get("action_tool")
                         and step.get("dispatch_outcome") != "not-dispatched"), None)
            no_action = "本次无已派发动作"
        else:
            last, no_action = next(actions, None), "本次无已记录动作"
        last_action = (last.get("action") or last.get("step_id") or "未命名步骤") if last else no_action
        labels.append(label + node_label + attempt_label)
        steps = f'<ol class="steps">{"".join(rows)}</ol>'
        if ordered:
            bodies.append(rows)
            steps = f'<a href="#{anchor}-step-1">查看首步</a>' if rows else ""
        reason = case_reason(case, anomaly_review)
        explanation = f'<p>{escaped(reason)}</p>' if reason else ""
        if "assessment" in case:
            explanation += assessment_html(case["assessment"], include_steps=False)
        sections.append(f'<section id="{anchor}"><header><h2>{label}</h2><strong>{escaped(attempt_label_for(case, anomaly_review))}</strong>'
                        f'</header><p class="identity">{identity}</p>{explanation}'
                        f'<p>最后记录的动作 · {escaped(last_action)}</p>{steps}</section>')
        replay = case.get("native_replay_url", "")
        replay_link = (f'<a href="{escaped(replay)}">查看本地原始回放</a>' if replay.startswith("file:///") else "")
        evidence = escaped(json.dumps(without_inline_pixels(case.get("evidence_index", {})), indent=2, ensure_ascii=False))
        diagnostics.append(f'<h3>{label}{attempt_label}</h3>{replay_link}<ul>{"".join(image_index)}</ul><pre>{evidence}</pre>')
    if ordered:
        sections.append(render_timeline(cases, labels, bodies))
    elif len(labels) > 1:
        sections = [f'<div data-owner="case-{i}">{section}</div>' for i, section in enumerate(sections, 1)]
    switch = filters(cases, labels) if not ordered and len(labels) > 1 else ""
    script = (Path(__file__).resolve().parents[1] / "assets" / "timeline.js").read_text(encoding="utf8")
    count = len({(case.get("case_id") or case["node_id"], case.get("branch_id")) for case in cases})
    attempts = sum(c["status"] not in {"not-executed", "not_executed"} or bool(c.get("run_result")) for c in cases)
    count_label = f"{count} 条用例" + (f" · {attempts} 次尝试" if attempts != count else "")
    summary = chrome_summary(stage, cases)
    if stage == "explore-chrome":
        attempted = sum(case.get("attempt_progress") != "not_started" and case["status"] not in {"not-executed", "not_executed"} for case in cases)
        count_label = f"{count} 条用例 · {attempted} 次尝试"
    if summary:
        if any(not step.get("monitoring") and recorded_action(step) for c in cases for step in c["steps"]):
            count_label = "原件判定 · " + count_label
        verdict = "业务通过" if all("assessment" in c for c in cases) else "最终通过"
        count_label += f' · 执行完整 {summary["completed"]} · {verdict} {summary["passed"]}'
    from .coverage_view import coverage_overview
    missing_cases = sum(bool(steps) for steps in gaps.values())
    missing_steps = sum(map(len, gaps.values()))
    quality = dict(missing_cases=missing_cases, missing_steps=missing_steps,
                   status="incomplete" if missing_cases else "pending")
    business = ""
    if summary:
        quality["business_passed"] = summary["passed"]
        business = f'业务通过 {summary["passed"]} · '
    if images is not None:
        images.page_quality = quality
    quality_note = "报告质量未通过" if missing_cases else "整页齐备，报告质量见独立校验"
    if stage != "playwright" and any("assessment" in case for case in cases):
        quality_note = "报告质量未通过" if missing_cases else "报告质量仍需独立校验"
        quality_note += "。按标为“整页待补”的用例统计，检查范围包括即时回执取图时段。"
    quality_label = f'<p class="evidence-limit" id="page-quality">{business}截图待补 {missing_cases} 例 · {quality_note}</p>'
    limits = coverage_overview(cases) if stage == "explore-chrome" or stage == "midscene" and summary else ""
    css = (Path(__file__).resolve().parents[1] / "assets" / "stage-report.css").read_text(encoding="utf8")
    from .review_report import review_section
    from .task_view import task_html
    task, references = task_html(task_progress, run_id, cases, gaps, source_root, folder)
    return install_image_viewer(
        f'<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">'
        f'<meta name="ui-test-delivery" content="daily"><meta name="viewport" '
        f'content="width=device-width, initial-scale=1"><title>{title}</title><style>{css}</style></head>'
        f'<body><main class="report"><header class="hero"><h1>{title}</h1><p>{count_label} · {escaped(run_id)}</p>'
        f'</header><nav class="quick" aria-label="报告导航"><a href="#acceptance">验收概览</a>'
        f'<a href="#contents">用例目录</a><a href="#{"timeline" if ordered else "case-1"}">步骤记录</a>'
        f'<a href="#agent">原件与版本</a></nav>{task}{acceptance(stage, cases, anomaly_review)}'
        f'{quality_label}{limits}{review_section(anomaly_review, cases)}'
        f'<nav id="contents" aria-label="用例与关键节点"><h2>用例与关键节点</h2><ol>{"".join(contents)}</ol>{switch}</nav>'
        f'{"".join(sections)}<details class="sources"><summary>证据索引与运行来源</summary>{"".join(diagnostics)}'
        f'</details>{references}{footer}</main><script>{script}</script></body></html>')


def publish_stage_report(stage, run_id, cases, output_dir, *, origin=None, source_root=None, original_folder=None, started_at=None,
                         anomaly_review=None, observation_source=None):
    """Call only after the stage adapter has checked source identity and finalized evidence."""
    from .generate_report import scan_sensitive

    if scan_sensitive([run_id, cases]):
        raise ValueError("E_STAGE_SENSITIVE_FIELDS")
    output = Path(output_dir).resolve()
    owner = None
    report = output / "report.html"
    if output.parent.name == "运行" and not source_root:
        from .module_report import publication
        report, owner = publication(output, stage, run_id, cases, started_at)
        source_root, original_folder = output.parent.parent, output
    images = DailyImages(report.parent, original_folder or source_root or output, output)
    task = None
    source = observation_source or output / "observations.json"
    if stage in {"midscene", "explore-chrome"} and source.is_file():
        from ui_test_core.strict_json import load_strict_json
        from .task_edition import task_edition
        task = task_edition(load_strict_json(source), source.parent, cases)
    html_document = render_stage_html(stage, run_id, cases, task_progress=task, folder=report.parent, origin=origin, stage_folder=output,
                                      source_root=source_root, images=images, original_folder=original_folder,
                                      anomaly_review=anomaly_review)
    local_io_path(output).mkdir(parents=True, exist_ok=True)
    if owner:
        import hashlib
        from .module_report import module_entries, owner_label, publish_entries
        entries = module_entries(source_root, stage, run_id, owner, report)
        html_document = html_document.replace("</header><nav", owner_label(owner) + "</header><nav", 1)
        owner["sha256"] = hashlib.sha256(html_document.encode("utf8")).hexdigest()
    report.parent.mkdir(parents=True, exist_ok=True)
    from .business_review import digest, review_material, review_version
    # Reissuing a reviewed report must preserve the execution verdicts in
    # the independent review packet. Only the displayed summary is current.
    prior_review = None
    if (stage in {"midscene", "explore-chrome"} and original_folder and original_folder != output
            and (original_folder / "stage.json").is_file()):
        from ui_test_core.strict_json import load_strict_json
        from .dual_review import _read
        from .review_panel import journal
        record = load_strict_json(original_folder / "stage.json")
        if record.get("report_owner") and (original_folder / "evidence-index.json").is_file():
            old = load_strict_json(original_folder / "evidence-index.json")
            if "review_material" in old:
                _, _, _, prior_html, _, _, _ = _read(original_folder / "stage.json")
                prior_review = journal(prior_html)
    execution_cases = cases
    if anomaly_review and anomaly_review["history"]:
        from .review_report import project_review
        execution_cases = [dict(case) for case in cases]
        project_review(execution_cases, {"cases": anomaly_review["original_cases"]})
    material = review_material(execution_cases, exploration=stage in {"midscene", "explore-chrome"})
    if stage in {"midscene", "explore-chrome"} and source.is_file():
        material["observation_sha256"] = digest(source.read_bytes())
    summary = output / "execution-summary.json"
    index = output / "evidence-index.json"
    identities = [{key: case[key] for key in ("case_id", "branch_id", "node_id", "session_id", "run_id", "attempt_ref",
                                               "status", "reason", "run_result_hash", "dispatch_count",
                                               "progress", "attempt_progress", "final_passed", "assessment") if key in case} for case in cases]
    for path, rows in ((summary, identities), (index, [without_inline_pixels(case.get("evidence_index", {})) for case in cases])):
        payload = dict(stage=stage, run_id=run_id, cases=rows)
        if path == index:
            payload["images"] = images.entries
            payload["review_material"] = material
            if prior_review is not None or (output / "stage.json").is_file() and index.is_file():
                from ui_test_core.strict_json import load_strict_json
                from .daily_lifecycle import with_expectations
                prior = old if prior_review is not None else load_strict_json(index)
                if prior.get("expectation_history"):
                    if prior["review_material"]["observation_sha256"] != material.get("observation_sha256"):
                        raise ValueError("E_REVIEW_ORIGINAL_MISMATCH")
                    payload["expectation_history"] = prior["expectation_history"]
                    html_document = with_expectations(html_document, payload)
        if path == summary and (progress := chrome_summary(stage, cases)):
            payload["summary"] = anomaly_review["summary"] if anomaly_review else progress
            if anomaly_review and anomaly_review.get("registration"):
                payload["anomaly_review"] = anomaly_review["registration"]
        if path == summary:
            from .four_results import assessment_summary
            if stage != "playwright" and (counts := assessment_summary(cases)):
                payload["assessment_summary"] = counts
            from .review_panel import correction_constraints
            if stage != "playwright" and (constraints := correction_constraints(cases, anomaly_review)):
                payload["correctable_steps"] = constraints
            if task:
                payload["task_progress"] = task
            payload["page_quality"] = images.page_quality
            summary_payload = payload
    from .dual_review import render_registered
    html_document = render_registered(html_document, output, report, payload, summary_payload, prior_review=prior_review)
    # A failed registration leaves the final document, including its review
    # panel. Compare that exact edition before writing either metadata file.
    existing = owner and report.is_file() and not (output / "stage.json").exists()
    if existing and report.read_bytes() != html_document.encode("utf8"):
        raise ValueError("E_STAGE_REPORT_COLLISION")
    for path, data in ((summary, summary_payload), (index, payload)):
        atomic_text(path, json.dumps(data, ensure_ascii=False, indent=2))
    if owner:
        owner["sha256"] = digest(html_document.encode())
    if not existing:
        atomic_text(report, html_document)
    if owner:
        publish_entries(entries)
    version = review_version(html_document, payload, summary_payload)
    delivery = dict(review_version=version, report_html=str(report), report_url=report.as_uri(),
                    execution_summary=str(summary), evidence_index=str(index))
    if "assessment_summary" in summary_payload:
        delivery["assessment_summary"] = summary_payload["assessment_summary"]
    if owner:
        delivery["report_owner"] = owner
    if "observation_sha256" in material:
        delivery["observations"] = str(source)
    return delivery
