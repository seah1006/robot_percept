# robot_percept 새 Aside 세션 인계 프롬프트

관측 시각: 2026-11-16 14:01 KST. 이전 부모 세션: 1NIgF2z2BvfBSkOh.
아래는 작업 지시이자 인계 자료다. 내용을 읽고 이미 완료된 일을 재구현하지 말고, 실제 파일·프로세스 상태부터 확인해 이어서 진행하라. 한국어로 답하라.

## 1. 가장 최근 사용자 지시 (기존 계획보다 우선)
1. **교수님 요구는 Grounding DINO 1.5다.** 기존 에이전트가 이를 놓치고 `IDEA-Research/grounding-dino-tiny`(1.5 아님)를 구현·평가했다. 사용자가 이를 정정했다. **Tiny 유지 추천으로 요구사항을 바꾸지 말 것.** Tiny 실험은 비교 기준선으로 보존하되, 1.5 전환이 최우선이다.
2. **사용자가 직접 테스트할 수 있는 환경을 만들어 달라.** 아직 완료되지 않았다. 서버·브라우저·화면에서 실제로 검증하고 접속 URL 및 가능한 기능/미연결 기능을 알려야 한다.
3. Claude 토큰은 **오늘 14:10 리셋 예정**이라고 사용자가 알려줬다. 그때 작업 재개 지시. 현재 시각을 확인하고 14:10 이전에는 본작업을 시작하지 말라. 14:10 이후면 한도를 확인하고 이어가라. Codex는 별도로 한도가 걸려 있으며 리셋 시각은 모른다.
4. 사용자는 컨텍스트 용량 때문에 새 세션으로 옮긴다. 질문으로 다시 시작하지 말고 이 문서로 인계받아라.
5. 기존 부모의 14:10 재개 루틴 `EHDBJizkUkvN02Sv`는 **중복 실행 방지를 위해 paused**로 바꿨다. 새 세션이 작업 소유자다. 이전 부모를 자동으로 다시 깨우지 말라.

### 1.5 전환 시 주의
- 현재 코드 `perception/grounding.py`의 MODEL_ID는 `IDEA-Research/grounding-dino-tiny`, revision `a2bb814dd30d776dcf7e30523b00659f4f141c71`. 지금까지 성능 수치는 모두 이 모델이다. **1.5 성능으로 쓰지 말 것.**
- 1.5에는 Pro/Edge가 있다. 사용자는 아직 둘 중 무엇인지 지정하지 않았다. 공식 배포·사용 가능 경로를 먼저 조사하고 프로젝트에 맞는 안을 제안하라. Tiny로 조용히 대체하지 말라.
- 공식 저장소: https://github.com/IDEA-Research/Grounding-DINO-1.5-API
- 이전 세션에서 확인한 공식 README는 DeepDataSpace 호스팅 API, API 토큰 신청, 추가 호출량 구매를 안내했다. 로컬 공개 가중치가 없다고 단정하지 말고 최신 공식 경로를 확인하라. API 클라이언트 Apache-2.0이 모델 가중치 공개·사용권을 자동으로 뜻하지 않는다.
- API 비용·토큰·영상 외부 업로드는 아직 승인/설정된 게 아니다. 새 유료 결제나 실물 카메라 영상 외부 전송은 먼저 확인받아라. 토큰은 비밀 관리·환경 변수로만, 출력/커밋 금지. 기존 계정·키는 필요한 스킬을 읽고 가용 경로부터 확인하라.

## 2. 저장소·환경
- 회사 PC, Windows + WSL Ubuntu-24.04, NVIDIA RTX 2080 SUPER 8GB.
- WSL repo: `/home/user/work/robot_percept`
- Windows: `\\wsl.localhost\Ubuntu-24.04\home\user\work\robot_percept`
- GitHub 공개: https://github.com/seah1006/robot_percept
- 브랜치 `wip/r2`, 마지막 확인 HEAD `b80d817`(원격 push 완료).
- master는 엄격한 PASS만. 현재 조건부 PASS는 wip/r2에만 저장했다. 임의로 master에 병합 금지.
- 원본 env `robot_percept`는 기존 SAM2/FP/r3 용. transformers를 여기에 설치하지 말 것.
- r5 env `robot_percept_g0c`: 원본 복제 + transformers 4.57.6. torch 2.14.0+cu130, numpy 2.5.3. 원본 freeze SHA256 `5212c735e645c4f948fd3b8de873dac69ba55a772396ec56e85a6e3de685ec00` 불변 확인됨.
- 원본 numpy dist-info 2.5.2/2.5.3 중복 있음. 실제 import는 2.5.3. 임의 삭제 금지.
- 실행 예:
  ```bash
  source /home/user/anaconda3/etc/profile.d/conda.sh
  conda activate robot_percept_g0c
  cd /home/user/work/robot_percept
  source sim_test/gl_env.sh
  export PYTHONPATH=/home/user/work/robot_percept
  export LD_LIBRARY_PATH=$CONDA_PREFIX/lib:${LD_LIBRARY_PATH:-}
  ```
