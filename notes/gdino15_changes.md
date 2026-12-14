# Grounding DINO 1.5
- 커밋 없음. 기존 SAM2/FP 화면 유지, 전용 탭/독립 Blueprint 추가.
- 공식 SDK main의 config.py/base.py/v2_task.py와 IDEA Grounded-SAM-2 예제 확인: api.deepdataspace.com, Token 헤더, POST /v2/task/grounding_dino/detection, GET /v2/task_status/{uuid}, code=0/data/status/result 계약.
- 모델 GroundingDino-1.5-Pro 고정, Edge 미확인. 로컬 Tiny 대체 없음.
- DDS_API_TOKEN 환경변수만 읽고 RP_GDINO15_ALLOW_UPLOAD=1 필수. simulation 소스 이외 차단. HTTP 리디렉션 금지. DDS_API_BASE는 공식 기본값 또는 loopback HTTP mock만 허용.
- SDK 설치 없음. requests 직접 사용. 실제 API 호출 없음.
- 단계 A 구현, B/C 미구현. 기존 실행 경로의 pick은 물체 name/T_cam_obj/gt_assist 의존성이 있으므로 독립 bbox-only 실행 경로 검토 필요.

## 재개 지점 (단계 A)
- A 코드 완료, V-D15 피드백 data URL/GET Token-only/API_RETRY/1536px gate 반영.
- 테스트 exec1077: flock -w 900 /tmp/rp_measure.lock -c pytest -q tests/test_gdino15_api.py tests/test_realtime.py tests/test_monowait.py 실행 대기/진행 중, 결과 미확인.
- 5096 서버 exec1079 유지형 실행 시작, 실제 HTTP 확인 미완. 초기 nohup은 생존 확인 실패.
- B/C 미완. 다음: 테스트 결과 수집, V-D15 mock 브라우저 검증, bbox-only 로컬라이즈/실행 설계.
- 추가 의존성 설치/커밋/실제 API 호출 없음.

- 5096 HTTP 확인 완료: /gdino15/status TOKEN_NOT_CONFIGURED 및 1.5 API 토큰 미설정. PID5566, exec1079. index 전용 탭 문자열 확인.
- 테스트는 다른 검증자 작업이 measure lock 보유 중이라 대기. 중복 대기 PID4762만 종료.

## I-D15b: 단계 B-1 (2026-11-16, 커밋 없음)
- 변경: `web/gdino15_localize.py` 신규, `web/gdino15.py` POST 엔드포인트 추가, `tests/test_gdino15_localize.py` 신규. `web/app.py` 및 금지 파일 수정 없음. 5080/5096 서버 미접촉, 실제 DDS API 호출 없음.
- `localize_from_bbox(bbox,label,K,T_world_cam,width,height)`는 기존 `Localizer.localize`의 bbox_midheight 경로 그대로 사용. 시뮬 테이블 z=.30, config/objects.yaml 높이 사전값, 현재 시뮬 카메라 K/T. SAM/SAM2/FoundationPose/Tiny import 없음.
- 입력은 원본 비반전 프레임의 xyxy 픽셀-edge bbox. 라벨은 canonical/정확 한국어 별칭/정확 영어 phrase만 정규화(임의 부분 문자열 매칭 없음). 알 수 없는 높이는 `UNKNOWN_HEIGHT_PRIOR` 422, 잘못된 bbox 400, 카메라 오류 409, 불가능한 광선 422.
- `POST /gdino15/localize` JSON `{"bbox":[x1,y1,x2,y2],"label":"mustard bottle"}`. 현재 runtime.status의 camera_K/T_world_cam 및 frame 크기만 읽음. 토큰/업로드 승인 불필요, detector/API 호출 안 함. 입력에 xyz/카메라/높이 덮어쓰기 불허.
- 응답 xyz는 **world 좌표(m), W2의 table_contact**이다. bbox 중심 광선과 table+height/2 교점을 계산한 뒤 height/2를 빼는 기존 W2 계약이며 mesh/body 원점이나 완전한 pose가 아니다. `method=bbox_plane`, `localizer_method=table_plane_bbox_midheight`, `source_badge=[시뮬인식]`, `message=SAM 미사용`, `sam_used=false`, `gt_assist=false`, `yaw_rad=null`.
- 테스트: 렌더 RGB + GT bounds 8점 투영으로 **mock bbox 입력만** 생성(mug/small_box/mustard). 추론 함수는 GT/seg/depth를 받지 않음. 기존 W2 결과와 1e-12 동등성 및 3cm bbox 근사 오차 상한 검사. 잘못된 입력/카메라/광선/높이 및 SAM2/FoundationPose sys.modules 미로드 검사 포함.
- 문법 검사: `/home/user/anaconda3/envs/robot_percept_g0c/bin/python -m py_compile web/gdino15_localize.py web/gdino15.py tests/test_gdino15_localize.py` 통과.
- pytest 실행: `source /home/user/anaconda3/etc/profile.d/conda.sh; conda activate robot_percept_g0c; cd /home/user/work/robot_percept; source sim_test/gl_env.sh; export PYTHONPATH=/home/user/work/robot_percept; export LD_LIBRARY_PATH=$CONDA_PREFIX/lib:${LD_LIBRARY_PATH:-}; flock -w 900 /tmp/rp_measure.lock -c 'flock -w 900 /tmp/rp_gpu.lock -c "pytest -q -s tests/test_gdino15_localize.py tests/test_gdino15_api.py"'`.
- 테스트 실행기 exec1084: 현재 measure lock 대기. 실행 시작 당시 보유 PID8386, 앞 대기8893. 최초 exec1083은 conda 활성화 스크립트와 `set -u` 충돌로 테스트 시작 전 종료, `set -u` 제거 후 재실행.

### 재개 지점 (I-D15b)
- 완료: B-1 구현/전용 mock 테스트 작성/문법 검사. V-D15(task sLNDYK6YhJcBQhg1)에 변경 파일·계약·실행 상황 전달.
- 미완: 위 pytest 실측 결과(잠금 대기 상태, 결과를 성공으로 간주하지 말 것), B-2 pick 연결 및 프런트 UI 연결. 5096은 재기동하지 않았으므로 현 프로세스 HTTP로 신규 엔드포인트 검증 안 됨.
- 다음: exec1084 결과 수집. 락 대기 중 종료되었으면 위 명령으로 재실행. 현재 detect bbox는 프레임/카메라 전환 후 stale 여부를 추적하지 않으므로, UI 연결 시 detection 프레임 ID/카메라 스냅샷 검증을 먼저 추가할 것.
- B-2 설계: `/robot/pick`의 `rt.send('pick',name=...,T_cam_obj=...,gt_assist=False)` 실행 경로 재사용하되, rt.selected를 설정하면 기존 track_loop가 SAM/FP로 진입할 수 있으므로 독립 선택 상태 사용. table_contact에서 config bounds 중심/원점 오프셋 보정 후 `inv(T_world_cam) @ T_world_obj_est` 구성 필요(yaw 미관측을 명시하고 단순 upright 가정은 별도 정책/검증 필요). 실제 status objects의 정확 라벨 단일 키만 name으로 연결하고 pose GT는 읽지 않기. 기존 cell owner/stop_latched arbiter는 /gdino15 경로를 보호하지 않으므로 pick 추가 시 동일 owner/stop gate 필수. 이 세션에서는 안전상 실행 연결 안 함.


