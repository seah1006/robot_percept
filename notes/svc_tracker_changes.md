# I-TRK box tracker 변경 / 재개 기록

- 작업일: 2026-11-16, I-TRK(Codex). 커밋 없음.
- 소유 신규 파일: `perception/box_tracker.py`, `tests/test_box_tracker.py`, 이 노트.
- 기존 파일 수정 없음. 기존 dirty/untracked 파일은 그대로 보존.
- SAM/SAM2/FoundationPose, detector 호출, 모델 다운로드, 패키지 설치 없음.
- 웹 연결 및 1.5 재호출은 구현하지 않음. 사용자 버튼 전용 원칙 유지.

## API

```python
from perception.box_tracker import BoxTracker, MultiBoxTracker
tracker = BoxTracker(frame_bgr, [x1, y1, x2, y2], 'label')
# 또는 tracker = BoxTracker(); tracker.init(frame_bgr, bbox_xyxy, label)
result = tracker.update(next_bgr)
# bbox: float xyxy, label, score=confidence, lost, age_frames,
# age_seconds, method, needs_redetect

multi = MultiBoxTracker(max_age_frames=120, max_age_seconds=5.0)
multi.init(frame_bgr, [{'id': 'object1', 'bbox': [x1,y1,x2,y2], 'label': 'cup'}])
# init은 전체 교체. 실패 시 기존 tracks 보존.
track_id = multi.add(frame_bgr, bbox_xyxy, label='other')
results = multi.update(next_bgr)  # list[dict], 각 dict에 id 포함
redetect = multi.needs_redetect
multi.remove(track_id)
multi.clear()
```

- `method='lk'` 기본: 박스 내 goodFeaturesToTrack 최대 100점, pyramidal LK 전후방 추적, FB 오차 1.5px 및 photometric error/이동 이상치 제거. 유효점 비율이 confidence이며 0.35 미만 또는 4점 미만이면 lost.
- 점 쌍 거리 비율 중앙값으로 등방 scale 추정, 보정 이동 중앙값으로 박스 갱신. 프레임당 scale은 0.8~1.25 범위. 점이 60% 미만일 때 현재 박스에서 다시 채움. confidence는 채우기 전에 계산.
- `method='mil'`: cv2.TrackerMIL_create만 사용. 네이티브 성공 여부를 confidence 0/1로 노출. 신뢰도는 detector 확률이 아니며 MIL의 occlusion 검출은 제한적.
- init bbox는 유한값 4개, 이미지 내부, 너비/높이 >=2px 필수. 비어 있거나 뒤집힌/이미지 밖 bbox는 ValueError. 무텍스처 bbox는 초기 lost=True.
- BGR uint8 HxWx3만 지원. update 해상도 변경은 ValueError. 인스턴스는 thread-safe하지 않음.
- lost는 init 재호출 전까지 유지. lost 또는 초기화 이후 120프레임/5초 도달 시 needs_redetect=True. 각 age 제한을 None으로 비활성화 가능. 시간은 time.monotonic.
- needs_redetect는 신호일 뿐, 자동 detector/1.5 호출은 절대 하지 않음.
- bbox는 추적 중 프레임 밖 좌표도 보존하며 가시 면적 비율 25% 미만이면 lost. rotation/perspective, re-ID, 가림 복구는 범위 밖.

## 검증 (robot_percept_g0c, OpenCV 5.0.0)

환경/실행:

```sh
source /home/user/anaconda3/etc/profile.d/conda.sh
conda activate robot_percept_g0c
cd /home/user/work/robot_percept
source sim_test/gl_env.sh
export PYTHONPATH=/home/user/work/robot_percept
export LD_LIBRARY_PATH=$CONDA_PREFIX/lib:${LD_LIBRARY_PATH:-}
flock -w 900 /tmp/rp_measure.lock -c 'python -m pytest tests/test_box_tracker.py -q -s'
```

PowerShell에서는 위 내용을 LF .sh로 저장해 `wsl -d Ubuntu-24.04 -- bash /mnt/c/...` 실행. set -u 미사용.

