# R11 H3-lite 구현·실측 보고서

## 변경 내용

- 웹·API·직접 점검 기본값: dev seed 10013, `1단계만`, R9/B1/O0. 빠른 시연 칩은 사전 성공을 확인한 선별 사례로 표시한다.
- 트레이 판정은 `P03 ×2, P05 ×1` 형식으로 표시한다. 결과, 타임라인, 실패 코드 표는 공통 한국어 매핑을 사용한다.
- `POST /api/compare`는 같은 seed의 지시 두 개를 파싱하고 초기 GT 좌표를 O0 러너와 동일한 `symbolic_from_gt`로 기호화한다. B1의 계획과 독립 검증 결과를 반환하고 화면에서 목표 필드와 행동 순번 차이를 표시한다.
- 최신 `front.jpg`/`head.jpg` 경로는 유지한다. 같은 인코딩 결과로 순번별 JPEG를 저장하고 `events.jsonl`, `result.json`을 별도로 남긴다.
- `GET /health`, 렌더 환경 자동 선택/`M2A_GL_ENV` 덮어쓰기, PID 기반 시작·중지, Flask 없는 직접 점검을 추가했다.

## 테스트

- `pytest tests/m2a -q`: `284 passed, 2 skipped, 1 warning in 47.44s`
- 데모 단위 테스트: `12 passed, 1 warning in 2.47s`.
- WSL Ubuntu-24.04, 브랜치 `m2a/ws-h-3`, base `6306515`. `assets/mujoco_menagerie`는 메인 워크트리 자산을 가리키는 기존 링크를 사용했다. 설치·커밋·push 없음.

## 실측

`flock -w 900 /tmp/rp_measure.lock`; `MUJOCO_GL=egl`, WSLg AMD/D3D12. 전부 dev 케이스, 시뮬레이션 P-gate, R9/B1/O0, 지시 `1단계만`, 교란 없음. 직접 점검은 워커 호출 직전부터 기록된 첫 프레임 이벤트와 워커 반환까지, HTTP 실행은 POST 직전부터 첫 프레임 이벤트 수신과 종료 상태 수신까지 측정했다. HTTP 상태 조회 간격 0.1초(임의 지정)가 포함된다. 프레임은 시퀀스 수와 카메라 JPEG 합계를 함께 표기한다.

| 실행 | seed | 회차 | 첫 프레임(초) | 완료(초) | 성공 / 엄격 판정 | 시퀀스 / JPEG | 점검 종료 코드 |
|---|---:|---:|---:|---:|---|---:|---:|
| 직접 | 10011 | 1 | 5.325 | 27.702 | 성공/충족 | 179 / 358 | 0 |
| 직접 | 10011 | 2 | 3.345 | 24.415 | 성공/충족 | 179 / 358 | 0 |
| 직접 | 10013 | 1 | 3.137 | 10.835 | 성공/충족 | 60 / 120 | 0 |
| 직접 | 10013 | 2 | 3.389 | 10.685 | 성공/충족 | 60 / 120 | 0 |
| 직접 | 10016 | 1 | 3.115 | 23.838 | 성공/충족 | 177 / 354 | 0 |
| 직접 | 10016 | 2 | 3.317 | 25.789 | 성공/충족 | 177 / 354 | 0 |
| HTTP | 10013 | 1 | 4.000 | 11.470 | 성공/충족 | 60 / 120 | 해당 없음 |

- 직접 점검 기준: 첫 프레임 ≤10초, 완료 ≤60초(둘 다 임의 지정). 6회 모두 통과했다.
- HTTP `POST /api/compare`: seed 10013, `1단계만` / `왼쪽 트레이 쓰지 마`. 왕복 **0.1073초**, 서버 **0.105613초**. 행동 2개 / 12개, 독립 검증 양쪽 통과, JPEG 0장. 목표 3초 이내(임의 지정) 충족.
- `/health`는 시작 직후 200, `default_skill=R9`, `mujoco_gl=egl`, `active_job=null`을 확인했다. `git_commit`은 워크트리의 base HEAD를 표시하며 미커밋 수정의 식별자는 아니다.
- 최초 HTTP 실행도 성공했지만 워커 벽시각과 클라이언트 벽시각을 빼서 얻은 첫 프레임 31.097초가 단조 시계 완료 11.863초를 초과하여, 해당 시간 조합은 폐기하고 같은 단조 시계를 사용하는 HTTP 계측 결과만 표에 채택했다.

## 원자료

- WSL 계측 루트: `/home/my/m2a_data/h3_measure_20261211_030847`. `check_*.json`, `check_*.exit`, `check_*.stderr`, `compare.json`, `compare_summary.json` 및 최초 HTTP 응답을 보존했다. 채택 HTTP 기록: `/home/my/m2a_data/h3_measure_20261211_030847/http_monotonic`의 `http_summary.json`, `job_http.json`, `health.json`, `server_start.txt`, `server_stop.txt`.
- Flask 로그: `/home/my/m2a_data/logs/demo_20261211_031055_887229732.log`, `/home/my/m2a_data/logs/demo_20261211_031249_135645648.log`.
- 전체 테스트 원문: `/home/my/m2a_data/h3_measure_20261211_030847/pytest.log`.
- 워커 원자료(각 폴더의 `frames/seq/`, `events.jsonl`, `result.json`):
- 10011/1: `/home/my/m2a_data/demo_checks/10011__3nqu57_`
- 10011/2: `/home/my/m2a_data/demo_checks/10011_yj74q8xa`
- 10013/1: `/home/my/m2a_data/demo_checks/10013_t03_vinb`
- 10013/2: `/home/my/m2a_data/demo_checks/10013_m42o2vza`
- 10016/1: `/home/my/m2a_data/demo_checks/10016_oucfrg4x`
- 10016/2: `/home/my/m2a_data/demo_checks/10016_jyh9grfw`
- HTTP 10013: `/home/my/m2a_data/demo_jobs/6fad144db0d5`

## 알려진 제한

- 지시 비교는 초기 SEED의 정답 위치를 사용한 기호 계획 검증이다. 실제 인식 성능, 집기 가능성, 스킬 성공, 실물 적용을 보장하지 않는다. 행동 차이는 순번 기준이다.
- 실측은 단일 WSL 시연 환경에서 성공을 사전 확인한 dev 사례만 대상으로 했다. 연구실 환경이나 전체 dev/test 집합의 일반화 근거가 아니다. WSLg가 `Dropped Escape call`을 stderr에 남겼지만 직접 점검의 판정과 종료 코드는 모두 성공이었다.
- JPEG와 JSONL은 실행마다 누적된다. 보존 정책과 자동 정리는 없다. 취소·예외로 정상 완료하지 않으면 완전한 `result.json`이 없을 수 있다.

## 면접에서 이렇게 설명하면 됨

1. 같은 장면에 지시 두 개를 넣어 O0와 동일한 기호화와 독립 검증을 거친 행동 차이를 보여줬습니다.
2. 계획 비교와 물리 실행을 분리해 응답은 빨라졌지만, 계획 검증이 파지 성공을 보장하지는 않습니다.
3. 라이브 화면은 최신 프레임, 영상 제작은 순번 JPEG와 이벤트를 사용해 화면 갱신과 사후 재현을 분리했습니다.
