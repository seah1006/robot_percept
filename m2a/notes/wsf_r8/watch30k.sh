#!/usr/bin/env bash
# Watch act_30k: snapshot policy at milestones, run diag on each snapshot, stop training at >=30000 steps.
O=$HOME/m2a_data/f6_home/act_30k; L=$HOME/m2a_data/f6_home/logs/act_30k.jsonl
last_steps() { grep '"event": "summary"' $L | tail -1 | python3 -c "import sys,json;l=sys.stdin.read().strip();print(json.loads(l)['steps'] if l else 0)"; }
snap() { local s=$1; [ -d $O/policy_$s ] && return; cp -r $O/policy $O/policy_$s; echo "snapshot $s"; 
  bash $HOME/m2a_tmp/diag_run.sh $O/policy_$s $HOME/m2a_data/f6_home/diag_act$s.json > $HOME/m2a_data/f6_home/logs/diag_act$s.log 2>&1 & }
done15=0; done22=0
while true; do
  s=$(last_steps)
  if [ "$s" -ge 15000 ] && [ $done15 = 0 ]; then snap $s; done15=1; fi
  if [ "$s" -ge 22500 ] && [ $done22 = 0 ]; then snap $s; done22=1; fi
  if [ "$s" -ge 30000 ]; then systemctl --user stop m2a-f6-home-act30k; snap $s; echo "### TRAIN STOPPED at $s"; wait; echo "### WATCH DONE"; exit 0; fi
  sleep 30
done