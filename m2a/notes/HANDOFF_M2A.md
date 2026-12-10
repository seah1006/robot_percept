# M2A 구현 인계 문서 (최신: 2026-11-28 01:00 KST, 집 PC)

기획: github seah1006/m2a-vla-proposal (발표 PDF/PPT, d_arch2 v2.1, d_eval2 v5). 구현: 이 저장소 `m2a/`, 브랜치 **m2a/main**.
마감 2026-12-18(임의 지정, 학기말) → 12주 계획을 M-min 축소판으로 압축(계약 `m2a/CONTRACT.md` 0절).

## 1. 지금 상태 (main 399093e 이후)
모든 성공률은 시뮬레이션, P-gate(GT 보조 weld 파지 근사) 조건.
| 층 | 모듈 | 핵심 수치 |
|---|---|---|
| 장면 S0 / 판정 J | `m2a/scene` | dev 200·L2 1,000 생성 실패 0 (V-C 조건부 PASS) |
| 계획 L2 / 파서 L1a | `m2a/plan` | pyperplan 2.1, B+C 연동 dev 200/200 verify (V-B 조건부 PASS) |
| G1 조작·스킬 | `m2a/sim` | 공식 게이트 P01 17·P02 17·P03 20·P04 19·P05 20·P06 20 (/20). skill_bench 1사이클 주변0 120/192, 주변3 98/192 (A5). A6 실험 스킬은 회귀로 미병합(브랜치 stash) |
| 디스패처·러너 | `m2a/run` | O0 A5판: L0 B1 15/20, B1c 15/20; 교란 L0 B1 7/20 vs B4 11/20; L1/L2 dev 60 B0 4, B1 2, B4 3, B4r 3 (/60). 병목 = 스킬(GRASP_SLIP·IK_FAIL). 결과 `m2a/notes/wse_runs/` |
| 인식 V1~V4 / O3 | `m2a/percept` | 새 head 카메라: 재현 전체 84.4%, 정밀 94.5%, Top-1 73.2%, P01/P02 43.9%, 위치 p50 0.6mm (V-G PASS는 옛 카메라 기준) |
| 학습 정책 | `m2a/data` | 2라운드 ACT(델타 행동) dev IK 8/37 vs ACT 1/37 (V-F 조건부 PASS). 3라운드: 행동을 **절대 EE 목표**로 바꿈(델타 재생 0/4 → 절대 재생 게이트 P03 10, P04 10, P05 9, P06 10 /10), 시연 400개 LeRobot v3 변환 완료. SmolVLA/ACT 학습·평가는 F4 진행 중 |
| LeRobot ROCm | `m2a/learn` | ACT b4 1GiB, SmolVLA b1 3.3GiB (합성) |
| 데모·뷰어 | `m2a/viz` | 데모 3종 mp4(`~/m2a_data/demo/`), 정적 HTML 로그 뷰어 |

## 2. 다음 할 일
1. F4: 학습 데이터 memmap화 → SmolVLA·ACT 학습 → dev 쌍체 평가(IK vs ACT vs SmolVLA, 언어 대상 지정).
2. E4: O3 dev 60 {B1,B1c,B4}·재관측 ablation·O0 vs O3 병목 분해 표(`m2a/notes/wse_tables/e4_a6final.md`).
3. 스킬 층 추가 개선 여부 결정(현재 병목). 놓은 뒤 P04 쓰러짐, 미부착 SLIP.
4. 봉인 test(seed 90000~90099) 해시 고정 → 코드 동결 → test 1회(사전등록 구성).
5. 보고서·발표: 기획서 대비 결과, 한계(P-gate 근사, 시뮬 전용, 무질감 렌더).
6. SAM 3.1: HF 계정(Seah1006) 승인됨, WSL HF 토큰 필요(사용자 결정 대기).

