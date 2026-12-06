"""The server ledger, visible menu and push are independent of the two stage reports."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

import pytest

SKILLS = Path(__file__).resolve().parents[1] / 'skills'
CORE = SKILLS / 'ui-test'
FIXTURES = Path(__file__).parent / 'fixtures'
sys.path.insert(0, str(CORE / 'tests'))
from passive_menu_site import menu_site


@pytest.mark.parametrize('stage', ['explore', 'formal', 'pycharm'])
@pytest.mark.parametrize('deny', [False, True], ids=['success', 'server-denied'])
def test_native_menu_traffic(stage, deny, tmp_path):
    with menu_site(deny=deny) as (url, ledger):
        env = dict(os.environ, UI_TEST_SUITE=str(CORE), MENU_FIXTURE_URL=url, TEST_PYTHON=sys.executable,
                   PYTHONPATH=os.pathsep.join([str(CORE), str(CORE / 'scripts'), str(CORE / 'tests')]))
        if stage == 'explore':
            env.setdefault('UI_TEST_MIDSCENE_PACKAGE', 'D:/midscene/package.json')
            entry = shutil.copy(FIXTURES / 'passive_menu_stage.cjs', tmp_path)
            cmd = [shutil.which('node'), entry]
        else:
            project = json.loads((CORE / 'assets/fixtures/specified-runner/project.json').read_bytes())
            project.pop('semantic_post_signatures')  # No traffic signatures have been configured.
            (tmp_path / 'ui-test.project.yaml').write_text(json.dumps(project), encoding='utf8')
            hooks = SKILLS / 'playwright-run/tests/fixtures/read_only_hooks.py'
            (tmp_path / 'conftest.py').write_text("from pathlib import Path\n"
                "pytest_plugins = ['scripts.ui_test_core.pytest_runtime_plugin']\n"
                "def pytest_ui_test_execution_evidence_root(): return str(Path.cwd()/'evidence')\n" + hooks.read_text(encoding='utf8'), encoding='utf8')
            shutil.copy(FIXTURES / 'passive_menu_case.py', tmp_path / 'test_local.py')
            cmd = [sys.executable, str(SKILLS / 'playwright-run/scripts/run.py'), '--task-ref', str(tmp_path / 'formal.json'),
                   '--batch-ref', 'native', '--node', 'test_local.py::test_load_menu']
            if stage == 'pycharm':
                helper = Path(os.environ.get('UI_TEST_PYCHARM_HELPER',
                    'C:/Program Files/JetBrains/PyCharm 2025.3/plugins/python-ce/helpers/pycharm/_jb_pytest_runner.py'))
                if not helper.is_file():
                    pytest.skip('PyCharm pytest helper is not installed on this host')
                cmd = [sys.executable, str(helper), '--target', 'test_local.py::test_load_menu', '--', '-q']
        proc = subprocess.run(cmd, cwd=tmp_path, env=env, capture_output=True, timeout=150)
        logs = (proc.stdout, proc.stderr, [p.read_text(encoding='utf8', errors='replace')[-1700:] for p in tmp_path.rglob('pytest.log')])
        assert ledger.count(('POST', '/menu')) == 1, (ledger, logs)
        assert ledger.count(('POST', '/bootstrap')) == 1 and ledger.count(('GET', '/updates')) == int(not deny)
        assert [('POST', '/bootstrap'), ('POST', '/menu')] == [entry for entry in ledger if entry[0] == 'POST']
        if stage == 'explore':
            assert proc.returncode == 0, logs
            observed = json.loads(proc.stdout.splitlines()[-1])
            assert observed['actual'] == ('Menu unavailable (403)' if deny else 'Menu from server / Push arrived')
            assert observed['status'] == ('blocked' if deny else 'observed') and observed['report'].startswith('file:')
        else:
            assert (proc.returncode != 0) == deny, logs
            report, = tmp_path.rglob('execution-summary.json')
            case, = json.loads(report.read_bytes())['cases']
            assert case['status'] == ('failed' if deny else 'passed') and case['run_result_hash']
            if deny:
                assert 'Menu unavailable (403)' in str(logs)
