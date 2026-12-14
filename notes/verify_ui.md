# V-UI 검증 (I-UI1 / I-UI2), 2026-11-17

환경: 5097 포트 실제 web.app.create_app + loopback mock DDS(5098, DDS_API_BASE) + mock Tiny(serve.py에서 web.services.LocalTiny 교체), HOME=/tmp/vui_home 격리, RP_DDS_DAILY_CAP=3(API) / 20(브라우저). 실제 DDS·실제 Tiny GPU·웹캠 0회. 코드 수정/커밋 없음. 스크립트: bench/verify_ui/{serve.py,start.sh,restart.sh,api_check.py,run_tests.sh}.

## 판정
1. 순수 1.5 탭: **PASS(서버 프로세스 한정)**. 1.5 요청만 보낸 서버의 sys.modules에 perception.grounding/hybrid/sam2/foundationpose 없음(bad=[]), 추적은 LK(box_tracker). 하이브리드 탐지 후에는 perception.grounding·hybrid_detector가 로드됨(정상, 하이브리드 탭 한정). 시뮬 워커 프로세스(앱 기본)는 SAM2/FP를 로드하며 이는 검증하지 않음/기존 동작. 배지: 하이브리드 결과 '결정: 로컬 grounding-dino-tiny' / '결정: 클라우드 GroundingDino-1.5-Pro', 기억 모델 열에 실제 모델명. **결함 D1(경미)**: 하이브리드·물건기억 탭에서도 헤더 부제가 'Grounding DINO 1.5 · DeepDataSpace API · SAM/FP 미사용'으로 남음(Tiny 사용 탭에서 1.5로 표기되는 곳 1건).
2. DDS 장부: **PASS**. 1.5 호출 3회 -> 장부 call/completion 3쌍, mock POST 3. 4번째 409 DAILY_CAP_REACHED(+한국어), mock POST 증가 0. 사용량 패널: 오늘/누적 횟수, '추정 사용액/잔액 (단가 가정·로컬 집계, 공식 청구액 아님)', 대시보드 링크. 장부에 토큰(FAKE_TOKEN) 없음. 하이브리드 클라우드 폴백도 같은 장부에 합산(2회 확인).
3. 물건 기억: **PASS(mock Tiny)**. 스캐너 시작 후 tiny_calls 증가, DDS POST 불변, cloud_calls=0, 탭 이탈 후 계속(13->23), 중지 후 증가 0. 질의 '병 어디 있어?' 답변 정상, 1.5/하이브리드 로컬/클라우드 결과가 모델명과 함께 기록. 실제 Tiny 로딩은 미검증.
4. 탭 격리: **PASS**. 1.5/하이브리드 탭에서 /click 409 GDINO15_MODE_BLOCKED, /teleop/mode 409, /gdino15/pick(하이브리드) 409 SERVICE_MODE_NO_PICK. 하이브리드 탭 전환 후 /gdino15/tracking 폴링 0(1초 대기 후 3초 창: services/status만). img/video src 비어 있음. SAM2 탭 복귀 시 /video 재개, mode 플래그 false, /click 정상 처리(허공 클릭 404 응답). 전환 직후 1회 in-flight tracking 호출 정도는 있음.
5. 추적 표시: **PASS(부분)**. 탐지 직후 '추적 중(LK) · 18프레임' (3초에 18 폴링), 장면 랜덤 후 '추적 끊김 · 다시 탐지하세요' + 박스 흐림, DDS POST 증가 0(자동 호출 없음). I-TRK2(box_tracker.py 09:24 변경) 반영본으로 서버 기동. tests/test_box_tracker.py 통과. 사라짐 케이스는 UI 실검증 없음(단위 테스트만), 웹캠 경로 미검증. **결함 D2(경미)**: 탐지 직후 박스 라벨이 'bottle 1.00'(추적기 신뢰도)로 표시되어 탐지 점수(0.93)가 가려짐.
6. 브라우저 실검증: **PASS(mock)**. 스크린샷 bench/verify_ui/: 15_detect.png, hybrid_tab.png, hybrid_local.png, hybrid_cloud.png, memory_tab.png, memory_query.png, memory_scanning.png, sam2_return.png, 15_after_randomize.png. 실제 Tiny GPU 1회 검증은 미실행.
7. 전용 테스트: **PASS**. flock -w 900 /tmp/rp_measure.lock pytest tests/test_services_web.py tests/test_gdino15_tracking.py tests/test_box_tracker.py tests/test_dds_usage.py -> 47 passed, 1 warning. 전체 pytest 미실행(요청).

## 기타 관찰
- UI 문구 '교수님 요구 1.5 단독 결과는...'(하이브리드 탭 경고)는 사용자용 문구로 부적절할 수 있음(D3, 경미).
- 검증 중 WSL VM이 한 차례 재시작되어(uptime 0) 5080 서버도 내려갔을 수 있음. 내 서버가 원인은 아님(내 서버는 5097만).
- 브라우저 새 탭이 열리지 않아 사용자의 DDS 대시보드 탭을 잠시 빌려 검증 후 원래 URL로 복원함.

