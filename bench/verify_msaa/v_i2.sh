cd /home/user/work/robot_percept
grep -rn "def make_env" --include=*.py . | head
grep -n "make_env" -A10 eval/run_benchmark.py | head -30
grep -n "^from\|^import" eval/run_benchmark.py | head -20