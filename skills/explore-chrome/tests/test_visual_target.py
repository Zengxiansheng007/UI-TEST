import runpy
from pathlib import Path

import pytest

publisher = runpy.run_path(str(Path(__file__).parents[1] / 'scripts/publish.py'))
target = dict(strategy='icon', scope='Inbox', name='Refresh')
step = dict(step_id='icon', action='click', target=target, intent='Refresh Inbox', expected_result='Updated',
            capture_viewport=True, verify={'visible': dict(selector='output', text='Updated', before_text='Idle')})


def test_visual_plan_and_blocked_receipt_preserve_exact_target_and_zero_clicks(tmp_path):
    case = dict(case_id='icon', branch_id='main', attempt_ref='1', target_url='http://127.0.0.1:8222/')
    canvas = {**step, 'target': {**target, 'strategy': 'viewport'}, 'allow_click_at': True}
    for current in (step, canvas):
        publisher['validate_case']({**case, 'steps': [current]})
        evidence = dict(target=current['target'], host=dict(source='chrome-devtools-mcp', version='fixture', tools=[]))
        row = dict(status='blocked', reason='Missing tool', image_missing_reason='No capture', visual_evidence=evidence)
        result = publisher['recorded_step'](current, row, {}, tmp_path, {}, require_origin=True)
        assert result['visual_evidence'] == evidence
        assert result['action_count'] == 0
        for patch in (dict(max_actions=2), dict(action='read'), dict(target={**current['target'], 'scope': ''})):
            with pytest.raises(ValueError, match='E_CHROME_PLAN_TARGET_SCOPE'):
                publisher['validate_case']({**case, 'steps': [{**current, **patch}]})


def test_icon_receipt_cannot_use_another_region_or_an_unadvertised_click(tmp_path):
    import base64
    png = base64.b64decode('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+aoloAAAAASUVORK5CYII=')
    (tmp_path/'icon-before.png').write_bytes(png)
    record = publisher['recorded_step']
    evidence = dict(target=target, host=dict(source='chrome-devtools-mcp', version='fixture',
                                            tools=['take_snapshot', 'click', 'take_screenshot']),
                    before=dict(image='icon-before.png', receipt='image', width=1, height=1),
                    viewport=dict(width=1, height=1, scale=1, dpr=1),
                    confirmed=dict(scope='Inbox', name='Refresh', count=1),
                    view=dict(scope='Inbox', count=1, hit=True))
    locator = dict(strategy='icon', pageId=5, uid='1_4', snapshot_receipt_ref='snapshot',
                   snapshot_excerpt='uid=1_3 region "Inbox"\nuid=1_4 button', basis='Inbox / Refresh')
    row = dict(status='unknown', action_tool='click', reason='connection lost', image_missing_reason='closed',
               visual_evidence=evidence, locator=locator,
               before_readback=dict(selector='output', actual='Idle', verification_actor='playwright'))
    result = record(step, row, dict(pageId=5), tmp_path, {}, require_origin=True)
    assert result['action_count'] == 1
    assert result['images'][0]['point'] == 'before'
    assert result['write_state'] == 'write_outcome_unknown'
    for patch in (dict(view={**evidence['view'], 'scope': 'Drafts'}),
                  dict(host={**evidence['host'], 'tools': ['take_snapshot']}),
                  dict(before={**evidence['before'], 'width': 60}, viewport={**evidence['viewport'], 'width': 60})):
        with pytest.raises(ValueError, match='E_CHROME_STEP'):
            record(step, {**row, 'visual_evidence': {**evidence, **patch}}, dict(pageId=5),
                   tmp_path, {}, require_origin=True)
