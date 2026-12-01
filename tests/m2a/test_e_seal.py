import json
from pathlib import Path

import pytest

from m2a.run import batch, seal


def test_dev_assignment_regression():
    situations = ('standard', 'missing', 'pretray', 'stacked', 'reach')
    for seed in range(10000, 10200):
        offset = seed - 10000
        old = ('L2' if offset % 6 == 0 or offset % 30 == 13 else 'L1',
               situations[offset % len(situations)])
        assert seal.assignment(seed, 'dev') == old


def test_canonical_hashing_is_deterministic():
    left = {'한글': [3, {'b': 2, 'a': 1}], 'z': False}
    right = {'z': False, '한글': [3, {'a': 1, 'b': 2}]}
    assert seal.canonical_bytes(left) == seal.canonical_bytes(right)
    assert seal.canonical_sha256(left) == seal.canonical_sha256(right)


def _fake_git(commit='abc123', dirty=''):
    def run(*args):
        if args == ('status', '--porcelain'):
            return dirty
        if args == ('rev-parse', 'HEAD'):
            return commit
        raise AssertionError(args)
    return run


def _patch_seal_inputs(monkeypatch, commit='abc123'):
    monkeypatch.setattr(seal, '_git', _fake_git(commit))
    monkeypatch.setattr(seal, '_generator_sha256', lambda: 'g' * 64)
    monkeypatch.setattr(seal.generator, 'generate',
                        lambda seed, level, situation, split, final_test=False: {
                            'seed': seed, 'level': level, 'situation': situation,
                            'split': split, 'final_test': final_test})


def test_create_refuses_dirty_tree(monkeypatch, tmp_path):
    monkeypatch.setattr(seal, '_git', _fake_git(dirty='?? dirty'))
    monkeypatch.setattr(seal.generator, 'generate', lambda *a, **kw: pytest.fail('must not generate'))
    with pytest.raises(RuntimeError, match='clean git tree'):
        seal.create(tmp_path/'seal.json')


def test_create_refuses_existing_file(monkeypatch, tmp_path):
    out = tmp_path/'seal.json'
    out.write_text('{}')
    monkeypatch.setattr(seal, '_git', lambda *a: pytest.fail('must check existence first'))
    monkeypatch.setattr(seal.generator, 'generate', lambda *a, **kw: pytest.fail('must not generate'))
    with pytest.raises(FileExistsError, match='overwrite'):
        seal.create(out)


def test_verify_detects_changed_spec_hash(monkeypatch, tmp_path):
    _patch_seal_inputs(monkeypatch)
    out = tmp_path/'seal.json'
    seal.create(out)
    original = seal.generator.generate

    def changed(seed, *args, **kwargs):
        spec = original(seed, *args, **kwargs)
        if seed == 90042:
            spec['changed'] = True
        return spec

    monkeypatch.setattr(seal.generator, 'generate', changed)
    with pytest.raises(RuntimeError, match='scene specification hash mismatch'):
        seal.verify(out)


def test_verify_detects_changed_commit(monkeypatch, tmp_path):
    _patch_seal_inputs(monkeypatch, commit='old')
    out = tmp_path/'seal.json'
    seal.create(out)
    monkeypatch.setattr(seal, '_git', _fake_git(commit='new'))
    with pytest.raises(RuntimeError, match='commit mismatch'):
        seal.verify(out)


def _assert_cli_error(argv, match, capsys):
    with pytest.raises(SystemExit):
        batch.main(argv)
    assert match in capsys.readouterr().err


def test_batch_final_test_refuses_missing_seal(capsys):
    _assert_cli_error(['--final-test', '--start', '90000', '--end', '90099'],
                      '--final-test requires --seal', capsys)


def test_batch_final_test_refuses_subset(capsys, tmp_path):
    _assert_cli_error(['--final-test', '--start', '90000', '--end', '90098',
                       '--seal', str(tmp_path/'seal.json')],
                      'complete seed range', capsys)


def test_batch_final_test_refuses_non_preregistered(monkeypatch, capsys, tmp_path):
    monkeypatch.setattr(seal, 'verify', lambda path: pytest.fail('must validate pair first'))
    _assert_cli_error(['--final-test', '--start', '90000', '--end', '90099',
                       '--seal', str(tmp_path/'seal.json'), '--configs', 'B4', '--perception', 'O0'],
                      'not preregistered', capsys)


def test_batch_final_test_refuses_excluded(monkeypatch, capsys, tmp_path):
    monkeypatch.setattr(seal, 'verify', lambda path: pytest.fail('must validate exclusion first'))
    _assert_cli_error(['--final-test', '--start', '90000', '--end', '90099',
                       '--seal', str(tmp_path/'seal.json'), '--configs', 'learned-policy',
                       '--perception', 'O3-knn'], 'excluded from sealed test', capsys)


def test_batch_final_test_refuses_second_run(monkeypatch, capsys, tmp_path):
    manifest_path = tmp_path/'seal.json'
    manifest_path.write_text('{}')
    monkeypatch.setattr(batch, 'SEAL_RUNS_DIR', tmp_path/'markers')
    monkeypatch.setattr(seal, 'verify', lambda path: {'overall_sha256': 'o' * 64})
    marker = batch.SEAL_RUNS_DIR/'B1__O0.started'
    marker.parent.mkdir()
    marker.write_text('{}')
    _assert_cli_error(['--final-test', '--start', '90000', '--end', '90099',
                       '--seal', str(manifest_path), '--configs', 'B1', '--perception', 'O0',
                       '--runs-dir', str(tmp_path/'runs')], 'already started', capsys)


def test_dev_job_tuple_remains_backward_compatible(monkeypatch):
    seen = {}

    def fake_run(*args, **kwargs):
        seen['args'] = args
        seen['kwargs'] = kwargs
        return {'ok': True}

    monkeypatch.setattr(batch, 'run_episode', fake_run)
    old_job = (10000, 'L2', 'standard', 'B1', 3, None, 'P-gate', True, 'O0', True, True)
    assert batch._job(old_job) == {'ok': True}
    assert seen['args'][:2] == (10000, 'dev')
    assert seen['kwargs']['final_test'] is False


def test_final_job_passes_test_split_and_final_flag(monkeypatch):
    seen = {}

    def fake_run(*args, **kwargs):
        seen['args'] = args
        seen['kwargs'] = kwargs
        return {'ok': True}

    monkeypatch.setattr(batch, 'run_episode', fake_run)
    job = (90000, 'L2', 'standard', 'B1', 3, None, 'P-gate', True, 'O0', True, True,
           'test', True)
    assert batch._job(job) == {'ok': True}
    assert seen['args'][:2] == (90000, 'test')
    assert seen['kwargs']['final_test'] is True