- 결과: **19 passed, 1 warning, 16.37s**.
- 합성 텍스처 30프레임(프레임당 x+3/y+1, scale +0.004): 최소 IoU **0.9905**, 최종 **0.9951**.
- 화면 밖 이동 시 lost, lost 유지/재초기화, 잘못된 bbox 8종, 잘못된 frame/해상도, 무텍스처, age 프레임/시간, Multi ID/트랜잭션, MIL 테스트 통과.
- 격리 subprocess에서 모듈 import 후 sys.modules에 sam2/foundationpose 계열 없음 확인.
- 실제 SimEnv reset(seed=0), mustard segmentation bbox, 물리 step 없는 연속 render_rgbd 2프레임: 정적 IoU **1.000000**, lost=False.
- CPU 640x480: OpenCV 8 threads, 5회 warmup 후 20회 update 평균. 동일 texture bbox를 1~3개 독립 추적, 렌더/초기화 제외, grayscale 변환 포함, 측정 락 내부.
  - 1박스: **15.205 ms/update**
  - 2박스: **21.822 ms/update**
  - 3박스: **40.824 ms/update**
- 시간은 공유 머신 참고치이며 pass/fail 성능 기준 없음. OpenCV thread 수 변경 안 함.
- 경고: 기존 dash pytest plugin의 PytestRemovedIn10Warning 및 shell libtinfo 버전 경고, 테스트 실패 없음.

## 미완 / 재개 지점

- 이 세션 목표(백엔드 추적 및 테스트)는 완료. 웹 연결은 요청대로 다음 세션.
- 다음 세션: Grounding DINO 1.5 사용자 버튼 결과로 init하고 프레임 update 연결. needs_redetect는 UI 표시만 하며 자동 1.5 호출 금지.
- UI 연동 시 원본 BGR 이미지 좌표계와 고정 해상도 보장, 프레임당 호출 주기/최대 age 정책을 명시하고 세션별 인스턴스 분리 필요.
- 실제 동적 시뮬 장면, 장기 가림/조명 변화 및 MIL 가림 실패는 별도 검증 필요. 현재 렌더 검증은 정적 두 프레임만.
- 검증자 V-SVC: BC6iR40hb8IiUHII에 신규 파일/실행법/결과 전달.

## I-TRK2 수정 (2026-11-16, 커밋 없음)
- FAIL-1: 초기 gray 템플릿을 고정 저장. 64x64 정규화 중앙 패치 NCC >= .30, +-30도/5도 간격으로 회전 허용. 외관 불일치 시 배경 재시드 금지. 가시 면적 60% 미만 lost.
- FAIL-2: confidence = 특징 생존율 * (1 - median_FB/FB_threshold) / (1 + median_motion_residual/8). 낮은 confidence/점 수 또는 외관 불일치 시 초기 템플릿의 제한된 주변 CPU NCC 검색(.65 이상)으로만 복구. 실패하면 confidence=0, sticky lost 및 needs_redetect. 박스 최소 변의 10% 초과 이동은 외관 재확인.
- 외관 기준은 재시드로 덮어쓰지 않음. detector/자동 클라우드 호출 없음. 기존 LK/MIL/API/다중 ID 유지.
- tests: 텍스처 배경에서 사라짐, 화면 이탈, 15/25px 이동 IoU >= .8, 복구 불가능 급이동 lost 회귀 추가.
- 최초 기존 19개 테스트 PASS. vt 19/19 PASS; translation .9999, zoom .9956, rotation .9703/lost False, fast25 1.0/lost False, 사라짐 즉시 lost, MIL 1.0. vd speed6/10/15/25 IoU1.0, 사라짐 첫 프레임 confidence0/lost True.
- 최초 update 평균: pytest 1박스24.048ms; vt 1박스20.47ms, 2박스34.24ms, 3박스73.37ms. 공유 머신/OpenCV8 threads, 측정 락 내부. 1박스25ms 목표 충족, 다중 박스 성능은 참고치.

