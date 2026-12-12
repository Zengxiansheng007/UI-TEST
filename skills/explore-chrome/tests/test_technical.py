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
