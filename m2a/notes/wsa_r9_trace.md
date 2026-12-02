# WSA 9라운드 grasp_lift 단계별 추적

- 범위: tuning seed만 사용. lift-slip 10개, closure-slip 10개, 최종 성공 대조 6개를 `wsa_r9_trace_seeds.txt`에 실행 전에 고정했다.
- 원자료: `wsa_gate_raw/bench_r9_trace.jsonl`.
- P-gate는 **GT 보조 weld 파지 근사**다.
- 계측은 MuJoCo control callback에서 각 sim-step 직전 상태를 읽는다. 기존 `env.step(n)` 호출 단위, weld 해제 로직, 판정은 바꾸지 않는다.

## 스키마
`skills.grasp_lift.events.r9_grasp_steps[]`에 다음을 기록한다.

- `time_s`, `phase` (`closure`, `closure_settle`, `lift`)
- `target_fingers`: 대상 물체에 닿은 fingertip 이름 집합
- `hand_q`, `hand_ctrl`, `hand_error=q-ctrl`, `hand_qvel`: Dex3 7개 관절
- `wrist_vz_T_m_s`, `wrist_az_T_m_s2`: table z축 손목 속도와 step 간 유한차분 가속도
- `weld_active`

## 관찰

### lift-slip 10개
- 10/10에서 lift 도중 fingertip 접촉이 0으로 내려갔다. 최종적인 0-contact 구간 직전의 마지막 단일 접촉은 index 9건, middle 1건이었다.
- 성공 대조 6/6은 lift 동안 0-contact가 없었다.
- 접촉 상실 직전 50 ms의 |wrist z 가속도| 최대 중앙값은 2.73 m/s²(범위 0.16~6.33)였다. 성공 대조의 전체 lift 최대 중앙값은 5.07 m/s²(2.81~8.13)로 더 컸다. 따라서 큰 가속도 peak만으로 slip을 설명할 수 없다.
- 같은 50 ms 구간의 최대 |q-ctrl| 중앙값은 0.105 rad(0.022~0.384)였다. 성공 대조의 전체 lift 최대 중앙값은 0.487 rad(0.247~1.012)였다. 손가락이 명령에서 더 크게 벌어지는 단일 패턴도 관측되지 않았다.
- 해석: 이번 표본에서는 상승 가속도나 actuator tracking보다, 두 손가락 접촉이 index 하나로 축소된 뒤 사라지는 접촉 기하가 직접적인 선행 신호였다. 기존 0.2 s grace 자체는 변경하지 않았다.

### closure-slip 10개
- P04 2건은 closure 200 step 내내 대상 fingertip 접촉이 없었다.
- P05 5건 중 3건은 최대 한 손가락만 닿았고, 2건은 index+thumb가 잠시 동시에 닿았지만 최종 gate 요청 시점에 부착 조건을 만족하지 못했다. 대부분의 closure step은 0-contact였다.
- 나머지 P01/P02 3건은 peak 집합에는 2~3개 finger가 나타났지만 접촉이 동시·지속되지 않아 weld가 붙지 않았다.
- 결론: closure 병목, 특히 P05는 force/gain 부족으로 단정할 근거보다 손 위치에 따른 접촉 동시성 부족이 더 직접적이었다.

## 한계
- 진단 표본 26개로 전체 tuning 분포를 추정하지 않는다.
- 성공 대조와 실패의 peak 비교 구간이 다르므로 가속도·오차 수치는 인과 추정이 아니라 반례 확인용이다.

## 후속 후보: hold_on_attach δ=0.10

- 기존 lift-slip trace 10개를 같은 seed로 재실행했다. 원자료 `wsa_gate_raw/bench_r9_trace_hold_d10.jsonl`.
- P-gate weld가 붙은 다음 제어 주기부터 각 closing 관절 ctrl을 `현재 q + closing 방향×0.10 rad`로 고정했다. δ는 **(임의 지정)**이며 gain, effort, gate, grace는 그대로다.
- lift 중 0-contact 발생은 기준선 10/10 → 후보 2/10으로 감소했다.
- 두 0-contact도 0.2 s grace 안에 회복해 grasp_lift는 10/10 성공했다. 최종 cycle은 9/10 성공했고 나머지 1건은 후속 `place/COLLISION`이었다.
- 이 결과는 weld 후 계속 최종 closure 목표로 밀던 제어가 접촉 상실에 기여했다는 가설과 일치하지만, 후속 배치 자세 변화까지 안전하다는 뜻은 아니다.
