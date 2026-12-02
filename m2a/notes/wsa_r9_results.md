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

## 후속: hold_on_attach

### 정의
P-gate weld 부착 직후 각 closing 관절 목표를 `현재 q + closing 방향×δ`로 고정해 release까지 유지한다. δ 0.02/0.05/0.10 rad는 모두 **(임의 지정)**이다. actuator gain·effort, `GATE_RULES`, 0.2 s grace, attach/release 구현은 변경하지 않았다.

### 고정 screen δ 선택
|δ|주변0 base→후보, f→o/o→f|주변3 base→후보, f→o/o→f|합계 성공|
|---:|---:|---:|---:|
|0.02|31→42, 14/3|42→52, 12/2|94/146|
|0.05|31→42, 13/2|42→53, 12/1|95/146|
|0.10|31→43, 13/1|42→54, 14/2|97/146|

δ=0.10은 합계 성공이 가장 높고 각 주변·부품의 성공→실패가 최대 1건이라 선택했다. screen에서 P05는 주변0 7→6, 주변3 13→12로 각각 -1이었다.

### 재추적
기존 lift-slip 10개에서 lift 중 0-contact가 10/10→2/10으로 감소했다. grasp_lift는 10/10 성공했고, cycle은 9/10 성공했다(1건 `place/COLLISION`).

### full tuning vs home_base
|부품|주변0 base→후보, f→o/o→f|주변3 base→후보, f→o/o→f|
|---|---:|---:|
|P01|20→26, 6/0|15→18, 4/1|
|P02|16→23, 8/1|15→21, 6/0|
|P03|20→22, 3/1|14→18, 4/0|
|P04|21→22, 3/2|17→22, 6/1|
|P05|19→17, 1/3|14→15, 2/1|
|P06|24→28, 6/2|23→25, 3/1|
|합계|120→138, 27/9|98→119, 25/4|

- grasp_lift closure/lift/post_lift: 주변0 `13/18/0 → 13/1/2`, 주변3 `22/20/0 → 22/1/0`.
- 주변0 place 실패는 26→28, judge 실패는 12→7. 주변3 place 실패는 35→36, judge 실패는 10→7.
- 이전 채택 게이트 140/115 중 주변0이 138로 2건 미달했고, P05 주변0 19→17로 부품별 회귀 허용 1을 초과했다.
- 판정: 기본 미채택, opt-in 실험 후보로 유지. 파지 병목은 크게 줄였지만 후속 물체 자세 변화로 place 실패가 늘 수 있다.

### 검증
- `pytest tests/m2a -q`: **264 passed, 2 skipped, 1 warning in 35.85s**.
- `git diff --check`: 통과.

## 후속: hold_on_attach_d10_noP05와 사전 등록 보류셋

### 근거와 구현
- tuning full에서 P05 주변0이 `19→17`로 회귀했으므로 `hold_on_attach_d10_noP05`는 P05에만 baseline ctrl을 유지하고 P01/P02/P03/P04/P06에 δ=0.10 **(임의 지정)**을 적용한다.
- 기본 `SkillRunner`는 변경하지 않았다. dev 장면 평가는 `M2A_SKILL_VARIANT=hold_on_attach_d10_noP05 python -m m2a.run.batch ...`에서만 후보 runner를 쓴다.
- `--final-test`와 해당 환경변수의 동시 사용은 CLI 오류로 거부한다. 실행 config에도 `skill_variant`를 기록한다.

### tuning full vs home_base
|부품|주변0 base→후보, f→o/o→f|주변3 base→후보, f→o/o→f|
|---|---:|---:|
|P01|20→26, 6/0|15→18, 4/1|
|P02|16→23, 8/1|15→21, 6/0|
|P03|20→22, 3/1|14→18, 4/0|
|P04|21→22, 3/2|17→22, 6/1|
|P05|19→19, 0/0|14→14, 0/0|
|P06|24→28, 6/2|23→25, 3/1|
|합계|120→140, 26/6|98→118, 23/3|

- 주변0 실패: grasp closure/lift/post `13/18/0→13/1/2`, place `26→27`, judge `12→6`.
- 주변3 실패: grasp closure/lift/post `22/20/0→22/1/0`, place `35→38`, judge `10→6`.

### 사전 등록 tuning 게이트
`r7_tuning_gate.py`에 기존 1-인자 동작을 보존하면서 `--base-tag`, `--candidate-tag`만 추가했다.

