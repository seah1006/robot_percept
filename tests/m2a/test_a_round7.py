"""R7's registered split and experimental lift routing."""
import hashlib
from collections import Counter
from types import SimpleNamespace

import numpy as np
import pytest

from m2a.sim.skill_bench import HOLDOUT_BASE_SEED, all_trials, make_trial, run_trial
from m2a.sim.skills import (
    MODES, SkillRunner, _ContinuousLiftRunner, _LowerCarryFallbackRunner, _ShortFirstHoldRunner,
    _SupportedUprightRunner, _VerticalExitRunner, _VerticalUprightRunner, _CarryBridgeRunner,
)


def test_holdout_seed_manifest():
    tuning, holdout = all_trials(2), all_trials(2, seed_base=HOLDOUT_BASE_SEED)
    key = lambda row: tuple(row[k] for k in ('part_id', 'source', 'dest', 'clutter', 'rep', 'arm'))
    assert Counter(map(key, tuning)) == Counter(map(key, holdout))
    ht = sorted(row['seed'] for row in holdout)
    assert len(ht) == len(set(ht)) == 384
    assert set(ht).isdisjoint(row['seed'] for row in tuning)
    assert hashlib.sha256(''.join(f'{s}\n' for s in ht).encode()).hexdigest() == (
        'f196c6abcdc69751931a4a0c62baee020c54dcfb59b7c1565795c3c116f7f4d1')


@pytest.mark.parametrize('mode', MODES)
@pytest.mark.parametrize('legacy', (False, True))
def test_only_nonlegacy_p_gate_uses_streamed_lift(mode, legacy):
    runner = _ContinuousLiftRunner(SimpleNamespace(grasp_slips={'right': 3}), mode)
    runner.legacy_place = legacy
    calls = []
    runner._move = lambda *a, **kw: calls.append((a, kw))
    assert runner._execute_lift('right', [1, 2, 3], 3) is None
    assert [a for a, _ in calls] == [('right', i, .24) for i in (1, 2, 3)]
    expected = [False, False, True] if mode == 'P-gate' and not legacy else [True] * 3
    assert [kw.get('settle', True) for _, kw in calls] == expected


@pytest.mark.parametrize('slip, motion_error, expected', (
    (True, None, 'GRASP_SLIP'), (True, 'COLLISION', 'GRASP_SLIP'),
    (False, 'COLLISION', 'COLLISION'), (False, 'TIMEOUT', 'TIMEOUT')))
def test_candidate_stops_after_gate_drop_or_motion_failure(slip, motion_error, expected):
    env = SimpleNamespace(grasp_slips={'left': 0})
    runner = _ContinuousLiftRunner(env, 'P-gate')
    calls = []

    def move(*args, **kwargs):
        calls.append(args)
        env.grasp_slips['left'] += slip
        return motion_error

    runner._move = move
    assert runner._execute_lift('left', [1, 2, 3], 0) == expected
    assert calls == [('left', 1, .24)]


def test_short_first_hold_retains_second_and_final_tracking():
    runner = _ShortFirstHoldRunner(SimpleNamespace(grasp_slips={'right': 0}), 'P-gate')
    calls = []
    runner._move = lambda *a, **kw: calls.append((a, kw))
    assert runner._execute_lift('right', [1, 2, 3], 0) is None
    assert calls == [(('right', 1, .24), {'dwell_s': .16}),
                     (('right', 2, .24), {}), (('right', 3, .24), {})]


@pytest.mark.parametrize('mode, legacy, has_slot, base_plan, expect_fallback', (
    ('P-gate', False, True, None, True),
    ('P-gate', False, False, None, False),
    ('P-gate', False, True, 'base', False),
    ('P-gate', True, True, None, False),
    ('P-phys', False, True, None, False),
    ('P-oracle', False, True, None, False),
))
def test_lower_carry_only_retries_no_ik_with_free_slot(monkeypatch, mode, legacy, has_slot,
                                                       base_plan, expect_fallback):
    calls = []

    def plan(self, arm, oid, target, tray, **kwargs):
        calls.append(kwargs)
        self.events['place_free_yaws'] = int(has_slot)
        return 'fallback' if kwargs else base_plan

    monkeypatch.setattr(SkillRunner, '_plan_place', plan)
    runner = _LowerCarryFallbackRunner(None, mode)
    runner.legacy_place = legacy
    assert runner._plan_place('right', 'o0', 'T2', True) == ('fallback' if expect_fallback else base_plan)
    assert calls == ([{}, {'carry_bottom': .075}] if expect_fallback else [{}])


