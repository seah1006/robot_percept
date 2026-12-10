# M2A: 휴머노이드 조립 준비(kitting)

가구 조립 전에 Unitree G1이 한국어 지시를 해석해 부품을 설명서 단계별 트레이에 담는 계층형 로봇 시뮬레이션입니다.

**평가 조건:** MuJoCo 시뮬레이션, 무질감 렌더, P-gate(접촉을 확인한 뒤 GT 보조 weld로 파지를 근사). O0는 정답 상태(GT) 인식, O3는 시뮬레이션 RGB-D 기반 예측 인식입니다. 실물 마찰 파지나 실사 성능을 주장하지 않습니다. [조건 근거](notes/REPORT.md)

## 구조

```mermaid
flowchart LR
    S0["S0 장면 생성·판정"] --> L1a["L1a 한국어 지시"]
    L1a --> L2["L2 계획·독립 검증"]
    L2 --> O3["O3 RGB-D 인식"]
    O3 --> A["A IK 조작 스킬"]
    A --> E["E 실행·재계획"]
    E -. 실패 후 재계획 .-> L2
    O3 -. 재관측 갱신 .-> L2
    A -. 모방학습 데이터 .-> F["F 학습 정책 · dev 검증"]
```

화살표는 모듈 구성 순서입니다. 실제 실행에서는 인식이 계획에 쓰는 물체 상태를 제공하고, 실패 시 재관측·재계획이 가능합니다. 학습 정책은 본 평가와 분리했습니다. [구조와 평가 범위](notes/REPORT.md)

## 디렉터리

| 경로 | 역할 |
|---|---|
| [scene/](scene/) · [knowledge/](knowledge/) · [config/](config/) | 장면 생성·판정, 설명서·부품 지식, 설정 |
| [plan/](plan/) · [percept/](percept/) | 한국어 파서, PDDL 계획과 독립 검증, RGB-D 인식 |
| [sim/](sim/) · [run/](run/) | G1 조작 스킬, 에피소드 실행·재계획과 배치 평가 |
| [data/](data/) · [learn/](learn/) | 시연 데이터 생성·변환, 학습 정책 평가 |
| [demo/](demo/) · [viz/](viz/) | 웹 시연과 로그·영상 시각화 |
| [env/](env/) · [notes/](notes/) | 재현 환경과 실험 보고서 |
| [tools/m2a/](../tools/m2a/) · [tests/m2a/](../tests/m2a/) | 실행 도구와 테스트 |

## 결과

### 봉인 test: 장면 단위

동결한 R7로 같은 **100장면**에서 구성별로 **1회** 평가했습니다. 전체 장면 성공률은 **0~3%**로 낮았고, 구성 간 성공률 우열은 입증되지 않았습니다. [봉인 결과](notes/wse_test_report.md) · [종합 보고서](notes/REPORT.md)

| 구성 | 성공 건수 [Wilson 95%] | 평균 진행도 | 근거 |
|---|---:|---:|---|
| B0-script / O3 | 3 [1.0%, 8.5%] | 0.250 | [봉인 결과](notes/wse_test_report.md) |
| B1 / O3 | 2 [0.6%, 7.0%] | 0.200 | [봉인 결과](notes/wse_test_report.md) |
| B1c / O3 | 1 [0.2%, 5.4%] | 0.190 | [봉인 결과](notes/wse_test_report.md) |
| B4 / O3 | 0 [0%, 3.7%] | 0.124 | [봉인 결과](notes/wse_test_report.md) |
| B1 / O0 (GT 인식 상한) | 1 [0.2%, 5.4%] | 0.203 | [봉인 결과](notes/wse_test_report.md) |

- **이 조건에서 GT 인식으로 바꿔도 진행도 개선이 검출되지 않았다.** B1의 O0−O3 진행도 차는 **+0.003 [−0.044, +0.048]**입니다. 실패가 스킬 단계에서 먼저 일어나 인식 효과가 가려졌을 수 있습니다. [봉인 쌍체 비교](notes/wse_test_report.md)
- 같은 봉인 조건에서 재계획(B4−B1, O3)의 진행도 차는 **−0.076 [−0.113, −0.042]**였습니다. 성공률 차이를 뜻하지 않습니다. [봉인 쌍체 비교](notes/wse_test_report.md)

### dev 및 튜닝: 후속 실험

아래는 봉인 test와 별개이며, 시연은 선별된 dev 사례입니다. 시연 결과를 일반 장면 성공률로 해석하지 않습니다.

