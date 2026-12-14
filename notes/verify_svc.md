# V-SVC 검증 (2026-11-16, 커밋 없음)

## 판정 (기본 NEEDS WORK, 직접 재현만 PASS)
- TRK: NEEDS WORK (LK 핵심 동작 PASS, 사라짐/이탈 lost 판정 FAIL)
- HYB: PASS (결정 분기/장부/표기 재현). 개선 권고 2건
- MEM: PASS (기록/질의/보존/스캐너/클라우드 0회 재현). 개선 권고 3건

## 공통
- 기존 tracked 파일 수정 0: 시작 시 해시 기준(bench/verify_svc/base_tracked.txt)과 대조해 동일. 신규 파일만 추가(perception 4+1, tests 4, notes 3). 이후 I-UI1이 web/* 수정(별도 작업, 범위 밖).
- 신규 패키지 0(conda revisions 최신은 사전 설치), sam2/FoundationPose/torch 미로드(모듈 import 후 sys.modules 확인), 실API 0(requests.Session.post/get를 예외로 교체한 상태에서 전 시나리오 통과), 토큰 문자열 장부/결과 미기록 확인, 저장소 밖 저장·파일 600/디렉터리 700 확인.
- 전용 pytest(flock): box_tracker 19, hybrid 13, dds_usage 8, object_memory 15 passed. 전체 pytest 미실행.
- 검증 스크립트: bench/verify_svc/vh.py(HYB) vm.py(MEM) vt.py(TRK) vd.py(TRK 원인)

## TRK
- PASS: 합성 텍스처 영상 독립 IoU. 평행이동 min .9999, 줌 1%/프레임 min .9956, 회전 20도 min .970, 15px/프레임까지 IoU 1.0, MIL 평행이동 1.0, 텍스처 없는 init lost, age_frames/age_seconds needs_redetect, 잘못된 bbox/크기 변경/미초기화 거부, 다중 id.
- FAIL-1: 물체가 사라져도 lost 안 됨. 첫 프레임 conf .39 후 특징점이 60% 미만이면 bbox 내부(=배경)에서 특징을 재시드하여 conf 1.0, 박스가 배경에 고정된 채 영구 정상. 물체가 화면 밖으로 나가도 동일(배경에 붙어 lost 안 됨).
- FAIL-2: 25px/프레임 급이동 시 IoU .77에서 .02로 드리프트, lost 없이 conf ~.4(임계 .35 위). 재검출 신호 없음.
- 시간(참고치, 락 안, 5080 테스트 중): update 640x480 1/2/3박스 평균 12.9/27.1/45.0ms (p95 18/44/68ms), I-TRK 보고 15.2/21.8/40.8ms.
- 재개점: fresh feature 재시드 조건 변경(원래 추적 점 기반 외관 유지 검증, 중앙 패치 템플릿 상관 등)과 bbox 이동량 대비 conf 하한. 수정 후 vt.py 재실행.

## HYB (모두 mock)
- local 채택(.95/.2): cloud 0, decided_by local, model IDEA-Research/grounding-dino-tiny, 장부 0, 결과 어디에도 '1.5' 문자열 없음.
- 애매(.69, 마진<.15, 검출 없음): allow_cloud True+준비됨이면 cloud, decided_by cloud, model GroundingDino-1.5-Pro, 장부 1건 success. allow_cloud False면 CLOUD_DISABLED로 로컬 유지. 토큰 없음/webcam 실물 차단은 로컬 유지 및 호출 0.
- 상한: RP_DDS_DAILY_CAP=2에서 3번째부터 DAILY_CAP_EXCEEDED, 로컬 결과(decided_by local) 유지, 클라우드 2회만 호출. 날짜 변경 시 리셋. 실패/BaseException/예약만 된 호출도 계수, 예외 문자열 토큰 미누출.
- 추정 잔액: 단가 0.01, 시작잔액 1.00에서 2회 후 0.98 '추정치(공식 청구액 아님)'. 단가 미설정이면 '단가 미설정'. 임계값 policy_status '미튜닝' 표기.
- 개선 권고: (1) RP_DDS_DAILY_CAP 미설정 시 상한 없음(None). allow_cloud True 시 기본 안전 상한 권장. (2) top1-top2 마진 규칙 때문에 같은 종류 물체 2개가 모두 .9 이상이어도 클라우드 호출(.95/.9 재현). (3) 기존 순수 1.5 호출은 장부에 미집계(구현자 보고대로, I-UI1이 연결 중).

## MEM
- 기록/조회: webcam 'cup' 2건, 최신 우선, region '가운데 아래'(3x3 중심), '5분 전', 모델명 표기. 한/영(컵, cup, Cup, 컵이 어디 있어?) 모두 조회. 상대시간 방금/30초/3시간/2일. 소스 분리, 존재하지 않는 물건 '기록이 없어요'.
- 보존: prune(3600) 1건 삭제, forget, 썸네일 기본 꺼짐, 켜면 파일 600/디렉터리 700 및 forget 시 삭제. 저장소 안 DB 경로 거부, 잘못된 bbox/NaN/score 거부.
- 스캐너: 생성 시 미시작, start/stop, 중복 start 무해, 정지 후 detect 중단, dedup 기록, cloud_calls 0. is_cloud/allow_cloud 없이 거부, 실제 GroundingDino15·HybridDetector(cloud 속성) 거부. 기본 detector는 로컬 Detector.
- 개선 권고: (1) 동의어 없음(mug, 머그컵, 'where is my cup' 문장 미조회), '내 컵'은 APIError 예외 그대로 노출. (2) 스캐너가 sightings 보존 정리를 자동 호출하지 않아 장기 구동 시 DB 증가(prune 수동). (3) 시뮬 라벨이 색 포함('blue cup')이라 webcam 'cup'과 질의가 갈림(소스 분리로 의도된 동작이나 안내 필요).

## 미실시
GPU/실 Detector 로드, 실 5080/웹캠, UI 연동(I-UI1 별도 검증).