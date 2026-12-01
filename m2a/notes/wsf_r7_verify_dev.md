# V-F5b 독립 검증 (읽기 전용, 2026-12-01 14:20 KST)
재집계 스크립트 /home/user/m2a_tmp/v_f5b_analyze.py, 출력 /home/user/m2a_tmp/v_f5b_analysis.txt. 유닛 m2a-f5-v3 inactive, journal `### STAGE DONE eval` 14:18:21 확인.

## 판정: 조건부 PASS (파이프라인·집계 무결성 PASS / 학습 정책 성능은 사실상 0%, 대상 지정 프로브는 무정보)

## 부품 x 정책 성공 수 (jsonl 직접 재집계 = summary 완전 일치, 80/80 장면, 중복·불완전쌍 0)
| 부품 | IK | ACT | SmolVLA |
|---|---|---|---|
| P03 | 16/20 [.584,.919] | 0/20 [0,.161] | 0/20 [0,.161] |
| P04 | 19/20 [.764,.991] | 0/20 | 0/20 |
| P05 | 11/20 [.342,.742] | 0/20 | 0/20 |
| P06 | 18/20 [.699,.972] | 0/20 | 0/20 |
| 전체 | 64/80 [.700,.873] | 0/80 [0,.046] | 0/80 [0,.046] |

## 쌍체 (같은 장면, 부트스트랩 10000회 seed41, 정확 McNemar 양측)
- ACT-IK: diff -0.800, 95% [-0.887,-0.713], IK만 성공 64 / ACT만 0, p=1.1e-19
- SmolVLA-IK: 동일 수치(-0.800, 64/0)
- SmolVLA-ACT: 0.000 [0,0], 불일치 0쌍 (둘 다 80장면 전부 실패, 차이 무의미)
- 부품별 ACT/SmolVLA-IK: P03 -0.80, P04 -0.95, P05 -0.55, P06 -0.90 (모두 p<0.001)

## 실패 코드 (전체)
- IK: GRASP_SLIP 15, IK_FAIL 1 (P05 8+1 슬립 포함)
- ACT: GRASP_SLIP 72, TIMEOUT 7, WRONG_OBJECT 1
- SmolVLA: TIMEOUT 29, GRASP_SLIP 24, IK_FAIL 27 (P06에서 IK_FAIL 12). 평균 ik_errors/장면 43.7, 마스크 소실 청크가 있는 장면 43/80, 평균 최대 상승 3.6 mm(ACT 0.4 mm)

## 프로브 (언어 vs 마스크) / 지연
- 프로브 9장면(P03 1, P04 3, P05 4, P06 1) x 4모드. 36행 모두 first_held=none -> 'none' 36/36. 언어 vs 마스크 어느 쪽이 지배하는지 판정 불가(정책이 아무것도 못 쥠). baseline probe는 SmolVLA 본 행과 동일 확인. 프로브는 부품당 첫 4장면 설계인데 `other` 방해물 부재 시 프로브 생략되어 부품별 1~4개로 불균등.
- 지연(워밍업 제외 1680콜): ACT p50 28.5 / p95 51.9 ms(최대 84.8), SmolVLA p50 621 / p95 804 ms(최대 1094). summary 값과 일치. 10 Hz 5틱 재계획 기준 SmolVLA는 청크당 0.6 s로 실시간(0.5 s 창)을 넘음.

## 재시도·실패 장면
- scene_failures [], missing_paired_scenes 0, expected 80, 정책 문구(2회 시도, 재시도 시 프로브 생략, 실패 장면 제외 명시) 기록됨. dev 폴더에 .interrupted/.failed 잔존물 없음(재시도 발생 흔적 없음). 학습은 240 s budget으로 체크포인트 재개: SmolVLA 3회(1-509, 510-1002, 1003-1200 completed), ACT 3회(1-1056, -2323, -3500 completed), 모두 exit0 로그 오류 0. 이 분할 재개는 보고서에 명시돼야 함.

## 학습 로그
- SmolVLA b1/chunk50/1200, fp32, lr1e-4, vision freeze, RTX 2080 SUPER, 400ep/31899프레임. 중앙 step 0.297 s, peak alloc 3.48 GB / reserved 3.65 GB. loss: 첫10평균 0.374 -> 마지막10평균 0.088 (step당 loss 0.007~0.12 진동, b1이라 잡음 큼).
- ACT b4/chunk20/3500, fp32, lr1e-5. 중앙 step 0.100 s, peak 1.02 GB. loss 116.8 -> 첫10평균 59.5 -> 마지막10평균 1.22 (step 3500 값 1.18).
- 학습 loss가 크게 내려갔는데 dev 성공 0%이므로 학습-평가 간 불일치(폐루프 오차 누적, 접근 정밀도, 데이터 100시연/부품 규모)를 시사. 원인 단정은 못 함.

## 출처 일관성
- 모든 단계 json 커밋 482aa56c(= 현재 HEAD). train/eval/gallery driver sha 63157773 = 현재 pipeline_lab.py, eval_f3.py·wsf_report 해시도 source_sha256과 일치.
- 주의1: 작업트리 dirty (frame_cache.py, pipeline_lab.py, wsf_report.md, test_f_frame_cache.py 수정, 미커밋). tracked_diff sha: train/gallery/eval 1eefa2ad로 일관, collect/convert b6117bb0, cache 4ae11483로 단계별 상이(코드가 단계 사이 수정됨). gate는 driver f092617f(구판)·clean로 기록. 즉 데이터 생성 단계와 학습/평가 단계가 서로 다른 드라이버 해시를 가짐. 커밋 해시만으로는 재현 불가, diff 보존 필요.
- 주의2: wsf_report.md는 아직 dev 결과(64/80, 0/80, 0/80)를 담지 않음(마지막은 12:42 기록, "HEAD ef486e0b" 문구가 현재 482aa56와 불일치).
- 주의3: 부품 간 같은 dev seed 4개(10002,10003,10007,10010) 공유. scene_digest로 구분되어 쌍체 키(seed,digest)에는 영향 없음.

## 한계
IK도 P05 55%로 낮음. 부품당 n=20, 단일 seed 학습. GT 보조 weld(P-gate) 파지 근사라 실제 파지 성능 주장 불가.