- PowerShell에서 `$PWD`가 Windows 경로로 먼저 확장되는 함정이 있었다. WSL은 LF `.sh` 파일 + `wsl -d Ubuntu-24.04 -- bash /mnt/c/...` 권장, PYTHONPATH 절대경로 사용.

## 3. 반드시 지킬 작업 방식
- **Codex 구현 / Claude 검증 / 부모 오케스트레이션·커밋**, Gemini는 읽기 전용 분석가.
- **Codex 한도 시 Claude나 부모가 코드 구현을 대신하지 말고 리셋 대기.** 문서 정리·조사·검증은 가능. 모델은 list_models로 현재 정확한 ID를 조회할 것.
- 직전 한도: Codex 구현자 usage limit, Claude 검증자 429. 마지막 정상 사용 모델은 openai-codex/gpt-6.1-sol, claude-code/claude-sonnet-5-5였다.
- 서브에이전트 동시 ≤8. 구현↔검증 직접 메시지 루프. 긴 작업은 약 10분마다 재개점 기록.
- 검증 기본은 NEEDS WORK. 직접 재현 원자료가 있는 범위만 PASS. 조건부/부분 통과를 전체 완료로 부풀리지 말라.
- 구현자는 커밋 금지, 부모가 검증 후 커밋. 공개 저장소에 얼굴 영상·원시 대용량·카탈로그 PDF·토큰·런타임 SQLite 올리지 말 것.
- 여러 서버/측정이 공존한다. 프로세스 이름/pattern kill 금지. 자기 포트의 PID 확인 후 그 PID만 종료. 사용자 테스트 5080은 임의로 끄지 말라.
- 성능 측정·전체 pytest·수 초 이상 CPU 작업: `flock -w 900 /tmp/rp_measure.lock`. GPU는 measure → `/tmp/rp_gpu.lock` 이중 락. **보유 5분 이내로 분할**. 운영 코드 안에 측정 락 금지.
- 구현자는 자기 테스트만, 전체 pytest는 검증자가 최종 snapshot에서 1회. 대기열 중복 폭주 주의.
- 출처 배지 [시뮬GT]/[시뮬인식]/[실물웹캠]/[녹화영상], GT 보조 여부 명시. GT 보조 OFF 주결과와 참고 ON을 분리.
- tune 1000~1019에서만 정책 조정·동결, eval 100000~100099 결과를 보고 재튜닝 금지. 모델/방식이 바뀌면 별도 실험으로 명확히 분리. 같은 장면의 여러 지시는 독립 표본이 아닐 수 있다는 CI 한계 명시.
- 안전 정책·sandbox를 넓히지 말고 최소 권한 사용. IDE 파일 수정 전 저장/리로드 안내.

## 4. 가장 먼저 읽을 문서
1. 이 문서, `notes/TEAM_R5.md`
2. `notes/HANDOFF_R3.md`의 **11-16 회사 PC 세션**
3. `notes/plan_r5_grounded_picking_cell.md` v3 (7장 지표, 10장 사용자 확정, 12장 착수 조건)
4. `notes/contract_r5.md` v1.2
5. 이번에 재개할 페어의 changes/results/verify만 읽기. 모든 과거 로그를 다시 읽지 말 것.
- `notes/HOME_PROMPT.md`는 과거 재개점이 섞여 있다. 최신 내용은 이 문서가 우선한다.

