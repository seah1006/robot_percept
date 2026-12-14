source /home/user/anaconda3/etc/profile.d/conda.sh; conda activate robot_percept
source /home/user/work/robot_percept/sim_test/gl_env.sh
export PYTHONPATH=/tmp/headsrc:/home/user/work/robot_percept/bench/verify_msaa
cd /home/user/work/robot_percept/bench/verify_msaa
flock -w 900 /tmp/rp_measure.lock -c 'timeout 250 python baseline_head_extra.py' 2>&1 | tail -30
uptime
