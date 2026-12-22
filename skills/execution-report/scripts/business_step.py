"""Read only the business facts attached to this observation and attempt."""
from html import escape
import json
import math
import re


_PRIVATE = re.compile(
    r"密码|口令|凭据|令牌|密钥|账号|帐号|用户名|登录名|(?:验证|恢复|认证|备份|登录|重置|安全|找回)(?:代)?码|"
    r"passw(?:or)?d|passcode|token|secret|cookie|authorization|credential|(?:api|private|access)[_ .-]?key|"
    r"user[_ .-]?name|account|session[_ .-]?id|"
    r"(?:recovery|backup|login|reset|verification|auth(?:enticator|entication)?|one[_ .-]?time|two[_ .-]?factor)[_ .-]?code|"
    r"(?:^|[^a-z])(?:auth|otp|totp|mfa|2fa|pin)(?:$|[^a-z])|"
    r"(?:sms|email|login|auth)[_ .-]?(?:totp|otp)|(?:^|[^a-z])(?:otp|totp|mfa|2fa|pin)[_ .-]?(?:code|value)",
    re.I,
)


def text(value):
    if isinstance(value, str):
        return escape(value) if value else "空字符串"
    return escape(json.dumps(value, ensure_ascii=False, allow_nan=False))


def authentication(step):
    return (str(step.get("step_id")).upper() == "AUTH" or step.get("credential_entry")
            or step.get("operation") in ("login", "authenticate", "recovery")
            or step.get("action") in ("登录", "login"))


def public_inputs(step):
    """Actual step inputs only. None means unavailable, {} means confirmed empty."""
    if (authentication(step) or not step.get("recorded", True) or step.get("reference_only")
            or step.get("status") in ("referenced", "not-executed", "not_executed", "skipped")
            or step.get("dispatch_outcome") == "not-dispatched"):
        return None
    data = step.get("business_data")
    if not isinstance(data, dict):
        return None
    if not data:
        return {}
    visible = {}
    for name, value in data.items():
        if (isinstance(name, str) and name.strip() and not _PRIVATE.search(name)
                and type(value) in (str, int, float, bool)
                and (type(value) is not float or math.isfinite(value))):
            visible[name] = value
    return visible or None


def usage(step):
    if authentication(step):
        return "受控账号 · 凭据不展示"
    if step.get("dispatch_outcome") == "not-dispatched":
        return "未派发 · 无本次输入"
    data = public_inputs(step)
    if data is None:
        return "该字段未展示" if step.get("business_data") else "未采集使用数据"
    if not data:
        return "无输入数据"
    rows = [f"<p><b>{escape(name)}</b>　{text(value)}</p>" for name, value in data.items()]
    if len(data) < len(step["business_data"]):
        rows.append("<p>部分字段未展示</p>")
    return "".join(rows)


def individual_results(step):
    """Show each observation once, including missing values and false or zero."""
    if authentication(step):
        return ""
    rows = []
    for result in step.get("results") or []:
        if not isinstance(result, dict) or "result_id" not in result:
            continue
        actual = text(result["actual"]) if "actual" in result else "未取得读值"
        expected = text(result["expected"]) if "expected" in result else "未记录预期"
        rows.append(f'<dt>逐项实测 · {text(result["result_id"])}</dt>'
                    f'<dd>预期 {expected} · 实际 {actual} · {text(result.get("status", "pending"))}</dd>')
    return "".join(rows)


def business_step(step, pictures, readback, *, assessment=None):
    status = step.get("status")
    extra = ""
    if step.get("reference_only") or status == "referenced":
        data, outcome, empty = "仅引用 · 无新输入", "引用已有事实，本次无新动作", "本次未取图"
    elif status in ("not-executed", "not_executed", "skipped"):
        data, outcome, empty = "未执行", "未执行 · 无实际结果", "未执行 · 无截图"
    elif step.get("recorded") is False:
        data, outcome, empty = "无执行记录", "缺少记录，无法判断是否执行", "无截图记录"
    else:
        data, empty = usage(step), "无可审阅截图"
        actual = step.get("actual_result")
        outcome = text(actual) if actual is not None and actual != "" else "未记录实际结果"
        if readback is not None and readback != actual:
            extra = f'<dt class="page-value">页面回读</dt><dd>{escape(readback)}</dd>'
    expected = step.get("expected_result")
    expected = text(expected) if expected is not None and expected != "" else "未记录预期"
    if step.get("reason"):
        label = "前序停点" if status in ("not-executed", "not_executed") else "原因"
        extra += f'<dt class="step-reason">{label}</dt><dd>{text(step["reason"])}</dd>'
    if step.get("key_reason"):
        extra += f'<dt class="page-value">关键依据</dt><dd>{text(step["key_reason"])}</dd>'
    if status == "unknown" and step.get("write"):
        extra += '<dt class="step-reason">写入结果未知</dt><dd>禁止重提</dd>'
    if assessment is not None and not authentication(step):
        from .four_results import business_checks
        checks = business_checks(assessment)
    else:
        checks = individual_results(step)
    return ('<div class="business-grid">'
            f'<div><h4>使用数据</h4>{data}</div>'
            f'<div><h4>预期结果</h4>{expected}</div>'
            f'<div><dl><dt>实际结果</dt><dd>{outcome}</dd>{checks}{extra}</dl></div>'
            f'<div class="business-images"><h4>业务截图</h4>{pictures or empty}</div></div>')