## 3. 환경 (집 PC: WSL Ubuntu-24.04, RX 7600 8GB, 12코어, WSL RAM 15GB)
- 시뮬·계획·인식(CPU): `conda activate robot_percept` + `source sim_test/gl_env.sh`.
- GPU 모델: `robot_percept_rocm` / 학습: `m2a_lerobot`. 둘 다 `HSA_ENABLE_DXG_DETECTION=1`, `LD_LIBRARY_PATH=$CONDA_PREFIX/lib`, 학습은 `M2A_TORCHVISION_PYTHON_ONLY=1`.
- NVIDIA PC: `bash tools/m2a/install_cuda.sh`로 같은 이름의 3개 환경을 CUDA torch로 생성(`m2a/env/README.md`). AMD 전용 환경변수는 불필요.
- 데이터·체크포인트 `~/m2a_data/`(git 밖), 실행 로그 `runs/`(gitignore, 요약은 `m2a/notes/wse_runs/`).
- `m2a/data/`는 루트 .gitignore `data/`에 걸리므로 커밋 시 `git add -f`.
- **운영 교훈(2026-11-28)**: (1) 메모리 15GB를 넘으면 OOM으로 Ubuntu 배포판 전체가 재시작되고 모든 백그라운드 작업이 죽는다(F3 학습이 영상 전체를 RAM에 올려 발생). 긴 작업은 `systemd-run --user --unit=<이름> -p MemoryMax=<N>G ...`로 띄워 OOM이 그 유닛에만 머물게 한다. (2) 서브에이전트가 nohup/yield로 띄운 프로세스는 그 에이전트 세션이 끝나거나 배포판이 재시작되면 죽을 수 있다 → systemd 유닛 사용. (3) 평가 배치는 작업 트리 병합과 섞이지 않게 고정 커밋 worktree(`~/work/rp_m2a_eval`)에서 돌린다.

## 4. 작업 방식
메인 에이전트가 계약·병합·검증 판정, 구현자(Codex GPT 또는 Claude)는 worktree `~/work/rp_m2a_<ws>`에서 소유 경로만 수정·커밋 금지, 검증자는 다른 모델로 독립 재현(기본 NEEDS WORK). 보고서: `m2a/notes/ws<a..h>_report.md`.

---

# 연구실 PC 세션 인계 (2026-12-01 14:30 KST, 메인 에이전트)

명세 `m2a/notes/TASK_R7_lab.md`. 브랜치: `m2a/ws-a-7`(스킬 7라운드), `m2a/ws-f-5`(데이터 재생성·CUDA 학습·dev). **둘 다 미병합**(검증 결과 아래).

## 환경 (연구실 PC: RTX 2080 SUPER 8GB CUDA, 8코어, RAM 15GB, 사용자 `/home/user`)
- conda: `~/anaconda3`, `~/miniforge3/envs/{robot_percept,robot_percept_rocm,m2a_lerobot}` → anaconda3 심볼릭 링크. GPU 두 환경 torch 2.14.0+cu130 CUDA 확인. 기존 `robot_percept`에는 pyperplan 등 6개만 추가.
- systemd 유닛에서 CUDA: `PATH/LD_LIBRARY_PATH`에 `/usr/lib/wsl/lib` 필요.
- **WSL 디스크를 D:\WSL\Ubuntu-24.04로 이동**(C: 용량 0으로 I/O 오류 발생했었음).
- **WSL 유지**: Windows 예약 작업 `m2a_wsl_keepalive`(wsl sleep infinity). 없으면 유휴 시 사용자 systemd 매니저가 exit해 유닛 전부 중단됨(11:16 사례).
- 모델 캐시: `~/.cache/huggingface/hub`(smolvla_base rev 5e8d12a6, SmolVLM2-500M), `~/m2a_data/models/hf/hub`(dinov2-small rev ed25f3a3). SAM 3.1/SAM 3 HF 접근 승인 확인(Seah1006), WSL 토큰 등록은 사용자 미완.
- 이 PC `pytest tests/m2a`: main 192 passed / A7 224 passed / F5 테스트 16 passed.

