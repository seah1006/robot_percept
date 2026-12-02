# F: G1 grasp_lift의 LeRobot v3 → ACT

## 구현

- `m2a/data/mask.py`: MuJoCo 물체의 전체 GT 자세(기울기 포함), 부품 치수, 활성 손목 K 및 T_table_cam으로 3D 상자의 투영 볼록 다각형을 rasterize한다. cylinder는 외접 직육면체를 사용한다. 근평면 0.1 mm(임의 지정), 정수 픽셀 중심, 화면 밖/픽셀 없음은 `mask_lost`. RGB에는 마스크를 적용하지 않는다.
- `m2a/data/recorder.py`: 10 Hz, HWC wrist 원본과 별도 uint8 HWC GT 투영 마스크. EE state15는 T xyz/wxyz, 직전 grip 명령, 7개 실측 관절. action7은 T의 위치 델타, 좌곱 축각, grip 명령. 숫자 메타(임의 지정)는 grasp_lift=1, P01~P06=1~6, source=0, sigma_cm=0, P-gate=1. 시뮬 `robot_percept`와 학습 `m2a_lerobot`은 각각 필요한 패키지가 달라 NPZ로 넘긴 뒤 공식 LeRobot 0.4.4 API로 v3 저장한다. RGB H.264는 원본 구도이나 손실 압축이다.
- `m2a/data/auto_demo.py`: standard L0 생성 장면의 목표에 맞춰 초기 관절·접근 yaw·높이·속도를 seed 기반으로 변동(임의 지정). 접근→하강→닫기→상승 오차를 EE 델타 API로 추종한다. 동일 목표 물체의 초기 높이 대비 10 cm 이상과 weld가 20틱 연속(2초, 임의 지정)일 때만 저장. 시뮬 API 기준 a26f31d의 weld는 엄지 대향·접촉 조건을 사용한다. 최종 수집은 메인 지시에 따라 P06(브래킷)만, 목표 100개(임의 지정); P04/P01 등으로 일반화했다고 보지 않는다.
- `m2a/data/train_act.py`: G-B와 동일 fp32, 배치 4, 청크 20, optimizer 100스텝, seed 41(임의 지정). 에피소드 경계를 보존한 action padding과 균일 프레임 샘플링, 스텝 손실·GPU allocator 피크·시간 JSONL, 이어 학습용 상태 저장. 학습 입력에서만 RGB와 GT 투영 마스크를 함께 좌우 반전한다. y 반전은 위치 극벡터 diag(1,-1,1), 회전 축벡터 diag(-1,1,-1), 관절 부호 (1,-1,-1,1,-1,1,-1)(임의 지정, 실제 좌우 시각/동역학 대칭성은 별도 검증 필요). 우측 기준으로 학습하며 왼팔 실행에 inverse mirror를 적용한다.
- `m2a/data/act_executor.py`: 시뮬/ACT 간 고정 binary pipe, 5틱 실행 후 20틱 청크 재계획(임의 지정). dev 10000~10199 중 표준 L0 P06의 첫 30개(임의 지정; 후보 실측 37)에서 생성 장면·초기 자세를 공유한 IK 전문가 대비 성공률/Wilson 95% CI 및 실패 유형을 기록한다.
- `tests/m2a/test_f_data.py`: 정면·회전·화면 밖·근평면 투영, 스키마·mirror, CPU LeRobot 에피소드 왕복.

## 실측 결과 (2라운드, 조건: GT 투영 마스크, P-gate-strict = GT 보조 weld 파지 근사 엄격판)

grasp_mode 표기: 코드 베이스 a26f31d(main 9abfc63 병합 전)의 `P-gate`는 엄격판과 같은 규칙이므로 이 보고의 모든 수치는 **P-gate-strict**다. 데이터셋 NPZ/LeRobot 메타의 숫자 `grasp_mode=1`(코드명 P-gate)이 곧 엄격판이다. 병합 후 완화 `P-gate`와 구분하려면 재수집 필요(미실시). 이 결과는 마찰 파지나 실세계 성능이 아니다.

### 데이터 (원자료 `~/m2a_data/`)
- 수집 `f_p06_spool/attempts_*.jsonl`, NPZ 101개. 부품 P06(브래킷)만, 목표 100(임의 지정) 초과 101. 총 시도 366회 중 성공 저장 101회 = **27.6%** (이전 파일럿 40/127 = 31.5% 포함). 실패: GRASP_SLIP 259, IK_FAIL 6. 이전 40개 NPZ는 스키마(wrist 256²×3, mask 256²×1 uint8, state 15, action 7), 프레임 60~72(평균 66.3), 성공 판정(10 cm 상승·weld 2초 유지) 확인 후 포함.
- LeRobot v3 `f_p06_lerobot/`(변환 로그 `f_p06_convert.log`): 101 에피소드, 6689 프레임, 10 Hz. 팔은 `meta/m2a_arms.json`(우 대표 / 좌 미러 학습).
- 시연 시드는 train 0~4999 중 P06 대상 장면(시드 약 1500까지 사용). 평가 dev 10000~ 와 분리.

### 학습 (ACT, m2a_lerobot, ROCm, fp32)
- 설정(임의 지정): 배치 4, 청크 20, 5000 step, seed 41, AdamW 기본 lr(LeRobot ACT 기본), 좌우 반전 증강, 이중 락, 1회 ≤290 s 4번에 나눠 이어 학습. 로그 `f_p06_train_{0..3}.log`, 체크포인트 `f_p06_act/{training_state.pt,policy/}`.
- 손실: 첫 10 step 평균 49.3(첫 111.8) → step 1597 최근10평균 1.98 → 3160 1.37 → 4718 0.87 → 5000 **0.83**. 총 학습 시간 795 s(실행 4회 합), step 중앙값 0.133 s. VRAM peak allocated 1.06 GB / reserved 1.15 GB.
- 수정(속도): 기존 코드는 샘플당 H.264 seek+청크의 마스크 20행 재독으로 약 2.4 s/step(5000 step 불가). wrist 영상 전체 디코딩과 parquet 열 1회 로드 후 메모리에서 청크를 만들도록 바꿔 0.14 s/step. 청크 끝 패딩 규칙은 LeRobot과 동일(마지막 행 복제, is_pad).

### dev L0 쌍체 평가 (P06 37장면, dev 10000~, 같은 장면·같은 초기 관절 섭동)
원자료 `f_p06_dev.jsonl`, `f_p06_dev.summary.json`, `f_p06_eval.out`. ACT 추론은 CPU(2 스레드), 10 Hz 관측→20틱 청크 중 5틱 실행 후 재계획(임의 지정), 최대 110 틱.

| 방법 | 성공 / 회 | Wilson 95% | 실패 유형 |
|---|---:|---|---|
| EE 델타 IK 전문가(grasp_lift) | 8 / 37 (21.6%) | 11.4%~37.2% | GRASP_SLIP 27, IK_FAIL 2 |
| ACT (5000 step, 시연 101) | 1 / 37 (2.7%) | 0.5%~13.8% | GRASP_SLIP 18, TIMEOUT 15, LIFT_SHORT 3 |

