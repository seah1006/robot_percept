#!/usr/bin/env bash
# Use under systemd-run --user ... -p MemoryMax=5G. Re-run any named phase.
set -euo pipefail
cd /home/user/work/rp_m2a_a7
mkdir -p runs
phase=${1:-all}
exec >"runs/a7_${phase}.log" 2>&1
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
P="$HOME/anaconda3/envs/robot_percept/bin/python"
test_all() {
  (set +u; source sim_test/gl_env.sh; measure flock -w 240 /tmp/rp_gpu.lock "$P" -m pytest tests/m2a -q)
}
measure() { flock -w 900 /tmp/rp_measure.lock timeout 290 "$@"; }
bench() {
  local split=$1 tag=$2
  shift 2
  for c in 0 3; do
    # Completed shards are immutable; a timed-out partial shard is regenerated.
    local summary="m2a/notes/wsa_gate_raw/bench_r7_${tag}_${c}_summary.json"
    [[ -s "$summary" ]] && continue
    measure "$P" -m m2a.sim.skill_bench --workers 3 --reps 2 --clutter "$c" \
      --seed-set "$split" --tag "r7_${tag}_${c}" "$@"
  done
}
case "$phase" in
  baseline) bench tuning base ;;
  test) test_all ;;
  tuning) bench tuning continuous --continuous-lift ;;
  screen)
    for candidate in short_hold lower_carry; do
      flag=--screen; [[ "$candidate" == lower_carry ]] && flag=--tuning-ik-screen
      [[ -s "m2a/notes/wsa_gate_raw/bench_r7_screen_${candidate}_summary.json" ]] && continue
      measure "$P" -m m2a.sim.skill_bench --workers 3 --reps 2 "$flag" \
        --variant "$candidate" --tag "r7_screen_${candidate}"
    done
    ;;
  full) bench tuning "${2:?variant required}" --variant "$2" ;;
  holdout)
    candidate=${2:?accepted tuning variant required}
    case "$candidate" in short_hold|lower_carry|supported_upright|vertical_exit|vertical_upright) ;; *) echo "Unsupported holdout candidate: $candidate" >&2; exit 2 ;; esac
    "$P" -m m2a.sim.r7_tuning_gate "$candidate"
    bench holdout holdout_base
    bench holdout "holdout_${candidate}" --variant "$candidate"
    ;;
  all)
    test_all || echo "pytest failed; preserving independent benchmark run"
    bench tuning continuous --continuous-lift
    ;;
  *) echo "Unknown phase: $phase" >&2; exit 2 ;;
esac
