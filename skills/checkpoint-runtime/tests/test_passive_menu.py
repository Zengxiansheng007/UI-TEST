"""Run both public checkpoint entry paths against real browser-generated menu traffic."""
from datetime import datetime, timezone
from hashlib import sha256
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

import pytest

SKILLS = Path(__file__).resolve().parents[2]
OWNER = SKILLS / 'checkpoint-runtime'
sys.path.insert(0, str(SKILLS / 'ui-test/tests'))
from passive_menu_site import menu_site


@pytest.mark.parametrize('mode', ['module-entry', 'function-button', 'bounded-evidence', 'invalid-json',
                                  'other-origin', 'form-query', 'wrong-module', 'redirected-module'])
def test_unsigned_menu_post(tmp_path, mode):
    button = mode != 'module-entry'
    reviewed = mode in {'bounded-evidence', 'invalid-json', 'other-origin', 'form-query', 'redirected-module'}
    with menu_site() as (url, ledger):
        root = tmp_path / 'runtime'
        shutil.copytree(OWNER / 'assets/fixtures/runtime-root', root)
        manifest = root / 'systems/demo-system/modules/requirement-pool/module.manifest.json'
        data = json.loads(manifest.read_bytes())
        if reviewed:
            url += {'bounded-evidence': '-repeat', 'invalid-json': '-invalid', 'other-origin': '-foreign',
                    'form-query': '-form', 'redirected-module': '-redirect'}[mode]
            data['readonly_post_signatures'] = [dict(method='POST', path_sha256=sha256(b'/bootstrap').hexdigest(),
                content_type='application/json', query_keys=[], body_keys=[], max_requests_per_session=1)]
            if mode == 'bounded-evidence':
                data['readonly_post_signatures'] *= 2  # Duplicate declarations must share one sampling limit.
            if mode in {'form-query', 'redirected-module'}:
                data['readonly_post_signatures'][0].update(content_type='application/x-www-form-urlencoded', query_keys=['view'], body_keys=['tag'])
        data.update(base_url=url, module_ready=dict(login_selector='#identity', feature_selectors=['h1', '#init'], ttl_seconds=60),
                    module_assertions=dict(title_contains='Menu fixture', url_contains='/entry', visible_text='Workspace ready'))
        item = data['function_buttons'][0]
        if mode == 'wrong-module':
            data['module_assertions']['visible_text'] = 'Another module'  # A same-named button exists on the wrong page.
        item.update(locator=dict(strategy='role', role='button', value='Open menu'),
                    result_assertions=dict(url_contains='/menu', visible_text='Menu from server'))
        manifest.write_text(json.dumps(data), encoding='utf8')
        packet = json.loads((SKILLS / 'ui-test/assets/fixtures/packet_valid.json').read_bytes())
        packet['scope'].update(system='demo-system', project_group='public-pilot', function='module-entry',
                               checkpoint='CP3-module-entry', environment='test', module_path=['requirement-pool'])
        packet['run']['started_at'] = datetime.now(timezone.utc).isoformat()
        ready = tmp_path / 'packet.json'
        ready.write_text(json.dumps(packet), encoding='utf8')
        report = tmp_path / 'report.json'
        cmd = [sys.executable, str(OWNER / 'scripts/run_checkpoint_runtime.py'),
               '--root', str(root), '--system-id', 'demo-system', '--module-id', 'requirement-pool',
               '--environment-alias', 'test', '--run-id', packet['run']['run_id'], '--ready-packet', str(ready),
               '--mode', 'live-public', '--report', str(report)]
        if button:
            cmd.extend(['--button-id', item['button_id'], '--node-path', shutil.which('node')])
        run = subprocess.run(cmd, env=dict(os.environ, UI_TEST_SUITE=str(SKILLS / 'ui-test'),
                             UI_TEST_BROWSER_CHANNEL='msedge'), capture_output=True, timeout=90)
        bootstrap = '/bootstrap?view=a&view=b' if mode in {'form-query', 'redirected-module'} else '/bootstrap'
        assert ledger.count(('POST', bootstrap)) == (2 if mode == 'bounded-evidence' else 1), (ledger, run.stderr)
        result = json.loads(report.read_bytes())
        wrong_page = mode in {'wrong-module', 'redirected-module'}
        assert (run.returncode, result['result']) == ((1, 'failed') if wrong_page else (0, 'passed')), (run.stderr, result)
        assert ledger.count(('POST', '/menu')) == int(button and not wrong_page)
        assert ('POST', '/submit') not in ledger
        if reviewed:
            samples = result['playwright']['semantic_readonly_post_decisions']
            expected = ['evidence-matched'] if mode in {'bounded-evidence', 'form-query'} else []
            assert [sample['decision'] for sample in samples] == expected