- 쌍체 차이(ACT−IK) = −18.9%p, 장면 부트스트랩 95% CI [−35.1, −5.4]%p(10000회, seed 41 임의 지정). CI가 0을 포함하지 않으므로 **IK가 낫다는 차이는 입증됨**(n=37). 쌍 분포: 둘 다 성공 0, IK만 8, ACT만 1, 둘 다 실패 28.
- 실패 분석: ACT는 22/37에서 그리퍼를 닫았으나(≥0.85) weld가 붙은 경우는 4건뿐이고 평균 최대 상승 0.7 cm(IK 6.6 cm). 즉 병목은 **파지 위치·자세 정밀도**(닫을 때 엄격 접촉 조건 미충족)이며, TIMEOUT 15건은 좌팔 11건으로 접근 단계에서 헤맴(좌우 미러 가정 미검증 가능성, 추정). IK 자체도 엄격판에서 21.6%라 상한이 낮고, IK 실패의 대부분(27/37)이 GRASP_SLIP이므로 학습 신호(시연)가 성공 샘플만이라도 정책이 이 정밀도를 재현하지 못했다. 좌/우 성공은 IK 좌 6·우 2, ACT 좌 1·우 0.
- 한계: 한 부품, 시연 101개, 모델 1개 seed, 1회 학습. M-min("ACT grasp_lift 1회 학습 + dev L0 평가") 충족, 성능 주장은 못 함. 추정: 시연 수 부족, 접근 오차 누적, 미러 가정.

### 테스트
- `tests/m2a/test_f_data.py`: robot_percept 3 passed 1 skipped(lerobot 없음), m2a_lerobot 4 passed(왕복 포함, 7.46 s). 전체 `python -m pytest tests/m2a -q`: **114 passed, 1 skipped**(`f_tests_full.log`).
- 변경: `act_executor.py`에 `summarize`(Wilson+쌍체 부트스트랩), 워커의 torchvision import 우회 수정. `train_act.py` 메모리 로딩.

### SmolVLA 확장에 필요한 것
- 같은 v3 데이터 재사용(task 문장 포함). 영상 키/통계 정합, 마스크를 보조 영상으로 넣을지 별도 비교, 더 많은 시연(여러 부품·노출 변화), 실제 인식 마스크로 교체, 지연 측정, 1주차 측정상 메모리 여유 확인. ACT가 접촉 정밀도에서 막혔으므로 VLA 이전에 시연 증가와 파지 자세 데이터 정제가 선행되어야 함.

### 남은 문제
- 완화 P-gate 재수집·재평가(병합 후), 시연 수 증가 대비 곡선, 좌우 미러 검증(좌팔 TIMEOUT 편중), 실행 청크 길이 변화, 추론 GPU 평가(지금은 CPU), 커밋은 메인이 `git add -f m2a/data`.
- 수집 코드 `auto_demo.py`는 `--part` 등 이전 라운드 수정 포함(미커밋).
## 3라운드: 4부품 언어 조건 VLA (오른팔)

- 베이스 `182469d` (`m2a/main`). **GT 투영 마스크, P-gate(GT 보조 weld 파지 근사)** 사용. 실물 마찰 파지나 인식 성능으로 해석하지 않는다. test seed 사용 안 함.
- 왼팔 train seed 0의 성공한 전문가 궤적 43개 표본: EE xyz/관절 왕복 최대 `5.94e-8`(각 항 원 단위), 회전 `7.60e-8 rad`, 축각/위치 action 왕복 `0`. `S=diag(1,-1,1)`에서 `SRS`와 미러 quaternion의 오차 `7.60e-8 rad`, 오른팔 FK 대조 위치 `1.0e-5 m`, 회전 `3.35e-16 rad`(각 최댓값). 원자료 `~/m2a_data/f3/mirror.jsonl`. 손목 영상 정렬, 접촉 및 폐루프 동역학 대칭성까지 입증하지 못했으므로 오른팔만 수집·학습·평가한다. 미러 구현 변경 없음.
- 현재 main `SkillRunner`에서 관측 10 Hz, 명령 관절 표적 FK와 실측 EE의 차이를 xyz/좌곱 축각으로 6차원 기록하고, 손 제어 명령을 profile grip 스칼라에 대응시켜 7차원으로 기록한다. 전문가 성공 + 추가 2초 weld 유지 확인; 학습 시 같은 시연만 사용. 관절 명령을 EE 제어로 재생할 때의 동등성은 별도 입증하지 않았다.
- 시연 목표 임의 지정: 부품별 100개, 총 400개; train 표준 L0에서 오른팔·P03/P04/P05/P06, 방해물 0~2개, source=0, 4개 영어 task, 에피소드마다 베이스 해시·장면 digest 메타 기록. LeRobot v3의 `meta/tasks.parquet`로 저장. 드라이버 `~/m2a_data/f3/driver.log`, 시연 원자료 `spool/attempts_*.jsonl`, 변환 `convert.log`, 데이터 `lerobot/`.
- 학습 임의 지정: same-data fp32, seed 41, SmolVLA base 고정 revision에서 b1/50청크/1200 step 목표(vision freeze + expert only, 10 denoise 유지), ACT b4/20청크/3500 step 목표. 256² wrist RGB, 별도 3채널 GT 투영 마스크, 15차원 state 공통. SmolVLA만 영어 문장; 양쪽 action 7. ROCm 이중 락에서 295초 타임아웃 및 체크포인트 이어 학습. 로그 `~/m2a_data/f3/{smolvla,act}/train_*.log`, 정책·optimizer 체크포인트 각각 동일 폴더 `policy/`, `training_state.pt`.
- dev는 부품당 20장면, 세 방법에 동일 장면·초기 관절 섭동, 최대 110틱·5틱 재계획(임의 지정). 오른팔 자연 생성 장면이 P06 18, P04 12개여서 동일 dev 시드 구간 내 표준 L0 목표 부품을 지정해 생성한 장면을 모자란 수만큼 추가한다. 세 방법 모두 대상 weld와 5.5 cm(임의 지정) 상승을 2초 유지해야 한다. IK는 스크립트 전문가, 학습 정책은 목표 OID를 EE 제어기에 넘기지 않아 weld 후보 지정으로 답을 누설하지 않는다(근접 물체의 GT synergy 및 P-gate 접촉 판정은 유지). 첫 weld OID로 마스크 제거, 문장 교란, 마스크 교란을 구분; 양 입력 일치 조건만으로 언어 grounding을 주장하지 않는다. 원자료 `~/m2a_data/f3/dev_*.jsonl`, `dev.summary.json`. 지연은 첫 호출 워밍업을 빼고 정책 프로세서·pipe·동기화 포함 왕복으로 집계한다.
- CPU 테스트: `python -m pytest tests/m2a -q` **151 passed, 1 skipped**, 26.02 s(`~/m2a_data/f3/tests.log`). 부품별 dev 20개·계약 범위, 쌍체 통계와 불완전 쌍 제외, 미러 왕복 테스트를 추가했다.