## I-D15c (Codex, 2026-11-16, 커밋 없음)
- 완료 1: 따라하기 비교 활성 또는 G1 선택 시 1.5 탭 진입 차단(웹캠/트래커 정지 요청 자체 안 함). 1.5 모드 CSS에서 teleop toolbar/compare/humanoid/video-wrap 강제 숨김. 영상 click JS 가드 + 서버 /click gdino15_active 409. /gdino15/mode는 teleop/busy/held/owner/stop 거부 후 runtime.drop()으로 기존 SAM/FP 추적 선택 해제. 1.5 모드에서 /teleop/mode enabled도 409.
- 완료 2: 현재 detect fetch/r.json은 try 내부임을 확인. 탐지 시작/실패 시 이전 canvas/result/선택 초기화, 오류 코드 한국어 매핑, 비JSON/네트워크 예외 한국어 fallback.
- 완료 3: 1.5 탭 헤더 부제 교체, 한글 자모/호환자모 프롬프트 거부, mode-tabs max-width를 본문과 같은 1240px로 수정.
- 완료 4: 기본 registry에 mustard만 있어 mug/small_box KeyError. 테스트에서 config의 실제 mesh를 test-only registry에 주입해 해결. sim/env.py 등 금지 파일 수정 없음. mock bbox는 GT bounds 투영으로 생성한 이상적 입력이며 실제 탐지 성능 평가 아님.
- 완료 5: localizer 테이블 평면은 sim.scene_builder.TABLE_TOP 참조. 숫자 .30 하드코딩 제거. SAM/FP import 없음.
- 변경 파일: web/static/app.js, web/static/style.css, web/app.py(/click 가드만 추가), web/teleop.py(모드 상호배제 가드), web/gdino15.py, web/gdino15_localize.py, perception/gdino15_api.py, tests/test_gdino15_api.py, tests/test_gdino15_localize.py, 이 notes 파일. 기존 타작업 미커밋 변경은 보존.
- 검사: node --check web/static/app.js 및 python -m py_compile 변경 Python 7개 통과.
- 전용 시험 exec1087: flock -w 120 /tmp/rp_measure.lock -c 'pytest -q -s tests/test_gdino15_localize.py tests/test_gdino15_api.py' -> 39 passed, 1 warning, 20.43s. 대기 상한은 요청의 900이 아닌 120으로 실행한 실수이며 실제 락 취득/시험 완료됨. mock bbox world contact 오차 mug=0.001626m, small_box=0.001132m, mustard=0.006274m.
- 이후 추가 자모/모드 5건 포함 API 회귀: exec1088, flock -w 900 /tmp/rp_measure.lock -c 'pytest -q tests/test_gdino15_api.py'. 기록 시 결과 대기 중이며 통과로 간주하지 말 것.
- 실제 DDS 호출 0, 토큰 설정 0, 5080/rp_test/Windows 웹캠/트래커 접근 0, 5096/PID5566 미접촉. 브라우저 동적 재검증 미실행. V-D15(sLNDYK6YhJcBQhg1)에 직접 변경/명령/39 passed 전달.

### 재개 지점 (I-D15c, 반드시 여기서 계속)
1. exec1088 결과 수집(추가 API 테스트 포함 예상 19건). 대기 종료/유실이면 환경 활성화 후 flock -w 900 /tmp/rp_measure.lock -c 'pytest -q tests/test_gdino15_api.py tests/test_gdino15_localize.py' 실행. 전체 pytest 금지.
2. 5096은 코드 반영 재시작하지 않았음. 기존 PID5566만 소유 확인 후 필요 시 재시작. 5080 및 rp_test 절대 접근 금지. V-D15와 mock UI 검증: 따라하기/G1에서 진입 거부, 1.5에서 숨김, /click409, 비JSON 결과 초기화/한국어, 탭 정렬.
3. [미완] 우선순위6 B-2는 안전상 노출하지 않음. UI 집기 버튼/endpoint/시뮬 pick 성공 시험 없음. 먼저 detect 응답에 서버 보관 detection_id+camera(K,T)/frame_seq+scene generation/시간을 붙이고, 전환/리셋/물체 이동 후 stale 박스를 거부할 정책 구현. raw bbox만 받는 현재 localize를 바로 실행에 연결하지 말 것.
4. B-2: exact canonical label이 status.objects의 정확 단일 key일 때만 name 사용(이름 키 외 pose GT 읽기 금지). config bounds_m 중심 c=(lo+hi)/2와 바닥 z=lo.z로 table_contact에서 body origin=[contact.x-c.x,contact.y-c.y,contact.z-lo.z] 보정(upright yaw=0 정책을 UI/응답 명시, yaw 관측치 없음). T_world_obj_est(R=I), inv(T_world_cam) @ T_world_obj_est 구성 -> rt.send('pick',name=name,T_cam_obj=...,gt_assist=False). rt.selected 설정 절대 금지. /gdino15/pick에는 cell owner/stop_latched 동일 게이트 및 busy/teleop/G1 차단 필요.
5. B-2 mock 시뮬 시험은 GT 투영이 입력 bbox 생성용임을 명시하고 실제 pick 성공/실패와 yaw=0 한계를 정직하게 남길 것. sim/env.py/control.py/grasp.py 등 금지 파일 수정하지 말 것.