## 재개점
D1 헤더 부제 탭별 갱신, D2 라벨 점수, D3 문구. 실제 Tiny GPU(락 /tmp/rp_gpu.lock 없음) 1회 확인, 웹캠 경로, 사라짐 UI 케이스는 미검증.


---
# 추가 검증 (2026-11-17 11:2x): I-TRK2 / I-HM2b / I-CACHE

## 선고지(내 결함)
- 1차 검증의 두 번째 서버(포그라운드)는 PowerShell 따옴표 오류로 HOME 격리가 되지 않았을 가능성이 높고, 부모가 지적한 09:31 mock 오염(호출 3, 목격 4)은 내 서버 실행 시점과 일치함. 내 노트의 "HOME 격리" 서술은 첫 서버에만 확인됨. 같은 오류로 repo에 빈 디렉터리 `CUsersUSER`가 생겼으나 이번 실행 시 이미 없음(Test-Path False).
- 이번 서버/스크립트는 별도 .sh 파일에서 HOME=/tmp/vui_home2(서버), mktemp(svc 스크립트)로 격리 후 실제 경로 장부(/tmp/vui_home2에 8줄=4호출, FAKE_TOKEN 0)로 확인.
- 실제 ~/.local/state/robot_percept/dds_usage.jsonl은 11:08(376B)->11:25:49(582B)로 늘었음. 내 호출은 전부 /tmp/vui_home2에 기록되어 내 것이 아님(그 후 내 10회 호출 동안 실제 파일 불변). 원인 불명, 부모 확인 필요.

## I-TRK2 (vt.py 19/19 PASS)
사라짐 -> lost+needs_redetect(3프레임), sticky/init 리셋, 화면 이탈 lost, 무텍스처 lost, age 정책, 25px/f 급이동 IoU 1.0 lost False, 회전 20도 0.97. 합성 데이터 한정(실물 미검증).

## I-HM2b
- vh.py 29/29 PASS: 기본 상한 50(cap unset), 동일 클래스 확신 2개 -> cloud 결정(INFO), 상한 2에서 DAILY_CAP_EXCEEDED, 장부 0/성공 구분, 토큰 누출 없음, 경로 HOME 기반.
- vm.py 28/29: 실패 1건은 'latest + region' 기대값 '오른쪽 아래' vs 실제 '가운데 아래'. 박스 x 400~450, 중심 425/640=0.664 -> 3등분 경계(0.667) 바로 안쪽이라 '가운데'가 규칙상 맞음(경계 걸침). 판단: 구현 결함 아님, vm.py 기대값/테스트 케이스가 경계값이라 부적절(x 520 등 명확히 오른쪽 케이스로 교체 권장). y 325/480=0.677 -> 아래 정확.
- 문장 질의('컵이 어디 있어?', 'where is my cup', '내 컵', '머그컵', 'cup.') 모두 hit. 'blue cup' 질의는 miss(색 수식어 포함 영어 구는 라벨 'cup'과 불일치, 의도 여부 불명, 관찰만).
- 스캐너에 HybridDetector(allow_cloud) 주입 시 ValueError 거부(이전엔 수용 INFO였음, 개선). 스캐너가 sightings prune 호출(이전 미호출, 개선). 실제 클라우드 클래스 거부 유지.

## I-CACHE (mock DDS, 5097, cap 10)
- 같은 프레임·프롬프트 재호출: mock POST 증가 0, 장부 증가 0, `cache_hit:true`, 배지 '캐시 재사용(0원)'. PASS
- force:true: POST+1, 장부+1. force 비bool -> 400 INVALID_INPUT. PASS
- 프롬프트 다름/모델(edge) 다름: 캐시 미사용(POST+1씩). 부분집합('bottle . cup .' -> 'bottle .'): hit, POST 0. 상위집합(+box): miss POST+1. PASS
- 상한: 장부 8/10에서 cap_warning '80% 이상 사용' 표시. 10/10에서 force/새 프롬프트 409 DAILY_CAP_REACHED, 캐시 hit은 200으로 통과(POST/장부 불변). PASS
- 장부: 실제 호출만 기록(캐시 hit 미기록), 토큰 0건.
- 결함 D4: usage `cost_hint`가 '이번 탐지 약 0.1위안(캐시면 0원)'으로 고정. RP_DDS_COST_PER_CALL=0.5 설정에도 0.1, 통화 '위안' 하드코딩(I-UI1 원칙: 통화 고정 금지, 설정 단가 사용과 불일치).
- 하이브리드 캐시: 상한 도달 후 시험이라 로컬 폴백(DAILY_CAP_EXCEEDED)만 확인, 하이브리드 캐시 hit은 이 실행에서 미재현(단위 테스트 주장만). TTL(300s/20s) 실시간 재현 미실시. 브라우저 UI(새로 탐지 버튼, 비용 표시) 스크린샷 미실시(API 수준만).
- 테스트 격리: 서버 실행의 HOME 격리 동작 확인(위). conftest/state_paths의 pytest 가드는 별도 pytest 재실행 안 함(I-CACHE 보고 218 pass 미재현).
