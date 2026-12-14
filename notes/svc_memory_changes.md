# I-MEM 물건 위치 기억 모듈

## 변경 파일 (신규만, 커밋 없음)
- `perception/object_memory.py`: SQLite 기억 저장 및 주기 스캐너. import 시 DB/스레드 생성 없음.
- `tests/test_object_memory.py`: mock/임시 DB만 사용하는 오프라인 테스트 15개.
- `notes/svc_memory_changes.md`: 본 작업 소유 노트.
- 기존 파일/다른 notes 수정 없음. 실제 웹캠, DDS, 5080, rp_test 접근 없음.

## API 및 데이터 계약
- `ObjectMemory(db_path=None, history_limit=10, thumbnails=None, thumbs_dir=None, thumb_retention_s=None)`
- `record(detections, source, frame_shape, model, ts=None, *, frame=None, deduplicate=False)` -> 삽입/갱신 ID 목록.
  - frame_shape=(height,width[,channels]), ts=Unix seconds, source=simulation|webcam.
  - dict(label/label_en/canonical_class, bbox/bbox_xyxy/box_xyxy, score, 선택 prompt/world_xyz), Detection DTO, 또는 objects/detections envelope 허용.
  - 실제 모델 문자열은 필수이며 그대로 저장. webcam world_xyz는 저장하지 않음.
- `last_seen(query, source=None, *, history_limit=None, now=None)` -> `{last_seen: row|null, history: 최근 N개(최근 1개 포함), answer: 한국어}`.
  - 기존 normalize_prompt를 source별로 호출해 정규화. bbox 중심을 3x3 한국어 영역으로 표시. 실제 근거 없는 '책상 위' 추측은 하지 않음.
  - 시스템 로컬 시각 HH:MM 및 상대 시간, 점수와 모델명 포함.
- `forget(label='all')` / `prune(retention, *, now=None)` -> 삭제 건수. retention 단위 초.
- 모듈 수준 record/last_seen/forget/prune도 지원하며 호출 때 env DB를 사용.

## 저장 및 개인정보
- 기본 `~/.local/state/robot_percept/object_memory.sqlite3`, `RP_OBJECT_MEMORY_DB` 변경 가능. 파일 모드 0600. 저장소 내부 경로는 거절.
- 썸네일 기본 off. `RP_OBJECT_MEMORY_THUMBNAILS=1` 또는 thumbnails=True로만 활성화. raw frame 전달 시 bbox crop만 JPEG 최대 160x160, 파일 0600.
- 기본 `~/.local/state/robot_percept/thumbs/`. 썸네일 보존 `RP_OBJECT_MEMORY_THUMB_RETENTION_S` (초, 기본 86400). init/record/query/prune/스캐너 cycle에서 자동 정리. 실행 프로세스가 없으면 정리는 다음 접근 때 수행.
- 전체 프레임을 디스크에 저장하지 않음. forget/prune 및 중복 갱신은 관련 crop도 삭제.

## 스캐너
- `MemoryScanner(detector=None, frame_provider=callable, watchlist=..., interval_s=30, *, memory=None, source='webcam', model=None, allow_cloud=False, max_calls_per_hour=None)`.
- 기본 detector는 기존 로컬 grounding.Detector만 lazy 생성. 모델명 MODEL_ID 그대로 기록. 실제 모델 실행 검증은 수행하지 않음.
- `frame_provider()` -> 기존 Frame DTO 또는 shape 가진 배열. 기본 로컬 Detector는 Frame DTO 필요.
- 주입 detector 계약 `detect(frame, queries)`, queries는 query_id/canonical_class/phrase의 dict 리스트. 모델은 model_name/model 문자열 또는 반환 envelope의 model로 제공해야 함.
- 네트워크 어댑터는 신뢰하는 주입 코드이며 `is_cloud=True` 선언 필수. 알려진 gdino15 클래스/1.5 모델도 cloud로 차단. allow_cloud=True와 양의 정수 시간당 상한 둘 다 없으면 생성 단계 거절. 실패한 시도도 rolling 1h 상한에 포함.
- DDS 클라이언트는 직접 연결하지 않음. 차후 클라우드 연결은 위 계약에 맞는 명시적 어댑터가 필요함.
- start/stop/status, 예외 후 다음 cycle 계속. 같은 source/label/model/frame 크기 및 IoU>=0.8, 최근 30초 기록은 갱신만.
- stop은 join. detector가 timeout 내 반환하지 않으면 TimeoutError 및 stop_requested 유지, 늦게 반환한 결과는 버림. 임의 Python detector 강제 kill은 하지 않음.

