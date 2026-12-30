"""Collect host-dispatched independent reviews on a single registered daily report."""
from pathlib import Path

from ui_test_core.file_lock import exclusive_file_lock
from ui_test_core.path_planner import validate_existing_path_containment
from ui_test_core.strict_json import load_strict_json
from ui_test_core.suite import selected_suite
from .appearance_review import complete_appearance_review
from .business_review import complete_business_review, digest, nonempty, review_version, write_new
from .generate_report import scan_sensitive
from .module_report import stage_location, registered_report, report_data
from .review_panel import disputes, journal, project, ROLES, show
from .stage_report import atomic_text


def preserve_report(report, folder, document):
    path = folder / ("review-" + digest(document.encode())[:24] + ".snapshot")
    validate_existing_path_containment(folder, path)
    try:
        write_new(path, document.encode())
    except FileExistsError:
        if path.read_bytes() != document.encode():
            raise ValueError("E_DUAL_REVIEW_HISTORY") from None


def render_registered(document, folder, report, index, summary, *, prior_review=None):
    prior = None
    if report.is_file() and (folder / "stage.json").is_file():
        prior = report.read_bytes().decode()
    text, _ = show(document, index, summary, prior_review or journal(prior or ""))
    if prior and text != prior:
        preserve_report(report, folder, prior)
    return text


def _read(stage):
    stage = Path(stage).absolute()
    folder, root = stage_location(stage)
    page, record, owner = registered_report(stage, folder, root)
    validate_existing_path_containment(root, page)
    document, index = report_data(root, page, folder, record, owner)
    summary = load_strict_json(folder / "execution-summary.json")
    if "review_material" not in index:
        raise ValueError("E_REVIEW_LEGACY_UNBOUND: 历史原件可查，缺少同版复核材料")
    version = review_version(document, index, summary)
    delivery = dict(report_html=str(page), review_version=version, execution_summary=str(folder / "execution-summary.json"),
                    evidence_index=str(folder / "evidence-index.json"), stage_record=str(stage))
    if index["review_material"].get("observation_sha256"):
        delivery["observations"] = str(folder / "observations.json")
    log = journal(document)
    state = project(version, summary, index, log)
    delivery["review_scope"] = state["review_scope"]
    delivery["requested"] = state["requested"]
    return delivery, state, record, document, summary, index, log


def review_status(stage):
    """Read without publishing, dispatching or invoking any browser."""
    return _read(stage)[1]


def review_delivery(stage):
    return _read(stage)[0]


def _update(source, change):
    # A relocated offline reader has no execution controller or writable stage.
    from ui_test_core.codex_dispatch_state import publish

    stage = Path(source).absolute()
    folder, root = stage_location(stage)
    lock = folder / ".report.lock"
    validate_existing_path_containment(root, lock)
    with exclusive_file_lock(lock):
        delivery, before, record, doc, summary, index, log = _read(stage)
        if not change(delivery, before, log, index):
            return before
        page = Path(delivery["report_html"])
        text, after = show(doc, index, summary, log)
        preserve_report(page, folder, doc)
        atomic_text(page, text)
        record["report_owner"]["sha256"] = digest(text.encode())
        publish(stage, record)
        return after


def request_review(stage, roles):
    """Register an additive request on this edition. This never dispatches a reviewer."""
    if (not isinstance(roles, (list, tuple)) or not roles
            or not all(isinstance(r, str) and r in ROLES for r in roles) or len(set(roles)) != len(roles)):
        raise ValueError("E_DUAL_REVIEW_REQUEST")

    def change(delivery, state, log, index):
        if set(roles) <= set(state["requested"]):
            return False
        scope = [r["anchor"] for k in ("cases", "steps") for r in index["review_material"][k]]
        log.setdefault("requests", []).append(dict(version=state["version"], roles=list(roles), scope=scope))
        return True

    return _update(stage, change)


def review_unavailable(stage, role, *, reason, incomplete=False):
    if role not in ROLES or not nonempty(reason) or scan_sensitive(reason):
        raise ValueError("E_DUAL_REVIEW_NOTICE")

    def change(delivery, state, log, index):
        if role not in state["requested"]:
            raise ValueError("E_DUAL_REVIEW_NOT_REQUESTED")
        prior = state["results"].get(role)
        if prior and ("reviewer" in prior or role not in state["pending"]):
            raise ValueError("E_DUAL_REVIEW_ALREADY_RECEIVED")
        result = dict(state="incomplete" if incomplete else "unavailable", version=state["version"], reason=reason)
        if prior and all(prior.get(k) == v for k, v in result.items()):
            return False
        log["events"].append(dict(role=role, result=result, scope={}))
        return True

    return _update(stage, change)


def receive_review(stage, role, directory, opinion, *, context, dispatch):
    """Host verifies independent fresh contexts and supplies their actual dispatch references."""
    if (role not in ROLES or not all(nonempty(v) and v == v.strip() for v in (context, dispatch))
            or scan_sensitive([context, dispatch])):
        raise ValueError("E_DUAL_REVIEW_INDEPENDENT")

    def change(delivery, state, log, index):
        if role not in state["requested"]:
            raise ValueError("E_DUAL_REVIEW_NOT_REQUESTED")
        if not isinstance(opinion, dict) or opinion.get("version") != state["version"]:
            raise ValueError("E_DUAL_REVIEW_VERSION")
        for event in log["events"]:
            if "dispatch" not in event:
                continue
            if event["role"] != role or event["result"]["version"] != state["version"]:
                if context == event["result"]["reviewer"] or dispatch == event["dispatch"]:
                    raise ValueError("E_DUAL_REVIEW_INDEPENDENT")
        receive = complete_business_review if role == "business" else complete_appearance_review
        result = receive(delivery, directory, opinion, reviewer=context)
        from .review_scope import fingerprints
        summary = load_strict_json(Path(delivery["execution_summary"]))
        scope = fingerprints(summary, index, log, role)
        if needed := state["review_scope"].get(role):
            scope = {key: scope[key] for key in needed}
        event = dict(role=role, dispatch=dispatch, result=result, scope=scope)
        if role == "business":
            event["disputes"] = disputes(result, index["review_material"])
        if event in log["events"]:
            return False
        if role not in state["pending"]:
            raise ValueError("E_DUAL_REVIEW_ALREADY_RECEIVED")
        log["events"].append(event)
        return True

    return _update(stage, change)


def decide_review(stage, reply):
    """Record only an actual reply. Mark the affected material for the requested roles."""
    def change(delivery, state, log, index):
        if reply in log["history"]:
            return False
        selected_suite().load_package("review").check_dispute(reply, state)
        log["history"].append(reply)
        projected = project(state["version"], load_strict_json(Path(delivery["execution_summary"])), index, log)
        log.setdefault("statistics", []).append(dict(before=state["effective_passed"], after=projected["effective_passed"],
                                                       pending_before=state["occurrence_count"],
                                                       pending_after=projected["occurrence_count"]))
        return True

    return _update(stage, change)
