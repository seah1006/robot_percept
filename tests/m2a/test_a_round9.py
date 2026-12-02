"""Round 9 opt-in grasp tracing and lift/closure candidates."""
from types import SimpleNamespace

import numpy as np
import pytest

from m2a.run import batch
from m2a.sim.skill_bench import make_trial, run_trial
from m2a.sim.skills import (
    SkillRunner, _HoldOnAttachRunner, _HoldOnAttachD02Runner, _HoldOnAttachD10Runner,
    _HoldOnAttachD10NoP05Runner, _R9BridgeRunner, _CarryBridgeRunner,
    _P05M15Zm5Runner, _P05M15Zp5Runner, _P05M25Zm5Runner, _P05M25Zp5Runner,
    _SettleCloseRunner, _SlowLiftRunner,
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


@pytest.mark.parametrize('cls,delta', (
    (_HoldOnAttachD02Runner, .02), (_HoldOnAttachRunner, .05), (_HoldOnAttachD10Runner, .10)))
def test_hold_on_attach_targets_current_q_plus_closing_delta(cls, delta):
    q = np.array([.1, .2, .3, -.4, -.5, -.6, -.7])
    model = SimpleNamespace(
        actuator_trnid=np.column_stack((np.arange(7), np.zeros(7, dtype=int))),
        jnt_qposadr=np.arange(7),
        actuator_ctrlrange=np.array([[-2., 2.]] * 7),
    )
    env = SimpleNamespace(hand_act={'left': np.arange(7)}, model=model,
                          data=SimpleNamespace(qpos=q.copy()))
    runner = cls(env, 'P-gate'); runner.legacy_place = False
    profile = {'close': [0, .64, 1.32, -1.05, -1.3, -1.05, -1.3],
               'close_from_open': False}
    expected = q + delta * np.array([0, 1, 1, -1, -1, -1, -1])
    assert np.allclose(runner._ctrl_on_attach('left', 'o0', profile), expected)
    runner.mode = 'P-phys'
    assert runner._ctrl_on_attach('left', 'o0', profile) is None


def test_hold_on_attach_d10_no_p05_is_part_scoped():
    profile = {'close': [0, .64, 1.32, -1.05, -1.3, -1.05, -1.3],
               'close_from_open': False}
    model = SimpleNamespace(
        actuator_trnid=np.column_stack((np.arange(7), np.zeros(7, dtype=int))),
        jnt_qposadr=np.arange(7), actuator_ctrlrange=np.array([[-2., 2.]] * 7))
    env = SimpleNamespace(hand_act={'left': np.arange(7)}, model=model,
                          data=SimpleNamespace(qpos=np.zeros(7)), object_parts={'p05': 'P05', 'p01': 'P01'})
    runner = _HoldOnAttachD10NoP05Runner(env, 'P-gate'); runner.legacy_place = False
    assert runner._ctrl_on_attach('left', 'p05', profile) is None
    assert runner._ctrl_on_attach('left', 'p01', profile) is not None


@pytest.mark.parametrize('name,cls', (
    ('hold_on_attach_d10_noP05', _HoldOnAttachD10NoP05Runner), ('r9_bridge', _R9BridgeRunner)))
def test_batch_skill_variant_is_dev_only(monkeypatch, capsys, name, cls):
    monkeypatch.setenv(batch.SKILL_VARIANT_ENV, name)
    assert batch._skill_runner_factory() is cls
    with pytest.raises(SystemExit):
        batch.main(['--final-test', '--start', '90000', '--end', '90099'])
    assert '--final-test does not allow M2A_SKILL_VARIANT' in capsys.readouterr().err


def test_r9_bridge_exposes_both_original_hooks():
    assert _R9BridgeRunner._ctrl_on_attach is _HoldOnAttachD10NoP05Runner._ctrl_on_attach
    assert _R9BridgeRunner._carry_prefix is _CarryBridgeRunner._carry_prefix


def test_batch_default_skill_factory_is_unchanged(monkeypatch):
    monkeypatch.delenv(batch.SKILL_VARIANT_ENV, raising=False)
    assert batch._skill_runner_factory() is None


def test_hold_on_attach_ctrl_is_not_overwritten_after_weld():
    trial = make_trial('P01', 'left_zone', 'T2', 0, 0)
    row = run_trial(trial, variant='hold_on_attach', trace=True)
    assert row['skills']['grasp_lift']['ok'], row
    events = row['skills']['grasp_lift']['events']
    held = [s['hand_ctrl'] for s in events['r9_grasp_steps'] if s['weld_active']]
    assert held and all(np.allclose(ctrl, events['hold_on_attach_ctrl']) for ctrl in held)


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