## I-D15d (Codex, 2026-11-16, 커밋 없음)
- 입력 소스 simulation/webcam 선택 추가. 카메라를 새로 열지 않고 teleop Blueprint의 mutex 보호 preview_snapshot()을 주입해서 최근 3초 이내 JPEG만 재사용. 수신 프레임 없거나 stale이면 NO_FRESH_WEBCAM_PREVIEW 409. Windows 트래커 파일 수정/실행/카메라 접근 없음. 기존 preview 경로가 있으므로 getUserMedia fallback은 추가하지 않음.
- 웹캠은 RP_GDINO15_ALLOW_REAL=1일 때만 서버 및 API client 양쪽에서 허용. 기본403. 웹캠은 RP_GDINO15_ALLOW_UPLOAD 대신 별도 REAL 승인을 사용. 시뮬은 기존 ALLOW_UPLOAD=1 유지. UI 경고 '웹캠 프레임이 외부 클라우드로 전송됨', [실물웹캠] 배지, 실제 요청 모델명 표시. 탐지 중 소스/모델 전환 비활성.
- DDS_API_TOKEN 우선, 없으면 DDS_API_TOKEN_FILE 또는 기본 ~/.config/robot_percept/dds_token 읽기. 파일 mode가 600이 아니면 경로/토큰 없는 RuntimeWarning. 토큰 출력/로그 없음.
- 모델 pro/edge 선택. Pro=GroundingDino-1.5-Pro. 공식 SDK main README.md, dds_cloudapi_sdk/tasks/v2_task.py 확인했으나 Edge 모델명을 확인하지 못했고 cloudapi-sdk.deepdataspace.com은 ENOTFOUND. Edge는 RP_GDINO15_EDGE_MODEL 필수, GroundingDino-1.5- 접두 검증, UI '미확인' 유지. 임의 Tiny 대체 없음.
- /gdino15/history는 실제 모델명별 최근30 결과를 서버 메모리에 기록(이미지 제외, 영속 파일 아님). detection_id는 식별자일 뿐 pick용 프레임 검증 기능은 아님.
- 변경 파일: perception/gdino15_api.py, web/gdino15.py, web/teleop.py, web/app.py(Blueprint 주입 한 줄), web/templates/index.html, web/static/app.js, tests/test_gdino15_sources.py(신규), notes/gdino15_changes.md. 타 작업 미커밋/금지 파일 변경 보존.
- 검증: python -m py_compile 변경 Python 통과. node --check web/static/app.js 최종 통과(중간 PowerShell $() 치환 오류 발견 후 수정). flock -w 900 /tmp/rp_measure.lock -c 'pytest -q tests/test_gdino15_api.py tests/test_gdino15_sources.py tests/test_gdino15_localize.py' -> exec1001, 47 passed, 1 warning, 11.71s. 첫 실행 exec1000은46pass/1fail(예외 한국어 메시지 기대값만 수정). 실제 DDS 호출0, 토큰 설정0, 5080/rp_test/Windows 웹캠/트래커 접근0, 5096 재시작/접근0. UI 브라우저 검증 미실행.

### 재개 지점 (I-D15d, 여기서 계속)
1. [미완/blocked] B-2 선택 bbox → localize → T_cam_obj → rt.send pick 연결 및 GT 투영 mock 시뮬 pick 성공 시험은 시간 제한으로 미실행. UI '선택 박스로 집기 (연결 준비 중)'는 항상 disabled, 응답 pick_allowed=false. 웹캠은 앞으로도 집기 금지. rt.selected 설정 없음. yaw 미관측 표시.
2. B-2는 I-D15c 지침대로 서버 보관 bbox+camera(K,T)+frame/scene generation+만료 검증부터 구현. 현재 detection_id만으로 유효성 검증됐다고 간주 금지. 기존 raw bbox /localize를 바로 pick에 연결 금지. 정확 label 단일 name, config bounds 보정/upright yaw0, owner/stop_latched/busy/teleop/G1 게이트 필요.
3. 5096 코드 미반영. 필요 시 ss -ltnp | grep :5096으로 현 소유 PID만 확인 후 재시작. V-D15(sLNDYK6YhJcBQhg1)에 변경/계약/47pass 전달. 최종 브라우저 mock 검증 요청. 실제 DDS 호출 절대 금지.
4. 모델별 기록은 현재 bounded 메모리 기록뿐. 사용자 기대가 영속 비교 보고서이면 별도 bench 경로(GDINO15 전용)로 추가하되 금지 bench 파일 건드리지 말 것. Edge 실제 모델명은 공식 추가 문서 확보 전까지 미확인 유지.
## I-D15e (Codex, B-2 한정, 2026-11-16, 커밋 없음)
- 변경: web/gdino15.py, web/gdino15_localize.py, web/sim_worker.py(scene_generation 2행만), web/static/app.js, web/templates/index.html, tests/test_gdino15_pick.py, 이 기록. 금지 파일/5080/rp_test/Windows 카메라 미접근, 5096 미재시작, DDS 실제 호출 없음.
- POST /gdino15/pick: owner/stop/mode/teleop/G1/busy 게이트 409. 서버 최신 detect 결과와 bbox+label 정확 일치 필수(detection_id 생략 시 최신 결과 사용), webcam 결과 REAL_SOURCE_NO_PICK. 탐지 시작 기준 30초 만료, generation/scene_generation/last_command/camera/K/T/frame_seq 역행/RGB 변화 검증. RGB 변화는 >20 차이 픽셀이 0.2% 초과일 때 거부하는 보수적 휴리스틱이며 작은 이동의 완전 검출 보장은 아님.
- localize_from_bbox(table_contact) → config bounds xy center 및 lo.z 오프셋 → R=I world pose → inv(T_world_cam) @ pose. status.objects는 키만 전달(값을 읽지 않음). canonical 또는 canonical_*/canonical-* 다중 키 AMBIGUOUS422, 정확 canonical 단일 키만 허용. rt.selected 설정 없음. send('pick',name=...,T_cam_obj=...,gt_assist=False) 재사용. yaw 미관측, upright 가정 응답/UI 표시.
- UI: 시뮬 결과 선택 시 집기 버튼 활성, /gdino15/pick 직접 호출 및 한국어 접수/오류 표시. 명령 접수는 집기 성공을 뜻하지 않음. 브라우저 검증/실제 집기 성공 주장은 하지 않음.
- 테스트: 신규 14건 포함 4개 전용 파일 합계 61 passed(19.35s). 최초 59pass/2fail은 저장 토큰 파일 영향, DDS_API_TOKEN_FILE=/tmp/gd15-test-no-token 격리 후 모두 통과. 최종 탐지 시작 시점 TTL 보정/invalid detection_id 방어 후 신규 테스트 재실행 아래 결과 참조. SAM2/FoundationPose sys.modules 미로드 검증 포함. Python compile 및 node --check 통과.