## 5. 이미 커밋된 결과 (재구현 금지)
- `6dc43bc` G0c 조건부 PASS: Tiny 회사 GPU 지연·VRAM, 원본 불변·설치 멱등. 집 RX7600 ROCm 동작은 11-10 재현됐지만 회사에서는 AMD 실행 불가.
- `f446c64` SA 조건부 PASS: 물체 9종(mug/small_box/can/ball/block/bottle/mustard/box/cup), 목적지 2개×2slot, tune20/eval100. 가림 미측정, mug/can/bottle은 단순 원통 근사. 안착 70장면 최대 이동 .053mm.
- `a297220` CT PASS(순수 로직): DTO 8종/오류14종/schema1, 상태 머신 epoch/cid/stop/owner. 독립166/166, mutation45/45.
- `9e8c58c` W2 조건부 PASS(순수 로직·시뮬GT 박스): bbox 중심광선×height/2 평면으로 바닥 중심 추정. 40장면/120물체 p95 .16~10.6mm(정답 박스·무가림·직립 조건). 실물 정확도 아님. 3m/입사각10°/보정 품질 게이트. ArUco/독립 격자/preview FOV 검증 미실시.
- `53d2ba0` G1 조건부 PASS(Tiny): 정책 v2r=고정9구문 다중 span-min, box .35/text .25/셀 면적상한 .04. eval100 지시300, 선택180/300=60.0%, Wilson54.36~65.38%, 대상없음 거절553/620=89.19%, p50/p95 169/219ms. 사전열람10장 제외166/270=61.48%. v1 단일질의는69.33%지만 absence거절37.26%. GT MSAA 교정·봉인 감사 완료.FP 회귀/SAM2+FP 공존·반복잔류·실물/ROCm 미검증. 이 값은 **1.5가 아닌 Tiny 비교 기준선**이다.
- `57e59cf` K 조건부 PASS(실행부 안전 경로): epoch/deadline/cid별 결과, FIFO밖stop, hold, 멱등/schema/confirm/cancelCAS, owner409, DB events, WS cell, estop→0.5s창→reset200, 재시작 aborted, 종료<5s/잔존0. 전체387PASS. physics stop p95~9ms, 최악IK400~480ms. IK동안 qpos/simtime변화0이라 계획지연, 보편500ms보증 아님. DB정규화/watchdog/restartlatch/접촉held·실행전cancel latch는 미완.
- `b80d817` 인계 문서 갱신.