<!-- F3 MEASURED START -->
### 실측 (원자료 `~/m2a_data/f3/`)

| 부품 | 저장 / 시도 | 성공 필터율 | 저장 시연의 방해물 0/1/2 |
|---|---:|---:|---|
| P03 | 60 / 81 | 74.1% | 31/16/13 |
| P04 | 53 / 57 | 93.0% | 24/18/11 |
| P05 | 54 / 67 | 80.6% | 27/18/9 |
| P06 | 59 / 62 | 95.2% | 20/27/12 |

전체 LeRobot 변환 아직 미완료.

스모크(본 실험 아님): 4 에피소드/324 프레임, `pilot/convert.log` 및 `pilot/lerobot/meta/tasks.parquet`.

smolvla 스모크: 2 step, 손실 0.1129→0.07694, peak allocated/reserved 3.29/3.44 GiB, 실행 131.5 s(`pilot/smolvla/train_0.log`).

act 스모크: 2 step, 손실 106.2→89.76, peak allocated/reserved 0.99/1.07 GiB, 실행 61.4 s(`pilot/act/train_0.log`).

smolvla: 전체 데이터 체크포인트 완료치 없음.

act: 전체 데이터 체크포인트 완료치 없음.

전체 데이터 dev 평가(쌍체 성공, 실패 및 언어 분석·추론 지연) 아직 미실측.
<!-- F3 MEASURED END -->

### 남은 문제

- 시연 EE 라벨을 시뮬 EE 델타 제어로 실제 재생하는 오차, 왼팔 영상 및 접촉 동역학 대칭성, 학습 시 항상 제공된 마스크를 제거·교란했을 때 생기는 분포 밖 효과. 언어 대조는 소수 탐색 표본이며, 아무 물체에도 weld되지 않으면 언어 vs 마스크 우위를 판정할 수 없다.
- 4개 소량 시연의 명령 재생 진단: 기록 상대 EE action을 순서대로 그대로 재생하면 0/4 성공(3/4 weld), 명령의 EE 표적을 복원해 매 틱 실측 자세 기준으로 재계산하면 2/4 성공(P04·P06, 3/4 weld). 직접 재생 위치오차 p95 5.30~8.71 cm, 표적 재계산 p95 1.15~1.26 cm(각 시연 내). 현재 전문가의 연속 관절 제어와 학습 정책의 10 Hz EE 실행이 동등하지 않으며 파지 정밀도 병목이 남아 있음을 보여준다. 샘플 4개이므로 일반화 금지. `pilot/replay.jsonl`, `pilot/replay_retargeted.jsonl`.
- 2라운드는 P06 한 부품·P-gate-strict, 3라운드는 P-gate·다부품이므로 라운드 간 수치 차이를 학습 구조의 인과효과로 해석하지 않는다.

### 3라운드 설계 변경: EE 델타 → 절대 EE 목표

서보 명령 증분과 실측 EE 변화가 일치하지 않아 기존 동작 그대로 재생하면 0/4 성공이었다. `ee_target_table_rotvec_v1`은 **테이블 T 좌표의 목표 위치 3 m + T축 기준 절대 회전 벡터(축×각) 3 rad + grip [0,1] 1**이다. 절대 목표는 `(p_meas + dp, Rot(dr)·R_meas)`에서 복원했다. 실행은 매 0.1 s에 `p_goal−p_current`, `log(R_goal·R_current⁻¹)`을 기존 IK API에 넘긴다. 이 보정은 목표 물체 피드백이 아니므로 기록된 목표열은 개루프로 재생된다. 시뮬 공용 API는 변경하지 않았다. 좌우 증강은 이번 절대 데이터에서 사용하지 않는다. 새 NPZ/LeRobot/정책 메타에 행동 의미 및 문자열 `grasp_mode` 기록; 시연·평가 CLI에서 `--grasp-mode P-gate|P-gate-strict` 명시. 해당 실험은 **GT 투영 마스크, P-gate(GT 보조 weld 파지 근사)** 조건이다.

재생 게이트 기준: 각 부품의 원 전문가 성공 중 처음 10개(임의 지정), 해당 물체 weld + 5.5 cm 이상 상승을 20틱 연속 유지, 부품별 ≥80% 필요. 제어기에 목표 oid를 넘기지 않는다. 원자료 `~/m2a_data/f3/absolute/recovered_*.{jsonl,summary.json}`.

| 부품 | 원 전문가 성공 | 절대 목표 복원 재생 | 통과 |
|---|---:|---:|---|
| P03 | 10/10 | 6/10 (60%) | 아니요 |
| P04 | 10/10 | 10/10 (100%) | 예 |
| P05 | 10/10 | 9/10 (90%) | 예 |
| P06 | 10/10 | 10/10 (100%) | 예 |


절대 스키마 변환 스모크 1에피소드/81프레임 완료(`absolute/schema_pilot/convert.log`); Parquet에서 `grasp_mode: string` 값 `P-gate`, `action: float[7]` 확인. 이 스모크로 학습하지 않았다.

P03은 10 Hz 절대 목표 서보로 다시 수집한다. 원래 IK 계획에서 목표열을 복원해 우선 그대로 재생하고, 실패 시 사전 고정한 그립 정착 시간 및 z 오프셋 변형(임의 지정)을 시도한다. 성공한 행동열과 그 실행 중 관측을 저장한 뒤, 새 reset에서 독립 개루프 재생한다. 나머지 부품은 복원한 목표를 사용한다. 혼합 데이터셋의 최종 재생 게이트에 모두 통과하기 전에는 학습하지 않는다. 이전 델타 파이프라인/보고 PID `8234`/`10515`와 확인된 직계 자식만 종료했고 네 원 수집기는 유지했다. 상단의 델타 스모크는 회귀 진단이며 본 실험의 모델 결과가 아니다.

WSL 재시작 후 원본 시연 400개(P03 100/132, P04 100/112, P05 100/123, P06 100/107) 및 P03 절대 재수집본 44개를 확인했다. P03 재수집 시연의 초기 개루프 게이트는 10/10(`absolute/native_P03.summary.json`). 기존 시연은 보존하고 남은 수집을 `ecef5f9` 고정 워크트리에서 재개했으며, 신규 시연 메타에 전체 커밋 해시를 기록한다. 재개 원자료는 `absolute/driver_resume.log`, `absolute/recollect_P03.log`, 재현 드라이버는 `absolute/resume_pipeline.sh`.

<!-- F3 ABS STATUS START -->
### 실측 (원자료 `~/m2a_data/f3/absolute/`)

- `native_P03` 개루프 검증: P03 10/10 (통과).
- `final_gate` 개루프 검증: P06 10/10 (통과), P03 10/10 (통과), P05 9/10 (통과), P04 10/10 (통과).
- CPU 회귀 테스트 `153 passed, 1 skipped` (`tests.log`).