### 재개 지점 (I-D15e, 필수)
1. [미완] 실제 시뮬 렌더 GT 투영 mock bbox → 실제 worker pick → held_object=='mustard' 시험. 이번 tests/test_gdino15_pick.py는 Flask mock/좌표/게이트만 검증하며 실제 pick 성공 시험은 아직 없음. GT는 테스트 bbox 생성용으로만 쓰고 구현에는 이름 키만 전달. Runtime에서 warmup을 끄고, SimEnv bounds 8코너 투영으로 mock detector 입력 생성 후 endpoint→rt.wait(command_id)→held_object 검증하는 test_sim_mustard_pick을 추가할 것(금지 파일 수정 금지). yaw0 가정 실패도 정직하게 기록.
2. 재개 환경/명령: source /home/user/anaconda3/etc/profile.d/conda.sh; conda activate robot_percept_g0c; cd /home/user/work/robot_percept; source sim_test/gl_env.sh; export PYTHONPATH=/home/user/work/robot_percept; export LD_LIBRARY_PATH=$CONDA_PREFIX/lib:${LD_LIBRARY_PATH:-}; export DDS_API_TOKEN_FILE=/tmp/gd15-test-no-token; export RP_PERCEPTION_WARMUP=0; flock -w 900 /tmp/rp_measure.lock -c 'pytest -q -s tests/test_gdino15_pick.py'. 실제 시험 함수 추가 후에는 같은 명령에 -k test_sim_mustard_pick 사용(현재 함수 미구현이므로 실행 성공으로 간주 금지).
3. [미완] 5096 재시작/브라우저 UI 확인. 필요 시 ss -ltnp로 :5096 소유 PID 확인 후 그 PID만 재시작. owner 게이트는 기존 arbiter와 같은 snapshot check이며 동시 owner 획득과 enqueue의 원자성 강화는 미구현. RGB 미세 이동/명령 직전 경쟁 한계 있음. 5080/rp_test/Windows 트래커·카메라 접근 금지.
4. V-D15(sLNDYK6YhJcBQhg1)에 변경/실행법/61pass/실제 집기 미완 직접 전달.

- I-D15e 최종 보정 후 재검증: tests/test_gdino15_pick.py 14 passed, 1 warning in 3.39s (exec1004).

## I-D15f (Codex, 공식 Edge 기본값/timeout 보정, 2026-11-16, 커밋 없음)
- 변경 파일: perception/gdino15_api.py, web/templates/index.html, web/static/app.js, tests/test_gdino15_api.py, tests/test_gdino15_sources.py, notes/gdino15_changes.md. 기존 타 작업 변경 보존, 금지 파일 수정 없음.
- 공식 Edge 기본값 GroundingDino-1.5-Edge 적용. RP_GDINO15_EDGE_MODEL 덮어쓰기 및 GroundingDino-1.5-* 검증 유지(Pro 값/빈 값/1.6/비정상 값 거부). availability.edge_model은 기본/환경변수 적용 실제 요청 이름 반환, 잘못된 설정이면 null. Pro 준비 상태는 잘못된 Edge 설정의 영향을 받지 않음.
- 기본 전체 탐지 deadline 40→90초. HTTP 1회 timeout=min(5,남은시간) 및 사용자 지정 timeout은 기존대로 유지. 가짜 monotonic 시계로 45초 이후 polling/48초 성공을 mock 검증, 실제 대기/클라우드 호출 없음.
- Edge 옵션의 미확인/환경변수 필수 문구 제거. 모델 선택 바로 아래에 "참고: 11-16 확인 시 클라우드 1.5 Edge 결과가 Pro와 동일했음(같은 백엔드로 보임)" 추가. 오류 안내는 미확인 대신 설정 오류로 수정. 결과 메타의 j.model 요청 모델명 표시는 그대로 유지. 같은 백엔드라는 표현은 부모 실API 관찰의 추정이지 서버 내부 모델 확인이 아님.
- 검증: 지정 conda/gl_env/PYTHONPATH/LD_LIBRARY_PATH 활성화, DDS_API_TOKEN_FILE=/tmp/gd15-test-no-token 격리 후 flock -w 900 /tmp/rp_measure.lock -c 'pytest -q tests/test_gdino15_api.py tests/test_gdino15_sources.py tests/test_gdino15_pick.py' → exec1005, 43 passed, 1 warning, 5.10s. 경고는 기존 dash pytest 플러그인 사용중단 예고. Windows node --check(web/static/app.js stdin) 통과.
- 실제 DDS API 호출0, 웹캠 접근0, 5080/rp_test 접근0, 서버 재시작0, 커밋0. 전체 git diff --check는 기존 타 작업 sim/control.py:463, sim/grasp.py:174 공백을 지적했으나 금지 파일이므로 수정하지 않음. 대상 tracked UI 두 파일 diff --check는 아래 최종 검사로 확인.

### 재개 지점 (I-D15f)
1. 이번 요청 범위 구현/전용 mock 회귀 완료. [미완] 실행 서버 반영/실제 브라우저 확인은 하지 않음. 사용자 테스트 중이므로 5080 및 /home/user/work/rp_test, 웹캠 접근 금지 유지. 실제 API 재호출 금지.
2. 실API에서 보고된 1.5 Edge/Pro 동일 결과는 요청 모델명 표기와 별개이며 응답에 실제 내부 모델 필드 없음. 결과 메타는 요청 모델명을 의미함. 기존 위 I-D15e 실제 worker pick 검증/경쟁 한계는 본 수정에서 다루지 않음.

