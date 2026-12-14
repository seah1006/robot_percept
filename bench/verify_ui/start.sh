#!/bin/bash
source /home/user/anaconda3/etc/profile.d/conda.sh; conda activate robot_percept_g0c; cd /home/user/work/robot_percept; source sim_test/gl_env.sh
export PYTHONPATH=/home/user/work/robot_percept; export LD_LIBRARY_PATH=$CONDA_PREFIX/lib:${LD_LIBRARY_PATH:-}
export HOME=/tmp/vui_home; rm -rf $HOME; mkdir -p $HOME
export DDS_API_BASE=http://127.0.0.1:5098 DDS_API_TOKEN=FAKE_TOKEN_VUI_123 RP_GDINO15_ALLOW_UPLOAD=1 RP_DDS_DAILY_CAP=${CAP:-3} RP_DDS_COST_PER_CALL=0.5 RP_DDS_START_BALANCE=100
export PORT=5097
nohup python bench/verify_ui/serve.py > bench/verify_ui/server.log 2>&1 &
echo $! > /tmp/vui.pid
sleep 45
tail -15 bench/verify_ui/server.log; ss -ltnp | grep -E ':509[78]'