def test_trace_reads_state_without_changing_outcome():
    trial = make_trial('P04', 'left_zone', 'T3', 0, 1)
    base, traced = run_trial(trial), run_trial(trial, trace=True)
    assert traced['stage'] != 'error', traced['reason']
    assert (traced['ok'], traced['stage'], traced['reason'], traced['final']) == (
        base['ok'], base['stage'], base['reason'], base['final'])
    lift = traced['skills']['grasp_lift']['events']['r7_lift_end']
    assert len(lift['object_in_grip_quat_wxyz']) == 4
    assert len(lift['relative_omega_grip_rad_s']) == 3
    assert traced['skills']['place']['events']['r7_place_steps']


@pytest.mark.parametrize('pid, tray, low_plan, want_retry', (
    ('P04', False, 'low', True), ('P06', False, None, True),
    ('P04', True, 'low', False), ('P03', False, 'low', False)))
def test_upright_prefers_valid_low_plan_and_preserves_fallback(monkeypatch, pid, tray, low_plan, want_retry):
    calls = []

    def plan(self, arm, oid, target, tray, **kwargs):
        calls.append(kwargs)
        return low_plan if kwargs else 'baseline'

    monkeypatch.setattr(SkillRunner, '_plan_place', plan)
    runner = _SupportedUprightRunner(SimpleNamespace(object_parts={'o0': pid}), 'P-gate')
    assert runner._plan_place('right', 'o0', 'T2', tray) == (low_plan if want_retry and low_plan else 'baseline')
    assert calls == (([{'low_upright': True}] if want_retry else []) +
                     ([] if want_retry and low_plan else [{}]))


@pytest.mark.parametrize('clear, usable, count', ((True, False, 1), (False, True, 2), (False, False, 4)))
def test_vertical_exit_checks_original_sweep_then_rise_and_transition(clear, usable, count):
    model = SimpleNamespace(geom=lambda name: SimpleNamespace(id=1), ngeom=2, geom_contype=[1, 1])
    data = SimpleNamespace(ctrl=np.zeros(1), site=lambda name: SimpleNamespace(xmat=np.eye(3)))
    env = SimpleNamespace(model=model, data=data, arm_act={'right': [0]},
                          layout={'trays': {'T3': {}}}, T_world_table=np.eye(4))
    runner = _VerticalExitRunner(env, 'P-gate')
    previews = []
    rises = []

    def preview(arm, path, geoms):
        previews.append(path)
        return clear if len(previews) == 1 else usable

    def segment(arm, start, goal, R, q, count):
        rises.append(goal - start)
        assert np.array_equal(R, np.eye(3))
        return [np.array([1.]), np.array([2.])]

    runner._fixture_free, runner._segment = preview, segment
    ans = runner._carry_prefix('right', np.zeros(3), np.array([3.]))
    assert len(previews) == count
    if usable:
        assert len(ans) == 2 and np.array_equal(ans[-1][0], [2.])
        assert np.array_equal(previews[1][-1], [3.])
        assert np.array_equal(rises[0], [0, 0, .035])
    else:
        assert not ans


def test_combined_exposes_both_candidate_hooks():
    assert _VerticalUprightRunner._carry_prefix is _VerticalExitRunner._carry_prefix
    assert _VerticalUprightRunner._plan_place is _SupportedUprightRunner._plan_place


@pytest.mark.parametrize('mode, legacy', (('P-phys', False), ('P-oracle', False), ('P-gate', True)))
def test_bridge_does_not_touch_disabled_modes(mode, legacy):
    runner = _CarryBridgeRunner(None, mode)
    runner.legacy_place = legacy
    assert runner._carry_prefix('right', None, None) == []
