# I-HYB(Codex) 혼합 탐지/장부 변경

## 변경 범위
- 신규 `perception/hybrid_detector.py`
- 신규 `perception/dds_usage.py`
- 신규 `tests/test_hybrid_detector.py`
- 신규 `tests/test_dds_usage.py`
- 본 노트만 소유. 기존 파일 수정/커밋 없음. web, sim, config, tools, bench 접근 변경 없음.

## API
```python
from perception.hybrid_detector import HybridDetector
# 프레임은 perception.interfaces.Frame (RGB bytes + FrameMeta)
detector = HybridDetector(allow_cloud=True, accept_threshold=.7, margin=.15)
result = detector.detect(frame, '병 찾아줘', source='simulation')
```
- **웹 1.5 탭과 완전히 별도 backend 모드**, 웹 연결 없음. 순수 1.5 기존 코드 불변.
- 기존 Detector import 재사용, 모델 ID/revision 기존 상수 그대로. 기본 실제 로컬은 CUDA/ROCm torch GPU 없으면 LOCAL_GPU_REQUIRED. 테스트는 local/cloud 객체 주입하여 전부 mock.
- 최고 점수 >= .7 및 2위와 차이 >= .15일 때 local 채택. 단일 탐지는 2위=0. 임계값 설정 가능, 결과 policy_status='미튜닝'. eval 데이터 사용/튜닝 없음.
- source별 기존 normalize_prompt로 만든 같은 영어 phrase들을 Tiny queries와 cloud prompt에 전달.
- cloud는 allow_cloud=True + 기존 availability의 토큰/업로드/실물 프레임 허용 조건 + 장부 상한 예약 통과 시에만 호출.
- 결과: mode='hybrid', decided_by='local'/'cloud', model 실제 ID, 각 object에도 실제 model/decided_by, local_model/revision/scores, cloud_called, local_accepted, reason, latency_ms(local/encoding/cloud/total), prompt/source.
- Tiny 출력은 IDEA-Research/grounding-dino-tiny로만 표시. Cloud는 resolve_model의 GroundingDino-1.5-Pro/Edge.
- 클라우드 실패 시 local 결과를 유지하며 reason=CLOUD_FAILED. 허용 안 됨/상한 등 사유와 local_accepted=False로 미채택 신뢰도를 구별. local 오류/GPU 부재는 예외이며 조용히 CPU 실행하지 않음.

```python
from perception.dds_usage import DDSUsage
usage = DDSUsage()  # 기본 ~/.local/state/robot_percept/dds_usage.jsonl
usage.summary()
usage.fetch_balance()  # 기본 {'status':'대시보드에서 확인','official':False}
# 공식 API 조사 후 callable 주입만: DDSUsage(fetch_balance=provider)
```
- POSIX flock + O_NOFOLLOW + fchmod(600), 디렉터리 신규 생성은 700. 토큰/요청/프레임/예외 문자열 장부에 기록하지 않음.
- JSONL은 호출별 `call` 예약 이벤트(시각/모델/초기 success=null/latency=null)와 `completion` 이벤트(success/latency) 두 줄. call_id로 결합. reserve 후 프로세스가 죽으면 pending이지만 호출 수/상한에는 포함해 보수적으로 보호.
- RP_DDS_DAILY_CAP 미설정=무제한, 0=차단, 음수/비정상 값=실패 폐쇄. 로컬 날짜 기준, 성공/실패/미완 모두 호출 수에 포함. 예약을 flock 안에서 원자적으로 수행하여 동시 실행 상한 보장.
- RP_DDS_COST_PER_CALL 없으면 '단가 미설정', 비용/잔액 None. 설정 시 Decimal 추정(today/total); RP_DDS_START_BALANCE에서 전체 예약 호출 비용 차감. 공식 청구액/공식 잔액 아님. 통화 단위는 환경 설정에 따르며 환산 안 함.
- 손상된 JSONL은 ValueError로 실패 폐쇄, 클라우드 미호출. 수동 복구 전 백업 필요.

