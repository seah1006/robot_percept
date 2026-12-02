# WSH2 M2A 발표용 웹 데모 구현 보고

## 구현 내용
- `m2a/demo/`: Flask 한국어 UI, seed/지시/config/인식/스킬 판 선택, 사전 목표 해석과 LANG_MISPARSE 표시, 원시 JSON, 교란 옵션, 최종 judge 패널.
- 에피소드는 spawn 워커 프로세스에서 한 번에 하나만 실행한다. 취소와 **180초 시간 제한(임의 지정)**이 있으며 워커 오류가 서버를 종료하지 않는다.
- 기존 실행 코드는 수정하지 않았다. 데모 환경/runner/planner 래퍼로 front/head JPEG를 **시뮬레이션 시간 최대 5 fps(임의 지정)**로 갱신하고 계획, 스킬 시작·결과, 재계획 이벤트를 polling API로 보낸다.
- dev seed 10000~10199만 허용하며 test seed 90000~90099와 `final_test`를 서버·워커 양쪽에서 거부한다. R9 환경변수는 워커 안에서만 설정한다.
- 화면 조건은 `시뮬레이션 · P-gate(GT 보조 weld 파지 근사) · O0=GT 인식 / O3=렌더 예측 인식`으로 고정했다.

## 실행
```bash
cd ~/work/rp_m2a_h2
source ~/work/robot_percept/sim_test/gl_env.sh
PYTHONPATH=$PWD ~/miniforge3/envs/robot_percept/bin/python -m m2a.demo.app --port 5091
```
접속: `http://127.0.0.1:5091` (`--host 0.0.0.0` 선택 가능). 중지는 실행 터미널의 Ctrl+C 또는 자신이 시작한 PID만 `kill`한다.

## 실제 HTTP 스모크
조건은 seed 10000, dev assignment L2/standard, `1단계만`, O0/B1이다.
- R7: 최종 응답 도착 130.835초, frame_seq 205, 진행률 0.75, 실패 `IK_FAIL`/termination `COLLISION`.
- R9: 최종 응답 도착 30.148초, frame_seq 213, 진행률 0.75, 실패 `IK_FAIL`/termination `COLLISION`.
- 증거: `~/m2a_data/demo_smoke/seed10000_r7_{front,head}.jpg`, `seed10000_r7_final.json`, `seed10000_r7_full_result.json` 및 동일한 `r9` 파일.
- 서버는 스모크 후 해당 PID로 종료했다.

## 빠른 시연 검증
O0/B1/R9, `1단계만`으로 실제 실행하여 스킬을 1개 이상 수행하고 성공한 seed만 UI 버튼에 넣었다.
- 10011: 성공, 21.937초, 9 skills
- 10013: 성공, 9.691초, 3 skills
- 10016: 성공, 22.675초, 9 skills
- 검색 기록/프레임/최종 JSON: `~/m2a_data/demo_smoke/quick_search.json`, `quick_<seed>_{front,head}.jpg`, `quick_<seed>_final.json`.

## 테스트
- 전용 테스트: 페이지, 유효/무효 한국어 parse, 기본 목표, test-seed 거부, fake worker lifecycle, 단일 실행 잠금, cancel.
- 전체 결과: `272 passed, 2 skipped`.

## 알려진 제한
- seed 10000은 실제 스모크에서 R7/R9 모두 충돌 실패했다. 성공으로 표기하지 않으며 발표에서는 검증된 빠른 시연 seed 10011/10013/10016을 권장한다.
- O3-knn은 첫 CPU embedder 호출이 느릴 수 있고 이번 실물 스모크 범위는 O0였다.
- polling 기반이며 브라우저 새로고침 뒤 과거 in-memory job 목록은 서버 재시작 시 복원되지 않는다.
- 재계획 트리거는 새 계획 생성 시 즉시 표시하기 위해 직전 스킬 실패 또는 관측 변화로 요약하고, 종료 로그의 상세 trigger도 보완 전송한다.

## 면접 설명
기존 로봇 실행 코드를 건드리지 않고 환경·runner·planner를 래핑해 웹 진행 이벤트와 카메라 프레임을 분리 수집했습니다.
시뮬레이션은 spawn 워커로 격리해 취소·시간 제한·오류 복구가 Flask 서버 안정성에 영향을 주지 않게 했습니다.
폴링은 SSE보다 구현과 재연결이 단순하지만 약간의 지연이 있으며, 발표 데모의 안정성을 우선한 선택입니다.
