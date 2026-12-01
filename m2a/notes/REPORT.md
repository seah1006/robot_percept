# M2A 최종 보고서: 휴머노이드 조립 준비(kitting) 계층형 VLA 시뮬레이션

작성 2026-12-01 (발표 2026-12-14, 문서의 기존 마감 12/18은 임의 지정이었음). 기획: github seah1006/m2a-vla-proposal (`planning/2차_VLA/d_arch2.md` v2.1, `d_eval2.md` v5). 구현: 이 저장소 `m2a/`, 브랜치 `m2a/main`.

> **조건 표기(모든 수치 공통)**: MuJoCo 시뮬레이션, Unitree G1 양팔, **P-gate = 접촉 확인 후 GT 보조 weld로 파지를 근사**(실물 마찰 파지 아님), 무질감 렌더. "O3"는 시뮬 렌더 RGB-D 예측 인식, "O0"는 GT 인식. 실사 성능 주장이 아니다.

## 1. 한 줄 요약
가구 부품을 설명서 단계별 트레이에 담는 작업을 **장면 생성 → 한국어 지시 파싱 → PDDL 계획·독립 검증 → RGB-D 인식 → G1 스킬 실행·재계획**으로 끝까지 연결했고, 봉인 test 100장면을 사전등록 5구성으로 1회 평가했다. 장면 성공률은 0~3%로 낮으며, 병목은 인식·계획이 아니라 **파지·운반 스킬(GRASP_SLIP·IK_FAIL)**임을 GT 인식 상한과 쌍체 비교로 확인했다. 학습 정책(ACT)은 dev 단일 스킬에서 학습량을 늘릴수록 좋아졌지만(0 → 60k step 19/40) IK(35/40)보다 유의하게 낮아 사전등록 규칙대로 test에서 제외했다.

## 2. 구조 (계층형)
|층|모듈|내용|
|---|---|---|
|S0 장면|`m2a/scene`|seed 결정적 장면 생성기(L0~L2 × 상황 5종: standard, missing, pretray, stacked, reach), 판정 J(트레이 수량·정착·순서·거짓 완료). test seed는 `final_test` 없이는 생성 거부|
|L1a 언어|`m2a/plan/parser_ko.py`|한국어 템플릿 지시 → 목표 구조체("2단계만", "다월은 빼고", "오른손만 써", "T3 다시 정리해", "긴 판재부터" 등), 정답 목표가 붙은 지시 24개|
|L2 계획|`m2a/plan`|PDDL(pyperplan 2.1) 계획기(B1) + 계획 코드와 독립된 목표 상태 검증기. B0-script = 설명서 고정 순서|
|인식 O3|`m2a/percept`|깊이 plateau 분할 + 치수·색·두께 + DINOv2-S kNN 식별 + 자세, 부재 재관측, 판재 배정|
|스킬 A|`m2a/sim`|G1 IK 서보, reach/grasp_lift/place, pick-from-tray/top, P-gate 파지|
|실행 E|`m2a/run`|디스패처, 에피소드 러너, 재계획(B4: 실패 시 재관측·재계획, R=3), 교란 주입, 로그, 배치 평가, 봉인 test 모드|
|학습 F|`m2a/data`, `m2a/learn`|자동 시연 → LeRobot v3 → ACT/SmolVLA grasp_lift 학습(절대 EE 목표 행동), dev 쌍체 평가|
|데모 H|`m2a/viz`|데모 mp4 3종, 정적 HTML 로그 뷰어|