## 검증
- 환경: robot_percept_g0c, source sim_test/gl_env.sh, PYTHONPATH=/home/user/work/robot_percept, LD_LIBRARY_PATH=$CONDA_PREFIX/lib:${LD_LIBRARY_PATH:-}.
- 명령: flock -w 240 /tmp/rp_measure.lock -c 'timeout 240 python -m pytest -q tests/test_hybrid_detector.py tests/test_dds_usage.py'
- 첫 실행 19 passed / 0.48s. 자체 점검으로 invalid Edge 설정이 Pro 장부를 막는 점을 수정하고 회귀 2개 추가. 최종 결과 아래 기록.
- 고점수/저점수/모호/0개 탐지, cloud 0회/1회, cap=0, 8-thread 동시 cap=1, 허용/토큰/소스별 차단, 한영 prompt, 모델 표기, 실패 fallback, 시간/비용/권한/토큰 비기록, 날짜 변경/pending, 공식 잔액 hook 검증.
- 실제 API 호출 0, GPU 사용 0, 실제 Tiny 로드 테스트는 선택 실행하지 않음.

## 미완/재개
1. 웹 연결은 다음 세션. 1.5 탭은 순수 1.5 유지, hybrid는 별도 모드/배지로만 연결. local_accepted=False와 reason을 UI가 반드시 표시할 것.
2. 공식 잔액 조회 API는 조사 결과 대기. 제공되면 fetch_balance callable만 추가; 토큰을 결과/로그에 넣지 말 것.
3. 실제 Tiny 단일 smoke가 필요하면 /tmp/rp_measure.lock + /tmp/rp_gpu.lock 안에서 5분 제한 실행. 본 세션은 mock 검증으로 끝냄.
4. 장부는 데이터 증가에 비례하여 읽으므로 장기간 운영 시 compaction/회전 설계 필요. 현재 수동으로 지우면 누적 비용/상한 이력 손실.
5. 장부를 통하지 않는 기존 순수 1.5 호출은 집계되지 않음. 기존 파일 수정 금지 범위 때문에 의도적으로 미연결. 추후 별도 승인 세션에서 중앙화 필요.
6. 토큰/프레임/임의 예외 텍스트 비기록은 장부/내부 실패 처리에 적용. 사용자가 prompt에 직접 비밀을 입력한 경우 result.prompt는 탐지 prompt 그대로이므로 외부 로깅 금지.

- 최종 mock 테스트 종료코드: 0 (21 tests).

## I-HM2b 재개 완료 (커밋 없음)
- 먼저 tests/test_object_memory.py와 두 변경 노트, notes/verify_svc.md를 git diff 없이 읽고 현재 구현을 이어서 검증했다. 현재 파일에는 개선의 핵심 로직이 이미 존재했으므로 보존하고 경계 회귀를 보강했다.
- RP_DDS_DAILY_CAP 미설정/공백이면 DEFAULT_DAILY_CAP=50. summary.daily_cap_status에 '기본 상한 (50회/일)' 표기. 명시 설정/0 차단/잘못된 값 실패 폐쇄 유지.
- 같은 라벨의 고득점 두 박스가 IoU<0.3이면 별도 인스턴스로 보고 마진 경쟁에서 제외한다. 다른 라벨은 3위 이하도 반드시 경쟁에 포함. 겹친 동일 라벨 박스는 다중 인스턴스 증거가 없어 기존 보수적 판단 유지. 임계값 상수 INSTANCE_IOU_THRESHOLD로 명명.
- 회귀 보강: 분리된 동일 라벨 2개, 다른 라벨 근접점수, 3번째 경쟁 라벨, 겹친 박스, 기본 50회 예약 후 hybrid fallback 차단, 공백 cap/상태.
- 지정 환경 및 flock -w 900 /tmp/rp_measure.lock 안에서 python -m pytest -q tests/test_hybrid_detector.py tests/test_dds_usage.py tests/test_object_memory.py tests/test_services_web.py: **71 passed, 1 warning in 6.31s**. 경고는 기존 dash pytest plugin deprecation. bash libtinfo 환경 경고도 발생하나 종료코드 0.
- bench/verify_svc/vh.py는 읽기/실행만: **29/29 PASS**, torch 미로드 확인. 출력 '(unlimited)'는 스크립트의 옛 고정 설명이며 실제 daily_cap 출력은 50. same-class INFO는 동일 좌표(높은 IoU)라 cloud인 것이 정상이다.
- 실제 DDS/Tiny 로드, 웹캠/5080/rp_test 접근 없음. web/* 및 bench/* 수정 없음. git reset/clean/checkout/stash 및 커밋 없음.
- 미완: 실제 모델/장시간 운영/공식 잔액은 기존 미검증 범위를 유지한다. 웹 연결은 별도 담당 범위.
