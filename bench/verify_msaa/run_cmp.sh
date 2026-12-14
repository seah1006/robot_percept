source /home/user/anaconda3/etc/profile.d/conda.sh; conda activate robot_percept
source /home/user/work/robot_percept/sim_test/gl_env.sh
rm -rf /tmp/headsrc/eval
cd /home/user/work/robot_percept/bench/verify_msaa
W=/home/user/work/robot_percept
flock -w 900 /tmp/rp_measure.lock -c "
export PYTHONPATH=/tmp/headsrc:$W
timeout 100 python cmp_render.py old 2>&1 | grep -v Exception | tail -4
export PYTHONPATH=$W
timeout 100 python cmp_render.py new 2>&1 | tail -4
export PYTHONPATH=/tmp/headsrc:$W
timeout 100 python cmp_render.py old 2>&1 | grep 'ms'
export PYTHONPATH=$W
timeout 100 python cmp_render.py new 2>&1 | grep 'ms'
"
uptime
