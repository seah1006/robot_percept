cd /home/user/work/robot_percept
for d in downloads assets models data; do
  if [ -e $d ] && [ ! -e /tmp/headsrc/$d ]; then ln -s $PWD/$d /tmp/headsrc/$d; fi
done
ls /tmp/headsrc
grep -rn "downloads\|demo_data" sim/objects.py | head -3
bash bench/verify_msaa/run_head2.sh 2>&1 | tail -25 | cut -c1-260