## I-D15g (Codex, 1.5 웹캠 실시간 오버레이, 2026-11-16, 커밋 없음)
- 변경 파일: web/teleop.py, web/gdino15.py, web/static/app.js, web/static/style.css, web/templates/index.html, tests/test_gdino15_preview.py(신규), notes/gdino15_changes.md. 금지 파일/기존 타작업 변경 보존.
- 기존 /teleop/preview.mjpg는 이미 teleop_enabled와 독립. 제어 활성화 로직은 변경하지 않았으며 1.5 웹캠 UI에서만 MJPEG img 연결. 탭 이탈/시뮬 소스 선택 시 src 제거 및 미리보기 타이머 해제. SAM2 teleop.js 수정 없음, /click 가드 유지.
- /teleop/status에 mutex 내 스냅샷 기준 preview_age_ms 추가(null=프레임 없음). UI는 활성 웹캠 탭에서만 500ms 간격 상태 조회, 최근 3초 프레임 없으면 '웹캠 미리보기 없음(트래커 미연결)' 및 오래된 영상 숨김. 상태 조회 실패도 3초 경과 후 없음 표시.
- 웹캠은 img 위 투명 canvas 박스만 렌더. canvas 내재 크기=탐지 응답 width/height, 표시 크기는 영상 영역 100%로 스케일. MJPEG와 탐지는 동일 tracker JPEG를 소비하고 서버 디코드/인코드는 좌우 반전 없음, UI 추가 CSS mirror 없음. 실제 트래커 코드/장치 접근 없이 이 공통 픽셀 경로로 방향 일치 확인(비대칭 색상 JPEG 테스트 포함).
- 서버 detected_at은 탐지 요청 시 선택한 프레임 수신 시점(epoch seconds, preview monotonic age 보정). '탐지 시점 HH:MM:SS 기준' 라벨, 프레임 시점부터 10초 후 오버레이 opacity .35. 시뮬 정지 영상은 기존대로 표시. 탐지 요청은 버튼 클릭에서만, 타이머는 상태 조회/오버레이 갱신뿐. 웹캠 pick 비활성/외부 클라우드 전송 경고 유지.
- 검증: 지정 conda/gl_env/PYTHONPATH/LD_LIBRARY_PATH, Node 경로 명시 후 flock -w 900 /tmp/rp_measure.lock -c "pytest -q tests/test_gdino15_preview.py" → exec1008, 4 passed, 1 warning, 0.99s. 실제 DDS 호출0/장치 접근0. 테스트: disabled 상태 MJPEG 수신 및 상태 불변/no send, missing/stale age, webcam→simulation 프레임 소스와 좌우 방향 및 pick 정책, Node mock DOM 탭/소스 연결·해제/타이머 해제/투명 오버레이/크기/시점/10초 fade/자동 탐지 없음.
- 최초 exec1006은 Node PATH 미설정으로 3 passed/1 skipped. exec1007은 PowerShell의 $PATH 보간으로 테스트 실행 전 종료(저장소 영향 없음). LF .sh 안에서 Node PATH 설정한 exec1008에서 4건 전부 통과. node --check web/static/app.js 및 py_compile web/teleop.py web/gdino15.py 통과. 대상 tracked 4파일 git diff --check 통과. 기존 dash pytest 플러그인 사용중단 예고 1건.

### 재개 지점 (I-D15g)
1. 요청 구현/전용 mock 테스트 완료. [미완] 실제 브라우저·MJPEG 장치 시각 검증은 사용자 장치 접근 금지 때문에 하지 않음. 5080, /home/user/work/rp_test, Windows 웹캠/트래커 접근 없음. 개발 서버 5096도 접근/재시작 안 함. 필요하면 :5096의 현재 소유 PID만 확인 후 해당 PID만 재시작하고, DDS 실제 호출 없이 mock UI 확인할 것.
2. live 박스는 추적 결과가 아닌 과거 탐지 프레임 기준이며 움직이는 물체를 따라가지 않음(라벨/10초 fade로 명시). 미리보기 해상도/구도가 이후 바뀌면 기존 박스가 현재 영상의 물체와 맞지 않을 수 있음. 이 요청은 자동 재탐지/추적을 하지 않음.
3. I-D15e 실제 worker pick 검증/경쟁 한계는 이 작업 범위 밖으로 그대로 유지. 커밋 없음.

## I-D15h (Codex, 일반 한영 사전/소스별 프롬프트, 2026-11-16, 커밋 없음)
- 변경 파일: config/vocab_ko_en_general.yaml(신규 JSON 형식), perception/gdino15_api.py, web/gdino15.py, web/static/app.js, tests/test_gdino15_prompts.py(신규), notes/gdino15_changes.md. 기존 타작업 변경 보존.
- 일반 사전: 명사 별칭 538개, 고유 영어 물체명 462개(464개 개념 행, 중복 영어 통합), 색/크기/모양 수식어 41개. 웹캠은 일반 사전만 사용(병=bottle, 컵=cup), 시뮬은 기존 frozen aliases/phrases 우선 후 일반 사전 fallback. config/vocab_ko_en.yaml 및 web/gdino15_localize.py 수정 없음.
- 조사/요청 표현/물체 연결과 한영 혼용, 중복 제거, DDS 마침표 형식 지원. 남은 한글/자모는 UNKNOWN_KOREAN_PROMPT 400 및 unsupported_words 목록과 지정 한국어 안내 반환. 일부 알려진 명사가 있어도 모르는 한글을 무시하지 않음.
- Blueprint와 API client 모두 source를 변환에 전달. UI 결과 메타에 실제 전송 프롬프트 표시, 미지원 단어별 오류 안내. 기존 집기 경로/라벨 정규화 변경 없음.
- 전용 검사: 지정 conda/gl_env/PYTHONPATH/LD_LIBRARY_PATH 및 DDS_API_TOKEN_FILE=/tmp/gd15-test-no-token, flock -w 900 /tmp/rp_measure.lock -c "pytest -q tests/test_gdino15_prompts.py" -> exec1010, 37 passed, 1 warning in 0.74s. 경고는 기존 dash pytest 플러그인 사용중단 예고. 최초 exec1009는 생성 과정의 JS replacement 특수문자 해석으로 Python 구문 오류, 함수 안전 재구성 후 37건 통과.
- 실제 DDS 호출0, 실제 웹캠/트래커 접근0, 5080/rp_test 접근0, 서버 접근/재시작0, 커밋0.

### 재개 지점 (I-D15h)
1. 요청 범위 구현과 전용 mock 테스트 완료. [미완] 서버 반영 및 실제 브라우저/장치 시각 검증은 미실행(접근 금지 준수). 최종 UI 표시는 prompt 응답값 기반이며 실제 DDS 호출 검증 아님.
2. 일반 사전은 로컬 규칙 기반이며 임의 한국어 자연어/모든 활용형 번역기가 아님. 등록되지 않은 한글은 목록으로 거부하고 영어 입력을 안내. 필요 시 신규 일반 사전만 확장; frozen 시뮬 vocab 및 B-1 라벨 정규화는 변경하지 말 것.
3. I-D15e 실제 worker pick 검증/경쟁 한계 및 I-D15g 과거 탐지 오버레이 한계는 이 작업과 별개로 유지.


