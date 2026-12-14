# verify_d15

판정: NEEDS WORK (구현 대기)

## 기준선
- HEAD b80d817, pytest 기준 387 passed(57e59cf)
- 미커밋 타작업: sim/control.py env.py grasp.py, web/cell_executor.py 등
- 읽음: web/app.py(546줄), index.html(158), app.js(203), perception/localize.py(60)
- 현재 1.5 구현 없음, notes/gdino15_changes.md 없음

## 재개 지점
구현자 단계 A 보고 대기 -> 항목1~6 검증

## 1차 정적 검토 (구현 초안 perception/gdino15_api.py, web/gdino15.py; 실호출 0)
- 경로/모델/Token 헤더/폴링 경로(/v2/task/grounding_dino/detection, /v2/task_status/{uuid})/body 구조: SDK(v2_task.py, base.py)와 일치
- 불일치: image 필드가 순수 base64, SDK는 data:image/jpeg;base64, 접두 -> FAIL 사유(구현자에 통보)
- 경미: GET에 Idempotency-Key 전송, code 202001 Retry 미처리
- 양호: 토큰 미설정/업로드 미승인/실물 차단 availability 선행, DDS_API_BASE loopback 제한, 응답 검증
- 미검증: 동적(mock) 오류, 브라우저, sys.modules, 회귀, pytest
## 재개 지점
단계 A 보고 수신 후 항목 2~6, 최종 pytest. 판정 NEEDS WORK 유지.

## 2차 (단계 A 동적 검증, 직접 재현)
- bench/verify_d15/mock_dds.py(loopback mock), t_client.py: 토큰없음/업로드플래그없음/실물 -> 네트워크 0, 코드 TOKEN_NOT_CONFIGURED/UPLOAD_NOT_APPROVED/REAL_FRAME_BLOCKED
- 정상: POST /v2/task/grounding_dino/detection (Token, Idempotency-Key, data:image/jpeg;base64, model GroundingDino-1.5-Pro, targets bbox) + GET /v2/task_status/abc123 (Token만) = SDK 일치
- 401 API_AUTH_FAILED, 429 API_RATE_LIMITED, 202001 API_RETRY, 비JSON/불량 bbox/토큰 포함 라벨 API_INVALID_RESPONSE, failed API_TASK_FAILED, hang/무한 running API_TIMEOUT, evil base INVALID_API_BASE: 모두 크래시 없음
- sys.modules: sam2/foundationpose/torch/perception.grounding 0 (클라이언트 단독 import). 정적 grep import 0
- tests/test_gdino15_api.py 14 passed
- 브라우저: 5096 토큰 미설정 표시+탐지 버튼 disabled, 5097(내 mock) 박스 2개 오버레이/목록/[시뮬인식], SAM2 탭 복귀 정상. 스크린샷 bench/verify_d15/d15_*.png
- 전체 pytest: flock 100s 대기 초과(다른 작업이 lock 보유) -> 미실행. B 완료 후 재시도 필요
## 결함
1. 1.5 탭에서 로봇 선택·따라하기 툴바 노출(스냅샷 재현). 따라하기 시 #video-wrap 이동->/click 가능성(정적: teleop.js:10)
2. app.js:231 r.json() try 밖: 비JSON 응답 시 예외
3. 탭 서브타이틀 'SAM2.1 · FoundationPose' 헤더가 1.5 탭에서도 유지(경미)
4. 'ㅋㅋㅋ' 같은 자모 프롬프트가 한글 검사 통과(경미)
## 재개 지점
단계 B(/gdino15/localize) 검증, G1 겹침(Gemini 2번)·오류 시 캔버스 잔존 재현, 최종 전체 pytest(flock -w 900)

## 3차 (단계 B-1, 직접 재현)
- bench/verify_d15/t_loc.py, 포트 5097(stub, 내 서버): GT 투영 bbox -> /gdino15/localize 200, xyz=world table_contact, XY 오차 (-2.1,+2.9)mm, z=0.30(테이블면), [시뮬인식], sam_used=false, gt_assist=false. 라벨 'mustard bottle'/'머스타드'/'mustard' 동일
- 오류: unicorn 422 UNKNOWN_HEIGHT_PRIOR, 역전/범위밖/비배열/NaN bbox 400 INVALID_BBOX, 키 누락 400 INVALID_INPUT, 크래시 없음
- 한계: bbox가 GT 투영(이상적)이라 실제 DINO 박스 오차는 미평가. table_plane z=0.30 하드코딩(web/gdino15_localize.py CameraModel)
- B-2(박스 기반 pick 실행) 미구현 -> 항목 7 미완
- 전체 pytest 미실행(lock 대기)

## 4차 (I-D15c 수정 확인, 직접 재현, 5097 mock)
- tests/test_gdino15_api.py+test_gdino15_localize.py: 44 passed (flock 하 22.7s) -> localize KeyError 해소
- 1.5 탭: 로봇선택/따라하기 툴바/legacy-panel/stepper/video-wrap 모두 display none, 부제 'Grounding DINO 1.5 · DeepDataSpace API · SAM/FP 미사용'
- 1.5 탭에서 POST /click -> 409 GDINO15_MODE_BLOCKED; SAM2 탭 복귀 후 /click 정상 경로(404 물체 아님 메시지), 툴바/영상 복귀
- 미확인: node 없어 node --check 불가, 오류 시 캔버스 초기화·G1/따라하기 활성 시 탭 진입 차단 미재현, 전체 pytest 보류(사용자 테스트 중), B-2 미구현
- 5차: I-D15d 47 tests(api+sources+localize) 재현 결과 위 출력 참조; 웹캠 게이트 RP_GDINO15_ALLOW_REAL=1 필요(코드 확인), B-2 미완, UI/브라우저 미재검증

