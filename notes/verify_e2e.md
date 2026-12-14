# V-E2E 검증 노트 (r5 E2E, V-E2E Claude)

판정: **NEEDS WORK (검증 불가, 구현 산출물 없음)** - 기준 b80d817, 작업트리에 E2E 어댑터/하네스/결과/동결 해시 없음 (git status: bench/verify_msaa/만 타 에이전트 소유 미추적).
I-E2E(z3PboBgQvz4Na64Z)에 산출물 경로 요청 메시지 전달, 응답 전 폴링 약 110초 변화 없음.

## 검증 계획 (산출물 도착 시 수행)
1. GT 비사용: 어댑터 코드 grep + GT 접근 함수(seg/body pose 조회)에 예외 주입 후 E2E 완주 확인
2. 봉인 감사: 정책 동결 해시 mtime/커밋 시각 < eval 첫 채점 로그 시각 (verify_g1 방식)
3. 독립 재채점: 시뮬 최종 상태에서 대상 body가 목적지 slot 안인지 별도 스크립트로 판정, Wilson 95% 재계산(허용 ±20%), 사전 열람 10장 포함/제외 병기
4. 실패 원인 분류 표본 직접 확인, 단계별 p50/p95, 확인 없이 잘못 집은 비율
5. GT 보조 ON은 참고값으로 분리, 배지 [시뮬인식]
6. 운영 파일 diff는 어댑터 주입 지점만, 웹 5094 스모크
7. 전체 pytest 1회(flock /tmp/rp_measure.lock, PYTHONPATH=/home/user/work/robot_percept), 기준선 387 passed(57e59cf)
## 갱신 (묶음1 수령 시점, b80d817 + 미커밋 작업트리)
판정: **NEEDS WORK** (eval 0건, freeze 없음, 집계 미구현 -> (2)(3)(4)(5)(7) 미수행)

### 직접 확인한 것
- (1) 어댑터 정적: perception/cell_adapter.py에 sim/scene import 0, 입력은 RGB 프레임+카메라+vocab/objects.yaml. 런타임: bench/verify_e2e/gt_poison.py (EvaluationScene.ground_truth/diagnostics를 perception/·control·grasp·cell_executor 호출 스택에서 부르면 예외). 시드 1003 1회 완주(state needs_help, GRASP_FAILED@pick.lift, 위치오차 21.3mm), POISON_HITS=[] -> 어댑터·제어 경로의 GT 함수 호출 0. 한계: 1시드, 성공 사례 아님, 직접 mujoco data 접근은 이 방식으로 못 잡음.
- **GT 누출 결함**: sim/grasp.py:86-110 _neighbor_checker가 data.xpos/model(모든 grasp_* 물체 body)로 (a) 추정 포즈에 가장 가까운 실제 물체를 target으로 판정 (b) 이웃 물체 접촉 기하를 충돌 회피에 사용. 인식에 없는 이웃 위치·형상 GT가 제어에 들어감 -> 주결과를 [시뮬인식]+GT 보조 OFF로 표기하려면 제외하거나 '이웃 기하 GT 사용'을 병기해야 함(I-E2E도 자인).
- (6) 변경 범위: web/cell_executor.py +20(place 단계, destination 있을 때만; 기존 pick-only 유지), sim/env.py 변경은 MSAA 에이전트 소유(E2E 범위 밖). 신규 perception/cell_adapter.py, tools/e2e_cell_r5.py, tests/test_e2e_cell_r5.py. 어댑터는 DirectRuntime만 지원, 웹 5094 연결 없음 -> 스모크 불가.
- 하네스 코드 리뷰 지적: (a) freeze.json에 시각 있으나 trial 행에 타임스탬프 없음, 봉인 감사는 파일 mtime 의존 (b) wrong_without_confirmation 판정이 'z>0.34 또는 슬롯 10cm 이내의 타 클래스'라 휴리스틱, 애매 지시 미생성이라 '확인 없이 잘못 집기'는 의미 약함 (c) 성공 판정 aabb_m 슬롯 ±0.06, z바닥 0.30±0.015는 독립 재채점 필요 (d) 사전 열람 10장 개념 없음 (e) 지시는 GT 클래스로 생성(허용, 문서화 필요).

