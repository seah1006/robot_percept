# 연구실 PC 라운드 7 작업 명세 (2026-12-01, 메인 에이전트)

인계: `m2a/notes/HANDOFF_M2A.md`, 계약 `m2a/CONTRACT.md`. 이 PC = **연구실 PC: RTX 2080 SUPER 8GB(CUDA, Turing, bf16 없음), 8코어, WSL RAM 15GB**, 사용자 홈 `/home/user`(집 PC는 `/home/my`).
이 PC에서 `pytest tests/m2a` = 192 passed, 2 skipped (dcfbc07, robot_percept env, 메인 확인).

## 공통 규칙
- 각자 worktree에서만 작업: A7 = `/home/user/work/rp_m2a_a7` (브랜치 `m2a/ws-a-7`), F5 = `/home/user/work/rp_m2a_f5` (브랜치 `m2a/ws-f-5`). 둘 다 `dcfbc07`에서 시작. 다른 worktree는 읽기만.
- 파일 편집: Windows 경로 `\\wsl.localhost\Ubuntu-24.04\home\user\work\rp_m2a_<ws>\...`. 실행: PowerShell에서 `wsl -d Ubuntu-24.04 -- bash <스크립트파일>` (인용 문제 회피, 스크립트는 worktree 안 `m2a/notes/` 또는 `/home/user/m2a_tmp/`에. `/tmp`는 WSL 재시작 시 사라짐).
- Python: sim/계획/CPU 인식 `~/anaconda3/envs/robot_percept/bin/python` (= `~/miniforge3/envs/robot_percept`, 심볼릭 링크). GPU 모델 `~/miniforge3/envs/robot_percept_rocm`(내용은 CUDA), 학습 `~/miniforge3/envs/m2a_lerobot` (설치 진행 중; 메인이 완료 알림). MuJoCo 렌더는 `source sim_test/gl_env.sh`.
- **긴 작업(수 분 이상)은 systemd 유닛으로**: `systemd-run --user --unit=m2a-<ws>-<이름> -p MemoryMax=<N>G ...`. 메모리 예산: A7 ≤ 5G, F5 수집 ≤ 6G, F5 학습 ≤ 7G 동시 합계 15G 넘지 말 것. nohup/백그라운드 셸 금지(세션 끝나면 죽음).
- 성능 수치·전체 pytest·수 초 이상 CPU 배치: `flock -w 900 /tmp/rp_measure.lock`, GPU는 measure→`/tmp/rp_gpu.lock` 이중 락, 한 번 보유 5분 이내(긴 학습은 GPU 락만 잡되 학습 유닛 하나만 GPU 사용 — F5 전용).
- 소유 경로 밖 수정 금지, 커밋·push 금지(메인이 검증 후 병합), 설치 금지(메인 담당). 데이터·체크포인트는 `~/m2a_data/`(git 밖), 실행 로그 `runs/`(gitignore).
- 정직성: P-gate는 GT 보조 weld 근사라고 표기. 수치 지어내기 금지. 근거 없는 상수는 "(임의 지정)" 표기(기존 관례).
- 보고서: 기존 `m2a/notes/ws<a|f>_report.md`에 "7라운드(연구실 PC)" 절 추가. 끝에 "면접 설명" 3줄(기존 관례).
- 사용 한도에 걸리면 그 시점 상태·재개 명령을 보고서에 남기고 보고.