### 최종 flock 실행 로그
```text
/bin/bash: /home/user/anaconda3/envs/robot_percept_g0c/lib/libtinfo.so.6: no version information available (required by /bin/bash)
synthetic IoU: minimum=0.9905 final=0.9951
...............CPU 640x480 boxes=1 mean_update_ms=16.317 opencv_threads=8
.CPU 640x480 boxes=2 mean_update_ms=45.168 opencv_threads=8
.CPU 640x480 boxes=3 mean_update_ms=74.877 opencv_threads=8
.sim static two-frame IoU=1.000000
......
=============================== warnings summary ===============================
../../anaconda3/envs/robot_percept_g0c/lib/python3.12/site-packages/dash/testing/plugin.py:104
  /home/user/anaconda3/envs/robot_percept_g0c/lib/python3.12/site-packages/dash/testing/plugin.py:104: PytestRemovedIn10Warning: The hookimpl pytest_addhooks uses old-style configuration options (marks or attributes).
  Please use the pytest.hookimpl(tryfirst=True) decorator instead
   to configure the hooks.
   See https://docs.pytest.org/en/latest/deprecations.html#configuring-hook-specs-impls-using-markers
    @pytest.mark.tryfirst

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
24 passed, 1 warning in 15.52s
PASS LK translation minIoU>=.9 (0.9999, 0.9999)
PASS LK zoom 1%/f minIoU>=.85 (0.9956, 0.9956)
INFO rotation 20deg minIoU 0.9703 lost False
INFO fast 25px/f minIoU 1.0 lost False
PASS LK fast 25px/f IoU>=.8 
INFO lost at frame after disappear (disappear idx 3): 3
PASS disappear -> lost + needs_redetect 3
PASS lost sticky until init 
PASS init resets lost 
PASS leaving frame -> lost [430, 140, 630, 340]
PASS textureless -> lost at init 
PASS age_frames -> needs_redetect [False, False, True, True]
PASS age_seconds -> needs_redetect 
INFO MIL translation minIoU 1.0 lost False
PASS MIL runs 
PASS multi ids/labels 
PASS reject bbox (-5, 0, 50, 50) 
PASS reject bbox (10, 10, 10, 10) 
PASS reject bbox (0, 0, 700, 50) 
PASS reject bbox (nan, 0, 5, 5) 
PASS size change rejected 
PASS update before init 
TIMING boxes=1 mean 12.18 ms p95 20.01 ms
TIMING boxes=2 mean 30.73 ms p95 42.10 ms
TIMING boxes=3 mean 30.12 ms p95 39.18 ms
PASS no sam2/FP/torch/grounding loaded []
cv2 5.0.0 threads 8
SUMMARY 19 / 19 []
speed 6 [1.0, 1.0, 1.0, 1.0, 1.0, 1.0, 1.0, 1.0] lost False conf [0.97, 1.0, 0.99, 1.0]
speed 10 [1.0, 1.0, 1.0, 1.0, 1.0, 1.0, 1.0, 1.0] lost False conf [0.88, 1.0, 1.0, 1.0]
speed 15 [1.0, 1.0, 1.0, 1.0, 1.0, 1.0, 1.0, 1.0] lost False conf [0.78, 0.97, 1.0, 0.99]
speed 25 [1.0, 1.0, 1.0, 1.0, 1.0, 1.0, 1.0, 1.0] lost False conf [1.0, 1.0, 1.0, 1.0]
vanish 0 0.0 True [200, 140, 400, 340]
vanish 1 0.0 True [200, 140, 400, 340]
vanish 2 0.0 True [200, 140, 400, 340]
vanish 3 0.0 True [200, 140, 400, 340]
vanish 4 0.0 True [200, 140, 400, 340]
vanish 5 0.0 True [200, 140, 400, 340]
```

## I-TRK2 재개 지점
- 수정 범위는 perception/box_tracker.py, tests/test_box_tracker.py, 이 노트뿐. bench 검증 스크립트는 읽기/실행만. 커밋/패키지설치/모델다운로드/5080/웹캠/rp_test 접근 없음.
- 동적 실물/장기 조명 변화/MIL 가림 검증은 미실시. 고정 템플릿 NCC 임계값은 위 합성 회귀 기준이며 조명·심한 외형 변화에 보수적으로 lost 가능. 재검출은 신호만 제공하며 자동 호출하지 않음.
- 다음 작업은 검증자에게 최종 로그 전달 및 UI 연결 담당자가 needs_redetect 표시 확인. 이 구현자의 두 결함 수정은 최종 로그 기준 확인.