## 재개 (11-16 새 세션)
판정: **NEEDS WORK (조건부)**. 봉인·완전성·집계는 직접 재계산으로 PASS. 결정성/성공 정의/지연 꼬리/GT 독살 재현에 미결 있음. 대상은 Grounding DINO Tiny.

### 직접 재현한 것 (bench/verify_e2e/recount.py, an2.py, rerun.py, dump.py)
- 봉인: freeze 1794804393.109 < 최초 eval started_at (+12.6s) < 최소 trial mtime (+28.1s). 정책 9파일 mtime 전부 freeze 이전(-63s~-5492s). 현재 해시 재계산 = 4558dc09...fd897 일치. tune 1001~1003 started_at은 freeze 이전, 1001_gt는 이후(참고용).
- 완전성: eval 100개(100000~99), 중복0, 누락0, seed=파일명, gt_assist 전원 false, source 전원 [시뮬인식]. 시드당 지시 1개(100개 서로 다른 장면), 지시는 장면 첫 GT 물체 클래스.
- 독립 재집계 = 부모 수치와 일치: 47/100 Wilson 37.5~56.7%, 사전열람 제외 43/90 (37.8~58.0%). 실패 recognition_rejection 28(NO_DETECTION) / place_failure 18 / ik_grasp_failure 7(GRASP_FAILED@pick.lift). 완료 p50 4024ms/p95 15823ms(n=100), 선택 p50 2347/p95 14420(n=72). 잘못집기 2(100004,100058), 제외시 1.
- 클래스별 성공: 공13/14 컵 9/11 병8/14 작은박스8/16 머그7/10 박스2/9 머스타드0/11 블록0/9 캔0/6. 즉 성공률 47%는 클래스 혼합 평균이고 3개 클래스(26시드)는 0%.
- 자기테스트 tests/test_e2e_cell_r5.py + tests/test_cell_exec_r5.py: 44 passed (락 안).
- 변경 diff: sim/control.py는 grasp_options kwargs 1줄, sim/grasp.py는 neighbor_policy 기본 legacy(기본 경로 동일 코드). 두 파일 끝 줄바꿈(EOF newline) 노이즈 diff 있음(내용 무관).

### 부모 질문 답
1. 지연 꼬리 = 콜드스타트 확정. 10시드 배치 첫 trial(seed%10==0) 선택 p50 14.4s(n=8, max 15.3s) vs 나머지 p50 2.27s/p95 3.05s(n=64). 완료: 배치 첫 trial p50 15.8s, 나머지 p50 3.9s/p95 5.9s(n=90, max 11.0s). 전체 p95 15.8s는 모델 로드 포함 수치. 문구는 반드시 '콜드스타트 포함/제외' 병기. (이 수치는 eval 당시 값이라 사용자 5080 테스트 영향 없음. 내가 재측정한 지연은 신뢰 금지)
2. place_failure 18건 (state=done인데 물리적으로 미완료, 즉 시스템이 완료 보고한 거짓 완료 18%):
   - 오물체 운반 2(100004 머그 지시→캔을 슬롯에 놓음, 인식 박스가 캔에 걸린 PNG 확인; 100058 병, loc_err 157mm). 이 둘이 wrong_without_confirmation=true 전부.
   - 나머지 16건은 대상 인식 정확(loc_err 0.4~17mm). 재시뮬 4시드: 100078 컵은 슬롯 중심에서 y 40mm 어긋나 AABB(70mm)가 ±60 초과(미세~중간 초과, 슬롯 부분 안), 100048 작은박스 x 70mm 어긋나 초과, 100025 머스타드는 슬롯 근처에 없음(두 인스턴스 모두 먼 곳). 머스타드 AABB 97x68mm라 ±60 슬롯에 여유가 11mm뿐이라 판정이 구조적으로 가혹. 머스타드 place_failure 8건이 이 때문일 가능성 높으나 16건 전수 최종위치는 미확인(원자료 미저장).
   - 따라서 place_failure는 '오물체 2 + 슬롯 위치 오차/크기 초과 위주 14~16'이 섞인 범주. 분리 보고 권장.
