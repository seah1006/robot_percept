# I1-lite 작업 보고서: README와 단일 진입점

작업 트리 `~/work/rp_m2a_i1`, 브랜치 `m2a/ws-i-1`, 기준 `6306515`.

## 변경

- `m2a/README.md`: 프로젝트 조건·계층 구조·디렉터리·결과·빠른 실행·한계. 봉인 test와 dev/튜닝/선별 시연의 결과를 구분했다.
- `tools/m2a/m2a.sh`: `test`, `demo`, `demo-stop`, `check`, `eval-dev`, `--help`. 현재 체크아웃에 H3-lite 하위 스크립트가 없으면 한국어로 이유를 안내한다.
- `tests/m2a/test_i_repo.py`: 상대 링크, 봉인 표 전체와 발췌 수치, 도움말, 데모 파일 유무와 인자 보존, 봉인 옵션 차단과 `flock`/배치 인자를 확인한다.
- `m2a/notes/wsi1_report.md`: 본 작업 보고서.

`eval-dev`는 기존 `m2a.run.batch`의 실제 옵션을 사용한다. 기본 dev 범위 `10000~10002`, B1 / O0, L0 standard, 작업자 1명, 결과 경로 `~/m2a_data/runs`는 **(임의 지정)**이며 필요한 값만 옵션으로 덮어쓸 수 있다. 배치 CLI가 dev 범위를 검증하고, 래퍼는 정확히 허용한 옵션만 전달해 `--final-test`, `--seal` 및 축약형을 차단한다. 실측은 명세의 `flock -w 900 /tmp/rp_measure.lock` 아래에서 실행한다. `test`와 `eval-dev`는 지정한 `robot_percept` Python을 기본으로 사용하고 `PYTHONPATH`는 저장소 루트로 고정한다.

## README 수치 대조

| README 수치 | 출처 |
|---|---|
| R7, 100장면, 구성별 1회, 성공률 0~3%, 구성 간 우열 미입증 | [봉인 test 실행 조건·결과](wse_test_report.md), [종합 §4.1](REPORT.md) |
| 성공 건수 [Wilson 95%], 진행도: B0-script/O3 `3 [1.0%, 8.5%], 0.250`; B1/O3 `2 [0.6%, 7.0%], 0.200`; B1c/O3 `1 [0.2%, 5.4%], 0.190`; B4/O3 `0 [0%, 3.7%], 0.124`; B1/O0 `1 [0.2%, 5.4%], 0.203` | [봉인 결과 표](wse_test_report.md) |
| B1 O0−O3 진행도 `+0.003 [−0.044, +0.048]`; O3 B4−B1 진행도 `−0.076 [−0.113, −0.042]` | [봉인 쌍체 비교](wse_test_report.md) |
| 한국어 지시 `2,032/2,400 (84.7%)`, 언어 제거 `62/2,400 (2.6%)`; 양팔 자동 계획 불가 `0`, 고정 팔 각각 `59/60`; 집기 `363/478`, 미끄러짐 `94` | [언어·팔·실패 지도](wsr9_report.md) |
| 공식 P-gate P01 `17/20`, P04 `19/20`, P06 `20/20` | [공식 파지 게이트](wsa_report.md) |
| R9→r9_bridge 튜닝 합계 `140→143`, `118→121`; B1/O3-knn의 dev 장면 성공 R7→R9→r9_bridge `1→4→4 (/60)` | [튜닝 비교](wsa_r9_results.md), [장면 비교](wsa_report.md) |
| 깊이 plateau/SAM 3/결합 제안 재현율 `84.4%/64.6%/86.2%`, 깊이 plateau/결합 정밀도 `40.7%/31.9%`; SAM 3.1 미평가 | [SAM 3 제안 평가](wsg4_report.md) |
| ACT dev 단일 스킬 `30k 15/40`, `60k 19/40`, `120k 21/40`; IK `35/40`; 단일 학습 seed, dev `n=40` 및 봉인 test 제외 | [ACT 학습 결과](wsf_report.md), [종합 §5](REPORT.md), [봉인 실행 조건](wse_test_report.md) |

## 검증

- 전체 `pytest tests/m2a -q`: **299 passed, 2 skipped, 1 warning in 49.79s** (Dash 플러그인 경고).
- I1 전용 `pytest tests/m2a/test_i_repo.py -q`: **22 passed, 1 warning in 0.16s**. `m2a.sh --help`와 `eval-dev --help` 실행, 봉인 옵션 축약형 차단, 배치 CLI의 범위 밖 입력(`10200`) 거부를 확인했다.
- 실제 `eval-dev` 기본 배치: 결과 경로만 세션 임시 폴더로 바꿔 실측했다. `config.json`에서 dev seed 10000~10002, L0 standard, B1/O0를 확인했다. `result.json`은 `complete=true`, 3장면 중 2건 성공, 실패 1건은 `GRASP_SLIP`. 실행 경로의 스모크 점검이며 일반 장면 성능 근거가 아니다.
- 봉인 test·보류셋은 실행하지 않았다. `REPORT.md` 수정, 커밋·push·설치·systemd 변경, CI 추가는 하지 않았다.
- 남은 일: H3-lite 병합 후 실제 시연 서버에서 `demo`·`demo-stop`·`check`를 통합 확인한다. 이 브랜치에서는 위임 스크립트의 유무와 인자 전달을 회귀 테스트로 확인했다.

## 면접에서 이렇게 설명하면 됨

- 봉인 장면 평가와 dev 스킬 개선·선별 시연을 분리하고, 수치 옆에 원문 근거를 붙여 서로 다른 성공률을 혼동하지 않게 했습니다.
- 새 평가기를 쓰지 않고 기존 배치를 단일 명령으로 감쌌으며, dev 옵션만 허용하고 공용 잠금을 써서 봉인 평가 실행과 실측 간섭을 막았습니다.
- 배치 CLI 전체를 노출하는 것보다 선택지는 좁지만, 소규모 dev 평가의 진입이 쉬워지고 링크·수치·위임 경로를 테스트로 확인할 수 있습니다.
