#!/usr/bin/env bash
cd $HOME/work/rp_m2a_a9
source $HOME/work/robot_percept/sim_test/gl_env.sh
export PYTHONPATH=$PWD OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
P=$HOME/miniforge3/envs/robot_percept/bin/python
for per in O3-knn O0; do
  echo "### $(date +%T) start r9b $per"
  M2A_SKILL_VARIANT=r9_bridge flock -w 900 /tmp/rp_measure.lock nice -n 5 $P -m m2a.run.batch --workers 4 --skill-label r9_bridge \
    --start 10000 --end 10059 --perception $per --run-id r9dev-r9b-$per --configs B1 > runs_r9dev_r9b_$per.log 2>&1
  echo "### $(date +%T) end r9b $per rc=$?"
done
echo "### R9B DONE"