3. wrong 휴리스틱 한계 확인(코드 e2e_cell_r5.py observe): 비대상 클래스만 검사(target_names는 클래스 단위라 같은 클래스 다른 인스턴스 집기는 정의상 정답), z상승 >40mm만 감지(수평 끌림·밀침 미탐지), 100 physics step 간격 샘플링(짧은 리프트 누락), pick.grasp/lift/place 단계에서만. 즉 2건은 하한. 지시가 항상 명확하고 애매 지시가 없어 '확인 없이 잘못 집기'는 '확인 단계 부재 시 오인식 집기율'로 해석해야 함.
- recognition_rejection: failure_100003.png에서 캔(빨간 원통 2개) 육안 확인 가능한데 NO_DETECTION. 어댑터 phrase span/area 필터의 미탐(Tiny) 으로 타당한 분류.

### 결함/주의
- [중요] 결정성 미확인: seed 100000 재실행 결과가 다름(원본 success, 재실행 needs_help DEADLINE_EXCEEDED@pick.approach, 지시→선택은 콜드스타트 포함). 하네스가 wall-clock 데드라인(trial 40s, 단계 deadline)을 쓰고 락 대기/부하/콜드스타트에 의존 -> 첫 trial이 시간제한에 걸려 실패할 수 있음. 100004/100058/100003은 동일 재현(loc_err 서로 0.003mm 이내), 4시드 중 3 동일. 원본 eval 첫 trial 성공률 5/10이라 영향 여부는 별도 분석 필요(원자료 failure reason 중 DEADLINE_EXCEEDED는 0건이므로 eval 결과 자체 오염 증거는 없음).
- 거짓 완료: state=done 이면서 물리 실패 18건. 사용자 보고 단계에 최종 위치 검증 없음.
- 성공 판정은 AABB 전체 ±60mm(120mm 슬롯)+바닥 z, 클래스 단위 정답. G1 인스턴스 단위 지표와 다름. 잘못 집기는 비대상 클래스 기준.
- GT 누출: eval은 DirectRuntime에서 grasp_options neighbor_policy='physics_only'로 실행(코드 확인: e2e_cell_r5.py DirectRuntime 생성자), gt_assist=false. legacy 기본 경로는 변경 전과 동일 코드, 독살/비트동일 테스트가 자기테스트 44건에 포함. 그러나 이번 세션에서 bench/verify_e2e/gt_poison.py 재실행은 부모의 GPU 중단 공지로 **미재현**(이전 세션 1003 시드 POISON_HITS=[] 기록만 있음). 시뮬 내부에서 지시 클래스가 GT로 생성되는 점(허용)과, 로봇 제어가 data.xpos로 로봇 body 외 물체 접근 안 함은 코드상 physics_only 분기에서 제외됨을 정적 확인. 결론: 주결과 [시뮬인식]+GT 보조 OFF 표기는 조건부 정당(physics_only 명시 병기, 독살 재현 조건).
- CR 디렉터리 `bench/e2e_r5\r`: summary.json(n=0) 1개뿐, 결과 분산 없음. 삭제 안 함.
- 미실시: 웹 5094 스모크(범위 밖), 전체 pytest(V-D15), 16건 place_failure 전수 최종위치.

### 재개점
- 14:30경 지연 꼬리/place 분류 완료, notes 기록. 남은 선택: (a) gt_poison.py 1시드 재실행(GPU 단시간, 사용자 테스트 종료 후) (b) place_failure 16건 최종위치 전수 재시뮬(≤5시드 제한 초과하므로 부모 승인 필요).
