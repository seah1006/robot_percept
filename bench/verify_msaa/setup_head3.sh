cd /home/user/work/robot_percept
for d in config; do
  if [ -e $d ] && [ ! -e /tmp/headsrc/$d ]; then ln -s $PWD/$d /tmp/headsrc/$d; fi
done
bash bench/verify_msaa/run_head2.sh > /dev/null 2>&1
cat bench/verify_msaa/head_extra.txt | cut -c1-300
python3 - <<'EOF'
import json
r=json.load(open('/home/user/work/robot_percept/bench/verify_msaa/baseline_head.json'))
import statistics as s
for o in ('mustard','box','cup'):
    x=[a for a in r if a['obj']==o]
    print(o,'n',len(x),'outLCC4 sum',sum(a['outside_lcc4'] for a in x),'ncomp>1',sum(a['ncomp4']>1 for a in x),'extra_vs0',sum(a['extra_vs0'] for a in x),'missing_vs0',sum(a['missing_vs0'] for a in x),'bbratio min/max',round(min(a['bbarea_ratio'] for a in x),3),round(max(a['bbarea_ratio'] for a in x),3),'iou mean',round(s.mean(a['iou'] for a in x),4),'rgb_eq',sum(a['rgb_eq'] for a in x),'depth_diff mean',s.mean(a['depth_diff'] for a in x))
EOF