## 6. 미커밋 작업 A: E2E (Tiny 실험, 1.5로 착각 금지)
- I-E2E `z3PboBgQvz4Na64Z`는 Codex 한도, V-E2E `njEy6XWbNUm2XYSQ`는 Claude 429로 중단.
- 변경 파일: perception/cell_adapter.py, tools/e2e_cell_r5.py, tests/test_e2e_cell_r5.py, web/cell_executor.py, sim/control.py, sim/grasp.py, bench/e2e_r5/*, notes/e2e_{changes,results}.md.
- RGB 전용 어댑터 → G1 Tiny → W2 → 실제 executor pick→place. destination이 있을 때만 place 추가, 기존 pick-only 호환 유지.
- GT 누출: 기존 _neighbor_checker가 실제 물체 data.xpos로 대상/이웃을 고르던 것을 optional neighbor_policy='legacy'(기본) / 'physics_only'(셀만)로 분리. 기본/명시 legacy 비트 동일 테스트, GT 함수 독살 테스트 12/12 PASS는 구현자 보고이며 검증자 최종 재현 전.
- 최종 동결: bench/e2e_r5/freeze.json, hash 4558dc09a728dead2a964e17a9e670bab1cf6cbda0b8a25d009114af647fd897, Unix1794804393.1088912. 동결 코드를 결과 확인 전에 바꾸지 말라.
- eval100은 10seed씩 자동 배치 exec1073으로 시작. 구현자는 20/100까지 확인 후 한도에 걸림.
- **14:01 최신 확인:** 실행 중 E2E 프로세스 0. bench/e2e_r5/에는 trial_100099.json 등 많은 결과가 이미 있다. 전체 100개 완전성, GT ON(seed1001 N1), summary 유무는 미검증. notes/e2e_results.md 첫머리는 과거 '미측정' 상태다. 재실행하지 말고 기존 JSON부터 조사하라.
- **주의:** bench에 CR 문자가 들어간 별도 디렉터리도 있다(표시상 e2e_r5 뒤에 역슬래시-r). ls -lb bench로 확인하고 출력 분산 여부를 조사. 추측으로 삭제하지 말 것.
- /tmp/e2e_eval100.log와 /tmp/run_e2e_r5_eval.sh는 14:01 확인 시 보이지 않았다. 이전 exec ID가 새 세션에서 유효하다고 가정하지 말라.
- 오집기는 다른 클래스가 40mm 넘게 올라가면 기록하며 100 physics step마다 보는 근사다. 짧은 오집기를 놓칠 수 있다. 성공은 지시 클래스 물체 AABB 전체가 목적지 slot 안에 안착한 경우. 같은 클래스 복수 인스턴스는 어느 것이든 정답인 클래스 단위 지시다. G1의 인스턴스 지표와 정의가 다름을 명시.
- DirectRuntime 전용이다. 기존 HTTP worker(name/T_cam_obj) 어댑터 주입은 미연결. 사용자가 웹에서 자연어→집기를 시험할 수 있다고 주장하지 말라.

## 7. 미커밋 작업 B: MSAA GT 교정·과거 평가 재계산
- I-MS qptL5g4tUHdAmsAS 구현 완료, V-MS AYbdVVSjS3lZmCrd는 Claude429 중단. 최종 PASS 없음.
- 변경: sim/env.py(seg 전용 offsamples0 context, RGB/depth 기존 context), tests/test_seg_msaa.py, tools/msaa_{audit,summary}.py, bench/msaa/audit.json, notes/msaa_{results,changes}.md.
- 구현자 보고: replay43(과거 smoke15+r3 FP28/30)을 재추론 없이 채점. RGB43/43 byte 불변, depth 경계 합1479px/최대54px 변화. 렌더 증가 +.626ms CI[-.596,1.837].
- **구분:** G1 셀은 먼 오염 픽셀/GT 박스 부풀림을 확인했지만, 기존 Panda43장은 먼 오염·bbox 부풀림0, 경계 픽셀 차이만 있었다. r1~r3 결과 전체가 잘못됐다고 단정하지 말라.
- SAM IoU: mustard28 .426495→.427840, smoke mustard .830399→.837849 / box .940613→.960838 / cup .974704→.988964. 클릭 좌표 변화6/43, overlap 선택 변화0/43(단일 물체). 모두 독립 재계산 필요.
- 누락 replay2개/저장 마스크 없는 파일럿은 재채점 blocked. 기존 pose30/30은 별개 지표이며 새 pose 추론 결과를 보장하지 않는다.
- V-MS 기준선 측정 도중 구현 파일이 바뀐 경쟁이 있었다. git show b80d817:sim/env.py로 원본을 검증 전용 파일에 꺼내 비교. 작업 트리를 되돌리지 말 것.

## 8. 사용자 테스트 환경의 정확한 상태
- 별도 worktree /home/user/work/rp_test를 b80d817 detached로 만들었다. 구현 중 원본 파일 변경으로부터 테스트 서버를 격리하려는 목적이다.
- ignored 자산/의존성은 원본 repo로 symlink: .venvs, FoundationPose, assets/mujoco_menagerie, cad_uploads/converted, data, downloads, nvdiffrast, pytorch3d-cxx20, sam2.1. 삭제/이동 주의.
- 이전 세션에서 5080 서버(exec1071)를 켜 WSL /status200, /tasks200, LAN /status200을 확인했지만, **14:01 현재 ss/ps상 서버0**. 장기 유지 실패다. 테스트 환경이 완성됐다고 보고하지 말라.
- 마지막 네트워크: 회사IP172.16.52.156, WSL172.31.72.119. 현재 IP를 다시 조회해야 한다. Windows portproxy는 172.16.52.156:5080→172.31.72.119:5080, 방화벽 robot_percept demo 5080(사내172.16.52.0/24만 허용). 변경 전 실상 확인.
- 이전 실행: env robot_percept_g0c, cwd rp_test, HOST0.0.0.0, PORT5080, PERCEPTION=stub, PYTHONPATH=/home/user/work/rp_test, RP_CELL_DB=/home/user/work/rp_test/cell_runtime.sqlite3, LD_LIBRARY_PATH 설정. 장기 bash yield로 띄웠다. nohup만으로는 유지되지 않았음.
- /tasks 필수 JSON: {"schema_version":1,"instruction":"mustard","source":"user_test"}, Idempotency-Key 헤더 필요.
- smoke task eacb0420e58a4157ba00354e74bb6b88은 MODEL_UNAVAILABLE/needs_help, owner=cell로 남았었다. 재기동 후 DB/status 확인해 사용자 조작이 막혀 있다면 올바른 복구 절차로 풀 것. DB 임의 삭제 금지.
- r5 대시보드 UI는 아직 없다. 이전 Panda/humanoid 화면 중심, r5 API는 있지만 기본 인식 미연결로 needs_help. **1.5 시험 UI는 아직 없다.**
- 안정된 snapshot을 실제로 기동하고 브라우저에서 검증한 뒤 URL·시험 방법·제한과 스크린샷을 전달하라.

## 9. Gemini 읽기 전용 분석가
- Windows C:\Users\USER\tools\gemini\gemini-ask.ps1은 -Model 지원. 사용 전 읽고 현재 상태 확인.
- 사용: pwsh -NoProfile -File <위 경로> -Name <작업> -Model gemini-4-hydrogen-high -Lines 30 -TimeoutSec 300 -Prompt "..."
- 로그 분류 hydrogen-low/medium, 일반 조사 high, 어려운 분석 xhigh, 교차확인 argon-high, 가벼운 변환 3.8-flash. Carbon 사용 불가.
- 파일 수정·측정/GPU·카메라·PASS 판정 금지. 긴 로그의 1차 요약에 활용하고 결과는 참고 자료로만 취급.
- headless shell 권한 거부로 빈 결과인데 GEMINI_OK가 뜬 사례 있음. 본문도 검사하고 파일 읽기 도구만 쓰게 지시. 권한을 무제한으로 넓히지 말 것.
- Guard에서 인터넷 차단 시 우회하지 말고 사용자 판단으로 설정 변경. 샌드박스 해제 요청 금지.

## 10. 새 세션 시작 순서
1. 현재 시각/모델 한도/프로세스·포트/Git dirty부터 확인. dirty를 reset/clean하지 말 것. 동시 에이전트가 있다면 소유권 조율.
2. 교수님 지정 1.5를 요구사항에 반영하고 공식 접근 경로 조사. 필요한 최소한의 확인만 사용자에게 요청. Tiny 평가를 계속하는 것으로 주목표를 바꾸지 말 것.
3. 이미 실행한 Tiny E2E 결과를 보존·조사해 재실행 없이 집계. Claude 복귀 후 검증. MSAA 검증도 재개. 한도 시 구현 역할을 임의로 바꾸지 말 것.
4. 사용자 테스트 환경을 안정 snapshot으로 기동하고 브라우저 검증. 1.5 미연결이면 명시하고 다음 연결·UI 작업을 진행. 결제/API 외부 전송은 별도 승인.
5. 1.5 도입 후 모델별 별도 실험으로 같은 지표 비교·검증. Tiny 전용4%cap/토큰 span 규칙을 1.5에 그대로 적용 가능하다고 가정하지 말 것.
6. 검증한 범위만 부모가 커밋. 조건부는 wip/r2, master는 엄격한 PASS만. HANDOFF_R3와 이 문서 갱신.

이전 대화를 처음부터 다시 읽을 필요는 없다. 빠진 세부사항이 필요한 경우만 관련 노트/기록을 찾아라. 사용자에게 짧게 중간 보고하며 계속 진행하라.

## 12. 새 세션(XIYVSqYkyNmsov86) 진행 기록 - 11-16 14:36 KST
- 1.5 조사: Pro/Edge 모두 다운로드 가중치 없음, DeepDataSpace API 전용. 공식 IDEA Grounded-SAM-2 gd1.5 예제가 V2Task /v2/task/grounding_dino/detection, model "GroundingDino-1.5-Pro" 사용. Edge 모델명 미확인. Aside Vault·방문기록에 DDS 계정/토큰 없음 -> 사용자에게 토큰·외부전송 승인·Pro/Edge 확인 필요.
- 사용자 추가 지시: 웹에서 탭으로 선택, "Grounding DINO 1.5" 탭은 SAM 없이 순수 1.5만.
  - I-D15(gzWLVCjWVDpzd7sJ) 단계 A(탭·1.5 API 클라이언트·bbox 표시) 완료, I-D15b(qrMkBOpR0KxXw3h5) B-1(/gdino15/localize, W2 bbox_plane) 완료. I-D15c(knRfSTde7m7TfJuG) UI 결함+B-2 진행 중. Codex 세션은 1회 약 10분 제한 -> 작은 단위로 연속 spawn.
  - V-D15(sLNDYK6YhJcBQhg1): 단계 A 조건부, B-1 조건부(머스타드 XY 오차 -2.1/+2.9mm, 이상적 투영 박스 기준). 결함: 1.5 탭 툴바 노출/따라하기 시 /click 위험, app.js r.json try 밖, localize 테스트 mug/small_box KeyError 2건. 전체 pytest 미실행.
- Tiny E2E: eval100 결과 100/100 존재, 동결 해시 일치. V-E2E(mMXylTuFEsoJ1i7e) 독립 재계산 일치: 47/100(Wilson 37.5~56.7), 제외 43/90, 봉인 PASS, neighbor_policy=physics_only. 지연 꼬리=배치 첫 trial 콜드스타트(제외 시 완료 p50 3.9s/p95 5.9s). place_failure 18은 state=done 거짓 완료(오물체 2 포함). 결정성 미확인(seed100000 재실행 DEADLINE). 판정 NEEDS WORK(조건부). bench/summary는 bench/e2e_r5/summary.json으로 재생성(빈 CR 디렉터리는 보존).
- V-MS(BuQDYUZjlO2R9Ql7) 진행 중.
- Gemini: g-b15-map, g-ui-review, g-e2e-place (C:\Users\USER\tools\gemini\out\*-1116-142026.md) 참고 자료로 전달.
- 5080 사용자 테스트: rp_test(b80d817) + 1.5 탭 파일 7개 오버레이(해시 /home/user/rp_launch/rp_test_overlay_1116.sha256), 실행 /home/user/rp_launch/run5080.sh(PERCEPTION 기본 fp), 로그 server5080.log. 이 세션의 장기 bash(exec)로 유지(Start-Process/nohup은 WSL 종료 시 사망). 웹캠 트래커 TEMP\rp_tracker\teleop_tracker_win.py(c98c3db3) --mode both --transport ws --url http://localhost:5080.
  - 14:33 브라우저 확인: SAM2+FP 탭 머스타드 추적 1.2mm/0.3°, IoU 94.6%, 집기 held=mustard. 1.5 탭 "토큰 미설정"·탐지 버튼 비활성. 따라하기 웹캠 표시 OK(카메라 5.8FPS/2.8Hz, 부하 중).
  - 사용자 테스트 중 -> 검증자에게 성능 측정 중지 공지함. 종료 후 재개 공지 필요.
- 미커밋 유지. 커밋은 MSAA 판정·전체 pytest 후.
## 13. 1.5 실제 API 확인 - 11-16 14:5x KST (부모 직접, 토큰 파일 ~/.config/robot_percept/dds_token 600, 다른 세션이 저장)
- 사용자 승인(14:4x, 부모 질문 응답): 토큰 사용자 발급, **웹캠 영상 외부 전송 허용**, **Pro/Edge 둘 다 비교**. 잔액 시작 ¥20.
- 공식 문서 algos.deepdataspace.com/en#/model/grounding_dino: 모델 GroundingDino-1.5-Pro / 1.5-Edge / 1.6-Pro / 1.6-Edge, 입력 긴 변 1536 자동 리사이즈, 예제 request timeout 90s.
- [시뮬인식] 5080 frame.jpg(640x480 시뮬) 실호출:
  - 1.5-Pro "mustard bottle": bbox [361.0,188.8,400.2,278.9] score .857, 1.40s.
  - 1.5-Edge 첫 호출 클라이언트 timeout 40s에서 API_TIMEOUT. timeout 90 재호출 성공 1.63s.
  - **1.5-Pro와 1.5-Edge 결과가 비트 단위 동일**(mustard, "yellow bottle . robot arm ." 2프롬프트). 1.6-Pro는 다른 값(.750 vs .829), 잘못된 모델명은 400001 -> 모델 파라미터는 반영됨. 현재 클라우드가 1.5 Edge를 1.5 Pro와 같은 백엔드로 서빙하는 것으로 보임(응답에 실제 모델 필드 없음). Pro/Edge 비교 결과를 별개 모델 성능으로 보고 금지, 이 관찰을 병기.
  - 호출 수 약 7회(Pro 2, Edge 3, 1.6 1, invalid 1).
- 클라이언트 기본 timeout 40s는 Edge 큐 대기에 부족할 수 있음 -> 90s 권장(구현자 반영 대상).
## 14. 5080 사용자 테스트 환경 - 11-16 15:0x KST (부모 브라우저 실검증)
- 유지 방식 변경: Windows 작업 스케줄러 `rp_test_5080`(conhost --headless wsl.exe ... bash /home/user/rp_launch/run5080.sh), `rp_tracker_5080`(%TEMP%\rp_tracker\run_tracker.cmd, 재시작 루프). Aside exec 세션은 약 14분 후 만료되어 서버가 죽었음(14:43). 재시작: WSL에서 5080 PID만 kill -> `schtasks /run /tn rp_test_5080`. 종료: PID kill 후 `schtasks /end`. 작업 삭제: `schtasks /delete /tn rp_test_5080 /f`.
- rp_test 오버레이 b: I-D15e까지 9파일(web/app.py, teleop.py, sim_worker.py, gdino15.py, gdino15_localize.py, perception/gdino15_api.py, static/app.js, style.css, templates/index.html), 해시 /home/user/rp_launch/rp_test_overlay_1116b.sha256. E2E/MSAA 미커밋 파일은 미포함.
- run5080.sh env: PERCEPTION=fp, RP_GDINO15_ALLOW_UPLOAD=1, RP_GDINO15_ALLOW_REAL=1(사용자 승인), RP_GDINO15_EDGE_MODEL=GroundingDino-1.5-Edge. 토큰은 파일에서 읽음.
- 부모 확인: 1.5탭 시뮬 "머스타드 병을 찾아줘" -> mustard bottle 50.5% 1.67s -> 선택 박스로 집기 -> held_object=mustard. 웹캠 소스 "person" 74.7% [실물웹캠], 집기 비활성. SAM2+FP 탭: mustard 추적 1.2mm/0.3°, IoU 94.6%, 집기 OK. 따라하기 웹캠 표시 OK.
- V-D15 B-2 조건부 PASS(mock 박스 5097, held mustard, XY 5.7mm, 게이트 409 3종). 전체 pytest 보류(사용자 테스트 중).
- V-MS 조건부 PASS(정확성 직접 재현 전부 일치, 렌더 시간 blocked).
- I-D15f(Edge 기본명·timeout 90·UI 문구) 진행. 끝나면 5080 재반영.
- 남은 일: 사용자 테스트 종료 후 재개 공지 -> 전체 pytest 1회 -> 검증 범위만 wip/r2 커밋(E2E 조건부, MSAA 조건부, D15 조건부) -> master 금지. 1.5 vs Tiny 같은 지표 실험(호출 비용, 잔액 ¥20 확인 필요).
## 15. 1.5탭 웹캠 실시간(I-D15f/g) - 11-16 15:2x KST
- I-D15f: Edge 기본명 GroundingDino-1.5-Edge, timeout 90s, UI 문구. I-D15g: 1.5탭 웹캠 소스 시 따라하기 없이 /teleop/preview.mjpg 실시간 + 박스 오버레이(탐지 시점 라벨, 10초 후 흐림, 자동 탐지 없음).
- 5080 오버레이 d(해시 /home/user/rp_launch/rp_test_overlay_1116d.sha256) 반영.
- 부모 5080 실기: 웹캠 실시간 표시(2초 간 프레임 변화), teleop enabled=false 유지, "person . hand" -> person 82.4%(실API 21.0s, 앞선 호출 1~2s) 오버레이·흐림 표시 확인. preview 4~7 FPS(트래커 처리 속도에 묶임).
- V-D15 조건부 PASS(서버 측): 미리보기 독립성, NO_FRESH_WEBCAM_PREVIEW/REAL_SOURCE_NO_PICK 409, 1.5 모드 중 teleop 활성 409. 75 passed 1 skipped(node 없음 JS 테스트). 미검증: 소스/탭 전환 시 스트림 해제 브라우저 확인.
- 실API 누적 약 11회.
## 16. 서비스 기능(사용자 선택: 실시간 박스 추적 / 로컬+클라우드 혼합·잔액 / 물건 위치 기억) - 11-16 15:3x ~ 11-17 11:0x
- 백엔드(신규 파일): perception/box_tracker.py(I-TRK, LK/MIL, cv2 5.0 contrib 없음), perception/hybrid_detector.py·dds_usage.py(I-HYB), perception/object_memory.py(I-MEM, SQLite ~/.local/state/robot_percept/). V-SVC(BC6iR40hb8IiUHII): HYB PASS, MEM PASS, TRK NEEDS WORK(사라짐/급이동) -> I-TRK2 11-17 09:24 수정.
- 웹: I-UI1(1.5탭 LK 추적·DDS 장부·일일상한·사용량 패널), I-UI2(web/services.py·static/services.js, 하이브리드 탭·물건 기억 탭). V-UI(AZjOOK4lAVa01gXZ) mock 기준 PASS, 경미 D1~D3 -> I-UI3 진행.
- I-HM2는 중단돼 미적용 -> I-HM2b 재개.
- Gemini(참고): DDS 잔액 조회 공개 API 없음, 1.5 Pro/Edge 0.1 CNY/call. 장부 도입 전 실호출 약 11회.
- 11-17 09:21 Windows 재부팅 -> WSL·5080·트래커 종료, portproxy 리스너 미기동. 10:59 schtasks 재실행 + iphlpsvc 재시작(관리자)으로 LAN 200 복구. schtasks는 once 트리거라 재부팅 시 자동 시작 안 됨.
- 5080 현재 오버레이 f(I-UI1/I-UI2 미반영). 다음: I-HM2b·I-UI3 완료 -> 오버레이 g(services.py, services.js, box_tracker, hybrid, dds_usage, object_memory 포함) + run5080 env RP_DDS_COST_PER_CALL=0.1 RP_DDS_START_BALANCE=18.9(장부 이전 약 11회 반영) -> 실제 Tiny GPU 로딩·하이브리드·기억·추적 브라우저 실검증.
## 17. 11-17 11:0x 5080 오버레이 g 실검증 (부모 브라우저)
- 오버레이 g 해시 /home/user/rp_launch/rp_test_overlay_1117g.sha256(16파일). run5080 env 추가: RP_DDS_COST_PER_CALL=0.1 RP_DDS_START_BALANCE=18.9 RP_DDS_DAILY_CAP=100.
- 실제 장부(~/.local/state/robot_percept/dds_usage.jsonl)에 11-17 09:31 mock 호출 3건(지연 7~13ms)이 섞여 있었음 -> dds_usage.mock_entries_1117_0931.bak로 분리. object_memory.sqlite3 mock 목격 4건 -> object_memory.mock_entries_1117.bak.sqlite3 백업 후 삭제. **결함: 어떤 검증/테스트가 HOME 격리 없이 실제 장부·기억 DB에 기록함 -> 다음 Codex 세션에서 테스트 격리 강제 필요.**
- 1.5 탭 시뮬 "머스타드" -> 실제 전송 프롬프트 mustard bottle ., 85.2%, API 39.6s(느림), LK 추적 90프레임, 사용량 오늘 1회·추정 잔액 18.8.
- 하이브리드: 실제 Tiny 첫 로딩 포함 23.3s, 이후 1.56s, 0.873 로컬 채택, 클라우드 0회.
- 물건 기억: "머스타드 어디 있어?" -> "11:09(22초 전) 시뮬 화면 가운데, 0.87, grounding-dino-tiny", 1.5 결과도 이력에 기록. 감시 5초 주기 시작/중지, 기록 2건, 클라우드 0회.
- SAM2 탭 복귀: /video 재개, 부제 원복.
- 미검증: I-TRK2·I-HM2b의 검증자 재검증, 웹캠 경로 하이브리드/감시, 전체 pytest, 커밋.
## 18. 1.5 비용 절감 평가(장면당 1회) - 11-17 11:2x~11:3x
- I-EV15: tools/eval_g15.py(plan/run/freeze/score, --max-calls 필수, raw 재사용), V-EV15(feqevtZPQxsp7qah) 하네스 PASS.
- 실호출: tune 1000~1019 20회(11:26~11:27), freeze 11:27:59 KST(sha de5aacb4…, score .25/area .25, tune 선택 37/61, 거절 114/123), eval 100000~100029 30회(11:28:53~11:30:26). 장부 call 51(오늘 브라우저 1 포함), 추정 ¥5.1, 추정 잔액 약 13.8.
- 결과 [시뮬인식] 1.5-Pro eval30(complete=false): 선택 52/90 57.8%(W 47.5~67.5), 거절 169/186 90.9%(85.9~94.2), 사전열람 제외 37/60·113/124. 같은 30장 Tiny v2r: 선택 52/90, 거절 157/186(84.4%). 쌍 비교 선택 41/11/11/27 McNemar p=1.0, 거절 148/21/9/8 p≈0.043(장면 상관·다중검정 미보정). 1.5 실패: no_detection 29 대부분 위치 맞고 라벨 혼동(can→red mug, box/small_box→cyan block, block→purple ball), wrong_present 9 중 8은 동일 클래스 다중 인스턴스 근소 점수차.
- 서비스 비용 절감 I-CACHE: 1.5/하이브리드 캐시(0원 재사용, 부분집합, TTL, 강제), 비용 표시·80% 경고, 테스트 HOME 격리·실제 경로 가드. V-UI: 1.5 캐시 PASS, 하이브리드 hit·TTL·UI 미검증, 결함 D4 cost_hint '약 0.1위안' 하드코딩. V-UI가 09:31 장부 오염 원인을 자기 PowerShell 따옴표 오류로 자인. 11:25 장부 증가는 부모 tune 실행.
- 5080 오버레이 h(I-CACHE 포함) 반영.