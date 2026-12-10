#!/usr/bin/env bash
set -e -o pipefail
cd "$(dirname -- "${BASH_SOURCE[0]}")/../.."
source m2a/demo/shell_env.sh
configure_demo_gl
export PYTHONPATH=$PWD
# 워커가 멈춰도 점검이 끝나도록 하드 타임아웃 90초(임의 지정). 초과 시 종료 코드 124.
exec timeout --kill-after=5 90 "$HOME/miniforge3/envs/robot_percept/bin/python" -m m2a.demo.check "$@"
