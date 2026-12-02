"""Round 9 opt-in grasp tracing and lift/closure candidates."""
from types import SimpleNamespace

import numpy as np
import pytest

from m2a.sim.skill_bench import make_trial, run_trial
from m2a.sim.skills import (
    SkillRunner, _P05M15Zm5Runner, _P05M15Zp5Runner,
    _P05M25Zm5Runner, _P05M25Zp5Runner, _SettleCloseRunner, _SlowLiftRunner,
)


def test_default_step_keeps_original_batching():
    calls = []
    runner = SkillRunner(SimpleNamespace(step=lambda n: calls.append(n)), 'P-gate')
    runner._step_with_r9_trace(17)
    assert calls == [17]


def test_default_trial_is_byte_identical_to_explicit_baseline():
    trial = make_trial('P06', 'left_zone', 'T2', 0, 0)
    implicit = run_trial(trial)
    explicit = run_trial(trial, variant='baseline')
    for row in (implicit, explicit):
        row.pop('wall_s', None)
        for skill in row.get('skills', {}).values():
            skill.pop('t_ms', None)
    assert implicit == explicit


def test_r9_trace_is_read_only_and_has_per_step_schema():
    trial = make_trial('P04', 'left_zone', 'T3', 0, 1)
    base, traced = run_trial(trial), run_trial(trial, trace=True)
    assert traced['stage'] != 'error', traced.get('reason')
    assert (traced['ok'], traced['stage'], traced['reason'], traced['final']) == (
        base['ok'], base['stage'], base['reason'], base['final'])
    steps = traced['skills']['grasp_lift']['events']['r9_grasp_steps']
    assert steps and {'closure', 'lift'} <= {row['phase'] for row in steps}
    expected = {'time_s', 'phase', 'target_fingers', 'hand_q', 'hand_ctrl', 'hand_error',
                'hand_qvel', 'wrist_vz_T_m_s', 'wrist_az_T_m_s2', 'weld_active'}
    assert set(steps[0]) == expected
    assert len(steps[0]['hand_q']) == len(steps[0]['hand_ctrl']) == 7
    assert all(b['time_s'] > a['time_s'] for a, b in zip(steps, steps[1:]))


def test_slow_lift_only_changes_enabled_p_gate_timing():
    runner = _SlowLiftRunner(SimpleNamespace(grasp_slips={'right': 0}), 'P-gate')
    runner.legacy_place = False
    calls = []
    runner._move = lambda *a, **kw: calls.append((a, kw))
    assert runner._execute_lift('right', [1, 2, 3], 0) is None
    assert calls == [(('right', q, .48), {}) for q in (1, 2, 3)]

    runner.mode = 'P-phys'
    calls.clear()
    assert runner._execute_lift('right', [1], 0) is None
    assert calls == [(('right', 1, .24), {})]


def test_settle_close_is_opt_in_hook():
    assert SkillRunner(None, 'P-gate')._after_close('left', 'o0', 0) is None
    assert _SettleCloseRunner._after_close is not SkillRunner._after_close


@pytest.mark.parametrize('cls,lateral,dz', (
    (_P05M15Zm5Runner, -.015, -.005), (_P05M15Zp5Runner, -.015, .005),
    (_P05M25Zm5Runner, -.025, -.005), (_P05M25Zp5Runner, -.025, .005),
))
def test_p05_offsets_are_part_and_mode_scoped(cls, lateral, dz):
    runner = cls(None, 'P-gate')
    runner.legacy_place = False
    profile = {'offset_hand_m': [1., 2., 3.], 'grasp_dz': .25}
    assert np.array_equal(runner._profile_offset('P05', profile), [0., 0., lateral])
    assert runner._profile_grasp_dz('P05', profile) == dz
    assert runner._profile_offset('P04', profile) == profile['offset_hand_m']
    assert runner._profile_grasp_dz('P04', profile) == .25
    runner.mode = 'P-oracle'
    assert runner._profile_offset('P05', profile) == profile['offset_hand_m']
    assert runner._profile_grasp_dz('P05', profile) == .25