## 6차 B-2 (5097 stub+mock DDS, t_pick.py 직접 재현)
- mode 활성 전 pick 409 GDINO15_MODE_REQUIRED; 잘못된 bbox 409 STALE_DETECTION; detect->pick 202 (gt_assist=false, sam_used=false, [시뮬인식], 'yaw 미관측 upright 가정'); 약 6초 내 held_object=mustard(실제 sim 파지 성공), 재사용 시 409 ROBOT_BUSY
- 추정 XY 오차 약 5.7mm(GT 투영 박스 입력, 실제 DINO 아님)
- 미검증: UI 집기 버튼(브라우저 창 끊겨 불가), 전체 pytest 보류, mug/small_box 실 sim pick

## 7차 코드 리뷰(정독, 실API 0회)
- resolve_model: Edge는 RP_GDINO15_EDGE_MODEL 정규식 GroundingDino-1.5-<x>, Pro와 같으면 거부 -> 요청 body model은 실제로 다름. 부모 관찰(Pro/Edge 결과 비트 동일)은 서버측 별칭 가능성, 클라이언트 결함 아님. UI는 '요청 모델명'으로 표기하고 '다른 모델 결과'를 단정하지 말 것
- 기본 timeout 40s는 Edge 첫 호출(부모: 40s 초과, 90s 성공)에 짧음 -> Edge 선택 시 90s 권장(요청)
- estimate_pick_pose: status objects 키만 사용(GT 미열람), 후보 다중 시 AMBIGUOUS 422, yaw 0 upright 가정 명시
- 잔여: UI 집기 버튼 직접 브라우저 검증은 부모가 5080에서 수행(내 재현 아님), 전체 pytest 보류

## 8차 I-D15f/g (5097 mock, 합성 JPEG을 /teleop/preview에 직접 POST; 실웹캠·실API 0)
- pytest tests/test_gdino15_* + test_teleop.py: 75 passed, 1 skipped(node unavailable: preview JS 시험 1건 미실행)
- 따라하기 비활성에서 preview POST/mjpg 수신: teleop enabled False 유지, state ready, active_command None, 로봇 명령 변화 없음. mjpg 1500B에 --frame 확인
- 웹캠 탐지: 프레임 없으면 409 NO_FRESH_WEBCAM_PREVIEW; 프레임 있으면 200 [실물웹캠] pick_allowed=false, detected_at 포함; webcam pick 409 REAL_SOURCE_NO_PICK; 1.5 모드 중 /teleop/mode enable 409; 모드 해제 후 정상 200
- preview_age_ms 4029ms로 증가(3초 신선도 판정 근거)
- Edge 기본명 GroundingDino-1.5-Edge, 기본 timeout 90s 코드 확인
- 미검증: 브라우저 탭/소스 전환 시 img src 제거·타이머 해제, 10초 fade, 자동탐지 0(코드상 버튼 클릭에서만 요청, 직접 재현 아님), 전체 pytest

## 9차 I-D15h 한국어 사전 (t_vocab.py 직접 재현, 실API 0)
- 사전 aliases 538항목/영어 고유 462종, modifiers 41. 웹캠 '모니터를 찾아줘'->'monitor .', '병'->'bottle .'(색 없음); 시뮬 '머스타드'->'mustard bottle .', 시뮬 '병'->'pink bottle .', '컵 어디 있어'->'blue cup .'(기존 시뮬 phrase 유지)
- 결함 a) '머스타드 병을 찾아줘'(UI 기본 문구): 웹캠 'mustard bottle . bottle .', 시뮬 'mustard bottle . pink bottle .' (병을 별도 명사로 중복 탐지)
- 결함 b) 시뮬 '빨간 병' -> 'red pink bottle .' (색 수식어+시뮬 phrase 충돌)
- 결함 c) tests/test_gdino15_api.py::test_jamo_rejected_without_network 4건 FAIL: 기대 정규식 UNKNOWN_KOREAN_PROMPT인데 str(exc)가 한국어 메시지('사전에 없는 단어: ...')로 바뀜(코드는 exc.code로 확인 가능). 테스트 갱신 필요. 5개 gdino15 파일 합계 4 failed 101 passed
- 20개 샘플 오역 없음(가방 bag, 구급상자 first aid kit, 건전지 battery, 두루마리 휴지 toilet paper, 귤 tangerine, 서류 document 등). 영어 중복값은 동의어 다대일(cell phone 4, television 4)로 의도적
- 미지원 단어는 UNKNOWN_KOREAN_PROMPT(쿠키몬스터, 자모)

## 10차 I-D15i 재현: 머스타드 병을 찾아줘 웹캠/시뮬 모두 mustard bottle . ; 시뮬 빨간 병 red bottle . ; 빨간 머스타드 병 red mustard bottle . ; 자모 테스트 통과; config/vocab_ko_en.yaml 무변경(git status 신규 general 파일만); gdino15 6파일 132 passed 1 skipped(node 없음)