## I-D15i (Codex, V-D15 한국어 사전 결함 3건 수정, 2026-11-16, 커밋 없음)
- 변경 파일: perception/gdino15_api.py, tests/test_gdino15_api.py, tests/test_gdino15_prompts.py, notes/gdino15_changes.md. config 사전/금지 파일 수정 없음. 기존 타작업 변경 보존.
- 머리명사 중복: 일반 사전 의미 키로 비교해 단독 명사가 다른 구의 마지막 단어와 같으면 흡수. 시뮬 색을 입히기 전 의미를 보존하므로 pink bottle로 변환된 '병'도 mustard bottle에 흡수. 입력 순서/띄어쓰기 무관. '머스타드 병을 찾아줘'는 두 소스 모두 mustard bottle . 이며 물병/향수/ballpoint pen에도 같은 원칙 적용. 명시적 색이 붙은 별도 병은 보존.
- 사용자 색 우선: 사용자 색 수식어가 있으면 시뮬 noun phrase의 기존 색만 제거하고 사용자 색을 적용. 동일 색 중복도 방지하며 small 같은 다른 속성은 유지. '빨간 병' -> red bottle ., '분홍 병' -> pink bottle ., '노란 작은 박스' -> yellow small box . . 일반/시뮬 기본 별칭과 색 없는 요청은 기존대로 유지.
- 자모 4건은 예외 문자열 정규식 대신 exc.value.code==UNKNOWN_KOREAN_PROMPT와 unsupported_words를 검사. POST/GET 모두 호출되지 않음을 확인. 한국어 메시지 변경은 유지.
- 24개 회귀 케이스 추가(12문구 x 2소스). 기존 '펜 볼펜' 기대값은 일반 머리명사 흡수 규칙에 따라 ballpoint pen 하나로 갱신.
- 환경: 지정 conda/gl_env/PYTHONPATH/LD_LIBRARY_PATH, DDS_API_TOKEN_FILE=/tmp/gd15-test-no-token. flock -w 900 /tmp/rp_measure.lock -c "pytest -v tests/test_gdino15_api.py tests/test_gdino15_sources.py tests/test_gdino15_localize.py tests/test_gdino15_pick.py tests/test_gdino15_prompts.py --junitxml=/tmp/d15i_results.xml" -> exec1011, 129 passed, 1 warning in 16.94s. warning은 기존 dash pytest 플러그인 사용중단 예고. 요청된 5개 파일만 실행(preview 제외).
- 파일별 결과: test_gdino15_api.py 21 passed, test_gdino15_sources.py 8 passed, test_gdino15_localize.py 25 passed, test_gdino15_pick.py 14 passed, test_gdino15_prompts.py 61 passed.
- 구문/대상 trailing whitespace 검사 통과. 최초 패치 시도는 conda 미활성 python shim 실행 불가로 변경 없이 종료, 활성화 후 정상 적용/시험 완료.
- 실제 DDS API 호출0, 5080/rp_test/웹캠 접근0, 서버 재시작0, 커밋0. 테스트는 기존 mock/합성 입력/시뮬 렌더만 사용.

### 재개 지점 (I-D15i)
1. 요청한 결함 3건 수정 및 지정 5파일 129건 전체 통과. 이번 범위 미완 없음. 검증자는 notes/verify_d15.md 9차 a/b/c를 재확인하면 됨(해당 파일은 수정하지 않음).
2. 실제 서버/브라우저/장치 검증은 접근 금지로 실행하지 않음. 실제 DDS API 재호출 없이 회귀 확인 가능. 기존 I-D15e worker pick/경쟁 및 I-D15g 과거 프레임 오버레이 한계는 이번 범위 밖으로 유지.

## I-UI1 (2026-11-16) 구현 및 재개 지점

- 수정: web/gdino15.py, web/static/app.js의 gd15 영역, web/templates/index.html의 1.5 탭. 신규 tests/test_gdino15_tracking.py. 커밋 없음. 기존 dirty 내용 보존.
- 1.5 탐지 원본 RGB→BGR로 MultiBoxTracker LK 초기화. GET /gdino15/tracking?detection_id=...에서 서버 프레임 update, POST /gdino15/tracking/reset에서 해제. 브라우저 140ms(최대 약 7Hz) 단일 순차 폴링. 추적 스레드 없음.
- 웹캠은 기존 preview_provider 최신 JPEG만 재사용, 같은 at이면 중복 update 생략. 시뮬은 runtime.frame(rgb_only=True), 응답에 해당 JPEG를 포함해 현재 프레임과 박스 함께 표시. 장치·5080 접근 없음.
- lost/needs_redetect, 해상도/프레임 오류, generation 변경, stale preview는 추적 끊김 안내와 흐림 표시. 자동 DDS 재호출 없음. LK 기본 나이 정책을 웹에서는 120프레임/30초로 설정(약 17초~30초 내 명시적 재탐지 필요). 탭/소스/모델/새 탐지 및 pagehide 시 폴링 정리, 진행 중 fetch abort/epoch 검증.
- 선택 집기는 result.objects 원본만 사용. 기존 stale 검사 변경 없음. SAM/Tiny/grounding/FP import 없음.
- DDSUsage.execute(resolve_model(model), detect) 연결: 예약 상한 초과 409 DAILY_CAP_REACHED + 한국어, 성공/실패/지연 기록. 토큰/프롬프트/이미지 장부 저장 안 함. 예약+완료 이벤트 두 줄이 논리 호출 1건.
- GET /gdino15/usage와 사용량 패널, 공식 대시보드 링크. 단가 미설정 안내 또는 추정 사용액/잔액(설정 단가 가정·로컬 집계·공식 청구액 아님). 통화는 환경 설정에 따르므로 UI에 위안이라고 고정하지 않음.
- 검증: 요청 환경 + flock -w 900 /tmp/rp_measure.lock -c 'python -m pytest -q tests/test_gdino15*.py', 임시 HOME으로 실제 사용량 파일 보호: **138 passed, 1 skipped, 1 warning / 20.24s**. 신규 6개 포함. 실제 DDS 호출 0. web/gdino15.py py_compile 통과. WSL node 없음, Windows node 문법 검사 별도 확인.
- 미완: 실제 브라우저/장치 E2E는 접근 제한상 수행하지 않음. DDS 402/403의 별도 잔액부족 코드는 기존 API가 403을 인증오류로 변환하여 web 경로에서는 원 상태를 복원할 수 없음. 이 범위에서는 기존 인증 오류 유지(일반 403을 잔액부족으로 오인하지 않음).
- **I-UI1 재개 지점**: V-SVC가 mock 회귀 및 허용된 환경에서 UI 렌더/폴링 해제/시뮬 원본 박스 집기 stale 게이트 검증. 필요하면 공개 API 상태 보존은 perception/gdino15_api.py 별도 작업에서 진행. 장기 다중 브라우저 추적은 현재 서버 단일 활성 1.5 모드와 동일하게 공유 상태이며 다중 세션 격리는 별도 개선 필요.


