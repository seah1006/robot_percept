#!/usr/bin/env bash
set -e -o pipefail
cd "$(dirname -- "${BASH_SOURCE[0]}")/../.."
source m2a/demo/shell_env.sh
configure_demo_gl
export PYTHONPATH=$PWD
exec "$HOME/miniforge3/envs/robot_percept/bin/python" -m m2a.demo.check "$@"
