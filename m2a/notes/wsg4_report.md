# W5 G4: SAM 3 vision foundation model depth

## 범위와 결론

무질감 MuJoCo head RGB-D 480×640의 dev 100장(10000–10099)만 사용했다. 실사 성능 주장은 하지 않는다. SAM 3는 이미지 인코딩을 프레임당 한 번만 하고 6개 텍스트 프롬프트에서 vision embedding을 재사용했다. GPU 정상 상태 목표 ≤3 s/image(임의 지정)는 1.25 s로 달성했다. 그러나 제안 재현율은 plateau보다 낮고, 단순 fusion은 재현율 +1.8%p 대신 정밀도가 크게 하락하므로 기본 제안원으로 채택하지 않는다.

## 구현

- `sam3_adapter.py`: NumPy 전용 필터와 torch-free 클라이언트, 길이-prefix pickle 프로토콜의 SAM 전용 프로세스. GPU worker는 이중 flock과 `timeout 285` 안에서 실행한다.
- 한 RGB에서 `get_vision_features`를 한 번 호출한 뒤 prompt별 decoder만 반복한다. prompt label을 보존하기 위해 모든 단어를 한 문장으로 합치는 1-pass 방식은 쓰지 않았다.
- 후처리(모두 임의 지정): score ≥.30, ≥20 px, 전체 영상의 18% 초과 제거, table-region 포함률 ≥70%, robot 겹침 ≤5%, cross-prompt mask IoU .75 NMS.
- fusion(임의 지정): plateau 우선, 기존 mask와 IoU .50 미만인 SAM mask만 추가한다.
- raw: `~/m2a_data/percept_sam3/raw/` 100 NPZ + `rows.jsonl`; 요약: `m2a/notes/wsg4_eval.json`, `wsg4_latency.json`.

## 지연

K=6 prompts, warm-up 제외 정상 상태. CPU thread 4개는 임의 지정이다.

| 장치/경로 | load | 첫 이미지 K=6 | 정상 이미지 K=6 |
|---|---:|---:|---:|
| RX 7600 fp16, experimental efficient SDPA | 5.14 s | 6.97 s | **1.25 s** |
| CPU fp32, 4 threads(임의 지정) | 1.52 s | 54.69 s | 51.98 s |

기본 ROCm 경로는 Flash/Mem Efficient가 experimental이라는 warning 뒤 느린 fallback을 탔다. fp16 첫 vision/decode가 20.66/7.22 s, peak alloc 5488 MiB였다. `TORCH_ROCM_AOTRITON_ENABLE_EXPERIMENTAL=1`로 efficient 경로를 허용하면 5.59/0.15 s, 1991 MiB였다. bf16은 첫 vision 13.71 s로 fp16보다 느려 채택하지 않았다. 첫 이미지에는 kernel 준비 비용이 포함되며 정상 상태 1.25 s가 운영 지표다.

## dev 100 proposal 평가

기존 `eval.py`처럼 greedy box IoU ≥.5로 TP를 정하고, TP mask IoU를 별도 집계했다.

| 제안원 | 예측/TP | recall all/visible | precision | TP mask IoU |
|---|---:|---:|---:|---:|
| depth plateau | 1054/429 | 84.4% / 84.6% | 40.7% | 94.1% |
| SAM 3 | 649/328 | 64.6% / 64.7% | 50.5% | 94.0% |
| plateau ∪ SAM | 1372/438 | 86.2% / 86.4% | 31.9% | 93.8% |

| part | plateau | SAM 3 | fusion |
|---|---:|---:|---:|
| D01 | 26/41 (63.4%) | 31/41 (75.6%) | 32/41 (78.0%) |
| P01 | 92/92 (100%) | 92/92 (100%) | 92/92 (100%) |
| P02 | 88/88 (100%) | 88/88 (100%) | 88/88 (100%) |
| P03 | 39/44 (88.6%) | 42/44 (95.5%) | 39/44 (88.6%) |
| P04 | 54/91 (59.3%) | 56/91 (61.5%) | 57/91 (62.6%) |
| P05 | 76/91 (83.5%) | 5/91 (5.5%) | 76/91 (83.5%) |
| P06 | 54/60 (90.0%) | 14/60 (23.3%) | 54/60 (90.0%) |

SAM은 판재와 일부 작은 부품에서 강하지만 P05/P06 텍스트 grounding이 매우 약하다. fusion은 9 TP를 추가하지만 318 predictions도 추가하고 greedy 충돌로 SAM의 P03 이점도 유지하지 못했다.

## SAM 3.1 상태

`facebook/sam3.1` cache에는 `sam3.1_multiplex.pt` official-package 형식만 있다. 현재 transformers 5.25의 `Sam3Model`/`Sam3Processor`로 로드할 수 없고, 지시대로 official sam3 package를 설치하지 않았다. 따라서 본 수치는 SAM 3이며 SAM 3.1은 **실행 불가/미평가**다.

## 오버레이

- good: `~/m2a_data/percept_sam3/overlays/good_10097.png`
- failure: `~/m2a_data/percept_sam3/overlays/failure_10000.png`
- fusion 후보: `~/m2a_data/percept_sam3/overlays/fusion_10047.png`

## 제한과 추천

기본은 plateau 유지, SAM은 선택적 재관측/보조 proposal로만 권장한다. 단점: plateau는 D01/P04 회수가 약하고, SAM 보조를 켜면 약 1.2 s GPU 비용과 많은 false positive가 추가된다. 현재 fusion은 O3에 연결하지 않았다. optional L0 B1도 기본 채택 근거가 부족해 실행하지 않았다.

테스트: `python -m pytest tests/m2a -q` → 272 passed, 2 skipped, 1 warning.

면접 설명:
1. 큰 vision encoder를 프레임당 한 번만 실행하고 텍스트 decoder만 반복해 GPU 지연을 1.25초로 줄였습니다.
2. 별도 프로세스와 workspace/robot/NMS 필터로 렌더러를 torch-free로 유지하고 오검출을 제한했습니다.
3. dev 100에서 fusion 재현은 올랐지만 정밀도 비용이 커서 plateau 기본값을 유지하는 보수적 결정을 했습니다.