## I-UI2 (2026-11-16, 커밋 없음)
- 신규 web/services.py: 하이브리드 탐지, 로컬 모델 상태, 기억 질의/삭제, 스캐너 시작/중지. web/static/services.js 및 두 탭 UI 추가. 기존 web/app.py에는 Blueprint와 공유 ObjectMemory 등록만 연결.
- LocalTiny는 서버 프로세스 내 lazy 생성/GPU 필수, 로딩/실패 상태 및 LOCAL_GPU_REQUIRED/LOCAL_LOAD_OR_DETECT_FAILED 코드. 공유 lock으로 하이브리드와 스캐너 Tiny 접근 직렬화. 실제 Tiny 로드하지 않음.
- HybridDetector.detect 결과별 로컬/클라우드 결정 배지, 로컬 점수/채택 여부/사유 및 지연 분해/정책 미튜닝 표시. 기존 HybridDetector의 allow_real/업로드 승인 및 DDSUsage 예약/상한 정책 그대로 사용. 1.5와 기본 장부 파일 경로 공유. 실제 DDS 호출0.
- MemoryScanner에는 공유 LocalTiny만 명시 주입(allow_cloud=False, model=Tiny). 주기 기본10초, 1~86400초 검증. 감시 상태/최근 프레임 취득 시각/기록 수/클라우드0회 표시. 감시는 탭 이탈 후에도 계속되며 UI에 명시, 중지 버튼으로 종료. 썸네일은 서비스 생성 시 명시 False.
- 1.5 Blueprint memory 인자 주입 및 성공 결과 저장만 추가(실패 시 memory_recorded=False; 탐지 성공은 보존). 탐지 경로에서 Tiny/SAM/FP 호출 없음. 하이브리드 결과도 실제 모델명으로 저장.
- 공용 1.5 격리 플래그를 두 새 탭에도 적용: /click 및 따라하기 기존 서버 게이트 재사용. service 식별 시 /gdino15/pick도 거부. 탭 전환시 GD15 preview/LK 폴링, 서비스 status 폴링/진행 중 하이브리드 fetch, legacy video src 해제. 전역 시스템 상태 스트림은 유지(로봇 상태 UI 용도).
- 변경 파일: web/services.py, web/static/services.js, tests/test_services_web.py(신규); web/app.py, web/gdino15.py, web/static/app.js, web/templates/index.html, 본 notes. 금지 파일 수정/커밋/5080/rp_test/장치 접근/서버 시작 없음.
- 검증: 지정 conda/gl_env/PYTHONPATH/LD_LIBRARY_PATH, 임시 HOME 사용량/기억 파일 격리, DDS_API_TOKEN_FILE=/tmp/ui2-no-token. flock -w 900 /tmp/rp_measure.lock -c 'python -m pytest -q tests/test_services_web.py tests/test_gdino15*.py' -> 145 passed, 1 skipped, 1 warning in 18.86s (exec1018). 신규 테스트 7건. skip은 기존 preview Node mock 테스트(WSL Node 없음). warning은 기존 dash 플러그인. Windows node --check app.js/services.js 통과, Python py_compile 통과, 대상 tracked diff --check 통과.
- V-SVC(BC6iR40hb8IiUHII)에게 계약/파일/145pass/미검증 범위 직접 전달.

### I-UI2 재개 지점
1. [미완] 실제 브라우저 렌더/탭 전환 E2E 및 실제 Tiny GPU 첫 로딩은 미실행. 부모가 승인 환경에서 확인. 개발 서버 필요 시 5096만, 기존 PID 소유 확인 후 작업. 실제 DDS 호출/웹캠 접근 금지 유지.
2. last_scan_at은 마지막 성공 프레임 취득 시각이며 Tiny 탐지/DB 기록 완료 시각과 다름. MemoryScanner API가 완료 timestamp를 제공하지 않아 별도 프레임 provider에서 계측. 정확한 완료 시각이 필요하면 모듈 소유자에게 API 확장 요청(금지 파일 수정하지 않음).
3. 모델 로드/탐지 실패는 공개 예외 텍스트를 숨기는 고정 코드. scanner.last_error는 MemoryScanner가 예외 클래스명만 제공하므로 /services/status.local_error를 함께 확인. 느린 Tiny의 stop은 SCANNER_STOP_PENDING409이며 늦은 결과는 기존 scanner가 버림.
4. 기존 GD15 Node mock fixture는 I-UI1부터 window/타이머 환경이 추가되어 Node 있는 환경에서 보강 필요 가능성. 이번 1skip을 브라우저 검증 통과로 해석하지 말 것. 전역 system status stream은 탭 간 공용 상태 전달이라 유지.

## I-UI3 (Codex, UI 결함 D1/D2/D3, 커밋 없음)
- 변경: web/static/app.js, web/templates/index.html, tests/test_ui3_frontend.cjs(신규), 본 notes. 기존 dirty 변경 보존. services.js/web/services.py/web/gdino15.py는 수정 불필요.
- D1: 성공한 탭 전환 뒤 헤더 부제를 4개 모드별로 설정. SAM2: SAM2.1 · FoundationPose · MuJoCo Franka Panda / 1.5: 기존 문구 / 하이브리드: Tiny(로컬) → 1.5(클라우드) 혼합 / 물건 기억: 로컬 Tiny 감시 · 목격 기록.
- D2: LK 응답 박스 좌표는 그대로 사용하되 tracker id로 최초 result.objects의 탐지 라벨/점수를 조회하여 표시. 추적 confidence=1.00으로 탐지 점수를 덮지 않음. 추적 상태는 별도 hint 크기 요소에 '추적 LK n프레임'. 자동 DDS 재호출/집기 동작 변경 없음.
- D3: 하이브리드 경고를 요청한 사용자용 문구로 교체(로컬 우선/불확실할 때 1.5 호출/단독 결과 탭 안내).
- 검증 환경: 지정 conda robot_percept_g0c + sim_test/gl_env.sh + PYTHONPATH/LD_LIBRARY_PATH. DDS_API_TOKEN_FILE=/tmp/iui3-no-token. flock -w 900 /tmp/rp_measure.lock -c "python -m pytest -q tests/test_services_web.py tests/test_gdino15_tracking.py" -> 13 passed, 1 warning in 2.98s (exec1001). warning: 기존 dash pytest 플러그인 사용중단 예고. shell libtinfo 버전 경고는 종료/테스트 결과 영향 없음.
- Windows Node v26.5.0: node --check app.js, services.js 통과. node tests/test_ui3_frontend.cjs 통과: 네 탭 부제, 재정렬된 tracker id와 confidence=1.00에서도 원래 0.93/0.87 탐지 점수 유지, 별도 LK 안내, 사용자용 하이브리드 문구. VM/DOM/network는 전부 mock.
- 실제 DDS 0회, 5080·/home/user/work/rp_test·웹캠 접근 0회, 서버 시작/재시작 0회, 커밋 0회. 금지 경로 수정 없음.