## 검증
- 지정 conda robot_percept_g0c + sim_test/gl_env.sh + PYTHONPATH/LD_LIBRARY_PATH 적용.
- `flock -w 900 /tmp/rp_measure.lock -c 'pytest -q tests/test_object_memory.py'`
- 최종: **15 passed, 1 warning in 2.19s**. warning은 기존 dash pytest plugin deprecation. bash libtinfo 버전 경고도 환경에서 출력되지만 종료코드 0.
- 커버: 기록/한영 동의어/최신 및 source/이력/9영역/상대시간/forget/prune/DB 0600/기본 crop 미생성/opt-in crop 및 만료/중복 억제/스캐너 예외 복구/중복 start/stop 이후 정지/탐지 지연 중 stop/클라우드 기본 차단/실패 포함 호출 cap/env/module API/저장소 내부 경로 거절.

## 미완 및 재개 지점
- 의도된 다음 세션 범위: 웹/웹캠 프레임 provider 연결, 실제 로컬 detector 스캔 통합. 기존 웹 파일은 변경하지 않음.
- 안경 등의 실제 물체 검출률, 실제 로컬 모델 초기화, 장시간 실행 및 다중 프로세스 부하 미검증.
- 주입 코드 자체가 몰래 네트워크에 접근하는 것은 Python 모듈만으로 sandbox하지 못함. 승인된 어댑터만 주입해야 함.
- 중복 갱신에서 crop 파일/DB 변경은 단일 SQLite 트랜잭션과 파일시스템의 분산 원자성을 보장하지 않음. DB 실패 시 남은 crop은 보존 기간 정리 대상.
- V-SVC 검증자에게 신규 파일/실행법/결과 전달. 후속 수정도 본 3개 파일로 한정.

## I-HM2b 재개 완료 (커밋 없음)
- 기존 tests/test_object_memory.py 내용을 먼저 읽었으며 선행 추가 케이스를 덮어쓰지 않았다. 세 모듈의 현재 핵심 개선 로직을 보존하고 경계 질의를 보완했다.
- last_seen 질의에서 소유격(내/제/우리/나의/저의, my/our/the)과 영어 where is/are, 한국어 의문 표현/문장부호 제거 후 정규화. 정규화 실패(APIError 포함)는 예외 대신 한국어 물건 이름 안내 반환.
- mug/머그컵/cup 동의어 조회 및 색상 포함 blue mug↔blue cup 조회 지원. 일반 cup은 색상 수식어를 제거한 머리명사로 시뮬 blue cup/red cup도 찾되 명시적 색상은 제한 유지. 저장 라벨/소스/모델은 변경하지 않음.
- MemoryScanner는 detector 호출/호출 제한 여부와 무관하게 매 cycle 시작에 memory.prune(retention_s) 실행. RP_OBJECT_MEMORY_RETENTION_S(초), 기본 604800=7일. 음수/NaN/Inf 거부. 탐지 실패 이후에도 다음 cycle 정리 수행.
- 기존 테스트에 나의/저의/대문자 영문 질문/물음표, 색상 머그컵 동의어/소스 유지, 잘못된 보존값 회귀 추가.
- 지정 환경 + flock -w 900 /tmp/rp_measure.lock에서 세 모듈 테스트와 tests/test_services_web.py: **71 passed, 1 warning in 6.31s**. warning은 기존 dash pytest plugin deprecation.
- bench/verify_svc/vm.py는 읽기/실행만: **28/29 PASS**, 유일한 FAIL은 기존 region 기대값 오류. 박스 (400,300,450,350), 화면 (480,640)의 중심 x=425는 640*2/3=426.67보다 작아 '가운데 아래'가 맞으나 스크립트는 '오른쪽 아래'를 기대한다. 최신 시각/5분 전/이력 등 실제 출력은 정상. 검증 스크립트는 수정하지 않았다.
- vm.py에서 mug/머그컵/내 컵/where is my cup 조회 모두 True, retention manual only 출력 False로 자동 prune 확인. blue cup으로 색 없는 webcam cup 미조회는 명시 색상 제한의 정상 동작.
- 실제 DDS/Tiny 로드/웹캠/5080/rp_test 접근 없음. web/* 및 bench/* 수정 없음. 커밋 및 금지 git 명령 없음.
- 미완: 실제 모델/장시간 구동 미검증 유지. vm.py 기존 기대값 정정은 본 작업 수정 허용 범위 밖이며 검증 담당자에게 위 좌표 근거 전달 필요.