## F5 결과 (원자료 `~/m2a_data/f5/`, 요약 `m2a/notes/wsf_r7_results/`, 검증 `wsf_r7_verify_dev.md`)
- 재생성: P03~P06 각 100(총 400 에피소드, 31,899 프레임, 집 31,903), 재생 게이트 P03 10, P04 9, P05 10, P06 10 /10. 드라이버 `m2a/data/pipeline_lab.{py,sh}`(재개·무결성·출처·청크 캐시).
- 학습(CUDA fp32): SmolVLA b1/chunk50/1200 step, step 0.297s, VRAM 3.48GB, loss .374→.088. ACT b4/chunk20/3500, step 0.100s, VRAM 1.02GB, loss 59.5→1.22.
- **dev 쌍체(80장면, P-gate)**: IK 64/80, **ACT 0/80, SmolVLA 0/80**. 프로브 36/36 무파지 → 언어 vs 마스크 판단 불가. 지연 ACT p50 28.5ms, SmolVLA p50 621ms. **loss는 내려갔는데 성공 0 → 학습-평가 불일치 의심(행동 정규화·좌표계·관측 키/전처리·청크 실행 방식). 다음 1순위 디버깅.**
- V-F5b 판정 조건부 PASS(집계 무결성 PASS, 정책 성능 0). 출처: 작업트리 dirty 단계 존재(지금 커밋으로 해소).

## A7 결과 (`wsa_report.md` 7라운드)
- 연구실 기준선 119/192(주변0), 100/192(주변3) (집 120/98). 보류 시드 384 해시 사전등록, **미개봉**.
- 후보(전부 opt-in, 기본 동작 불변): continuous_lift 119→111 미채택, short_hold·lower_carry 탈락, supported_upright 단독 미채택, vertical_upright 결합 119→125 / 100→99 미채택, carry_bridge 선별 주변3 18→20/37(전수 미실행).
- 결론: 스킬 병목은 운반 중 트레이 벽 손가락 충돌, P04 놓기 후 쓰러짐, 들기 SLIP이 섞여 있어 단일 후보로 140/115 미달.

## 다음 할 일 (우선순위)
1. F5 학습-평가 불일치 디버깅: 학습 데이터 에피소드 하나를 정책에 넣어 오프라인 행동 오차 확인 → 평가 루프의 관측·정규화·청크 적용을 학습 경로와 대조(`m2a/data/eval_f3.py`, `act_executor.py`, `train_act.py`).
2. A7: carry_bridge 전수 → 통과 시 결합, 아니면 스킬 현 상태 동결 결정.
3. 봉인 test 해시 고정·보고서(마감 12/18).

---

# 집 PC 세션 인계 (2026-12-01 20:30 KST, 메인 에이전트)

## 한 일 (모두 m2a/main에 병합·push)
- **A7 마감**: 집 PC 같은 PC 쌍으로 carry_bridge 튜닝 전수 주변0 120→122, 주변3 98→104(회귀 0). 게이트 140/115 미달 → 사용자 결정으로 **미채택·기본 스킬 동결(R7 동결판)**, 보류셋 미개봉. `wsa_report.md` 8라운드.
- **F5 원인 확정**: dev 0%는 학습량 부족(3,500 step×b4 = 0.44 에폭). 파이프라인 버그 5종(관측·평가 루프·오프바이원·VAE 잠재·영상 압축) 배제. 같은 설정 30k step에서 ACT dev 15/40 vs IK 35/40(쌍체 −0.50 [−0.65,−0.35]). 마스크는 거의 무시(지우면 예측 2.9 mm 변화). `wsf_report.md` 8라운드, 스크립트 `m2a/notes/wsf_r8/`. 연구실 F5의 dirty 의존 테스트 수정.
- **봉인 test 1회 실행 완료**: 실행 모드 `m2a/run/seal.py`·`batch --final-test`(E5), 봉인 `wse_test_seal.json`, 결과 `wse_test_report.md`. 성공 B0 3, B1 2, B1c 1, B4 0, B1/O0 1 (/100). 병목 = 스킬(GRASP_SLIP·IK_FAIL), O0≈O3, B4 진행도 −0.076(유의). 학습 정책은 G2로 test 제외. **test는 다시 돌릴 수 없다**(marker 커밋됨).
- 집 PC 운영: WSL 유휴 종료로 systemd 유닛이 두 번 죽음 → Windows 예약 작업 `m2a_wsl_keepalive`(트리거 없음, 수동 시작)로 유지. 작업 끝나면 `Unregister-ScheduledTask m2a_wsl_keepalive`.

