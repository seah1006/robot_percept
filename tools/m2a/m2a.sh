#!/usr/bin/env bash
set -euo pipefail

usage() {
    cat <<'EOF'
사용법: tools/m2a/m2a.sh <명령> [옵션]

  test           전체 m2a 테스트 (pytest tests/m2a -q)
  demo [옵션]    데모 서버 시작 (옵션은 demo_start.sh로 전달)
  demo-stop      데모 서버 종료
  check [옵션]   발표 전 데모 점검 (옵션은 demo_check.sh로 전달)
  eval-dev       소규모 dev 배치 평가 (eval-dev --help 참고)
  --help, -h     이 도움말

테스트와 평가에는 robot_percept Python을 사용합니다. 다른 경로라면
M2A_PYTHON에 실행 파일의 절대경로를 지정하세요.
EOF
}

eval_usage() {
    cat <<'EOF'
사용법: tools/m2a/m2a.sh eval-dev [옵션]

  --start SEED --end SEED   시작·끝 dev seed (둘 다 포함; 10000~10199)
  --configs CONFIG [...]  실행 구성
  --situations CASE [...] 장면 상황
  --level LEVEL           장면 레벨
  --workers N             배치 작업자 수
  --perception MODE       인식 모드
  --runs-dir DIR          결과 폴더 (기본: ~/m2a_data/runs)
  --run-id ID             실행 식별자
  --skill-label LABEL     실행에 기록할 스킬 라벨

기본: 10000~10002, B1 / O0, L0 standard, 작업자 1명 (임의 지정).
봉인 test와 보류셋은 실행하지 않습니다.
EOF
}

die() {
    printf 'm2a: %s\n' "$*" >&2
    exit 2
}

run_demo() {
    local script="tools/m2a/$1"
    shift
    [[ -f "$script" ]] || die "$script 파일이 없습니다. 시연(H3-lite) 작업이 합쳐진 체크아웃에서 다시 실행하세요."
    exec bash "$script" "$@"
}

setup_python() {
    python_bin="${M2A_PYTHON:-$HOME/miniforge3/envs/robot_percept/bin/python}"
    [[ -x "$python_bin" ]] || die "Python 실행 파일을 찾을 수 없습니다: $python_bin (robot_percept 환경 또는 M2A_PYTHON을 확인하세요.)"
    export PYTHONPATH="$PWD"
}

command_name="${1:---help}"
if [[ "$command_name" == --help || "$command_name" == -h ]]; then
    usage
    exit 0
fi
shift
cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.."

case "$command_name" in
    test)
        [[ "$#" -eq 0 ]] || die "test 명령에는 옵션이 없습니다."
        setup_python
        exec "$python_bin" -m pytest tests/m2a -q
        ;;
    demo) run_demo demo_start.sh "$@" ;;
    demo-stop) run_demo demo_stop.sh "$@" ;;
    check) run_demo demo_check.sh "$@" ;;
    eval-dev)
        if [[ "${1:-}" == --help || "${1:-}" == -h ]]; then
            eval_usage
            exit 0
        fi
        # Allow exact dev options only: argparse abbreviations must not reach --final-test or --seal.
        # The batch CLI validates both seed bounds and writes the run configuration.
        for arg in "$@"; do
            case "${arg%%=*}" in
                --start|--end|--configs|--situations|--level|--workers|--perception|--runs-dir|--run-id|--skill-label) ;;
                -*) die "eval-dev에서 허용되지 않는 옵션: $arg (eval-dev --help 참고)" ;;
            esac
        done
        setup_python
        command -v flock >/dev/null || die "실측 잠금에 필요한 flock 명령을 찾을 수 없습니다."
        # Small smoke batch defaults and output directory (임의 지정); explicit options override them.
        exec flock -w 900 /tmp/rp_measure.lock "$python_bin" -m m2a.run.batch \
            --start 10000 --end 10002 --configs B1 --situations standard --level L0 \
            --workers 1 --perception O0 --runs-dir "$HOME/m2a_data/runs" "$@"
        ;;
    *) die "알 수 없는 명령: $command_name (--help 참고)" ;;
esac
