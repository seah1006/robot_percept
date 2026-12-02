# WSA 9라운드 후보 평가

P-gate는 **GT 보조 weld 파지 근사**다. 모든 실험은 집 PC, tuning seed, `--workers 3`, measure lock에서 수행했다. holdout과 90000~90099 seed는 사용하지 않았다.

## 후보 정의
- `settle_close`: closure 뒤 최소 0.30 s, 최대 0.50 s 동안 |finger qvel|≤0.05 rad/s를 기다림. 시간·임계값은 **(임의 지정)**.
- `slow_lift`: 각 lift waypoint 보간 시간을 0.24→0.48 s로 2배. **(임의 지정)**.
- P05 grid: lateral offset -0.015/-0.025 m와 grasp 높이 -0.005/+0.005 m 조합. 모두 **(임의 지정)**이며 P05, nonlegacy P-gate에만 적용.

## P05 tuning 전수 64개 grid

|후보|주변0 기준→후보, f→o/o→f|주변3 기준→후보, f→o/o→f|합계 성공|
|---|---:|---:|---:|
|m15_zm5|19→18, 4/5|14→15, 4/3|33|
|m15_zp5|19→22, 5/2|14→13, 2/3|35|
|m25_zm5|19→14, 2/7|14→10, 1/5|24|
|m25_zp5|19→12, 3/10|14→10, 1/5|22|

합계 성공이 가장 높은 `p05_m15_zp5`를 고정 screen 후보로 선택했다. 단점: 주변3이 1건 감소했고 성공→실패가 3건이라 이 단계만으로 채택할 수 없다.

## 고정 screen
- `wsa_r9_screen_seeds_0.txt`: 기존 grasp_lift slip 31 + 부품별 동수 성공 31 = 62.
- `wsa_r9_screen_seeds_3.txt`: 기존 grasp_lift slip 42 + 부품별 동수 성공 42 = 84.
- 표의 `f→o/o→f`는 같은 seed의 실패→성공/성공→실패다.

### 주변 0
|부품|base|settle_close|slow_lift|p05_m15_zp5|
|---|---:|---:|---:|---:|
|P01|5/10|5/10 0/0|4/10 0/1|5/10 0/0|
|P02|9/18|9/18 0/0|9/18 0/0|9/18 0/0|
|P03|5/10|5/10 0/0|7/10 2/0|5/10 0/0|
|P04|4/8|4/8 0/0|4/8 0/0|4/8 0/0|
|P05|7/14|7/14 0/0|7/14 0/0|9/14 3/1|
|P06|1/2|1/2 0/0|1/2 0/0|1/2 0/0|
|합계|31/62|31/62 0/0|32/62 2/1|33/62 3/1|

실패 분해: base closure/lift 13/18. settle 13/18. slow 13/15 + place GRASP_SLIP 2. P05 후보 10/18 + place COLLISION 1.

### 주변 3
|부품|base|settle_close|slow_lift|p05_m15_zp5|
|---|---:|---:|---:|---:|
|P01|10/20|10/20 0/0|10/20 0/0|10/20 0/0|
|P02|7/14|6/14 0/1|6/14 0/1|7/14 0/0|
|P03|5/10|5/10 0/0|5/10 0/0|5/10 0/0|
|P04|4/8|3/8 0/1|4/8 0/0|4/8 0/0|
|P05|13/26|13/26 0/0|13/26 0/0|10/26 0/3|
|P06|3/6|3/6 0/0|3/6 0/0|3/6 0/0|
|합계|42/84|40/84 0/2|41/84 0/1|39/84 0/3|

실패 분해: base closure/lift 22/20. settle 22/19 + place COLLISION 1 + judge 2. slow 22/18 + place COLLISION 2 + judge 1. P05 후보 19/23 + place GRASP_SLIP 2 + reach COLLISION 1.

## full tuning

|후보|실행 여부|이유|
|---|---|---|
|settle_close|미실행|screen 개선 없음, 주변3 성공→실패 2|
|slow_lift|미실행|두 주변 합계 순증 0, 성공→실패 존재|
|p05_m15_zp5|미실행|주변3 성공→실패 3|
|조합|미실행|결합할 무회귀 단일 후보가 없음|

사전 프로토콜의 “screen을 개선하고 새 실패가 없는 후보만 full tuning” 조건을 통과한 후보가 없었다. 따라서 192×주변0/3 full tuning 결과를 만들지 않았으며 holdout도 열지 않았다.

## 권고
- **기본 SkillRunner 유지, 세 후보 모두 미채택**.
- `settle_close` 단점: 시간을 늘려도 closure/lift slip을 회복하지 못했고 후속 place/judge 회귀가 생겼다.
- `slow_lift` 단점: P03 주변0 lift는 일부 회복했지만 더 긴 동작 뒤 place 실패와 다른 성공 seed 회귀가 생겼다.
- `p05_m15_zp5` 단점: 주변0 P05 closure는 개선됐지만 clutter 3에서 반대로 악화돼 강건하지 않았다.

## 검증
- `pytest tests/m2a -q`: **260 passed, 2 skipped, 1 warning in 34.84s**.
- `git diff --check`: 통과.
