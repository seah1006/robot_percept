# r5 E2E changes (I-E2E)

## 묶음1
- 신규: perception/cell_adapter.py, tools/e2e_cell_r5.py, tests/test_e2e_cell_r5.py.
- 변경: web/cell_executor.py. 부모 승인 범위 확대: 기존 pick-only 완료 결함에 destination 있을 때 pick→place 추가. 슬롯은 DB metadata occupied_slots에 예약 완료 기록. 기본 perception=None 유지, 기존 pick-only payload 호환.
- 어댑터: RGB→불변 Frame→9개 사전 phrase span_min .35/.25 + area .04→지시 클래스 최고점→W2 bbox 중간높이→Localization. GT import/identity/pose 참조0. LLM0.
- 클래스 사전 고정 bounds 중심/하단 offset으로 mesh origin 복원. yaw 미관측→0rad 가정.
- 런너는 실제 CellExecutor/CellDB 및 sim.cell_scene_eval 셀 world, 기존 Controller 사용. DirectRuntime은 transport 대체만 담당. pick object_pose_fn=None, place callback은 추정 pose 반환하여 GT pose가 off 제어로 들어가지 않음.
- tests/test_e2e_cell_r5.py + 기존 tests/test_cell_exec_r5.py = 41 passed (7.34s), measure lock, robot_percept_g0c.
- 커밋0, app.py 변경0.

## 미완/주의
1. sim/grasp.py 기존 choose_grasp→_neighbor_checker는 model/data의 실제 객체 위치로 최근접 target을 추정해 이웃 충돌 제외. 어댑터에 GT identity/pose는 없으나, 엄격한 'GT pose 사용0' 전체 제어 주장에는 해당 기하정보 의존을 분리 검토 필요. 기존 정책 그대로 쓰라는 요구와 충돌할 수 있어 검증자/부모에게 보고.
2. DirectRuntime만 새 T_world_obj/bounds payload를 지원. 기존 web/sim_worker.py는 name/T_cam_obj payload 필요. 운영 HTTP 실제 cell adapter 주입은 미완, 5095 smoke 미실시.
3. GT ON 참고 경로·최종 집계 CLI 아직 미구현. wrong_without_confirmation은 최종 위치 기반으로 일시 잘못 집었다가 원위치 놓은 경우 누락 가능.
4. tune 한 시드만 실행 중이며 정책 동결 미생성. eval 미실시. 성공률을 추정/대체하지 않는다.

## 재개 지점
- tune 실행 session1068 (timeout280, measure→gpu 이중 락). 결과 bench/e2e_r5/trial_1000.json 및 meta_1000.json 확인.
- tune 재현: cd /home/user/work/robot_percept; source sim_test/gl_env.sh; export PYTHONPATH=/home/user/work/robot_percept; flock -w 60 /tmp/rp_measure.lock flock -w 60 /tmp/rp_gpu.lock timeout 280 /home/user/anaconda3/envs/robot_percept_g0c/bin/python -u tools/e2e_cell_r5.py --start 1000 --count 1 --out bench/e2e_r5
- tune 수정 완료 후 --freeze; eval은 --eval --start 100000 --count 5 (최대5분 청크), 총100시드까지 별도 실행. --eval은 freeze hash 불일치 거부.
- 소유 web/cell_executor.py, 신규3파일. V-E2E=njEy6XWbNUm2XYSQ.

## 2차 묶음: GT 누출 차단 및 측정 정책 동결
- sim/grasp.py: choose_grasp에 optional neighbor_policy='legacy' 추가. 기본 경로는 기존 _neighbor_checker 그대로 호출. 'physics_only'에서는 실제 객체 GT 위치 기반 target 제외를 하지 않으며, 추정 T_world_obj + bounds만으로 후보 생성, 물리 충돌은 MuJoCo에 맡김.
- sim/control.py: 기존 choose_grasp 호출에 **getattr(self,'grasp_options',{})만 추가. 기존 Controller에는 빈 kwargs여서 정책 불변. 셀 DirectRuntime만 physics_only 선택.
- 독살/회귀 tests: 11/11 PASS 4.65s. 기본/명시 legacy 반환 계획 모든 ndarray np.array_equal; _neighbor_checker 예외에서도 physics_only 성공; ground_truth/diagnostics 예외의 transport pick/place 경로 통과. 실제 Controller 독살 E2E terminal 테스트 1건 추가 실행 중.
- tune1001 성공, bbox localization error1.7396mm; tune1002 NO_DETECTION; tune1003 GRASP_FAILED, localization error21.3445mm. tune1000은 앞 묶음 NO_DETECTION.
- 동결: bench/e2e_r5/freeze.json, hash=4558dc09a728dead2a964e17a9e670bab1cf6cbda0b8a25d009114af647fd897, Unix1794804393.1088912. 이 시각 이후 최초 eval 시작. 각 trial started_at/completed_at 기록.
- 사전 열람 eval 목록: 100000,100001,100002,100003,100004,100005,100006,100007,100008,100009. 포함100/제외90을 summary.json 두 그룹에 출력.
- 잘못 집기: 지시와 다른 클래스 물체의 원점 z가 초기보다40mm 초과 상승하면 1. 물리100step(약0.2s)마다 평가전용 관측. 관측값은 제어/선택에 전달하지 않음. 따라서 아주 짧은 상승 누락 가능. 같은 클래스 복수 instance는 클래스 수준 지시로 어느 것이든 정답.
- 성공: 대상 클래스 중 어느 하나의 평가 GT AABB 전체가 지정 120x120mm slot 내부, 바닥 z와 .30 차이<15mm. 거절도 전체 지시 분모에 포함. 지시→선택/집기/완료 시간은 각각 관측된 표본 수(n)를 함께 기재하며 cold-start 모델 로드 포함.
- 실패분류: 인식/매핑 거절, 위치오차(집기실패 및 평가 xy error>30mm), IK·집기 실패, 놓기/복귀 실패. 위치오차와 인식 박스 오류 인과는 완전 분리 불가한 휴리스틱.
- HTTP 기존 name/T_cam_obj worker 연동과 5095 smoke는 부모 결정으로 **다음 라운드**, 이번 범위 밖.

## 현재 재개 지점 (2차)
- eval100 실행 session1073, 로그 /tmp/e2e_eval100.log, 실행기 /tmp/run_e2e_r5_eval.sh. 10seed 청크별 measure→gpu 이중락 + timeout280s. 총100 완료 뒤 GT ON seed1001 N1 및 summary 자동 생성.
- 자기테스트 실제 GT 독살 추가본 session1074. 결과 확인 후 V-E2E에 전달.
- 동결 이후 변경은 tests/notes만. 정책 파일 변경 금지, hash 불일치는 eval가 거절.
- 완료 후 bench/e2e_r5/summary.json을 notes/e2e_results.md에 기입. 실패PNG 최대5개 자동 생성.
