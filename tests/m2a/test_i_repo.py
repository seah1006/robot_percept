"""Repository checks for the README and the M2A command wrapper."""

import os
from pathlib import Path
import re
import subprocess
from urllib.parse import unquote, urlsplit

import pytest


ROOT = Path(__file__).resolve().parents[2]
README = ROOT / 'm2a' / 'README.md'
NOTES = README.parent / 'notes'
CLI = ROOT / 'tools' / 'm2a' / 'm2a.sh'


def test_readme_relative_links_exist():
    links = re.findall(r'\[[^\]\n]+\]\(([^)\s]+)\)', README.read_text(encoding='utf-8'))
    relative_paths = []
    for link in links:
        uri = urlsplit(link)
        if not uri.scheme and not uri.netloc and uri.path and not uri.path.startswith('/'):
            relative_paths.append(unquote(uri.path))
    assert relative_paths
    missing = [link for link in relative_paths if not (README.parent / link).exists()]
    assert not missing, f'깨진 README 상대 링크: {missing}'


def _table_rows(path):
    return [tuple(cell.strip() for cell in line.strip('|').split('|'))
            for line in path.read_text(encoding='utf-8').splitlines() if line.startswith('|')]


def test_readme_sealed_results_match_source():
    source_name = 'wse_test_report.md'
    sealed = NOTES / source_name
    readme = [row for row in _table_rows(README) if row[-1] == f'[봉인 결과](notes/{source_name})']
    assert readme
    expected = [(config, success, progress) for config, success, _, progress, *_ in _table_rows(sealed)
                if re.fullmatch(r'\d+ \[.*\]', success)]
    assert [row[:3] for row in readme] == expected


@pytest.mark.parametrize(('report', 'values'), [
    ('REPORT.md', ('0~3%',)),
    ('wse_test_report.md', ('+0.003', '[−0.044, +0.048]')),
    ('wse_test_report.md', ('−0.076', '[−0.113, −0.042]')),
    ('wsr9_report.md', ('2,032/2,400 (84.7%)',)),
    ('wsr9_report.md', ('62/2,400 (2.6%)',)),
    ('wsr9_report.md', ('363/478', '94')),
    ('wsa_report.md', ('17/20',)),
    ('wsa_r9_results.md', ('140→143', '118→121')),
    ('wsa_report.md', ('1→4→4',)),
    ('wsg4_report.md', ('86.2%', '31.9%')),
    ('wsf_report.md', ('35/40', '21/40')),
])
def test_readme_sampled_claims_reference_their_source(report, values):
    source = (NOTES / report).read_text(encoding='utf-8').splitlines()
    linked = [line for line in README.read_text(encoding='utf-8').splitlines()
              if f'(notes/{report})' in line]
    assert any(all(value in line for value in values) for line in source)
    assert any(all(value in line for value in values) for line in linked)


def _run_cli(*args, cwd, cli=CLI, env=None):
    return subprocess.run(['bash', str(cli), *args], cwd=cwd, env=env, check=False,
                          capture_output=True, encoding='utf-8')


def test_wrapper_help_works_outside_repo_without_python(tmp_path):
    result = _run_cli('--help', cwd=tmp_path, env={**os.environ, 'M2A_PYTHON': '/nonexistent'})
    assert result.returncode == 0, result.stderr
    assert all(command in result.stdout for command in ('test', 'demo', 'demo-stop', 'check', 'eval-dev'))


@pytest.fixture
def isolated_cli(tmp_path):
    # Model both the I1-only checkout and the integrated demo without running any server.
    cli = tmp_path / 'checkout' / 'tools' / 'm2a' / CLI.name
    cli.parent.mkdir(parents=True)
    cli.write_bytes(CLI.read_bytes())
    return cli


@pytest.mark.parametrize(('command', 'script'), [
    ('demo', 'demo_start.sh'), ('demo-stop', 'demo_stop.sh'), ('check', 'demo_check.sh'),
])
def test_wrapper_handles_missing_demo_and_preserves_arguments(command, script, isolated_cli, tmp_path):
    missing = _run_cli(command, cwd=tmp_path, cli=isolated_cli)
    assert missing.returncode != 0
    assert script in missing.stderr and 'H3-lite' in missing.stderr

    (isolated_cli.parent / script).write_text('printf "%s\\n" "$PWD" "$@"\n', encoding='utf-8')
    forwarded = _run_cli(command, '--flag', '공백 있는 값', cwd=tmp_path, cli=isolated_cli)
    assert forwarded.returncode == 0, forwarded.stderr
    assert forwarded.stdout.splitlines() == [str(tmp_path / 'checkout'), '--flag', '공백 있는 값']


@pytest.mark.parametrize('option', ['--final-test', '--final', '--seal=manifest.json', '--sea'])
def test_eval_dev_rejects_sealed_options_before_python(option, tmp_path):
    result = _run_cli('eval-dev', option, cwd=tmp_path,
                      env={**os.environ, 'M2A_PYTHON': '/nonexistent'})
    assert result.returncode != 0
    assert '허용되지 않는 옵션' in result.stderr and option in result.stderr


def test_eval_dev_forwards_real_batch_options_inside_lock(tmp_path):
    # Print argv instead of opening the shared lock or starting a simulation.
    fake_flock = tmp_path / 'flock'
    fake_flock.write_text('#!/bin/bash\nprintf "%s\\n" "$PYTHONPATH" "$@"\n', encoding='utf-8')
    fake_flock.chmod(0o700)
    env = {**os.environ, 'PATH': f'{tmp_path}{os.pathsep}{os.environ["PATH"]}', 'M2A_PYTHON': '/bin/bash'}
    result = _run_cli('eval-dev', '--end', '10001', '--perception', 'O3-depth', cwd=tmp_path, env=env)
    assert result.returncode == 0, result.stderr
    argv = result.stdout.splitlines()
    assert argv[:7] == [str(ROOT), '-w', '900', '/tmp/rp_measure.lock', '/bin/bash', '-m', 'm2a.run.batch']
    assert argv[-4:] == ['--end', '10001', '--perception', 'O3-depth']
