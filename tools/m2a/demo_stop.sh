#!/usr/bin/env bash
set -e -o pipefail
cd "$(dirname -- "${BASH_SOURCE[0]}")/../.."
source m2a/demo/shell_env.sh
base="$HOME/m2a_data"
if [[ ! -d $base ]]; then echo '실행 중인 데모 PID 파일이 없습니다.'; exit 0; fi
exec 9>"$base/demo.lifecycle.lock"
flock 9
pidfile="$base/demo.pid"
if [[ ! -f $pidfile ]]; then echo '실행 중인 데모 PID 파일이 없습니다.'; exit 0; fi
pid=$(cat "$pidfile")
if ! is_demo_pid "$pid"; then
    echo 'PID 파일이 현재 데모 프로세스를 가리키지 않습니다. 다른 프로세스는 종료하지 않습니다.' >&2
    exit 1
fi
children=$( { ps -o pid= --ppid "$pid" 2>/dev/null || true; } | tr -s " \n" " ")
for c in $children; do kill -- "$c" 2>/dev/null || true; done
kill -- "$pid"
# Wait for TERM for up to 5 seconds (임의 지정), never use a process-name kill.
deadline=$((SECONDS + 5))
while is_demo_pid "$pid" && ((SECONDS < deadline)); do sleep 0.1; done
if is_demo_pid "$pid"; then
    printf '데모 PID %s가 아직 종료되지 않았습니다.\n' "$pid" >&2
    exit 1
fi
rm -f -- "$pidfile"
printf '데모 PID %s 종료\n' "$pid"