| 부품 | 저장 / 시도 | 성공 필터율 | 저장 시연의 방해물 0/1/2 |
|---|---:|---:|---|
| P03 | 100 / 104 | 96.2% | 48/29/23 |
| P04 | 100 / 112 | 89.3% | 44/33/23 |
| P05 | 100 / 123 | 81.3% | 42/43/15 |
| P06 | 100 / 107 | 93.5% | 39/40/21 |

LeRobot v3.0: 400 에피소드, 31903 프레임, 10 Hz. `lerobot/meta/tasks.parquet`.

smolvla: 전체 데이터 체크포인트 완료치 없음.

act: 전체 데이터 체크포인트 완료치 없음.

전체 데이터 dev 평가(쌍체 성공, 실패 및 언어 분석·추론 지연) 아직 미실측.
<!-- F3 ABS STATUS END -->

### F4 메모리 격리 재개 (3라운드 절대 EE 데이터)

- `m2a/data/frame_cache.py`: 에피소드 경계와 원본 Parquet 행·영상 프레임 정합을 검증하며 손목/마스크를 uint8 `.npy`에 스트리밍 저장한다. 행 그룹은 16프레임(임의 지정) 배치로 읽는다. state/action/index도 저장하고 학습은 읽기 전용 mmap에서 현재 미니배치만 복사한다. 캐시는 프레임 수·dtype·shape와 파일당 최대 33개(임의 지정) 균등 샘플의 SHA-256을 확인한다. 새 캐시는 검증 전 노출하지 않는다.
- 절대 EE·오른팔·P-gate, GT 투영 마스크, fp32, AMD Radeon RX 7600, ROCm HIP 7.16.26385. 전체 학습 설정: SmolVLA batch 1 / chunk 50 / 1200 step, 비전 인코더 동결 및 expert만 학습; ACT batch 4 / chunk 20 / 3500 step. `m2a-f4-train.service`, `MemoryMax=6G`, ROCm GPU 이중 락, 시스템 available 3 GiB 미만 대기. 프로세스 RSS 4 GiB는 목표(임의 지정)이며 cgroup 상한과 다른 지표다.
- 4에피소드 / 324프레임 캐시: 최대 RSS 230,404 KiB, wall 2.24초. 원자료 `~/m2a_data/logs/f4_pilot_cache.{log,time}`.
- 4에피소드 스모크(각 8 step, 임의 지정; 이 손실은 전체 훈련이나 검증 손실이 아님):

| 정책 | 첫 → 마지막 loss | step 중앙값(계산) | wall | VRAM peak allocated / reserved (B) | max RSS (KiB) | 원자료 (`~/m2a_data/logs/`, `.log` / `.time`) |
|---|---:|---:|---:|---:|---:|---|
| SmolVLA | 0.18838 → 0.54302 | 0.34966 s | 47.54 s | 3,530,640,896 / 3,693,084,672 | 4,456,360 | `f4_pilot_smolvla_20261128T005603_0` |
| ACT | 109.34498 → 24.87158 | 0.14583 s | 20.78 s | 1,066,383,360 / 1,151,336,448 | 2,537,208 | `f4_pilot_act_20261128T005650_0` |

- SmolVLA 스모크는 6 GiB 유닛에서 완료했으나 4 GiB RSS 목표를 약 0.25 GiB 초과했다. base 저장 단계에서 라이브러리의 CPU 텐서 사본이 점유할 수 있으나 기여량은 미계측이다. WSL 유휴 종료 및 일시적 서비스 오류 후 복구해 재개했다. 드라이버 `~/m2a_data/f3/absolute/resume_pipeline4.sh`, 통합 로그 `~/m2a_data/logs/f4_pipeline.log`, 유지 클라이언트 로그 `~/m2a_data/logs/f4_wsl_client.log`.
- CPU 회귀: `pytest tests/m2a -q` 154 passed, 2 skipped (`robot_percept`, `~/m2a_data/logs/f4_tests.log`). 캐시 왕복·손상 감지·스트리밍 검사 2 passed (`m2a_lerobot`, `~/m2a_data/logs/f4_tests_cache.log`); 후자는 PyArrow가 없는 `robot_percept`에서 스킵된다.
- 전체 캐시·훈련 및 dev 평가 진행 상태는 아래에 기록한다. IK/ACT/SmolVLA 쌍체 Wilson 95%, 차이의 쌍체 부트스트랩 95%, 언어↔마스크 충돌 첫 파지 표와 추론 지연은 전체 dev 원자료가 생성되기 전에는 미실측이다. 예정 경로: `~/m2a_data/f3/absolute/f4_dev/dev.summary.json`.
- SmolVLA 체크포인트 재개 스모크: `resume_step=8`, 새 최적화 step 없이 재개·재저장 완료. 최대 RSS 5,659,888 KiB (약 5.40 GiB), wall 39.45초. 원자료 `~/m2a_data/logs/f4_pilot_smolvla_20261128T005812_0.{log,time}`. 최초 기동과 재개 RSS를 별도로 비교해야 한다.

## 7라운드(연구실 PC) - F5 재생성·CUDA 학습 파이프라인 (2026-12-01, 진행 중)

### 구현·고정 조건
- 실제 HEAD `ef486e0b6ffb31880dfe0a3294ef5391c14a528f`(R7 명세 추가); `git diff dcfbc07 -- m2a/sim`은 비어 있음. 시작 때 dcfbc07와 스킬 코드 동일성 검증. A7 코드는 병합하지 않음.
- `m2a/data/pipeline_lab.{py,sh}`: 단계별 collect/gate/convert/cache/gallery_data/gallery/train_smolvla/train_act/eval 및 cpu/all 재개 CLI. 각 산출 마커·실행 로그에 commit/config/driver SHA256 기록. 루트 .gitignore의 data/ 때문에 신규 파일은 메인 병합 시 `git add -f` 필요. 커밋·설치 없음.
- R3와 같은 오른팔, P-gate(**GT 보조 weld 파지 근사**), GT 투영 마스크, 10Hz, train0~4999, dev10000~10199. P03/04/05/06 원본 전문가 각100개, P04/05/06 절대 EE 복원, P03은 기존 고정 후보의 10Hz 절대서보 재수집. 부품별 최초10개 개루프 재생≥8/10 및 전체400개 확인 전 학습 차단. test 미사용.
- round3/collect_targets에 resume/budget 추가. 기존 CLI 기본 budget은 무한으로 호환 유지; 드라이버는230초 청크(임의 지정, 락5분 규칙용), CPU/GPU 측정은 timeout285초. 변환은 recorder의 `--measure-lock-per-episode`로 에피소드별 락. 캐시는 기존 streaming/mmap 사용.
- 단일 systemd 유닛 수집 MemoryMax6G, CPUQuota300%(임의 지정, A7 공유), BLAS/OMP2 threads; 훈련 직전에 같은 유닛 MemoryMax7G로 변경. 수집·훈련 동시 실행 없음. GPU 학습은 GPU 전용 락,240초 budget 체크포인트 반복. F4 fp32 설정 그대로: SmolVLA b1/chunk50/1200step/vision freeze/expert only; ACT b4/chunk20/3500step. VRAM·step 시간은 학습 JSONL, RSS는 time -v. 추가 step 실험 없음.
- dev 각 부품20개 총80장면, 같은 장면의 IK/ACT/SmolVLA. 한 장면씩 락을 취득하고 최종 eval_f3.summarize로 Wilson95%, 쌍체 bootstrap10000회(seed41,기존R3), 첫 weld의 언어/마스크 대상 선택과 추론 지연 합산. 첫4장면/부품에 언어/마스크 탐색 대조.

