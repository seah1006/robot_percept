# R11 작업 명세: 12/14(월) 시연 대비 (2026-12-11 03:40 KST, 메인 에이전트)

계획 원안 `PLAN_R11_demo.md`를 독립 검수(GPT-6.2 Sol, APPROVE WITH CHANGES)한 뒤 확정한 범위.
확정 판단: A10·A11·E6·F9 연구 작업은 **시연 이후로 보류**(보류셋 재사용 불가, 동결 위험, 튜닝 통과가 장면 개선을 보장하지 않음: r9_bridge 선례). 동일 UI 재생 모드 개발은 하지 않고 **독립 MP4**를 안전망으로 쓴다. 시연 기본 조건은 이미 검증된 **R9 / B1 / O0 / "1단계만" / seed 10013**(예비 10011·10016).

## 공통 규칙
커밋·push·설치·systemd 변경·`pkill -f` 금지. 실측은 `flock -w 900 /tmp/rp_measure.lock` 아래에서. dev seed(10000~10199)만, test seed 90000~90099와 보류셋 금지. `m2a/run`, `m2a/sim`, `m2a/plan`, `m2a/scene`, `m2a/percept`는 읽기 전용(import만). 임의로 정한 상수는 코드 주석과 보고서에 "(임의 지정)". 실행 환경: `source ~/work/robot_percept/sim_test/gl_env.sh` 후 `~/miniforge3/envs/robot_percept/bin/python`, `PYTHONPATH=$PWD`.

## H3-lite: 시연용 데모 다듬기 (worktree `~/work/rp_m2a_h3`, 브랜치 `m2a/ws-h-3`)
소유 경로: `m2a/demo/**`, `tests/m2a/test_h_demo*.py`, `tools/m2a/demo_start.sh`, `tools/m2a/demo_stop.sh`, `tools/m2a/demo_check.sh`, `m2a/notes/wsh3_report.md`.
1. 기본값: seed 10013, 지시 "1단계만", 스킬 R9, config B1, 인식 O0. 빠른 시연 칩에는 "선별된 dev 사례(사전 실행으로 성공 확인)"라고 표시.
2. 한국어 판정 화면: 트레이 표의 기대/실제를 JSON 대신 "P03 ×2, P05 ×1" 형식으로. 실패 코드 한국어 설명 표(예: GRASP_SLIP 파지 중 미끄러짐, IK_FAIL 역기구학 해 없음, COLLISION 충돌, PLAN_VIOLATION 지시 제약으로 계획 불가, LANG_MISPARSE 지시 해석 실패, PERCEPT_MISS 인식 누락, LIFT_SHORT 들어올림 부족, TIMEOUT 시간 초과; 코드베이스에 있는 다른 코드도 포함). 타임라인의 reason_code에도 같은 설명을 붙인다.
3. "지시 비교" 영역: 같은 seed에 지시 두 개를 넣으면 `POST /api/compare`가 각각 파싱 → GT 기호 상태(O0과 같은 방식, 러너가 쓰는 함수 재사용)로 B1 계획(`m2a.plan.planner.plan`) → 독립 검증기(`verifier.verify`) 결과를 돌려주고, 화면에 목표와 행동열을 나란히, 다른 부분을 강조. 시뮬레이션 없음. 응답 시간 측정해 보고(목표 3초 이내, 임의 지정). 기본 예시 쌍: "1단계만" vs "왼쪽 트레이 쓰지 마".
4. 프레임 기록: 워커가 기존 최신 프레임(front.jpg/head.jpg)은 그대로 두고, 추가로 `frames/seq/{camera}_{seq:05d}.jpg`, `events.jsonl`, `result.json`을 job 폴더에 남긴다(영상 제작용). 
5. `GET /health`: `{ok, git_commit, default_skill, mujoco_gl, active_job}`.
6. `tools/m2a/demo_start.sh [--port 5091] [--host 127.0.0.1]`: 렌더 환경 설정(AMD/WSL이면 `sim_test/gl_env.sh`, `nvidia-smi`가 있으면 `MUJOCO_GL=egl`만, `M2A_GL_ENV`로 덮어쓰기 가능), PID를 `~/m2a_data/demo.pid`, 로그를 `~/m2a_data/logs/demo_<시각>.log`에 쓰고 `/health` 200까지 기다린 뒤 URL 출력. `demo_stop.sh`는 PID 파일의 프로세스만 종료.
7. `tools/m2a/demo_check.sh` (발표 전 점검): Flask 없이 워커를 직접 돌려 seed 10013 R9/O0/B1 "1단계만" 실행. 첫 프레임까지 시간, 완료 시간, 성공 여부 출력. 실패, 첫 프레임 > 10초, 완료 > 60초면 종료 코드 1 (두 기준 임의 지정). `--seed`로 다른 seed.
8. 테스트: `/api/compare`, `/health`, 기본값, 실패 코드 설명, 프레임 기록 경로. 전체 `pytest tests/m2a -q` 통과.
9. 실측: 현재 코드로 `demo_check.sh`를 10011·10013·10016 각 2회, `demo_start.sh` 후 HTTP로 10013 1회 + `/api/compare` 1회. 결과(시간, 성공, frame 수)를 `wsh3_report.md`에.

