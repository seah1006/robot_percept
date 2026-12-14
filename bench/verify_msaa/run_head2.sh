source /home/user/anaconda3/etc/profile.d/conda.sh; conda activate robot_percept
source /home/user/work/robot_percept/sim_test/gl_env.sh
export PYTHONPATH=/tmp/headsrc:/home/user/work/robot_percept/bench/verify_msaa
cd /home/user/work/robot_percept/bench/verify_msaa
ls
if [ -f baseline.py ]; then mv baseline.py baseline_head.py; fi
if [ -f baseline.json ]; then mv baseline.json INVALID_baseline_worktree.json; fi
sed -i "s#sys.path.insert(0,'/home/user/work/robot_percept')#sys.path.insert(0,'/tmp/headsrc')#; s#verify_msaa/baseline.json#verify_msaa/baseline_head.json#" baseline_head.py
grep -n "headsrc\|baseline_head.json" baseline_head.py | cut -c1-120
flock -w 900 /tmp/rp_measure.lock -c "timeout 280 python baseline_head.py > head_simenv.txt 2>&1; timeout 250 python baseline_head_extra.py > head_extra.txt 2>&1"
tail -3 head_simenv.txt | cut -c1-200; cat head_extra.txt | cut -c1-250
uptime
