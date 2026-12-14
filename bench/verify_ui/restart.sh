#!/bin/bash
# kill only the PID listening on our own port 5097, then restart with CAP env
pid=$(ss -ltnp | grep ':5097' | head -1 | sed 's/.*pid=\([0-9]*\).*/\1/')
echo "port-5097 pid=$pid"
[ -n "$pid" ] && kill "$pid"
sleep 5
ss -ltnp | grep -E ':509[78]'
CAP=${CAP:-20} setsid bash /home/user/work/robot_percept/bench/verify_ui/start.sh > /tmp/vui_start.out 2>&1 < /dev/null &
sleep 55
ss -ltnp | grep -E ':509[78]'