### 실측 진행·환경 장애
- 초기 신규 드라이버 안전성 테스트3 passed(0.06초), compileall 및 git diff --check 성공. 전체 pytest 미실시.
- 10:35 KST 원본 P03 시연6개 저장 확인(예 seed106/123,81프레임). 최종 절대 시연이나 재생 성공률이 아니다.
- 이후 WSL I/O 실패로 첫 보고서 append도 실패. 부모 확인 원인은 **Windows C: 용량0**, WSL 디스크를 D:로 이동해 복구. F5 메모리초과가 원인이라고 주장하지 않는다. 부모가 모든 m2a 유닛 중지 확인 후 재개 요청. 복구 후 기존6개 NPZ가 남아 있음을 확인했고, 재개 시 모든 저장 NPZ 배열을 실제 로드(CRC 포함)하여 shape/finite/right/train/P-gate를 검증하도록 보강했다.
- 설치 로그 DONE 및 메인이 SmolVLA revision `5e8d12a6e2975b0e5e5fce7c8caf47c371d257b6`, SmolVLM2-500M-Video-Instruct 캐시 준비 완료 통보. 고정revision snapshot 디렉터리 확인. `/usr/lib/wsl/lib` PATH/LD_LIBRARY_PATH 반영.
- 수집/게이트/변환/캐시/갤러리/각 학습/dev는 아직 완료 수치 없음. 집PC400ep/31903프레임과의 최종 비교는 생성 후 갱신해야 한다.

| 부품 | 집PC R3 절대 저장/시도 | 연구실PC 최종 절대 저장/시도 | 집PC 게이트 | 연구실PC 게이트 |
|---|---:|---|---:|---|
| P03 |100/104|진행 중|10/10|미실측|
| P04 |100/112|미실측|10/10|미실측|
| P05 |100/123|미실측|9/10|미실측|
| P06 |100/107|미실측|10/10|미실측|

원자료 `~/m2a_data/f5/{raw,absolute,spool,logs,lerobot,frame_cache,smolvla,act,dev}`. 갤러리 `~/m2a_data/percept_v2/train_dinov2_gallery.npz` 예정. 단계 완료는 journal의 `### STAGE DONE`과 `~/m2a_data/f5/<stage>.json` 참조. 부모에게 단계별 상태와 장애/복구를 알렸고, 자식10분 제한 뒤 실행 유닛은 계속 유지한다.

### 재개 명령
실행 중인 F5 유닛이 없을 때만 실행. `all` 대신 collect/gate/convert/cache/gallery_data/gallery/train_smolvla/train_act/eval로 단일 단계 재개도 가능.
```bash
systemctl --user status m2a-f5-resume --no-pager
journalctl --user -u m2a-f5-resume -n 40 --no-pager
systemd-run --user --unit=m2a-f5-resume -p MemoryMax=6G -p CPUQuota=300% \
  -p WorkingDirectory=/home/user/work/rp_m2a_f5 \
  --setenv=M2A_F5_UNIT=m2a-f5-resume.service \
  bash /home/user/work/rp_m2a_f5/m2a/data/pipeline_lab.sh all
```
중단된 변환의 `lerobot.building`은 자동 삭제하지 않는다. 원자료 검사 후 임시 변환본만 다른 이름으로 옮기고 convert 재실행. 학습 체크포인트는 --resume 자동 적용. 저장된 NPZ 재사용, .tmp는 완료 시연으로 세지 않는다.


### 복구 후 무결성 실측 (10:50 KST)
- 기존6개 중5개 배열/CRC 정상. `raw/P03/00123.npz`는 디스크용량 소진 시점 손상(zip이 아닌 data)으로 판명되어 `quarantine/raw/P03/00123.npz`로 옮겨 원본 보존. 무결성 로그 `resume_integrity.json`에 오류·경로 기록. `allow_pickle=True`로 우회하지 않음.
- resume 시 성공 로그만 있고 실제 NPZ가 없거나 격리된 경우 해당 시드를 재수집하도록 round3를 보강했다. 정상5개는 그대로 재사용.
- 10:49:54 재개 `m2a-f5-resume.service`: 무결성 단계 완료, measure 락 대기 후 수집 계속. 신규 테스트는 손상격리·정상원본보존까지 추가하여 **4 passed**(0.19초), git diff --check 성공.
### 최종 인계 시점 (10:52:09 KST)
- `m2a-f5-resume.service` active/running, MemoryCurrent631042048B(약602MiB), MemoryMax6442450944B(6GiB).
- P03 원본 시연21개, 손상 격리했던 seed123은 정상 파일로 재수집 확인. 최종 절대시연·재생 게이트·변환·학습·평가는 계속 미완료이며 수치가 없다.
- 현재 all 유닛은 끄지 않고 유지한다. 부모가 `### STAGE DONE collect`, `gate`, `convert`, `train_smolvla`, `train_act`, `eval` 마커를 확인해 단계별 알림 및 최종 표를 보완해야 한다. 자식10분 제한 시 재개 명령은 위 절에 기재.

### V-F5 독립 검증 후 보강 (2026-12-01 11시)
1. provenance에 HEAD 외 dirty/git status, 추적 diff SHA256, 수정 추적파일 및 data Python 모듈별 SHA256 추가(`lab_integrity.py`).
2. 학습 완료는 로그 문자열이 아니라 policy/m2a_run.json의 steps/batch/chunk/completed, gate.json SHA256 일치, 게이트 마커 이후 mtime으로 판정. 학습 identity에도 gate SHA를 넣어 오래된 데이터 체크포인트를 거부. gate 인자 없는 기존 CLI 체크포인트 identity는 유지.
3. gate.json은 절대파일 목록(path/size/mtime_ns)의 SHA256 및 부품별 summary SHA256을 보관. require_gate는 목록 재계산, 각100개, spool 정확400개/경로 일치/깨진 symlink 거부, 각10회·성공8 이상을 재검증. 부분 게이트 summary는 데이터 목록 binding이 같은 경우만 재사용. 기존 LeRobot 결과도 convert.json의 gate SHA가 다르면 자동 재사용하지 않음. 이 목록 해시는 파일 내용 전체의 암호학적 무결성 인증은 아니며 일반적인 수정/교체를 검출하는 출처 연결이다.
4. dev는 장면당 최대2회, 두번째에는 프로브 생략. timeout124/정책실패를 scene_failures.jsonl에 기록하고 다음 장면 계속. 전체 summary에 missing_paired_scenes/failed scenes와 프로브 생략 정책 명시. 중단된 부분 JSONL은 별도 이름으로 보존해 성공률 분모에 섞지 않음.
5. M2A_F5_UNIT 누락 시 학습 전 RuntimeError로 중단. 긴 학습만 GPU 전용 락(공통규칙 예외), 측정/평가는 measure→GPU.
6. CUDA 갤러리 스모크 `m2a-f5-gallery-smoke.service`는 MemoryMax3G, measure→GPU 락으로 실제 DinoSmall(112) 임베딩 및 gallery() 빌더를 실행. 정식 train RGB-D가 아직 없으면 격리된 합성1crop으로 실행하며 production gallery로 사용하지 않음. 결과 `~/m2a_data/f5/gallery_smoke_result.json`, 스크립트 `m2a/notes/wsf_gallery_smoke.{py,sh}`.
7. validate_existing은 raw/absolute action_encoding, 폴더의 target_part, train case_for의 scene_digest를 검사. RGB/mask 전체 디코딩 대신 npy 헤더만 읽고 state/action finite 검사. 초기 디스크 장애에서 이미 손상 격리한 사실은 앞 절 참조.

