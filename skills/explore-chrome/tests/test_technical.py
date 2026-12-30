import json
import subprocess
from pathlib import Path

import pytest

from test_write_result import publisher


def case(mode):
    sample = json.loads(subprocess.check_output(['node', str(Path(__file__).with_name(
        'technical_sample.cjs')), mode], timeout=45))
    plan = dict(run_id='technical', case_id='SAVE', branch_id='primary', attempt_ref='1',
                approval_ref='controlled', target_url=sample['binding']['url'], steps=[sample['step']])
    publisher['validate_case'](plan)
    return plan, dict(binding=sample['binding'], steps=[sample['row']])


@pytest.mark.parametrize('mode,outcome,expected', [
    ('noise','passed',{'note'}), ('pending','passed',{'pending'}),
    ('negative','passed',{'note'}), ('denied','failed',{'failed'}),
    ('missing','unknown',{'failed','insufficient'}), ('conflict','unknown',{'insufficient'}),
    ('partial','failed',{'failed'}), ('server','unknown',{'insufficient'}),
])
def test_published_technical_impact(tmp_path,mode,outcome,expected):
    plan, receipt = case(mode)
    result = publisher['build_case'](tmp_path,plan,receipt,'technical',require_origin=True)
    step = result['steps'][0]
    assert step['status'] == outcome
    assert expected <= {item['status'] for item in step['findings']}
    assert result['status'] == ('observed' if expected == {'note'} else 'blocked')
    if outcome == 'unknown':
        assert step['write_state'] == 'write_outcome_unknown'
    if mode == 'noise':
        with pytest.raises(ValueError, match='E_CHROME_PAGE_OWNER'):
            publisher['build_case'](tmp_path, dict(plan, case_id='OTHER'), receipt, 'technical', require_origin=True)
    if mode == 'partial':
        assert step['write_result']['acceptance'] == 'accepted'


def test_cannot_rewrite_technical_evidence(tmp_path):
    plan, receipt = case('partial')
    step = receipt['steps'][0]
    event = step['readback']['interface_result']['events'][0]
    event['required']['attachments'] = True
    with pytest.raises(ValueError,match='E_CHROME'):
        publisher['build_case'](tmp_path,plan,receipt,'technical',require_origin=True)
    event['required']['attachments'] = False
    event['unauthorized'] = 'extra body'
    with pytest.raises(ValueError,match='E_CHROME'):
        publisher['build_case'](tmp_path,plan,receipt,'technical',require_origin=True)

def test_html_does_not_conceal_conflicting_replies(tmp_path, monkeypatch):
    import hashlib
    main = Path(__file__).resolve().parents[2] / 'ui-test'
    monkeypatch.syspath_prepend(str(main / 'scripts'))
    from ui_test_core.suite import selected_suite
    suite = selected_suite(main)
    plan, receipt = case('conflict')
    source = tmp_path / 'plan.json'
    source.write_bytes(json.dumps(plan).encode())
    digest = hashlib.sha256(source.read_bytes()).hexdigest()
    publisher['prepare'](suite, tmp_path, source, digest)
    receipt.update(run_id=plan['run_id'], plan_sha256=digest, started_at='2026-12-12T10:00:00+00:00',
                   ended_at='2026-12-12T10:00:01+00:00')
    file = tmp_path / 'receipt.json'
    file.write_bytes(json.dumps(receipt).encode())
    html = Path(publisher['seal'](suite, tmp_path, file)['report_html']).read_text(encoding='utf8')
    assert '自然请求 1' in html and '自然请求 2' in html
    assert '受理为真' in html and '受理为假' in html and 'HTTP 200' in html
    assert '禁止重提' in html


@pytest.mark.parametrize('mode', ['partial', 'denied'])
def test_conclusive_last_write_may_be_complete_and_failed(tmp_path, mode):
    plan, receipt = case(mode)
    actual = publisher['build_case'](tmp_path, plan, receipt, 'technical', require_origin=True)
    assert actual['attempt_progress'] == 'complete'
    assert actual['status'] == 'blocked'
    assert actual['steps'][0]['status'] == 'failed'
    plan['steps'].append(dict(plan['steps'][0], step_id='MORE'))
    stopped = publisher['build_case'](tmp_path, plan, receipt, 'technical', require_origin=True)
    assert stopped['attempt_progress'] == 'interrupted'

    legacy = publisher['build_case'](tmp_path, dict(plan, steps=plan['steps'][:1]),
                                     receipt, 'technical', require_origin=True, legacy_stop=True)
    assert legacy['attempt_progress'] == 'interrupted'


@pytest.mark.parametrize('mode', ['missing', 'conflict', 'server'])
def test_uncertain_terminal_dispatch_stays_interrupted(tmp_path, mode):
    plan, receipt = case(mode)
    actual = publisher['build_case'](tmp_path, plan, receipt, 'technical', require_origin=True)
    assert actual['attempt_progress'] == 'interrupted'
    assert actual['steps'][0]['write_state'] == 'write_outcome_unknown'