## 3. 기획 대비 달성 (d_eval2 15.3 M-min / 목표선)
|항목|구분|상태|근거|
|---|---|---|---|
|G1 파지(폴백 weld 근사 포함, 표기)|M-min|달성(P-gate). 공식 게이트 P01 17·P02 17·P03 20·P04 19·P05 20·P06 20 (/20)|`wsa_report.md`|
|장면 생성기·판정|M-min|달성. dev 200 + L2 1,000장면 생성 실패 0|`wsc_report.md`|
|PDDL 계획(B1)·독립 검증기|M-min|달성. dev 200장면 symbolic→plan→verify 200/200|`wsb_report.md`, CONTRACT §11|
|언어 템플릿 지시(계획 단위)|M-min(v4)|부분. 파서·지시 24개·테스트 완료, 지시 변형별 계획 정답률 표는 미작성|`wsb_report.md`|
|IK 실행·재계획(B4)|M-min|달성(구현). 효과는 음성(아래 4.1)|`wse_report.md`|
|O0 / O3 인식|M-min|달성. O3 dev: 재현 84.4%, 정밀 94.5%, Top-1 73.2%, P01/P02 43.9%|`wsg_report.md`|
|봉인 평가(구성 1,2,3,5,6)|M-min|**달성(1회 실행)**|`wse_test_report.md`|
|ACT grasp_lift 학습 + dev L0 평가|M-min(v5)|달성. 30k step dev 15/40, 60k step 19/40(IK 35/40)|`wsf_report.md` 8라운드|
|실사 인식 트랙(IKEA Manuals at Work)|M-min|**미수행**(시뮬 렌더만 평가)|-|
|팔 배정 실험|M-min|부분. 팔별 파지 게이트(예: P06 오른팔 16/20)와 계획기의 인계·한 팔 fixture까지. 배정 전략 비교 실험은 없음|`wsa_report.md`, `wsb_report.md`|
|학습 정책 test 투입(구성 4)|목표선|G2 규칙으로 **제외**|`wsf_report.md` 8라운드|
|σ 주입 곡선·시연 수 곡선·SmolVLA 병행|목표선|미수행(SmolVLA는 1,200 step 학습·dev 0/80까지)|`wsf_report.md` 7라운드|
|데모 영상|3주차 범위|달성 3종(L0 B1, L1 pretray B4, 교란 후 재계획)|`wsh_report.md`|

## 4. 주요 결과

### 4.1 봉인 test (seed 90000~90099, 100장면, 1회)
봉인 `wse_test_seal.json`(장면 해시 합 `ccca4c7f…`), 스킬 R7 동결판, 작업자 4, R=3.

|구성|성공 [Wilson 95%]|평균 진행도|주요 실패|
|---|---:|---:|---|
|B0-script / O3|3 [1.0%, 8.5%]|0.250|GRASP_SLIP 42, IK_FAIL 41|
|B1 / O3|2 [0.6%, 7.0%]|0.200|GRASP_SLIP 47, IK_FAIL 39|
|B1c / O3|1 [0.2%, 5.4%]|0.190|GRASP_SLIP 50, IK_FAIL 34|
|B4 / O3|0 [0%, 3.7%]|0.124|GRASP_SLIP 50, PERCEPT_MISS 23, PLAN_VIOLATION 12|
|B1 / O0 (GT 인식 상한)|1 [0.2%, 5.4%]|0.203|GRASP_SLIP 57, IK_FAIL 42|

- **인식은 병목이 아니다**: B1의 O0−O3 진행도 차 +0.003 [−0.044, +0.048].
- **재계획은 진행도를 낮췄다**: B4−B1 −0.076 [−0.113, −0.042] (재관측 단계의 PERCEPT_MISS·PLAN_VIOLATION 증가).
- 성공률 차이는 어느 쌍에서도 입증되지 않았다(성공 0~3건). 상세: `wse_test_report.md`.

### 4.2 층별 dev 결과 (요약)
- 스킬 벤치(1사이클, 192장면 × 2조건): 주변 물체 0개 120/192, 3개 98/192. R7 후보 중 carry_bridge가 회귀 0으로 +2/+6이었으나 사전등록 게이트(140/115) 미달로 미채택·동결(`wsa_report.md` 8라운드).
- 실행(O0, A5판): L0 B1 15/20, B1c 15/20; L1/L2 dev 60 B0 4, B1 2, B4 3, B4r 3 (/60). 병목 GRASP_SLIP·IK_FAIL(`wse_report.md`).
- 인식 O3(새 head 카메라, dev 100): 재현 84.4%, 정밀 94.5%, Top-1 73.2%, 위치 p50 0.6 mm. 잘린 판재(P01/P02) 식별이 약점(43.9%).