**실행 중 수집 유지 및 코드 로딩 확인:** PID2603은 기존 pipeline 함수를 메모리에 로드하고 하위 CLI만 새 프로세스로 실행한다. 수집 동작/프로세스는 변경·중지하지 않았다. 후속 함수는 자동 갱신되지 않으므로 `~/m2a_data/f5/reload_after_collect.json`을 남겼다. 수집 완료 후 첫 replay_f3 gate subprocess는 이 마커를 확인해 **F5_RELOAD_REQUIRED**로 작업 전 중단한다(회귀 테스트 확인). 기존 유닛은 이 안전 경계에서 스스로 종료되므로 구버전 변환/학습으로 진행하지 않는다. 부모는 수집 완료를 확인한 뒤 다음을 실행한다. 현재 수집 중에는 실행하지 않는다.
```bash
journalctl --user -u m2a-f5-resume -n 40 --no-pager
# ### STAGE DONE collect 및 F5_RELOAD_REQUIRED 확인 후, 기존 유닛 inactive/failed일 때만:
systemd-run --user --unit=m2a-f5-v2 -p MemoryMax=6G -p CPUQuota=300% \
 -p WorkingDirectory=/home/user/work/rp_m2a_f5 \
 --setenv=M2A_F5_UNIT=m2a-f5-v2.service \
 bash /home/user/work/rp_m2a_f5/m2a/data/pipeline_lab.sh all
```
새 main은 reload 마커를 제거하고, 저장 시연을 재검증·재사용한 뒤 강화된 후속 단계로 진입한다. 신규/수정 `test_f_lab.py` **13 passed**(0.38초): 출처 해시, stale gate/data, 깨진 symlink, stale checkpoint/config/시각, unit 누락, dev bounded retry, 메타3종 변조, 구버전 안전차단 검증. 전체 pytest 및 실제 학습/dev 수치는 아직 없다. 커밋 없음.
### 갤러리 스모크 실제 결과 (11:01:34 KST)
- [blocked] measure→GPU 락 획득 후 `robot_percept_rocm`에서 torch.cuda.is_available() assert 통과. 이후 DinoSmall 생성이 local-only 가중치 누락으로 실패했다. 이는 갤러리 성공이 아니다.
- 정확한 누락 경로: `~/m2a_data/models/hf/hub/models--facebook--dinov2-small/snapshots/ed25f3a31f01632728cabb09d1542f84ab7b0056/model.safetensors`(config/preprocessor도 필요). `m2a/percept/models.py`는 이 경로를 하드코딩하며 ~/.cache/huggingface를 검색하지 않는다. 메인에게 준비 요청 전달. 소유 밖 코드 수정/설치 없음.
- 캐시 준비 후 기존 수집 유닛을 중지하지 않고 `systemd-run --user --unit=m2a-f5-gallery-smoke-v2 -p MemoryMax=3G -p CPUQuota=100% bash /home/user/work/rp_m2a_f5/m2a/notes/wsf_gallery_smoke.sh` 실행. 스모크는 락 내에서 격리된 합성1crop 빌더를 검사하며 production 갤러리는 200 train으로 별도 생성한다.
- 검증 후 최종 상태: `test_f_lab.py`13 passed, compileall/diff --check 성공. 수집 PID2603 유지, 강제 stop/restart 미실행. 미완료 6번(갤러리 전체 로드/빌드)은 캐시 준비에 막혔음을 명시한다.
### 캐시 준비 후 스모크 재시도 (11:03:17 KST)
부모가 DINOv2 고정revision 캐시를 준비했다고 통보했고 `m2a-f5-gallery-smoke-v2.service`로 같은 스모크를 재실행했다. 11:03:48 현재 기존 수집의 measure 락 대기 중이며, 모델 로드/빌드 성공으로 아직 보고하지 않는다. 자식10분 제한 이후에도 스모크 유닛은 지속된다. 부모는 `journalctl --user -u m2a-f5-gallery-smoke-v2 -n 40 --no-pager` 및 `~/m2a_data/f5/gallery_smoke_result.json`을 확인해 최종 결과를 보완한다. 캐시 누락 자체는 준비 통보로 해소됐으나 실제 CUDA 갤러리 빌드 판정은 재시도 결과에 따른다.
### 캐시 285초 timeout 수정 (2026-12-01 12시)
- 부모가 확인한 v2 실패: cache 로그 `cache_1796095359419737448.log`, 350/400ep·27982/31899프레임 뒤 exit124. 최종 캐시를 공개하지 않은 것은 정상이나, 매번 전체를 재시도하면 같은 지점에서 멈추는 운영 결함이었다.
- `frame_cache.py`를 **영속 staging + 에피소드 청크 재개**로 변경. `.frame_cache.building/progress.json`에 source signature/선택/예상프레임/완료ep/프레임과 청크별 배열 sampled SHA256 저장. 각25ep(임의 지정:최대5분 락 내 충분한 진행분을 남기기 위한 운영 단위), budget 경계, 마지막ep에서 flush→progress.tmp fsync→atomic replace. 중간 .tmp나 미완료 청크를 완료 처리하지 않는다.
- 다음 실행은 완료 청크의 shape/dtype, 샘플 SHA, index 경계를 재검증하고 해당 wrist/mask/state/action을 재사용. 기존 순차 Parquet/영상 reader는 prefix를 다시 읽어 cursor만 재정렬하므로 영상 seek의 프레임 정합 문제를 새로 만들지 않는다. prefix의 영상/마스크를 다시 캐시에 쓰지 않는 회귀 테스트 추가.
- 각 실행 budget220초(임의 지정,검증·저장·종료를 포함한285초 한도에 여유 제공) 후 CacheIncomplete/exit75. 드라이버는75만 재시도하며 매번 measure 락을 해제·재획득한다. 다른 실패는 숨기지 않는다. 락 밖 I/O 예외는 사용하지 않았다. 기존 최종 캐시 형식/version1과 학습 mmap API는 유지한다.
- 테스트 `m2a_lerobot`에서 `test_f_frame_cache.py + test_f_lab.py` **16 passed(4.05초)**. 중단/재개/완료prefix재사용/최종atomic publish/partial손상검출/원본signature변경거부 포함. compileall·git diff --check 통과. 첫10초 도구 제한 테스트는 중단됐고, 이후 락을 사용한 충분한 시간의 실행으로 다시 확인했다.
- 이전 v2의350ep 임시 결과는 검증 manifest가 없어 재사용으로 주장하지 않는다. 새 영속 캐시로 재생성한다. 과거 임시 디렉터리를 임의 일괄 삭제하지 않았다.
- 12:35:50 `m2a-f5-v3.service`를 all로 시작. MemoryMax6G/CPUQuota300%, M2A_F5_UNIT 지정, PATH/LD_LIBRARY_PATH에 /usr/lib/wsl/lib 명시. 같은 유닛이 학습 전7G로 전환한다. 기존 수집/게이트/변환은 재검증·재사용한다. 갤러리는 학습과 독립이므로 all의 순서를 cache→SmolVLA→ACT→gallery_data/gallery→dev로 바꿔, 아직 없는 RGB-D200개 생성 때문에 학습 진입이 지연되지 않게 했다. 모델/데이터/평가 정의 변경 없음.
```bash
journalctl --user -u m2a-f5-v3 -n 40 --no-pager
systemctl --user status m2a-f5-v3 --no-pager
# 유닛이 없을 때 재개:
systemd-run --user --unit=m2a-f5-v3 -p MemoryMax=6G -p CPUQuota=300% \
 -p WorkingDirectory=/home/user/work/rp_m2a_f5 \
 --setenv=M2A_F5_UNIT=m2a-f5-v3.service \
 --setenv=PATH=/usr/lib/wsl/lib:/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin \
 --setenv=LD_LIBRARY_PATH=/usr/lib/wsl/lib \
 bash /home/user/work/rp_m2a_f5/m2a/data/pipeline_lab.sh all
```
학습 진입 및 캐시 최종 수치는 실제 로그 확인 후 아래에 갱신한다. 커밋 없음.
### v3 실측 확인 (12:41 KST)
- 첫 캐시 worker `cache_1796096176167445010.log`:293/400ep·23441프레임에서 budget checkpoint, exit75. 다음 `cache_1796096378206025087.log`에서 **resuming verified cache:293/400 episodes,23441 frames** 확인 후 나머지107개 완료, exit0.
- **12:40:27 `### STAGE DONE cache`**. 최종 `~/m2a_data/f5/frame_cache/manifest.json`:400에피소드/31899프레임/version1, source b9b00e9de54c20f2f46d9174bc860a0ae73bc6e76c0a372fa1617b39bb522be7. 검증 통과 후 최종 경로로 atomic publish. 집PC31903과4프레임 차이는 관측 사실이며 원인/성능 인과효과를 주장하지 않음.
- 12:41:19 `m2a-f5-v3.service` active, MemoryMax7516192768B(7GiB) 전환, SmolVLA worker PID69969 및 rp_gpu.lock 보유 확인. 실제 약4.6GiB 메모리로 모델 초기화/학습 단계에 진입했다. 로그 `~/m2a_data/f5/logs/train_smolvla_1796096427598979688.log`, b1/chunk50/1200step/fp32. 이 확인 시점에는 최적화 step 완료나 학습 성능을 주장하지 않는다.
- 에피소드마다 전체5개 mmap flush하던 비용을 청크 경계로 모았으며 shared file-backed dirty page는 최종 checkpoint flush 전에 완료 처리하지 않는다. 두번째 worker가 수정분을 읽었고, 최종 수정본 회귀테스트 **16 passed(4.13초)**. compileall/diff --check 재확인. 부모에게 캐시 완료/학습 진입을 알렸다. 유닛은 종료하지 않고 후속 단계까지 지속.
12:42:17 추가 확인: 위 SmolVLA 로그에 실제 optimizer step **117**까지 완료(실행 elapsed108.26초), GPU 학습 진행을 확인했다. 전체1200step 완료나 평가 성능이 아닌 진입/진행 검증이다.

