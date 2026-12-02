#!/usr/bin/env bash
# Dev 60 scenes (10000..10059, mixed L1/L2): R7 frozen skills vs R9 hold_on_attach_d10_noP05, same code/commit, paired.
cd $HOME/work/rp_m2a_a9
source $HOME/work/robot_percept/sim_test/gl_env.sh
export PYTHONPATH=$PWD OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
P=$HOME/miniforge3/envs/robot_percept/bin/python
run() { local tag=$1 var=$2 per=$3; shift 3
  echo "### $(date +%T) start $tag"
  M2A_SKILL_VARIANT=$var flock -w 900 /tmp/rp_measure.lock nice -n 5 $P -m m2a.run.batch --workers 4 --skill-label "$tag" \
    --start 10000 --end 10059 --perception $per --run-id r9dev-$tag-$per "$@" > runs_r9dev_$tag_$per.log 2>&1
  echo "### $(date +%T) end $tag $per rc=$?"; }
run r7 "" O3-knn --configs B0-script B1 B4
run r9 hold_on_attach_d10_noP05 O3-knn --configs B0-script B1 B4
run r7 "" O0 --configs B1
run r9 hold_on_attach_d10_noP05 O0 --configs B1
echo "### R9DEV DONE"