| 실험 | 관측과 해석 | 근거 |
|---|---|---|
| 한국어 지시 | 기호 계획·검증 통과 **2,032/2,400 (84.7%)**, 언어를 제거한 기본 목표 계획이 지시 목표를 만족 **62/2,400 (2.6%)**. 실제 조작 성공률과는 다른 지표입니다(dev, GT 기호 상태). | [언어 실험](notes/wsr9_report.md) |
| 팔 배정 | 양팔 자동은 계획 불가 **0건**, 한 팔 고정은 좌·우 각각 **59/60장면**에서 계획 불가였습니다. 도달 범위 비교이며, 양손 협응의 이득은 측정하지 않았습니다(dev 60장면, R7·B1/O0). | [팔 배정 실험](notes/wsr9_report.md) |
| 스킬 실패 지도 | 집기 성공 **363/478**, `grasp_lift` 스킬의 미끄러짐(`GRASP_SLIP`) 실패 **94건**. 장면 전체가 아닌 집기 시도 기준이며, R7 동결 스킬·dev 200장면·B1/O0 조건입니다(R9 이전). | [스킬 실패 지도](notes/wsr9_report.md) |
| 파지 게이트 | 공식 P-gate에서 P01 **17/20**, P04 **19/20**, P06 **20/20**. 부품별 파지 벤치이며 실물 마찰 파지나 장면 성공률이 아닙니다. | [공식 게이트](notes/wsa_report.md) |
| R9와 r9_bridge: 스킬 | 한 사이클 튜닝 벤치 합계(R9→r9_bridge)는 주변 물체 없음 **140→143**, 주변 물체가 있는 조건 **118→121**이었습니다. | [튜닝 벤치](notes/wsa_r9_results.md) |
| R9와 r9_bridge: 장면 | dev 장면의 B1/O3-knn 성공은 R7→R9→r9_bridge **1→4→4 (/60)**로, r9_bridge가 R9보다 장면 성공을 높이지 못했습니다. | [장면 비교](notes/wsa_report.md) |
| SAM 3 | 제안 재현율은 깊이 plateau **84.4%**, SAM 3 **64.6%**, 결합 **86.2%**였지만 정밀도는 깊이 plateau **40.7%**에서 결합 **31.9%**로 낮아졌습니다. 사용한다면 선택적 재관측용 보조 수단입니다. 단점은 오검출과 추가 비용이며 결합을 기본 O3에 연결하지 않았습니다. **SAM 3.1은 미평가**입니다. | [SAM 3 평가](notes/wsg4_report.md) |
| ACT 학습 정책 | dev L0 단일 `grasp_lift` 쌍체 결과: ACT **30k 15/40 → 60k 19/40 → 120k 21/40**, IK **35/40**. ACT는 IK보다 유의하게 낮아 사전등록 규칙에 따라 **봉인 test에서 제외**했습니다. | [ACT dev 평가](notes/wsf_report.md) · [봉인 범위](notes/wse_test_report.md) |

## 빠른 실행

명령은 저장소 루트의 Bash에서 실행합니다. 로봇 모델과 시뮬레이션 환경이 이미 준비되어 있어야 합니다.

**집 PC (AMD/WSL)**: 설치된 `robot_percept` 환경을 사용합니다. 기존 [GL 환경 설정](../sim_test/gl_env.sh)을 불러옵니다.

```bash
source ~/work/robot_percept/sim_test/gl_env.sh
```

**NVIDIA PC**: 시뮬레이션 환경이 없다면 [CUDA 설치 도구](../tools/m2a/install_cuda.sh)로 준비합니다. 이미 준비되어 있다면 설치 단계는 건너뛰세요. GPU 인식·학습 환경 선택은 설치 도구의 `--help`를 참고하세요.

```bash
bash tools/m2a/install_cuda.sh --envs sim  # 처음 준비할 때만
export MUJOCO_GL=egl
```

래퍼는 시뮬레이션용 `~/miniforge3/envs/robot_percept/bin/python`을 사용하며, 설치 위치가 다르면 `M2A_PYTHON`에 Python 실행 파일의 절대경로를 지정할 수 있습니다.

```bash
./tools/m2a/m2a.sh --help
./tools/m2a/m2a.sh test       # 전체 m2a 테스트
./tools/m2a/m2a.sh check      # 발표 전 점검
./tools/m2a/m2a.sh demo       # 출력된 URL에서 시연
./tools/m2a/m2a.sh demo-stop  # 시연 서버 종료
./tools/m2a/m2a.sh eval-dev   # dev split 소규모 배치
```

[실행 도구](../tools/m2a/m2a.sh)는 `eval-dev --help`에서 허용 옵션을 안내하고, 배치 결과를 기본적으로 `~/m2a_data/runs`(임의 지정)에 기록합니다. 테스트셋·보류셋 평가를 지원하지 않습니다. 데모 하위 스크립트가 없는 체크아웃에서는 `demo`, `demo-stop`, `check` 실행 시 해당 시연 작업이 합쳐진 체크아웃이 필요하다고 안내합니다. CUDA 환경 설치가 자동으로 실행되지는 않습니다.

## 한계

- P-gate는 GT 보조 weld 파지 근사입니다. 실제 물체의 마찰로 버티는 파지 성능이 아닙니다. [한계 근거](notes/REPORT.md)
- 시뮬레이션 전용·무질감 렌더입니다. **실사 트랙(Manuals at Work)은 미수행**입니다. [한계 근거](notes/REPORT.md)
- 봉인 장면 성공률이 낮아 구성 간 성공률 우열을 주장할 수 없습니다. 진행도 차이도 평가 조건에 한정합니다. [한계 근거](notes/REPORT.md)
- 학습 정책은 단일 학습 seed, 집 PC 데이터로 재학습한 dev **n=40** 결과입니다. [한계 근거](notes/REPORT.md)
- 일부 상수는 임의 지정이며, 각 보고서의 `(임의 지정)` 표시를 따릅니다. [한계 근거](notes/REPORT.md)
