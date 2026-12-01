#!/usr/bin/env bash
cd $HOME/work/rp_m2a_f5
source $HOME/work/robot_percept/sim_test/gl_env.sh
export PYTHONPATH=$PWD OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=2
$HOME/miniforge3/envs/robot_percept/bin/python $HOME/m2a_tmp/diag_policy.py "$1" "$2" --device cpu