### 면접 설명
1. 저장소 밖 재현 드라이버를 코드화하고 데이터·게이트·모델 단계의 설정과 커밋을 남겼습니다.
2. 독립 개루프 재생을 통과하기 전에 학습하지 못하게 하고 메모리·락 사용을 격리했습니다.
3. 현재 재수집 진행 단계이므로 아직 없는 학습·평가 결과로 성능 개선을 주장하지 않습니다.
## 8라운드(집 PC, 2026-12-01) - F5 "loss는 내려갔는데 dev 0%" 원인 분석
- 조건: 집 PC(WSL Ubuntu-24.04, RX 7600 ROCm, fp32), 데이터는 집 PC F4 절대 EE 400 에피소드/31,903 프레임(`~/m2a_data/f3/absolute`, F5와 같은 정의: 오른팔·P-gate·GT 투영 마스크·10Hz). 연구실 F5 체크포인트는 이 PC에 없어 **같은 설정으로 다시 학습**했다(ACT b4/chunk20/fp32, 사전학습 backbone 없음, lr 1e-5). 모든 성공률은 P-gate(GT 보조 weld 파지 근사) 시뮬레이션이다.
- 스크립트·원자료: `m2a/notes/wsf_r8/`(진단 스크립트, `results/*.json`), 체크포인트 `~/m2a_data/f6_home/act_{3500,30k}/`(git 밖). 학습 루프 `wsf_r8/train_home.sh`(240초 budget 재개, GPU 락).

### 배제한 원인 (파이프라인 버그 없음)
|가설|검사|결과|
|---|---|---|
|평가 관측 ≠ 학습 관측|t=0 실시간 관측 vs 기록 NPZ vs 학습 캐시 (`diag_obs.py`)|state 차이 0, 마스크 0/255·면적 동일, 손목 RGB 평균 픽셀차 1.5(렌더)·2.7(영상 압축)|
|평가 루프 결함|기록 행동을 `eval_f3.rollout`에 오라클로 주입|`replay_f3.replay`와 4부품 결과 동일(단, rollout 110틱이 에피소드 약 80틱보다 길어 끝 행동 반복 → 동등성 "증명"이 아닌 보조 증거, V 검증 지적)|
|행동-관측 오프바이원|기록 순서·`chunk_indices` 코드 대조(독립 검증자 GPT-5.6 Sol)|발견 안 됨|
|ACT VAE 잠재 누설(학습=사후 z, 추론=z=0)|같은 학습 입력에서 두 경로 L1 (`diag_latent.py`)|30k: 0.071 vs 0.079, 위치 9.8 vs 9.4 mm, KL 0.0004 → 누설 없음|
|영상 압축(학습) vs 원본 렌더(평가)|같은 프레임 두 이미지로 예측 (`diag_codec.py`)|원본 쪽 오차가 오히려 작음(30k: 13.0 vs 15.0 mm). 단 픽셀차 2.7에 예측 8.9 mm 이동 → 시각 특징 불안정|