## TASK A7: 스킬 층 7라운드 (병목 개선) — 소유: `m2a/sim/`, `tests/m2a/test_a_round7.py`, `m2a/notes/wsa_*`
배경: 인계 문서 1·2절, `wsa_report.md` 6라운드. 현재 병목 = `grasp_lift/GRASP_SLIP`(들기 중 접촉 소실로 weld 해제), `IK_FAIL`, 놓은 뒤 P04/P06 쓰러짐. 6라운드 안정화 후보는 회귀로 미병합(같은 실수 금지).
1. **기준선 재현**: 이 PC에서 `skill_bench`를 R5 최종과 같은 시드·설정으로 돌려 120/192(주변0), 98/192(주변3)이 재현되는지 먼저 확인(다르면 원인 기록 후 이 PC 수치를 기준선으로).
2. **과적합 방지**: 기존 고정 시드 = 튜닝셋. 확인용 **보류 시드 세트**를 새로 정의(같은 생성 규칙, 겹치지 않는 시드, 부품×주변 조건 동일 구성)하고, 시작 전에 시드 목록 해시를 보고서에 기록. 최종 채택은 보류셋에서도 개선·비회귀일 때만.
3. 목표: 튜닝셋 주변0 ≥ 140/192, 주변3 ≥ 115/192 [가설], **부품별 회귀 허용 1 이하**, 보류셋 합계 비회귀. 우선순위: (a) GRASP_SLIP(들기 중 접촉 소실: 들기 속도·가속, 들기 전 닫힘 정착, 손목 자세·접근 높이, 저점 손-테이블 간섭) (b) IK_FAIL(접근 후보·자세) (c) P04/P06 놓기 후 쓰러짐(6라운드 교훈: 저점 간섭이 공중 릴리스로 이어짐).
4. 금지: `GATE_RULES`·`attach()`·해제 조건·판정 기준 변경(성공률을 판정 완화로 올리지 말 것). P-phys/P-oracle 동작 변경 금지. 기존 API 호환 유지(`SkillRunner.run(...)` 시그니처 등).
5. 산출: 변경 전후 동일 시드 표(부품×조건, 고장 코드), 보류셋 표, `tests/m2a/test_a_round7.py`, `pytest tests/m2a -q` 전체 통과, 원자료 `m2a/notes/wsa_gate_raw/bench_r7_*`.

## TASK F5: 연구실 PC 데이터 재생성 + CUDA 학습 + dev 쌍체 평가 — 소유: `m2a/data/`, `m2a/learn/`, `tests/m2a/test_f_*.py`, `m2a/notes/wsf_*`
배경: `wsf_report.md` 3라운드(절대 EE)·F4. 집 PC의 `~/m2a_data`는 이 PC에 없다(git 밖). 사용자 결정: **이 PC에서 다시 생성**.
1. **재현 드라이버를 git 안에**: 집에서는 드라이버(`resume_pipeline*.sh`)가 `~/m2a_data`에만 있었다. `m2a/data/pipeline_lab.sh`(또는 .py)로 저장소 안에 만들고, 단계별 재개 가능하게(수집 → 개루프 재생 게이트 → LeRobot v3 변환 → frame_cache → 학습 → dev 평가). 각 단계 산출물에 커밋 해시·설정 기록.
2. **수집**: 3라운드와 같은 정의로 P03·P04·P05·P06 각 100 에피소드(절대 EE 목표, 오른팔, P-gate, GT 투영 마스크, 10Hz). 시드 규칙은 3라운드와 동일하게(train 구간). 수집은 고정 커밋 worktree(현재 `dcfbc07` = 네 worktree, sim/ 수정 금지)에서. 재생 게이트(부품별 10회 개루프) 통과 전 학습 금지. 집 PC 수치(저장/시도, 31903 프레임 등)와 비교표.
3. **인식 갤러리**: O3에 필요한 `~/m2a_data/percept_v2/train_dinov2_gallery.npz`를 기존 생성 코드로 재생성(코드 위치는 `wsg_report.md` 참고, m2a/percept 코드는 수정하지 말고 실행만). GPU 사용 시 GPU 락.
4. **학습(CUDA, 2080 SUPER)**: F4 설정 기준(SmolVLA batch 1 / chunk 50 / 1200 step, 비전 인코더 동결·expert만; ACT batch 4 / chunk 20 / 3500 step). Turing은 bf16 없음 → fp32 기본(fp16 autocast는 선택 실험, 결과 분리). VRAM·step 시간·RSS 기록. 가능하면 step 수를 늘린 판(임의 지정 아님: 근거 기록)도 별도.
5. **dev 쌍체 평가**: 계획대로 IK vs ACT vs SmolVLA(같은 장면 쌍체), Wilson 95%, 쌍체 부트스트랩 차이, 언어 대상 지정(SmolVLA) vs 마스크 대상 지정 분석, 추론 지연. 결과 `~/m2a_data/f5/dev/` + 요약을 보고서에(원자료 경로 포함).
6. A7이 스킬을 바꾸는 중이다. **F5는 dcfbc07 스킬로 고정**(데이터·IK 기준선 일관성). A7 병합 후 재평가 여부는 메인이 결정.
