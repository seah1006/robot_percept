#!/usr/bin/env bash
set -e -o pipefail
port=5091  # 명세 기본 포트
host=127.0.0.1
while (($#)); do
    case $1 in
        --port|--host)
            if (($# < 2)); then echo "$1 뒤에 값을 입력하세요." >&2; exit 2; fi
            if [[ $1 == --port ]]; then port=$2; else host=$2; fi
            shift 2 ;;
        -h|--help) echo '사용: tools/m2a/demo_start.sh [--port 5091] [--host 127.0.0.1]'; exit 0 ;;
        *) echo "지원하지 않는 옵션: $1" >&2; exit 2 ;;
    esac
done
if [[ ! $port =~ ^[1-9][0-9]{0,4}$ ]] || ((port > 65535)) || [[ -z $host ]]; then
    echo '유효한 호스트와 포트(1~65535)를 입력하세요.' >&2
    exit 2
fi
cd "$(dirname -- "${BASH_SOURCE[0]}")/../.."
source m2a/demo/shell_env.sh
configure_demo_gl
export PYTHONPATH=$PWD
python="$HOME/miniforge3/envs/robot_percept/bin/python"
base="$HOME/m2a_data"
mkdir -p "$base/logs"
exec 9>"$base/demo.lifecycle.lock"
flock 9
pidfile="$base/demo.pid"
if [[ -f $pidfile ]] && is_demo_pid "$(cat "$pidfile")"; then
    printf '이미 데모가 실행 중입니다 (PID %s).\n' "$(cat "$pidfile")" >&2
    exit 1
fi
rm -f -- "$pidfile"
probe=$host
case $probe in 0.0.0.0) probe=127.0.0.1;; ::) probe='[::1]';; *:*) probe="[$probe]";; esac
url="http://$probe:$port"
# Do not treat an existing HTTP listener's response as readiness of our own process.
if curl --noproxy '*' -s --max-time 1 -o /dev/null "$url/health"; then
    printf '이미 HTTP 응답자가 있습니다: %s\n' "$url" >&2
    exit 1
fi
log="$base/logs/demo_$(date +%Y%m%d_%H%M%S_%N).log"
nohup "$python" -m m2a.demo.app --host "$host" --port "$port" >"$log" 2>&1 </dev/null 9>&- &
pid=$!
printf '%s\n' "$pid" > "$pidfile"
ready=0
cleanup() {
    if (( !ready )); then
        if is_demo_pid "$pid"; then kill -- "$pid" 2>/dev/null || true; fi
        rm -f -- "$pidfile"
    fi
}
trap cleanup EXIT
trap 'exit 1' INT TERM
# Startup polling budget: 30 seconds; interval 0.25 s (임의 지정).
deadline=$((SECONDS + 30))
while ((SECONDS < deadline)); do
    if ! kill -0 "$pid" 2>/dev/null; then break; fi
    status=$(curl --noproxy '*' -s --max-time 1 -o /dev/null -w '%{http_code}' "$url/health" || true)
    if [[ $status == 200 ]] && is_demo_pid "$pid" && grep -q 'Running on ' "$log"; then
        ready=1
        printf '%s\n로그: %s\n' "$url" "$log"
        exit 0
    fi
    sleep 0.25
done
printf '데모 준비 실패. 로그: %s\n' "$log" >&2
exit 1
