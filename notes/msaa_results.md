# MSAA 영향 재평가 (I-MS, 2026-11-16)

[시뮬GT] 교정 GT 재채점, SAM2/FP 재추론 0회. 기존 입력으로 저장된 SAM 마스크를 고정하여 GT만 교체. 모든 렌더는 measure→gpu 락/240초 제한.

## 1. 진단
| 데이터 | 물체 | N | off4 추가오염px 합/최대 | off4 LCC 밖 합 | off0 LCC 밖 합 | bbox 면적비 최대 |
|-|-|-:|-:|-:|-:|-:|
| bench/eval/fp_n30_r3 | mustard | 28 | 1/1 | 0 | 0 | 1.000 |
| bench/eval/fp_smoke_v1 | mustard | 5 | 0/0 | 0 | 0 | 1.000 |
| bench/eval/fp_smoke_v1 | box | 5 | 0/0 | 0 | 0 | 1.000 |
| bench/eval/fp_smoke_v1 | cup | 5 | 0/0 | 0 | 0 | 1.000 |

- offsamples0은 ID 색 혼합 자체를 방지. largest connected component 후처리는 실제 가림으로 떨어진 물체 조각을 버리고, 본체에 붙은 오염을 제거 못하므로 채택하지 않음.
- Panda 기존 replay 43장에서는 먼 오염(LCC 밖) 0px, bbox 부풀림 0건. HANDOFF의 G1 셀 장면 82×72 사례를 Panda에서도 재현했다고 주장하지 않음. 경계의 누락/1px 혼합만 확인.
- 원본 live model/data를 사용하되 전용 Renderer context 생성 시에만 샘플0, finally 원복. RGB/depth context MSAA4 유지.

## 2. 재채점 (평균 IoU)
| 데이터 | 물체 | N | 기존 GT | 교정 GT | 클릭 변경 | overlap 선택 변경 |
|-|-|-:|-:|-:|-:|-:|
| bench/eval/fp_n30_r3 | mustard | 28 | 0.426495 | 0.427840 | 4/28 | 0/28 |
| bench/eval/fp_smoke_v1 | mustard | 5 | 0.830399 | 0.837849 | 1/5 | 0/5 |
| bench/eval/fp_smoke_v1 | box | 5 | 0.940613 | 0.960838 | 1/5 | 0/5 |
| bench/eval/fp_smoke_v1 | cup | 5 | 0.974704 | 0.988964 | 0/5 | 0/5 |

- 웹 overlap은 web/app.py select_at의 mask&seg 최대 overlap 규칙을 저장 SAM 마스크에 적용. replay가 모두 단일물체 장면이므로 다중물체 오선택 안정성 일반화 불가.
- HANDOFF mustard pose 30/30은 pose 원자료 독립 재계산 수치이며 mask IoU 성공 개수가 아님. 여기서 pose 재추론/집기 재실행하지 않음. 교정 클릭·depth로 재추론 시 pose 성공률 보장 못함.
- fp_n30_r3 replay 28/30만 존재. 없는 2개를 임의 복원/대체하지 않음. r3_gpu 파일럿 등 replay 없는 결과는 SAM 마스크가 없어 재채점 불가 [blocked: 저장 SAM 마스크 없음].

## 3. RGB / depth / 렌더 비용
- 동일 상태 RGB 변경: 0 byte / 43장.
- 저장 RGB 대비 현재 RGB 변경: 0 byte. 저장 GT 대비 재생 legacy GT 변경: 0 pixel.
- depth 변경: 합 1479px, 장당 최대 54px. 원시 depth 렌더 context 불변이며 최종 segmentation 경계 0 마스킹만 변화.
- 640×480 RGB+depth+seg 24쌍: legacy 평균 35.003ms → 교정 35.628ms, 평균 증가 0.626ms (paired bootstrap95% -0.596~1.837ms).
- 증가 CI가 0을 포함하므로 성능 저하 입증 안 됨. 상한 1.837ms(33.3ms 예산의 5.5%)로 판단하여 옵션화 없이 교정 기본 적용. full RGB-D+seg 기존부터 평균35ms로 30fps 예산 초과이며 웹 전체30fps 달성으로 해석 금지.
- RGB-only 및 segmentation=False는 추가 Renderer 생성/렌더 호출 0회. 웹은 seg 필요 시에만 분리 pass. 30fps 전체 웹 달성 여부는 별도 통합측정 대상(이 측정은 full RGB-D+seg 경로).

## 4. 환경 / 원자료
- 측정시각: 2026-11-16T13:39:01+09:00
- load: 1.05 1.22 1.26 1/246 2529
- shared host; measure+gpu locks held; no own model inference
- 원자료: bench/msaa/audit.json; 측정도구 tools/msaa_audit.py; 집계 tools/msaa_summary.py.
- GPU 정보:
```
Mon Nov 16 13:39:01 2026       
+-----------------------------------------------------------------------------------------+
| NVIDIA-SMI 610.57.01              KMD Version: 610.88        CUDA UMD Version: 13.3     |
+-----------------------------------------+------------------------+----------------------+
| GPU  Name                 Persistence-M | Bus-Id          Disp.A | Volatile Uncorr. ECC |
| Fan  Temp   Perf          Pwr:Usage/Cap |           Memory-Usage | GPU-Util  Compute M. |
|                                         |                        |               MIG M. |
|=========================================+========================+======================|
|   0  NVIDIA GeForce RTX 2080 ...    On  |   00000000:65:00.0  On |                  N/A |
| 29%   34C    P8             14W /  250W |     978MiB /   8192MiB |     10%      Default |
|                                         |                        |                  N/A |
+-----------------------------------------+------------------------+----------------------+

+-----------------------------------------------------------------------------------------+
| Processes:                                                                              |
|  GPU   GI   CI              PID   Type   Process name                        GPU Memory |
|        ID   ID                                                               Usage      |
|=========================================================================================|
|    0   N/A  N/A              27      G   /Xwayland                             N/A      |
+-----------------------------------------------------------------------------------------+
```

## 5. 자체 검사
- /tmp/msaa_tests.log 참고. 전체 pytest는 검증자 소유, 구현자는 tests/test_seg_msaa.py만 실행.
- 커밋 없음, web/* 미변경.
..                                                                       [100%]
=============================== warnings summary ===============================
../../anaconda3/envs/robot_percept/lib/python3.12/site-packages/dash/testing/plugin.py:104
  /home/user/anaconda3/envs/robot_percept/lib/python3.12/site-packages/dash/testing/plugin.py:104: PytestRemovedIn10Warning: The hookimpl pytest_addhooks uses old-style configuration options (marks or attributes).
  Please use the pytest.hookimpl(tryfirst=True) decorator instead
   to configure the hooks.
   See https://docs.pytest.org/en/latest/deprecations.html#configuring-hook-specs-impls-using-markers
    @pytest.mark.tryfirst

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
2 passed, 1 warning in 10.40s