## 완료(20:30 이후)
- ACT 60k: dev 쌍체 40장면 ACT 19/40 vs IK 35/40(−0.40 [−0.55,−0.225]), 마스크 의존 생기기 시작(11.0 mm). `wsf_report.md` 60k 절.
- 최종 보고서 `m2a/notes/REPORT.md`(저장소 마크다운, 사용자 선택).

## 다음 할 일 (**발표 12/14**, 사용자 확인 12-01; 문서의 12/18은 임의 지정이었음)
1. 발표 자료(12/14): `REPORT.md`를 바탕으로. 형식 미정.
2. 보고서 미흡 항목: 언어 지시 변형별 계획 정답률 표, 팔 배정 전략 비교, 실사 트랙(미수행으로 보고).
3. (선택, dev 전용) 스킬 GRASP_SLIP 개선, SmolVLA 장기 학습, ACT 사전학습 backbone·마스크 의존 유도.
---

# R11 시연 대비 (2026-12-11 새벽, 집 PC, 메인 에이전트)

명세 `TASK_R11.md`(계획 초안 `PLAN_R11_draft.md`를 GPT-6.2 Sol이 검수, APPROVE WITH CHANGES). A10·A11·E6·F9 연구는 **시연 이후로 보류**.

## 한 일 (m2a/main, 태그 `m2a-demo-rc1`)
- H3-lite(데모): 기본 seed **10016**·"1단계만"·R9/B1/O0, 한국어 판정·실패 코드, 판정 표에 지시 요청/기대(재고 기준)/실제 + 부족 보고 안내, `/api/compare` 지시 비교(0.1초), 프레임 기록(`frames/seq`, `events.jsonl`, `result.json`), `/health`, `tools/m2a/demo_{start,stop,check}.sh`. 점검: 10016 첫 프레임 약 3초·완료 22~27초 성공(10011 약 24초, 10013 약 11초).
- I1-lite: `m2a/README.md`, `tools/m2a/m2a.sh`(test·demo·demo-stop·check·eval-dev).
- 독립 검증(Claude Sonnet, PASS WITH FIXES) 반영: README 조건 표기, 점검 90초 하드 타임아웃, 중지 시 워커 정리(+pipefail 버그 수정), 테스트 대기 monotonic.
- REPORT.md 갱신(R9·언어/팔·SAM 3·ACT 120k, 평가와 시연 분리).
- 시연 절차서 `DEMO_RUNBOOK.md`. 발표 PPT(13장, 시연 영상 52초 포함)와 영상은 Aside 세션 산출물(git 밖).
- 테스트 306 passed, 2 skipped.

## 남은 일
- **시연 방식 확정(2026-12-11 사용자 결정): 녹화 영상 시연.** 라이브 실행 안 함. 절차는 `DEMO_RUNBOOK.md`.
- 발표 PC에서 PPT 5번 슬라이드 영상 재생 확인(PowerPoint, 안 되면 MP4 직접 재생).
- 발표 리허설, 최종 태그 `m2a-presentation-v1`.