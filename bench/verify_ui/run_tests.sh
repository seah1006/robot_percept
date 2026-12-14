#!/bin/bash
source /home/user/anaconda3/etc/profile.d/conda.sh; conda activate robot_percept_g0c; cd /home/user/work/robot_percept; source sim_test/gl_env.sh
export PYTHONPATH=/home/user/work/robot_percept; export LD_LIBRARY_PATH=$CONDA_PREFIX/lib:${LD_LIBRARY_PATH:-}
export HOME=/tmp/vui_test_home; rm -rf $HOME; mkdir -p $HOME; export DDS_API_TOKEN_FILE=/tmp/vui-no-token
date; stat -c '%y %n' perception/box_tracker.py perception/hybrid_detector.py perception/dds_usage.py perception/object_memory.py
tail -25 notes/svc_tracker_changes.md | cut -c1-400
flock -w 900 /tmp/rp_measure.lock -c 'python -m pytest -q tests/test_services_web.py tests/test_gdino15_tracking.py tests/test_box_tracker.py tests/test_dds_usage.py 2>&1 | tail -15'
