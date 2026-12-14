cd /home/user/work/robot_percept/bench/verify_msaa
sed -i "s/for name in ('mustard','box','cup'):/for name in ('mustard',):/" baseline_head.py
source /home/user/anaconda3/etc/profile.d/conda.sh; conda activate robot_percept
source /home/user/work/robot_percept/sim_test/gl_env.sh
export PYTHONPATH=/tmp/headsrc:/home/user/work/robot_percept/bench/verify_msaa
flock -w 900 /tmp/rp_measure.lock -c "timeout 250 python baseline_head.py > head_simenv.txt 2>&1"
python3 - <<'EOF'
import json,statistics as s
r=json.load(open('/home/user/work/robot_percept/bench/verify_msaa/baseline_head.json'))
x=r
print('n',len(x),'outLCC4 sum',sum(a['outside_lcc4'] for a in x),'ncomp>1',sum(a['ncomp4']>1 for a in x),'extra_vs0',sum(a['extra_vs0'] for a in x),'missing_vs0',sum(a['missing_vs0'] for a in x),'bbratio',round(min(a['bbarea_ratio'] for a in x),3),round(max(a['bbarea_ratio'] for a in x),3),'iou mean',round(s.mean(a['iou'] for a in x),4),'rgb_eq',sum(a['rgb_eq'] for a in x),'depth_diff mean',s.mean(a['depth_diff'] for a in x), 'seg_all_diff', [a['seg_all_diff'] for a in x])
EOF