## I1-lite: README와 한 줄 실행 (worktree `~/work/rp_m2a_i1`, 브랜치 `m2a/ws-i-1`)
소유 경로: `m2a/README.md`(신규), `tools/m2a/m2a.sh`, `tests/m2a/test_i_repo.py`, `m2a/notes/wsi1_report.md`.
1. `m2a/README.md`(한국어): 한 줄 소개, 조건 표기(시뮬레이션·P-gate·무질감, 실사 주장 아님), Mermaid 구조도(S0 장면 → L1a 언어 → L2 계획·검증 → O3 인식 → A 스킬 → E 실행·재계획, 학습 F는 곁가지), 디렉터리 안내, 결과 요약(수치는 반드시 `m2a/notes/REPORT.md`, `wse_test_report.md`, `wsr9_report.md`, `wsa_r9_results.md`, `wsg4_report.md`, `wsf_report.md`에서 그대로 옮기고 각 수치 옆에 근거 파일 링크), quickstart(집 PC AMD/WSL, NVIDIA는 `tools/m2a/install_cuda.sh`, 테스트, 데모, dev 배치 평가), 한계 5개(REPORT §5).
2. `tools/m2a/m2a.sh`: 하위 명령 `test`(pytest tests/m2a -q), `demo`(→ `tools/m2a/demo_start.sh "$@"`), `demo-stop`, `check`(→ `demo_check.sh`), `eval-dev`(기존 batch CLI로 dev 소규모 실행, 실제 CLI 옵션을 코드에서 확인해 연결), `--help`. 아직 없는 demo_*.sh는 다른 작업이 만든다: 파일이 없으면 친절한 오류.
3. 테스트: README의 상대 링크가 모두 존재, `m2a.sh --help` 종료 코드 0, 숫자 몇 개가 근거 파일에 실제로 있는지 대조.
4. CI 워크플로는 만들지 않는다(이번 범위 밖).

## 메인 에이전트 몫
- REP: `REPORT.md` 갱신(R9·언어·팔 배정·스킬 실패 지도·SAM 3·ACT 120k, 평가와 시연 분리, "인식은 병목이 아니다" 표현 수정, 교란 dev 7/20 vs 11/20은 CI 0 포함으로 구분).
- VID: 데모 MP4 3~4분(H3 병합 후), 기존 mp4 3종은 버전·조건 표기해 예비.
- DECK: 결과 발표 PPTX + 새 발표 스크립트(기존 기획 스크립트의 SmolVLA 실행·SAM 3.1·현장 즉시 사용 주장 제거).
- REH: 콜드 스타트 리허설, 연구실 PC 절차서, 라이브 중단 기준(첫 프레임 10초·완료 30초 초과 시 영상 전환, 임의 지정).

## 일정
- 12/11(금): H3·I1 구현 → 독립 검증 → 병합·push. REPORT 갱신. 사용자에게 시연 장소·장비·발표 시간 확인.
- 12/12(토): 코드 동결(태그 `m2a-demo-rc1`) → 영상 → 발표 자료 초안.
- 12/13(일): 발표 기기 기준 리허설, 최종 태그 `m2a-presentation-v1`.
