import pytest
from pathlib import Path
import json
import runpy
import subprocess
import hashlib

HERE = Path(__file__).parent
chrome = runpy.run_path(str(HERE.parent / "scripts/publish.py"))


def observed_read_sample(output, receipt):
    signals = {s["step_id"]: {k: s[k] for k in ("technical", "feedback") if k in s}
               for s in receipt["steps"]}
    receipt.update(json.loads(subprocess.check_output(
        ["node", str(HERE / "read_fixture.cjs"), "pass", output],
        input=json.dumps(signals).encode(), timeout=45)))


def sample(scenario):
    result = json.loads(subprocess.check_output(['node', str(HERE/'read_fixture.cjs'), scenario], timeout=30))
    return (dict(result['plan'], run_id='view', approval_ref='test'),
            dict(result['receipt'], plan_sha256='approved', run_id='view',
                 started_at='2026-12-13T12:01:02+08:00', ended_at='2026-12-13T12:01:04+08:00'))


@pytest.mark.parametrize('mode,reason', [('cover','遮挡'), ('transparent','透明'), ('clip','截断'),
                                        ('code','编码'), ('storage','保存内容'), ('clear','')])
def test_actual_display_and_source_have_separate_effects(tmp_path, mode, reason):
    plan, receipt = sample('view-'+mode)
    unsafe = mode in ('code', 'storage')
    assert len(receipt['steps']) == (2 if unsafe else 3)
    row = receipt['steps'][1]
    assert row['status'] == ('failed' if reason else 'passed')
    case, = chrome['build_batch'](tmp_path, plan, 'approved', receipt)['cases']
    assert case['final_passed'] == (mode == 'clear')
    assert case['progress'] == ('interrupted' if unsafe else 'complete')
    step = case['steps'][1]
    assert reason in (step['reason'] or '')
    assert step['presentation']['text'] == 'Expected format'
    assert step['presentation']['selection']['label'] == 'Inbox'
    if reason:
        row['status'] = row['readback']['status'] = 'passed'
        with pytest.raises(ValueError, match='PRESENTATION'):
            chrome['build_batch'](tmp_path, plan, 'approved', receipt)


def test_batch_gaps_and_special_scope_are_not_screenshot_failures(tmp_path, monkeypatch):
    main = HERE.parents[1] / 'ui-test'
    monkeypatch.syspath_prepend(str(main / 'scripts'))
    from ui_test_core.suite import selected_suite
    suite = selected_suite(main)
    plan, receipt = sample('pass')
    for index, (step, row) in enumerate(zip(plan['steps'], receipt['steps'])):
        step['feedback'] = dict(expectation='no-error' if index == 1 else 'observe',
                                channels=[dict(selector='.toast', severity='error', kind='toast')])
        row['feedback'] = dict(step_id=row['step_id'], binding=receipt['binding'], frame=None,
            channels=step['feedback']['channels'], baseline=[], events=[], actions=[dict(tool='take_snapshot', at_ms=2)],
            document={k:receipt['binding'][k] for k in ('url', 'timeOrigin')},
            coverage=dict(started_ms=1, ended_ms=4, termination='complete'))
        if index < 2:
            row['feedback']['coverage']['limits'] = ['canvas', 'cross-origin-frame', 'popup']
        else:
            step['capture_viewport'] = True
            row['image_missing_reason'] = '宿主未提供 take_screenshot'
    source = tmp_path/'plan.json'
    source.write_bytes(json.dumps(plan).encode())
    receipt['plan_sha256'] = hashlib.sha256(source.read_bytes()).hexdigest()
    ready = chrome['prepare'](suite, tmp_path, source, receipt['plan_sha256'])
    observed_read_sample(ready['output'], receipt)
    proof = tmp_path/'receipt.json'
    proof.write_bytes(json.dumps(receipt).encode())
    delivery = chrome['seal'](suite, tmp_path, proof)
    result = json.loads(Path(delivery['observations']).read_bytes())
    first, second, third = result['cases'][0]['steps']
    assert result['summary'] == {'completed':1, 'passed':0}
    assert first['findings'][0]['status'] == 'note'
    assert second['findings'][0]['status'] == 'insufficient'
    assert third['status'] == 'passed' and not third['findings']
    report = Path(delivery['report_html']).read_text(encoding='utf8')
    for term in ['监测覆盖缺口', '画布', '跨域框架', '新页面', '无报错依据不足', '宿主未提供 take_screenshot', '1 至 4 ms']:
        assert term in report


def test_navigation_recovery_binds_only_an_explicit_readonly_failure(tmp_path):
    plan, receipt = sample('pass')
    plan.pop('read_guard')
    plan['steps'].pop()
    receipt['steps'].pop()
    for i, (step, row) in enumerate(zip(plan['steps'], receipt['steps'])):
        first = i == 0
        before = 'idle' if first else 'not available'
        name = 'open' if first else 'again'
        step.pop('display_only')
        step.update(action='click', risk_level='r0-read-only', max_actions=1,
                    target=dict(strategy='snapshot', role='button', selector='#go', name=name),
                    verify=dict(visible=dict(selector='#state', text='T-02 ready', before_text=before, require_change=True)))
        if not first:
            step['navigation_recovery'] = dict(from_step='title', object=dict(selector='#id', text='T-02'))
        row['action_tool'] = 'click'
        row['action_receipt_ref'] = 'click-'+name
        row['locator'].update(selector='#go', snapshot_excerpt=f'uid={row["locator"]["uid"]} button "{name}"')
        row['image_missing_reason'] = 'no capture'
        row['status'] = row['readback']['status'] = 'failed' if first else 'passed'
        doc = {k:receipt['binding'][k] for k in ('url','timeOrigin')}
        row['readback']['document'] = dict(before=doc, after=doc)
        row['readback']['page_result'].update(selector='#state', status=row['status'],
             actual='not available' if first else 'T-02 ready', baseline=dict(state='visible', actual=before))
        if first:
            row.update(reason='not available')
            row['readback']['page_result'].update(cause='mismatch', expected='T-02 ready')
    chrome['validate_case'](plan)
    result = chrome['build_batch'](tmp_path, plan, 'approved', receipt)
    assert result['summary'] == {'completed':1,'passed':0}
    assert result['cases'][0]['steps'][1]['navigation_recovery']['from_step'] == 'title'
    receipt['steps'][0]['readback']['page_result']['actual'] = 'not authorized'
    with pytest.raises(ValueError, match='NAVIGATION'):
        chrome['build_batch'](tmp_path, plan, 'approved', receipt)
    plan['steps'][1]['risk_level'] = 'r2-ui-write-test'
    with pytest.raises(ValueError, match='NAVIGATION'):
        chrome['validate_case'](plan)