### 4.3 학습 정책 (grasp_lift, dev L0, 오른팔, 절대 EE 목표)
- 연구실 F5(CUDA, 400 시연): IK 64/80, ACT 0/80, SmolVLA 0/80. loss는 내려갔지만 성공 0.
- 집 PC 원인 분석: 관측·평가 루프·라벨 정렬·VAE 잠재·영상 압축 5개 가설을 배제했다. 같은 설정에서 step만 늘린 학습 곡선으로 **학습량 부족**(3,500 step × batch 4 = 데이터 0.44회)을 확정했다.

|ACT step|에폭(추정)|첫5 행동 위치오차|dev 폐루프|
|---|---:|---:|---:|
|3,500|0.44|20.2 mm|0/8|
|15,514|1.9|14.3 mm|1/8|
|30,000|3.8|11.3 mm|**15/40** (IK 35/40, 쌍체 차 −0.50 [−0.65, −0.35])|
|60,000|7.5|7.1 mm|**19/40** (IK 35/40, 쌍체 차 −0.40 [−0.55, −0.23])|

- 시각 진단: 30k에서는 **대상 지정 마스크를 거의 무시**(지워도 예측 2.9 mm 변화)했고, 60k에서 11.0 mm로 마스크 의존이 생기기 시작했다. 60k 실패는 LIFT_SHORT 12·GRASP_SLIP 5·TIMEOUT 4로, 집기보다 들어 올려 유지하는 단계가 약하다. 언어/마스크 대상 지정 비교(프로브)는 다시 돌리지 않았다.
- 결론: 학습 정책은 실제로 집을 수 있게 됐지만 IK보다 유의하게 낮아, d_eval2 G2 규칙에 따라 test 구성에서 제외하고 dev 결과로만 보고한다.

## 5. 한계 (발표에서 반드시 말할 것)
1. P-gate는 GT 보조 weld 파지 근사다. 실물 마찰 파지 성능이 아니다.
2. 시뮬 전용·무질감 렌더. 실사 트랙(Manuals at Work)은 하지 못했다.
3. 장면 성공률이 낮아 구성 간 성공률 우열은 주장할 수 없다(진행도 차이만 해당 조건에서 보고).
4. 학습 정책은 단일 학습 seed, dev n=40, 집 PC 데이터로 재학습한 결과다.
5. 일부 상수는 임의 지정이다(각 보고서에 "(임의 지정)" 표기).

## 6. 다음에 한다면
- 스킬: grasp_lift GRASP_SLIP(들기 중 접촉 소실)과 운반 중 트레이 벽 간섭이 1순위. 장면 성공률은 부품 성공률의 곱이라 여기서 가장 크게 오른다.
- 재계획: 실패 후 재관측의 인식·기호 상태 불일치를 분해(B4 음성 결과의 원인).
- 학습 정책: 사전학습 backbone, 마스크 의존 유도, 더 긴 학습. SmolVLA 장기 학습.
- 실사: Manuals at Work 영상으로 검출·분할 일반화 점검.

## 7. 재현
- 봉인 test: `m2a/notes/wse_seal.md`, 스크립트 `m2a/notes/wse_runs/sealed_test.sh`, 원자료 `m2a/notes/wse_runs/wse-test-*`.
- 학습 정책 진단: `m2a/notes/wsf_r8/`(스크립트·결과 JSON), 체크포인트는 git 밖 `~/m2a_data/f6_home/`.
- 환경: 집 PC(AMD ROCm) `m2a_lerobot`·`robot_percept_rocm`·`robot_percept`, NVIDIA PC는 `tools/m2a/install_cuda.sh`.
- 전체 테스트: `pytest tests/m2a -q` → 251 passed, 2 skipped (집 PC, 2026-12-01).

## 8. 면접 설명
- 장면 생성부터 계획·인식·스킬·재계획까지 계층형으로 연결하고, 봉인한 test를 사전등록 구성으로 한 번만 돌려 선택 편향을 막았다.
- GT 인식 상한과 쌍체 비교로 "인식이 아니라 스킬이 병목"임을 수치로 분리했고, 재계획의 음성 결과도 그대로 보고했다.
- 학습 정책의 "loss는 내려가는데 0%" 문제를 가설 배제 순서로 디버깅해 학습량 부족을 학습 곡선으로 확정했다.
