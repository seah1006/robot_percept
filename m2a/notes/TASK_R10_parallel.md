# R10 병렬 작업 명세 (2026-12-02 18:40, 메인 에이전트) — Codex 한도로 대기 중

모두 base `ddbf822`(m2a/main)에서 만든 worktree가 집 PC에 준비돼 있다(변경 0). Codex 리셋 후 같은 명세로 재시작. 공통 규칙: 커밋·push·설치·systemd 변경·`pkill -f` 금지, 벤치는 `flock -w 900 /tmp/rp_measure.lock` 아래 ≤290초, dev/튜닝 데이터만(보류셋·test 시드 금지), GATE_RULES·attach/release·grace·판정·effort 불변, 새 동작은 opt-in, 임의 상수 "(임의 지정)", 한도 도달 시 `m2a/notes/<task>_status.md`에 재개 방법.

|작업|worktree / 브랜치|소유 경로|목표|판정 기준(사전 등록)|
|---|---|---|---|---|
|A10 놓기 충돌|`~/work/rp_m2a_a10` / `m2a/ws-a-10`|`skills.py` 운반·놓기 함수(끝에 `# --- A10 ---` 블록), skill_bench 변형 등록, batch.py `DEV_SKILL_VARIANTS` 1줄, `test_a_round10.py`, `wsa_r10_*`|R9 이후 1순위 실패 transport_place COLLISION(놓기 시도의 약 18%) 분해(경유점·충돌 링크·손 안 물체 자세) → R9 위 opt-in 후보 `r9_place_*`|튜닝 full에서 R9 대비 두 조건 합계 ≥ R9, 하나 이상 증가, 조건별 부품 회귀 ≥ −1|
|A11 닫힘 미끄러짐|`~/work/rp_m2a_a11` / `m2a/ws-a-11`|`skills.py` 접근·닫힘 함수(`# --- A11 ---`), 나머지 A10과 동일 형식, `test_a_round11.py`, `wsa_r11_*`|closure GRASP_SLIP(튜닝 13/22, 손끝 1개만 접촉, P05 비중 큼) 분해 → `r9_close_*`(예: 스킬 내 1회 재닫힘, 소형 부품 yaw 정렬)|A10과 같음|
|E6 재계획|`~/work/rp_m2a_e6` / `m2a/ws-e-6`|`m2a/run/*`(batch.py는 opt-in 플래그만), `test_e_round6.py`, `wse6_*`|B4가 진행도를 낮추는 원인(dev60 R9: B1 .327 vs B4 .200, PERCEPT_MISS 23) 분해 → opt-in `--replan-policy v2`(재관측 전 팔 정리, 가림 시 이전 믿음 유지 등)|dev 10000~10059 B4/O3·O0(R9) 쌍체: B1/O3 R9(.327) 이상 또는 기존 B4보다 유의하게 높음|
|F9 σ 실험|`~/work/rp_m2a_f9` / `m2a/ws-f-9`|`m2a/data/sigma_*.py` 또는 `m2a/notes/wsf9/`, `test_f_sigma.py`, `wsf9_*`|d_eval2 §17.3: 목표 위치 오차 σ∈{0,1,2,4} cm(임의 지정)에서 IK 개루프 / (가능하면) 폐루프 / ACT 120k(마스크 채널만 σ만큼 이동, 원본 영상 유지) 비교, dev 40장면|σ별 성공·Wilson·쌍체 차. ACT가 어느 σ에서도 못 이기면 "이득 없음"으로 보고|
|H3 데모|`~/work/rp_m2a_h3` / `m2a/ws-h-3`|`m2a/demo/**`, `test_h_demo*.py`, `wsh3_report.md` (포트 5093)|판정 표 한국어화, head 카메라 레이아웃, R9 기본, 첫 실행 예열; "인식 보기"(plateau 제안+라벨, SAM 3 버튼); "지시 비교"(두 지시의 목표·계획 나란히); start/stop 스크립트, /health|Flask 테스트 + 실제 스모크(O0/R9, O3-knn, SAM 3 1회, 비교 모드)|
|I1 엔지니어링|`~/work/rp_m2a_i1` / `m2a/ws-i-1`|`m2a/README.md`, `m2a/docs/`, `tools/m2a/m2a.sh`, `.github/workflows/m2a-ci.yml`, `test_i_repo.py`, `wsi1_report.md`|README(구조도 Mermaid, 결과 요약 링크, quickstart, 한계), 문서 3종, 한 줄 실행 스크립트, CPU 테스트 CI|README 링크 유효, 스크립트 --help, workflow YAML 파싱, 로컬 CI 선택 테스트 통과|

현재 R9 = `M2A_SKILL_VARIANT=hold_on_attach_d10_noP05`(튜닝 120→140·98→118, 보류셋 133→150·103→124, dev60 B1/O3 진행 .189→.327). 발표 12/14, 코드 동결 목표 12/10.