### I-UI3 재개 지점
1. 요청 D1/D2/D3 수정 및 전용 회귀/JS 문법/mock UI 검증 완료. 이번 범위 미완 없음.
2. [미완/검증 한계] 실제 브라우저 시각 E2E·실제 DDS·실제 Tiny GPU·장치는 미실행. 기존 notes/verify_ui.md의 실제 Tiny/웹캠/사라짐 UI 검증 한계는 유지하며 해당 파일은 수정하지 않음.
3. 재검증: 지정 2파일 pytest와 Node tests/test_ui3_frontend.cjs. Node 없는 WSL에서는 Windows node로 UNC repo 경로의 cjs를 실행 가능. 공유 작업 트리이므로 기존 타작업 변경 유지.


## I-CACHE (Codex, 테스트 상태 격리/0원 캐시/비용 안내, 커밋 없음)
- 변경 파일: perception/state_paths.py(신규), perception/gdino15_cache.py(신규), perception/dds_usage.py, perception/object_memory.py, perception/hybrid_detector.py, web/gdino15.py, web/services.py, web/static/app.js, web/static/services.js, web/templates/index.html, tests/conftest.py(신규), tests/test_gdino15_cache.py(신규), tests/test_gdino15_tracking.py, 본 notes. 기존 dirty 변경 보존; 금지 파일 수정 없음.
- 최우선 격리: autouse fixture를 gdino15/services/hybrid/memory/dds_usage 이름의 테스트 모듈에만 적용. HOME, RP_DDS_USAGE_PATH, RP_OBJECT_MEMORY_DB, DDS_API_TOKEN_FILE을 테스트별 tmp_path로 강제. DDSUsage가 RP_DDS_USAGE_PATH를 존중하도록 수정. ObjectMemory 기본 state/thumbnail 경로는 import 때 고정한 HOME 대신 생성 시 HOME으로 계산.
- 런타임 가드: PYTEST_CURRENT_TEST가 있으면 OS passwd 기준 실제 사용자 ~/.local/state/robot_percept 내부 경로를 거부. DDSUsage 생성/파일 잠금 및 ObjectMemory 생성/DB 연결 시 확인. 명시 경로/환경변수로 실제 파일을 지정해도 거부. 신규 검사에서 실제 두 파일의 size/mtime_ns가 그대로임을 확인; 기존 오염 기록 삭제는 하지 않음.
- 캐시: 프로세스 메모리만 사용, RGB->64x48 gray 축소 평균 절대차 <=2, 동일 원본 shape, 모델/소스 분리, 기본 TTL simulation300초/webcam20초. 최대16건/만료 정리/deepcopy 및 잠금. 정규화 구문 집합 부분집합이면 정확히 일치하는 label만 필터링(불명확한 라벨을 추측해 재사용하지 않음). 이미지 디스크 저장 없음.
- 1.5 Blueprint별 캐시 및 HybridDetector 인스턴스별 캐시. 실제 DDS 성공만 캐시; 캐시 hit는 usage.execute를 건너뛰어 예약/장부/상한 소모0. 하이브리드 로컬 판단은 매번 유지하고 불확실할 때 클라우드 캐시 확인, cache hit시 cloud_called=False/decided_by=cloud. 기존 업로드/실물 승인/availability 게이트 유지.
- 응답 cache_hit/cached_from(epoch 초)/cache_badge 및 UI '캐시 재사용(0원)'/원 탐지 시각. 두 탭 '새로 탐지' 버튼 -> force:true(불리언만 허용). 하이브리드 force는 로컬 판단을 무시하는 무조건 클라우드 호출이 아니라, 클라우드 fallback이 필요한 경우 캐시만 우회한다.
- 두 탐지 버튼 옆 '이번 탐지 약 0.1위안(캐시면 0원)' 표시(하이브리드는 클라우드 호출 시). 기존 설정 단가/공식 청구액 아님 안내 보존. DDSUsage.summary cap_warning은 일일 상한80% 이상일 때 제공, 두 탭 사용량에 경고 표시.
- 검증: 지정 robot_percept_g0c/gl_env/PYTHONPATH/LD_LIBRARY_PATH에서 flock -w 900 /tmp/rp_measure.lock -c 'python -m pytest -q tests/test_gdino15*.py tests/test_services_web.py tests/test_hybrid_detector.py tests/test_object_memory.py tests/test_dds_usage.py --tb=short' -> **218 passed, 1 skipped, 1 warning in 26.45s** (/tmp/icache-tests2.log). 신규 cache 9건: 동일 프레임 DDS mock POST0/장부1, 변화 재호출, force, subset, sim/webcam TTL, 모델/소스/복사 격리, 실제 경로 가드/파일 불변, 비용/80% 문구, 하이브리드 hit/force, endpoint TTL 포함. 기존 장부 실패 테스트는 캐시 우회 force:true로 목적 보존.
- 최초 회귀 213passed/1skipped/2failed는 새 테스트의 http_ok GET side_effect가 첫 호출 후 소진된 fixture 문제. 반복 성공 mock으로 수정 후 위 전체 통과. skip은 기존 preview의 WSL Node 없음, warning은 기존 dash pytest 플러그인. Windows node --check app.js/services.js 및 node tests/test_ui3_frontend.cjs 통과. 대상 tracked app.js/index.html git diff --check 통과.
- 실제 DDS0/장치0/5080·rp_test 접근0/서버 시작·재시작0/커밋0. 실제 HOME 파일은 읽기 stat 검증만, 수정/삭제하지 않음.

### I-CACHE 재개 지점
1. 구현/전용 및 기존 mock 회귀 완료. V-UI(AZjOOK4lAVa01gXZ)에게 결과 직접 전달. [미완/검증 한계] 실제 브라우저 시각 E2E/실제 DDS/Tiny GPU/웹캠은 금지로 미실행. skip을 통과로 해석하지 말 것.
2. UI 캐시 배지와 force 버튼/비용 경고를 허용된 mock 브라우저 환경에서 확인 가능. 실제 DDS 재호출 없이 위 pytest와 Windows Node로 재검증. 캐시는 각 Blueprint/HybridDetector 인스턴스 내에만 있어 프로세스 재시작 시 삭제되고 두 탭 간 공유되지는 않음.
3. 부분집합 라벨 필터는 정규화된 영어 구문과 DDS label의 정확한 일치만 허용. 임의 DDS 라벨 동의어 매핑/다중 서버 공유 캐시/기존 실제 장부 mock 행 정리는 범위 밖. 금지 perception/gdino15_api.py와 grounding.py는 읽기만 수행.