### 학습량에 따른 변화 (같은 데이터·설정, step만 증가)
|step (에폭 추정)|loss 마지막10|첫5 행동 위치오차(학습 프레임)|정지 기준선|학습 장면 폐루프|dev 폐루프|
|---|---:|---:|---:|---:|---:|
|3,500 (0.44, F5와 동일)|1.28|20.2 mm|14.8 mm|0/12|0/8|
|7,912|0.39|15.5 mm|14.8 mm|1/12|0/8|
|15,514|0.17|14.3 mm|14.8 mm|0/12|1/8|
|23,038|0.09|11.8 mm|14.8 mm|1/12|0/8|
|30,000 (3.8)|0.084|11.3 mm|14.8 mm|2/12|4/8|
- 정지 기준선 = 현재 EE에 머무를 때 오차(정지 구간이 많아 유리한 기준이라 "과소적합 지표"로만 사용, 검증 지적). 에폭 = step×4/31,903.
- **dev 쌍체 40장면(부품별 dev_cases 앞 10개, F5 dev와 같은 장면의 앞 절반)**: IK 35/40 [Wilson .739,.945] vs ACT(30k) 15/40 [.242,.530]. 차이 −0.50, 쌍체 부트스트랩 95% [−0.65, −0.35](10000회, seed 41), IK만 성공 20 / ACT만 0. 부품별 ACT/IK: P03 8/10, 10/10; P04 1/10, 10/10; P05 4/10, 7/10; P06 2/10, 8/10. ACT 실패 GRASP_SLIP 18, LIFT_SHORT 3, WRONG_OBJECT 2, TIMEOUT 2; 평균 최대 상승 43 mm(3.5k 때 0 mm). 원자료 `results/dev40_act30k.json`, `results/pair40_ik_act30k.json`.
- 시각 의존(30k, `diag_vision.py`): 손목 RGB를 지우면 예측 25.6 mm 이동(오차 29.6 mm), 다른 장면 RGB+마스크로 바꾸면 16.6 mm, **마스크만 지우면 2.9 mm** → 대상 지정 마스크를 거의 쓰지 않는다. 현재 EE +10 mm 교란에 9.3 mm 이동(상태 의존 큼).

### 결론
1. F5 dev 0/80의 주원인은 **학습량 부족**이다(3,500 step × batch 4 = 데이터 0.44회). 파이프라인 버그 후보 5개는 위 검사에서 발견되지 않았다. 같은 설정에서 step만 30k로 늘리자 dev 0 → 15/40이 됐다.
2. 그래도 IK보다 유의하게 낮다(쌍체 차 −0.50). d_eval2 15.3 G2 규칙("dev 성공률이 IK보다 현저히 낮으면 음성 결과로 보고, 학습 정책 구성은 test에서 제외 가능")에 따라 **봉인 test 구성 4(학습 정책/O3)는 제외**하고, 학습 정책은 dev L0 결과로 보고한다(M-min 요건 "ACT grasp_lift 학습 + dev L0 평가" 충족).
3. 한계: 단일 학습 seed, dev n=40(부품당 10), 집 PC 데이터로 재학습(연구실 F5 데이터·체크포인트와 별개), SmolVLA는 재학습하지 않음(1,200 step 결과 그대로 0/80). 마스크 무시는 언어/마스크 대상 지정 비교(F5 프로브)를 여전히 무정보로 만든다.
4. 다음 후보(미실행): 더 긴 학습·큰 batch, ImageNet 사전학습 ResNet18(ACT 원 설정), 마스크 의존 유도(입력 결합 방식 변경), SmolVLA 장기 학습.

### 면접 설명
- "loss는 내려가는데 성공 0%"를 관측·평가 루프·라벨 정렬·VAE 잠재·영상 압축 순서로 하나씩 배제하고, 남은 가설(학습량)을 step만 바꾼 학습 곡선으로 확인했다.
- 오라클 재생과 오프라인 행동 오차로 "평가기가 맞는지"와 "정책이 맞는지"를 분리했다.
- 개선 후에도 IK와 쌍체 비교해 열세를 수치로 남기고, 사전 등록 규칙대로 test 구성에서 제외했다.
### 60k step 추가 (2026-12-01 21:45, 사용자 승인)
- 30k 체크포인트에서 이어 60,000 step(에폭 추정 7.5), 마지막10 loss 0.059. 스냅샷 45,699·60,000.
- 학습 프레임 첫5 위치오차 7.1 mm(정지 기준선 14.8), 학습 장면 폐루프 5/12.
- **dev 쌍체 40장면(30k와 같은 장면)**: IK 35/40 vs ACT 19/40 [Wilson .329,.625]. 차이 −0.40, 쌍체 부트스트랩 95% [−0.55, −0.225], IK만 17 / ACT만 1. 부품별 ACT/IK: P03 9/10, P04 2/10, P05 3/10, P06 5/10. ACT 실패 LIFT_SHORT 12, GRASP_SLIP 5, TIMEOUT 4; 평균 최대 상승 50 mm.
- 시각 진단: 마스크만 지우면 예측 11.0 mm 이동(30k 2.9 mm) → 학습이 길어지며 마스크 의존이 생기기 시작. RGB 제거 20.7 mm, 다른 장면 시각 21.4 mm, EE +10 mm 교란 9.2 mm.
- 결론 갱신: 학습량을 늘릴수록 개선이 이어지지만 IK와의 차이는 여전히 유의하다. G2 제외 판단은 그대로(봉인 test는 이미 실행됨). 원자료 `wsf_r8/results/{dev40,pair40_ik,vision}_act60k.json`.
### 120k step 추가 (2026-12-02 18:20)
- 60k에서 이어 120,000 step(에폭 추정 15), 마지막10 loss 0.038. 학습 프레임 첫5 위치오차 6.4 mm, 학습 장면 폐루프 8/12.
- **dev 쌍체 40장면**: IK 35/40 vs ACT 21/40 [Wilson .375,.671], 차 −0.35 [−0.50, −0.20], IK만 15 / ACT만 1. 부품별 ACT/IK: P03 7/10, P04 4/10, P05 4/10, P06 6/10. 실패 LIFT_SHORT 9, GRASP_SLIP 7, IK_FAIL 2, WRONG_OBJECT 1.
- 마스크만 지우면 예측 19.6 mm 이동(30k 2.9 → 60k 11.0 → 120k 19.6): 학습이 길어질수록 대상 지정 마스크 의존이 커짐.
- 학습 곡선(dev /40): 30k 15 → 60k 19 → 120k 21로 포화 추세. 추가 학습은 중단. 원자료 `wsf_r8/results/{dev40,pair40_ik,vision}_act_120k.json`.