- 주변0: `140/192`, 목표 140, 부품 delta `{P01:+6,P02:+7,P03:+2,P04:+1,P05:0,P06:+4}` → 통과.
- 주변3: `118/192`, 목표 115, 부품 delta `{P01:+3,P02:+6,P03:+4,P04:+5,P05:0,P06:+2}` → 통과.
- 기록: `wsa_r9_gate_hold_d10_noP05.txt`.

### 보류셋 개봉 전 확인
- `HOLDOUT_BASE_SEED=30400`, 384개 seed를 정렬하고 각 줄 LF로 기록했다.
- SHA-256 `f196c6abcdc69751931a4a0c62baee020c54dcfb59b7c1565795c3c116f7f4d1`, 사전 등록값과 일치.
- 목록 `wsa_r9_holdout_seeds.txt`. 이 후보 한 번만 baseline과 쌍으로 실행했다.

### holdout baseline vs 후보
|부품|주변0 base→후보, f→o/o→f|주변3 base→후보, f→o/o→f|
|---|---:|---:|
|P01|24→28, 4/0|10→15, 5/0|
|P02|21→24, 3/0|11→16, 6/1|
|P03|23→24, 2/1|17→20, 3/0|
|P04|17→21, 6/2|20→27, 7/0|
|P05|23→23, 0/0|19→19, 0/0|
|P06|25→30, 6/1|26→27, 2/1|
|합계|133→150, 21/4|103→124, 23/2|

- 주변0 실패: grasp closure/lift/post `12/17/0→12/0/2`, place `15→22`, judge `13→4`.
- 주변3 실패: grasp closure/lift/post `23/18/0→23/0/1`, place `39→42`, judge `8→1`.
- tuning과 holdout 모두 전체 성공이 증가하고 P05는 baseline과 동일했다. 단점은 상대 자세 변화로 place 실패가 증가했다는 점이다.

### 판정·검증
- 성능 근거상 기본값 채택을 권고하지만, 이번 변경에서는 요청대로 기본값을 바꾸지 않고 opt-in으로만 노출했다.
- `pytest tests/m2a -q`: **267 passed, 2 skipped, 1 warning in 36.15s**.
- `git diff --check`: 통과.

## 후속: r9_bridge

`hold_on_attach_d10_noP05`와 기존 `carry_bridge`를 다중 상속으로 최소 결합했다. P05 hold 제외와 carry_bridge의 모든 조건·탐색값·fallback은 그대로다. 사전 판정 기준은 `wsa_r9_bridge_preregister.md`와 `wsa_report.md`에 실행 전에 기록했다.

### home_base 대비
|부품|주변0 base→bridge, f→o/o→f|주변3 base→bridge, f→o/o→f|
|---|---:|---:|
|P01|20→26, 6/0|15→18, 4/1|
|P02|16→23, 8/1|15→21, 6/0|
|P03|20→23, 4/1|14→18, 4/0|
|P04|21→23, 3/1|17→23, 7/1|
|P05|19→19, 0/0|14→16, 2/0|
|P06|24→29, 6/1|23→25, 3/1|
|합계|120→143, 27/4|98→121, 26/3|

### R9 대비 및 판정
|부품|주변0 R9→bridge, f→o/o→f|주변3 R9→bridge, f→o/o→f|
|---|---:|---:|
|P01|26→26, 0/0|18→18, 0/0|
|P02|23→23, 0/0|21→21, 0/0|
|P03|22→23, 1/0|18→18, 0/0|
|P04|22→23, 1/0|22→23, 1/0|
|P05|19→19, 0/0|14→16, 2/0|
|P06|28→29, 1/0|25→25, 0/0|
|합계|140→143, 3/0|118→121, 3/0|

- 사전 기준 A: 두 조건 모두 비감소이고 둘 다 증가 → 통과.
- 사전 기준 B: 조건별 부품 변화 최저 0 ≥ -1 → 통과.
- 최종 판정: **튜닝 통과**. holdout/test는 열지 않았다.
- 실패 분해(home/R9/bridge): 주변0 closure `13/13/13`, lift `18/1/1`, place COLLISION `2/3/3`, IK_FAIL `12/16/16`, place 기타 `12/8/5`, judge `12/6/6`. 주변3은 closure `22/22/22`, lift `20/1/1`, COLLISION `22/27/24`, IK_FAIL `8/9/9`, place 기타 `5/2/2`, judge `10/6/6`.
- `M2A_SKILL_VARIANT=r9_bridge`로만 dev batch에서 활성화되며 `--final-test` 거부는 유지한다.
- 테스트: `269 passed, 2 skipped, 1 warning in 36.52s`.
