#!/usr/bin/env bash
# One-time sealed test (d_eval2 15.2): 5 preregistered configs x seeds 90000..90099. No timeout (a kill would burn the marker).
set -u
cd $HOME/work/robot_percept
source sim_test/gl_env.sh
export PYTHONPATH=$PWD OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
P=$HOME/miniforge3/envs/robot_percept/bin/python; S=m2a/notes/wse_test_seal.json
run() { local cfg=$1 per=$2 id=$3
  echo "### $(date +%T) START $cfg/$per $id"
  flock -w 900 /tmp/rp_measure.lock nice -n 5 $P -m m2a.run.batch --final-test --seal $S --start 90000 --end 90099 \
    --configs $cfg --perception $per --workers 4 --skill-label "R7 동결" --run-id $id
  local rc=$?; echo "### $(date +%T) END $cfg/$per rc=$rc"
  if [ -f m2a/notes/wse_seal_runs/${cfg}__${per}.started ]; then
    git add m2a/notes/wse_seal_runs/${cfg}__${per}.started && git commit -q -m "m2a: 봉인 test 실행 marker $cfg/$per ($id, rc=$rc)"
  fi
  [ $rc -eq 0 ] || { echo "### ABORT after failure"; exit $rc; }
}
run B0-script O3-knn wse-test-b0-o3
run B1 O3-knn wse-test-b1-o3
run B1c O3-knn wse-test-b1c-o3
run B4 O3-knn wse-test-b4-o3
run B1 O0 wse-test-b1-o0
echo "### $(date +%T) SEALED TEST DONE"