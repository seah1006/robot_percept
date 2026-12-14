#!/bin/bash
source /home/user/anaconda3/etc/profile.d/conda.sh; conda activate robot_percept_g0c; cd /home/user/work/robot_percept; source sim_test/gl_env.sh
export PYTHONPATH=/home/user/work/robot_percept; export LD_LIBRARY_PATH=$CONDA_PREFIX/lib:${LD_LIBRARY_PATH:-}
export HOME=$(mktemp -d /tmp/vui_svc.XXXX); export DDS_API_TOKEN_FILE=/tmp/vui-no-token
echo HOME=$HOME
[ -d CUsersUSER ] && find CUsersUSER | head -5 && rmdir CUsersUSER 2>&1
before=$(stat -c %Y ~/../user/.local/state/robot_percept/* 2>/dev/null | md5sum)
for s in vt vh vm; do echo "=== $s"; flock -w 900 /tmp/rp_measure.lock python bench/verify_svc/$s.py 2>&1 | grep -v Warning | tail -${TAILN:-60}; done
echo "--- HOME contents after:"; find $HOME -type f | head
echo "--- real state dir mtimes:"; stat -c '%y %n' /home/user/.local/state/robot_percept/*
