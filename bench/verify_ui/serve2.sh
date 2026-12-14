#!/bin/bash
source /home/user/anaconda3/etc/profile.d/conda.sh; conda activate robot_percept_g0c; cd /home/user/work/robot_percept; source sim_test/gl_env.sh
export PYTHONPATH=/home/user/work/robot_percept; export LD_LIBRARY_PATH=$CONDA_PREFIX/lib:${LD_LIBRARY_PATH:-}
export HOME=/tmp/vui_home2; rm -rf $HOME; mkdir -p $HOME
echo "HOME=$HOME"
export DDS_API_BASE=http://127.0.0.1:5098 DDS_API_TOKEN=FAKE_TOKEN_VUI_123 RP_GDINO15_ALLOW_UPLOAD=1 RP_DDS_DAILY_CAP=${CAP:-10} RP_DDS_COST_PER_CALL=0.5 RP_DDS_START_BALANCE=100 PORT=5097
stat -c '%y %s %n' /home/user/.local/state/robot_percept/* > /tmp/vui_real_before.txt
exec python bench/verify_ui/serve.py
