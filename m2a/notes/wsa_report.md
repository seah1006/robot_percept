# 작업자 A: G1 부품 키팅 및 게이트 G-A

## 변경 파일
- `m2a/sim/{__init__,g1_manip_env,skills,gate_grasp}.py`: 환경, 스킬, 게이트/도달표/캡처 러너
- `m2a/config/layout.json`: 테이블, 영역, 트레이, 팔별 도달표
- `tests/m2a/test_a_manip.py`: 모델·비트 필터·GT/IK·게이트 조건·반환 스키마 검증. `tests/m2a/__init__.py` 삭제는 메인이 먼저 반영한 181659a와 동일한 조치.
- `m2a/notes/{wsa_report.md,wsa_gate_raw/,img_a/}`: 본 보고서, 원자료, 캡처
- `python -m pytest tests/m2a -q`: 8 passed, 1 warning (Dash pytest 플러그인 경고). 커밋 없음.

## 레이아웃 및 도달표
- 좌표는 m. 값은 임의 지정. 월드 테이블 중심 `(0.34,0,0.90)` 및 `top_z_world=0.90` (초기 `null`), 회전은 단위행렬. 초기 후보 `(0.47,0,0.82)`에서는 원거리 x에서 손바닥 하향 IK가 거의 실패.
- 트레이 공통 x `.10 → -.01`, y `+.16/0/-.16` 유지. 내부 `(.24,.13)` 유지, 바닥 `.004`, 벽 두께 `.006`, 벽 높이 `.03`.
- left `[-.20,.20,.26,.48] → [-.20,-.05,.24,.46]`; right `[-.20,.20,-.48,-.26] → [-.20,-.05,-.46,-.24]`; center `[-.22,-.04,-.24,.24] → [-.22,-.14,-.12,.12]`. 먼저 팔 도달을 위해 x를 줄였고, 측면 y는 P01이 들어가도록 확장했으며, center x 끝은 트레이 외벽과 겹치지 않도록 조정.
- 영역 면적 왼쪽·오른쪽 각각 `.0330`, 중앙 `.0192`, 합 `.0852 m²`. P01 `.20×.06`은 세 영역 모두 yaw=π/2로 단품 완전 수납 가능(회전 자유도·다수 배치는 제한; L2 실패하면 생성기의 제약 배치 확인 후 축척 변경 검토). 축척을 길이 방향으로만 줄이면 파지 폭은 보존되나 접촉·관성은 달라지므로 게이트 재측정 필요.
- 도달표는 그립 사이트 하향 자세로 영역 3×3 점 및 각 트레이 중심을 측정. 각 점은 저점 `.025`(트레이 `.065`) 및 10 cm 위에서 같은 yaw로 IK 위치 2.5mm·회전 2.5° 이내에 드는 후보가 하나 이상이면 성공(16개 yaw, 임의 지정). 이는 정적 IK로 경로 충돌 및 부품별 자세까지 보장하지 않음.

|팔|목표|수렴 점|
|---|---|---:|
|left|left_zone|9/9|
|left|right_zone|3/9|
|left|center_zone|9/9|
|left|T1|1/1|
|left|T2|1/1|
|left|T3|1/1|
|right|left_zone|3/9|
|right|right_zone|9/9|
|right|center_zone|9/9|
|right|T1|1/1|
|right|T2|1/1|
|right|T3|1/1|
영역은 과반수(5/9)이고 트레이는 중심 1/1이면 기호 `reach`에 포함(임의 지정). 원자료: `m2a/notes/wsa_gate_raw/reach.jsonl`.

## 게이트 G-A
GT 보조 스크립트로 단품 배치. 원래 부품 치수 유지. 시드 P01/P04/P06 = 10042/10043/10044, 좌우 교대로 10회씩, 모드 간 동일 자세. 측면 영역 부분집합에서 x∈[-.155,-.095], |y|∈[.338,.374], 판재·브래킷 yaw=π/2±.25 rad, 다월 yaw=[-π,π] 균일(모두 임의 지정). 전체 영역 또는 임의 전방위 yaw를 대표하지 않음. 목표는 10 cm 상승 및 2초 유지 후 중심 z≥7 cm이고 여전히 손에 붙음. 12/20이 부품별 통과선(가설). 보유 여부: weld 활성+손 영역 내, 또는 물리 모드에서 손 영역 내 유효 손끝 접촉. P-gate 순간에는 별도 끝마디 2개 이상을 요구. Dex1 평행 그리퍼는 이 Menagerie G1 디렉터리에 모델이 없어 제외. P-oracle은 테스트/디버그 전용.

|부품|모드|성공|Wilson 95% CI|실패 유형|원자료 (`m2a/notes/wsa_gate_raw/`) |
|---|---|---:|---:|---|---|
|P01|P-phys|0/20|0.0%–16.1%|GRASP_SLIP 20|`P01_P-phys_00-20.jsonl`|
|P01|P-gate|20/20|83.9%–100.0%|없음|`P01_P-gate_00-20.jsonl`|
|P04|P-phys|0/20|0.0%–16.1%|GRASP_SLIP 20|`P04_P-phys_00-20.jsonl`|
|P04|P-gate|0/20|0.0%–16.1%|GRASP_SLIP 20|`P04_P-gate_00-20.jsonl`|
|P06|P-phys|20/20|83.9%–100.0%|없음|`P06_P-phys_00-20.jsonl`|
|P06|P-gate|20/20|83.9%–100.0%|없음|`P06_P-gate_00-20.jsonl`|

## 모드 추천과 남은 문제
메인 결정으로 P-gate를 주력 모드로 추천(검증된 P01/P06 데모용). 기준 프로파일에서는 P04가 미통과했으며(정식 핀치 재측정은 아래 참조),, P-gate 성공률을 실물 마찰 파지 성능으로 해석하지 않는다. P-phys는 비교군으로 유지한다.
- 스킬은 GT를 보조로 쓰고 관절 보간으로 움직인다. `transport_place`/`put_aside`에는 대상 중심에 놓는 구현이 있으나, 빽빽한 트레이의 빈 슬롯 탐색·이송 경유점·복수 부품 배치는 이번 게이트 미검증.
- 계약 요청: `trays[*].floor_z`, `wall_thickness`; 기호 reach는 집계표이며 실행 전 개별 부품 좌표·yaw에 대해 재확인. `render(cam)`은 `(RGB uint8, depth float32 m)`, 선언 순서 RGB→depth. 선택적 목표 좌표를 스킬 디스패처가 넘기는 규약은 2주차에 합의 필요.

## PNG

`m2a/notes/img_a/P01_front.png`, `m2a/notes/img_a/P01_wrist_l.png`, `m2a/notes/img_a/P04_front.png`, `m2a/notes/img_a/P04_wrist_l.png`, `m2a/notes/img_a/P06_front.png`, `m2a/notes/img_a/P06_wrist_l.png`, `m2a/notes/img_a/front.png`, `m2a/notes/img_a/head.png`, `m2a/notes/img_a/wrist_l.png`, `m2a/notes/img_a/wrist_r.png`

육안 확인: 헤드에는 세 트레이가 보인다. 조정 후 손목 영상에서 P01은 손끝에 판재가 걸리고, P06은 손끝 사이에 부품이 놓인 것을 확인했다. P04는 손에 남지 않았다.

## P04 후속 진단
진단은 `m2a/notes/wsa_p04_diagnostic.py`로 재현. 동일 시드·유지 판정·20회 단위. 확대 가설은 런타임에만 적용하여 `parts.json`은 수정하지 않았다.

|조건|성공|최대 동시 손끝 수(횟수)|최종 중심의 원래 손바닥 경계 밖 최대 거리|원자료|
|---|---:|---|---:|---|
|baseline|0/20|{0: 2, 1: 18}|11.5 mm|`m2a/notes/wsa_gate_raw/P04_diagnostic_baseline.jsonl`|
|pinch|17/20|{0: 3, 2: 17}|18.3 mm|`m2a/notes/wsa_gate_raw/P04_diagnostic_pinch.jsonl`|
|pinch_wider|17/20|{0: 3, 2: 17}|18.3 mm|`m2a/notes/wsa_gate_raw/P04_diagnostic_pinch_wider.jsonl`|
|pinch_large|16/20|{0: 3, 1: 1, 2: 16}|32.6 mm|`m2a/notes/wsa_gate_raw/P04_diagnostic_pinch_large.jsonl`|

기준 P04 하강 목표는 T 기준 `.105→.033 m` (임의 지정); 20회 중 18회 손끝 최대 한 곳, 2회는 손끝 접촉 없음. 손바닥 경계를 넓혀도 이 기준 궤적에서는 두 손끝 조건을 채우지 못한다. `pinch`: 검지를 먼저 닫고 중지는 열어 두며 손 프레임 오프셋을 적용했다. `pinch_wider`: 여기에 손바닥 경계만 확장했다. `pinch_large`: 원래 경계를 쓰고 반지름 `.016`, 높이 `.08`로 바꿨다. 모두 임의 지정 실험값.

## 정식 파지 프로파일 및 추가 평가

- `m2a/sim/grasp_profiles.json`: P04에만 `index_thumb_pinch`. 검지부터 닫고 중지는 열어 둔다. 엄지 닫기 지연 0.52와 손 프레임 오프셋 `[-.020, 0, -.018]` m는 진단에서 채택한 임의 지정값. 손바닥 게이트 조건과 `parts.json` 치수는 유지. P01/P06과 기타 부품은 이전 `three_finger`.
- 좁은 게이트는 앞의 20개 동일 P04 초기 자세에서 정식 프로파일을 재측정. 일반화는 각 부품 20회(좌/우/중앙에 각각 7/7/6회). 시드 10142/10143/10144. 각 영역 직사각형 전체에서 중심 xy 균일 추출한 뒤 테이블 밖 또는 트레이 외곽과 초기 물체 AABB가 겹치는 경우만 다시 추출. IK·물리 결과에 따른 재추출 없음. P01/P06 yaw는 영역 장축 ±15°, 직립 P04 yaw는 `[-π,π]`. 중앙 팔은 교대 배정.
- L0은 기존 좁은 측면 샘플의 처음 10개를 사용하고 좌→T1, 우→T3. `grasp_lift`→`transport_place` 직후 2초 정착 후 독립 GT 검사. 트레이 내부 XY 여유 `.01 m`, 중심 z `[floor_z, floor_z+.08 m]`, 선속력 `<.02 m/s`, 두 스킬 성공까지 모두 필요. yaw·시드·샘플 배분·판정 상수는 임의 지정. 스택·장애물·트레이 다중 적재는 평가하지 않음.
- 재현: 각 작업은 `flock -w 900 /tmp/rp_measure.lock timeout 295 python -m m2a.sim.gate_grasp {gate|general|l0} --part P04 --mode P-gate` 형태로 개별 실행. 원자료는 아래 파일과 `m2a/notes/wsa_gate_raw/` 참조.

|시험|부품|모드|성공|Wilson 95% CI|실패 유형 (단계)|원자료|
|---|---|---|---:|---:|---|---|
|gate|P04|P-gate|17/20|64.0%–94.8%|GRASP_SLIP 3|`gate_profiles_v1_P04_P-gate_00-20.jsonl`|
|gate|P04|P-phys|0/20|0.0%–16.1%|GRASP_SLIP 20|`gate_profiles_v1_P04_P-phys_00-20.jsonl`|
|general|P01|P-gate|13/20|43.3%–81.9%|IK_FAIL 7|`general_profiles_v1_P01_P-gate_00-20.jsonl`|
|l0|P01|P-gate|8/10|49.0%–94.3%|judge/inside_xy 2|`l0_profiles_v1_P01_P-gate_00-10.jsonl`|
|general|P04|P-gate|18/20|69.9%–97.2%|GRASP_SLIP 1, IK_FAIL 1|`general_profiles_v1_P04_P-gate_00-20.jsonl`|
|l0|P04|P-gate|8/10|49.0%–94.3%|grasp/GRASP_SLIP 2|`l0_profiles_v1_P04_P-gate_00-10.jsonl`|
|general|P06|P-gate|20/20|83.9%–100.0%|없음|`general_profiles_v1_P06_P-gate_00-20.jsonl`|
|l0|P06|P-gate|10/10|72.2%–100.0%|없음|`l0_profiles_v1_P06_P-gate_00-10.jsonl`|

### 영역별 일반화 결과
- P01: left_zone 6/7, right_zone 7/7, center_zone 0/6; 기하 조건 제외 50회.
- P04: left_zone 6/7, right_zone 7/7, center_zone 5/6; 기하 조건 제외 1회.
- P06: left_zone 7/7, right_zone 7/7, center_zone 6/6; 기하 조건 제외 6회.

좁은 공식 기준에서 P-gate 세 부품이 이제 12/20을 통과한다(P01/P06 기존 결과에 미수정 프로파일). 일반화·배치 수치는 그 기준과 별개다.

### RGB-D와 캘리브레이션 API

- `env.render(cam)` → `(rgb, depth)`. `rgb`는 `np.uint8`, 순서 RGB, `(H,W,3)`; `depth`는 `np.float32`, `(H,W)`, 카메라 광축 +z의 미터(픽셀별 유클리드 거리 아님). 헤드·전면은 `(H,W)=(480,640)`, 손목은 `(256,256)`.
- `env.camera_K(cam)` → `float64 (3,3)` 픽셀 단위 pinhole 내부행렬. `fx=fy=H/[2 tan(fovy/2)]`, `(cx,cy)=((W−1)/2,(H−1)/2)`; 정수 인덱스의 픽셀 중심 관례. 왜곡 없음.
- `env.T_world_cam(cam)` 및 `env.T_table_cam(cam)` → 각각 카메라→월드, 카메라→테이블의 `float64 (4,4)` 동차변환. 카메라 좌표축은 오른쪽 +x, 아래 +y, 전방 +z. 손목은 프레임마다 움직이므로 `render`와 같은 시뮬레이션 상태에서 읽는다. `p_T=T_table_cam·[d K⁻¹(u,v,1)ᵀ;1]`.
- `layout.json`의 `floor_z`, `wall_thickness` 유지. 기호 `reach`는 영역 수준이고 개별 자세는 `IK_FAIL`이 날 수 있다. 배치의 물리 성공은 `internal_done`이 아니라 독립 GT 판정으로 구분한다.
- 정식 P04 핀치 PNG: `m2a/notes/img_a/P04_pinch_front.png`, `m2a/notes/img_a/P04_pinch_wrist_l.png`.
- 네 카메라의 RGB/depth shape와 dtype은 EGL 실렌더로 확인했다. 정식 P04의 손목 캡처에서 물체가 검지와 엄지 사이에 있음을 육안 확인했고, 같은 프레임의 기록된 접촉도 `index`, `thumb`였다.
- 다음 병목: P01 중앙 0/6은 전부 `IK_FAIL`. 물체별 중심·yaw에 맞춘 접근 자세와 보관 위치를 별도로 검증해야 한다. L0의 P01 실패 2회는 스킬 성공 후 XY 판정에서 탈락했으므로 트레이 내판 방향과 릴리스 궤적을 개선 후보로 남긴다. 이 시험의 성공 기준은 중심과 정착이지 발자국 전체가 트레이에 들어갔다는 뜻은 아니다.
- 앞 절의 `wsa_p04_diagnostic.py`는 정식 프로파일 이전 코드를 기준으로 한 역사적 진단 스크립트다. 현재 버전 재현은 정식 `gate_grasp.py` 명령을 사용한다.


---

# 3라운드 (2026-11-27, 작업자 A3: 이전 A 작업자 중단분 이어받음)

모든 P-gate 수치는 **P-gate(GT 보조 weld 파지 근사)** 이며 실물 마찰 파지 성능이 아니다. 원자료는 모두 `m2a/notes/wsa_gate_raw/`.

## 변경 파일
- `m2a/sim/g1_manip_env.py`: `GATE_RULES`, `env.gate_mode`(기본 `P-gate`), `set_gate_mode`, `weld_info[arm]`(oid, fingers, thumb_opposed, gate_mode, sim_time), `watch_contacts/unwatch_contacts`(매 물리 스텝 최소 손끝 접촉 수). attach/해제 규칙을 모드별로 분리. (메인이 befadaf로 중간 병합)
- `m2a/sim/skills.py`: `MODES=('P-phys','P-gate','P-gate-strict','P-oracle')`, `run()` 때 env 규칙 설정, `events.thumb_opposed`, `events.min_contacts_during_lift`, `events.approach_yaw`. befadaf 이후 미병합분: 중앙 판재(P01~P03) 접근 yaw 우선순위, 트레이 접근 충돌 검사를 벽만으로 한정.
- `m2a/sim/gate_grasp.py`: `--mode P-gate-strict`, `--tag`(기본 round3), 행에 `thumb_opposed`, `min_contacts_during_lift`, `min_contacts_during_hold`.
- `m2a/config/layout.json`: center_zone `[-0.22,-0.14,-0.12,0.12] → [-0.235,-0.155,-0.12,0.12]`(아래 결정). **계획·생성기에 영향 있으니 메인이 C에 알림 필요.**
- `tests/m2a/test_a_round2.py`: 모드 이름, P-gate 기본 규칙(엄지 불필요, 접촉 1개면 유지, 0개 200ms 연속이면 해제), 접촉 감시 최소값, strict 규칙, strict 러너 반환 키 테스트.
- 측정·진단 스크립트: `m2a/notes/wsa_round3_measure.py`(center/tray/top/clutter, `--mode`, `--center` 후보 덮어쓰기), `wsa_round3_center_diag.py`(P01 중앙 heading 스윕), `wsa_round3_tray_diag.py`(트레이 접근 차단 geom).
- API 시그니처·반환 키는 바꾸지 않았다(추가 필드·메서드만).

## 모드 정의
|모드|weld 조건|해제 조건|용도|
|---|---|---|---|
|`P-gate`(기본)|손 닫힘 + 서로 다른 손끝 ≥2곳 접촉(엄지 무관) + 물체 중심이 손바닥 영역 안|weld 중 손끝 접촉 **0개가 200 ms 연속** → release + GRASP_SLIP. 손 열면 해제|기획서 정의, E·F 사용|
|`P-gate-strict`|위 + 엄지 포함|접촉 **≤1개가 200 ms 연속** → release + GRASP_SLIP|대향 파지 엄격판(비교군)|
|`P-phys`|weld 없음(순수 마찰)|-|비교군|
|`P-oracle`|접촉 무관 weld|-|디버그 전용|
- 200 ms, 손끝 2곳, 손바닥 영역 경계는 임의 지정(이전 라운드 값 유지). `thumb_opposed` = weld 순간 엄지 접촉 여부(P-phys는 닫힘 직후 엄지 접촉 여부). `min_contacts_during_lift` = 들어 올리는 10 cm 구간 매 스텝 최소 손끝 접촉 수.
- env 규칙은 env 단위 상태다. 같은 env에서 strict 러너를 쓴 뒤 `apply_ee_delta`를 쓰면 strict 규칙이 남는다(기본으로 돌리려면 `env.set_gate_mode('P-gate')`).

## 공식 게이트 (gate_grasp.py, 기존 seed 10042/10043/10044, 좌우 10회씩, 같은 초기 자세)
|부품|모드|성공|Wilson 95% CI|weld 시 엄지 대향|성공 중 lift 최소 접촉(횟수)|실패|원자료|
|---|---|---:|---:|---:|---|---|---|
|P01|P-gate|18/20|69.9–97.2%|13/20 weld (성공 중 13/18)|0:5, 1:13|GRASP_SLIP(lift) 2|`gate_round3_P01_P-gate_00-20.jsonl`|
|P01|P-gate-strict|0/20|0.0–16.1%|13/13 weld|-|GRASP_SLIP closure 7, lift 13|`gate_round3_P01_P-gate-strict_00-20.jsonl`|
|P04|P-gate|17/20|64.0–94.8%|17/17 weld|1:16, 2:1|GRASP_SLIP(closure) 3|`gate_round3_P04_P-gate_00-20.jsonl`|
|P04|P-gate-strict|1/20|0.9–23.6%|17/17 weld|2:1|GRASP_SLIP lift 16, closure 3|`gate_round3_P04_P-gate-strict_00-20.jsonl`|
|P06|P-gate|20/20|83.9–100.0%|20/20 weld|3:20|없음|`gate_round3_P06_P-gate_00-20.jsonl`|
|P06|P-gate-strict|20/20|83.9–100.0%|20/20 weld|3:20|없음|`gate_round3_P06_P-gate-strict_00-20.jsonl`|
- strict 결과는 이전 작업자가 보고한 중간값(0/20, 1/20, 20/20, `gate_round2_*`)과 같다.
- 해석: P01 P-gate 성공 18회 중 5회는 들어 올리는 동안 손끝 접촉이 잠깐 0개가 됐다(200 ms 미만이라 유지). P04 성공 17회 중 16회는 lift 중 접촉이 1개까지 떨어졌다. 즉 P-gate 성공 상당수는 엄지 대향 마찰로 버티는 파지가 아니고, weld가 붙잡고 있는 상태다. P06만 엄지 포함 3접촉을 끝까지 유지했다.

## D3 중앙 영역 (center_zone) 결정
측정: `wsa_round3_measure center`, seed 10170+부품, 부품·팔별 20회, P01 yaw=영역 장축±15°(생성기 규칙), P04/P06 yaw 균일. 물체가 영역 안에 완전히 들어가는 자세만 추출. "집기" = grasp_lift 성공. 같은 실행에서 put_aside로 center_zone에 다시 놓는 것(2 s 후 영역 안·정지·바닥 높이 ±5 mm)도 기록.

|조건|P01 L/R 집기|P04 L/R 집기|P06 L/R 집기|원자료|
|---|---|---|---|---|
|round2(strict, 원래 영역)|0/20, 0/20 (closure에서 weld 실패)|집기+치우기 0/40|집기+치우기 12/40|`round2_center.jsonl`|
|P-gate, 원래 영역, heading 수정 전|0/20, 0/20 (weld는 되나 lift 중 접촉 0 → SLIP)|14/20, 15/20|17/20, 17/20|`round3_center_P-gate_*`|
|P-gate, 원래 영역, P01 heading 수정 후|18/20, 17/20|(위와 같음)|(위와 같음)|`round3b_center_P-gate_P01_*`|
|**P-gate, 영역 x −0.015 이동(채택)**|**20/20, 18/20**|**19/20, 20/20**|**20/20, 16/20**|`round3c_center_P-gate_*`|
- 채택안 양팔 합계: P01 38/40(83.5–98.6%), P04 39/40(87.1–99.6%), P06 36/40(76.9–96.0%). 팔별 최저는 P06 right 16/20(80%, CI 58.4–91.9%, 실패 4회 모두 pregrasp TIMEOUT)로 기준 ≥80%를 겨우 채운다. 그래서 `reach_exclude`는 넣지 않았다.
- P01 원인과 수정: heading 스윕(`round3_center_diag_P01.jsonl`, 4샘플×양팔×8 오프셋) 결과, 기본 접근(판재 폭 가로지르기, yaw+π/2)은 중앙에서 전부 IK_FAIL이었다. 판재 길이 방향(yaw+0)은 weld 후 lift 중 접촉이 0이 돼 전부 SLIP. 대각(왼팔 yaw+3π/4, 오른팔 yaw+π/8~π/4)은 대부분 성공했다. 기존 코드는 관절 거리가 가장 작은 heading을 골라 길이 방향을 자주 택했다. 그래서 중앙 판재에 한해 "폭 방향 > 대각 > 길이 방향" 우선순위를 줬다(가중 100, 임의 지정).
- 영역 이동 근거: 원래 영역에서 P04 실패가 영역의 먼 쪽(x ≥ −0.165)에 몰렸다(left 해당 4회 중 3 실패, right 5회 중 4 실패). 크기 .08×.24는 유지했다. x 폭을 줄이면 P01(폭 .06, ±15°)이 들어가지 않는다. 새 영역 x 끝 −0.155는 트레이 외벽 x=−0.136과 0.019 m, 테이블 끝 −0.25와 0.015 m 떨어져 있어 겹치지 않는다. 이동량 0.015 m는 임의 지정이고 후보는 이것 하나만 측정했다.
- 남은 문제: 중앙 P01 weld는 항상 index+middle이었다(엄지 대향 0/38). put_aside로 중앙에 다시 놓기는 P01에서 COLLISION(빈 자리 없음)이 잦다(이동 후 left 11/20, right 5/20). 들어 올린 뒤 판재 yaw가 바뀌어 폭 .08 영역에 발자국이 안 들어가는 것으로 추정한다. P04는 원래 영역에서 집기 성공 29회 중 24회가 놓은 뒤 높이 판정에서 탈락했다(쓰러짐 추정). `layout.reach` 표(`reach.jsonl`)는 영역 이동 후 재측정하지 않았다.

## pick-from-tray / pick-from-top / 주변 물체 (P-gate, 10/10/30회, seed 10050+i, round2와 같은 물체 선택 rng)
|시험|round2(strict, 수정 전)|round3(P-gate, 수정 후)|Wilson 95%|round3 실패 유형|원자료|
|---|---:|---:|---:|---|---|
|트레이 안 집기|0/10 (pregrasp COLLISION 8)|2/10|5.7–51.0%|TIMEOUT(pregrasp, T2) 3, GRASP_SLIP lift 3(판재, index+middle weld), closure 2|`round3_tray_P-gate.jsonl`|
|적층 위 집기|1/10|4/10|16.8–68.7%|GRASP_SLIP lift 5(P05 캠락, 엄지 포함 3접촉 weld 뒤), closure 1|`round3_top_P-gate.jsonl`|
|주변 물체 있을 때 집기|3/30|17/30|39.2–72.6%|GRASP_SLIP lift 10, closure 2, IK_FAIL 1|`round3_clutter_P-gate.jsonl`|
- 트레이 보정: 진단(`wsa_round3_tray_diag.py`) 결과, 접근을 막은 원인은 손을 연 운동학 미리보기에서 엄지 끝이 트레이 바닥·테이블을 24~32 mm 파고드는 것이었다. 테이블 집기에서도 같은 일이 생기고 접촉 물리로 해결되므로, 미리보기 충돌 검사를 트레이 벽(`T*_x±`, `T*_y±`)으로만 한정했다. 이후 COLLISION 0회. 접근 높이 후보(+.012/+.024 m)는 이전 작업자 코드를 유지했다.
- 부품별: 트레이 P04 1/2, P03 1/1, P01 0/2, P02 0/3, P05 0/2. 적층 위 P04 4/5, P05 0/5. 주변 물체 P01 5/6, P02 4/7, P03 1/1, P04 5/10, P05 1/3, P06 1/3.
- round2는 strict 규칙으로 측정했으므로 모드 차이와 수정 효과가 섞여 있다. 수정 효과로 확인된 것은 트레이 COLLISION 제거뿐이다. 나머지 향상은 주로 규칙 완화 때문으로 추정한다.

## 다물체 정착·가림률 (기존 원자료, 재측정 안 함)
정착(`round2_settle.jsonl`): 생성기 dev seed 10000~10049, L1/L2 각 25, 상황 5종 각 10. 5 s 물리 후 높이 변화 >5 mm, 속도 ≥.02 m/s, 서로 파고듦 중 하나라도 있으면 실패.

|상황|장면|물체 수|실패 장면|
|---|---:|---:|---:|
|standard|10|68|0|
|missing|10|58|0|
|pretray|10|63|0|
|stacked|10|63|0|
|reach|10|65|0|
|합계|50|317(트레이 안 20, 적층 10 포함)|0 (50/50 통과)|

가림률(`round2_visibility.jsonl`): seed 10080~10103, 24장면 152물체. 헤드 카메라 세그멘테이션 픽셀 수를 perception_pose 전후로 비교.

|상황|물체|0픽셀 전→후|50픽셀 미만 전→후(임의 기준)|
|---|---:|---|---|
|standard|40|5→5|11→11|
|missing|36|3→3|4→4|
|pretray|24|1→1|2→2|
|stacked|24|2→2|3→3|
|reach|28|2→2|5→5|
|합계|152|13→13 (8.6%)|25→25 (16.4%)|
- perception_pose는 가림률을 바꾸지 않았다. 기본 자세에서 이미 팔이 헤드 시야를 가리지 않기 때문이다. 0픽셀 13개는 모두 측면 영역의 바깥쪽(|y|≈.36~.45)이다. 그중 5개의 중심을 헤드 카메라에 투영해 보니 5개 모두 이미지 밖(u<0 또는 u>640)이었다. 즉 가림이 아니라 **헤드 화각 밖**이다(나머지 8개는 같은 위치대라 같은 이유로 추정). 인식(G)에 측면 영역 바깥 끝이 헤드에 안 보인다고 알려야 한다. 전후 0.8 s 동안 물체 6개가 5 mm 넘게 움직였다(최대 31 mm, seed 10081 o6). 팔 동작이 아니라 초기 정착 때문으로 추정한다.

## 테스트
`python -m pytest tests/m2a -q` → 116 passed, 1 warning(Dash 플러그인 경고).

## 남은 문제
- P-gate 성공을 마찰 파지로 읽으면 안 된다. P01 엄지 대향 weld는 게이트 13/20, 중앙 0/38이다. P01·P04는 lift 중 접촉이 0~1개까지 떨어진다. strict 기준으로는 P01 0/20, P04 1/20이다.
- 트레이 안 집기 2/10: T2(가운데 트레이) 접근에서 TIMEOUT(손목 관절 추종 오차 ~1 rad, 원인 미확인). 트레이 안 판재는 길이 방향·대각 접근 모두 lift 중 SLIP.
- 적층 위 P05(캠락) 0/5: 엄지 포함 3접촉 weld 뒤 lift 중 SLIP.
- 중앙 치우기 배치: P01은 빈 자리 탐색 실패(COLLISION), P04는 놓은 뒤 쓰러짐(추정).
- 중앙 판재 heading 우선순위는 P01로만 측정했다. P02/P03 중앙은 측정하지 않았다.
- center_zone 이동 후 `layout.reach` 표를 재측정하지 않았다. 계획층과 생성기(C)에 영역 변경을 반영해야 한다.
- 팔 링크 충돌 off(V-A D4)는 그대로 남아 있다.


---

# 4라운드 (2026-11-27, 작업자 A4: 스킬 층)

모든 성공 수치는 **P-gate(GT 보조 weld 파지 근사)**, O0(GT 자세)이다. 실물 마찰 파지 성능이 아니다. 원자료는 `m2a/notes/wsa_gate_raw/`. 중간분(skills v2, P05 프로파일, skill_bench, gate_grasp)은 메인이 bd3e123으로 병합했다. 아래 "중간 이후"는 그 위의 미커밋 변경이다.

## 변경 파일
- `m2a/sim/skill_bench.py`(신규): 스킬 단위 하니스. 부품 P01~P06 × 출발 {left_zone, right_zone, center_zone, 트레이(목적과 다른 트레이)} × 목적 {T1, T2, T3, put_aside→center_zone} × 주변 물체 {0, 3} × 반복 2 = 384회, 시드 `20400+…` 고정(생성기 split 밖, 임의 지정). 팔은 출발 쪽 팔, 중앙·T2는 교대, `layout.reach`에 둘 다 있는 팔만. 1회 = reach_pregrasp → grasp_lift → transport_place|put_aside → 1.5 s 정착 → 독립 GT 판정(트레이: 기존 judge 기준, put_aside: 중심이 center_zone 안 + 발자국 5 mm 이내 + 세워진 높이 ±5 mm + 정지; 모두 임의 지정). 주변 3개 = 출발 영역 1개, 목적 영역 1개(이미 담긴 부품처럼 벽에 붙임, 판재는 yaw ±3°), 아무 데나 1개. `--legacy`는 3라운드 스킬(손목 고정 놓기, 접근 경유점 없음, P05 프로파일 없음) 재현용.
- `m2a/sim/skills.py`: 
  - `transport_place`/`put_aside` v2(`_place_v2`, `_plan_place`): 놓을 때 손 yaw를 자유 변수로 탐색(판재는 최종 yaw를 트레이 장축 x(center_zone은 y) ± {0, .12, .25, .4} rad, 나머지는 30° 간격 12개, 손 회전량 작은 순). 각 yaw마다 빈 자리(다른 물체·트레이 벽 비겹침, 트레이는 벽 쪽부터 채움, 격자 17×27) 최대 3곳에 대해 IK(위 지점 + 4분할 하강) 확인, 하강 경로를 닫힌 손 미리보기로 테이블·트레이 충돌 검사. 릴리스 높이 후보 지지면 위 .006/.016 m, 안 되면 벽 위 .018 m. 하강은 .008 m 더 내려가되 물체가 지지면에 닿으면 멈추고 놓는다. 이송은 들어 올린 뒤 몸 쪽(x −.03, +.02 m) 경유점을 거친다. `layout.reach[arm]`에 목적이 없으면 움직이지 않고 `IK_FAIL`(`events.place_reject='reach_table'`). 어떤 yaw에서도 빈 자리가 없으면 `COLLISION`, 자리는 있으나 IK가 안 되면 `IK_FAIL`. 기존 동작은 `runner.legacy_place=True`로 재현(`_place_v1`).
  - `reach_pregrasp`: pregrasp 위 .08 m 경유점을 먼저 거침(T2 트레이 집기 TIMEOUT 대책). 프로파일 `grasp_dz` 키(선택, 기본 0) 지원.
  - 추가 events: `place_slot`, `place_delta_yaw`, `release_bottom`, `place_touched`, `place_candidates_tried`, `place_free_yaws`, `retreat_reason`. 반환 키·시그니처 변경 없음. `_empty_slot(oid, region)` 기존 호출 결과 동일(선택 인자만 추가).
  - 상수(모두 임의 지정): `PREGRASP_RISE .08`, `PLACE_CLEAR .002`, `CARRY_BOTTOM .10`, `RELEASE_BOTTOMS (.006,.016,None)`, `RELEASE_PRESS .008`.
- `m2a/sim/grasp_profiles.json`: P05 `three_finger_lateral`(3지 닫기 + 그립 프레임 측면 −.02 m 오프셋).
- `m2a/sim/gate_grasp.py`: `PART_IDS`에 P02/P03/P05 추가(시드 10045~10047, 기존 부품 시드 불변), 원통은 yaw 균일. reach 작업은 트레이도 3×3점, `--tag`가 round3가 아니면 `reach_<tag>.jsonl`.
- `m2a/sim/g1_manip_env.py`: head 카메라 위치·pitch(아래 절).
- `m2a/config/layout.json`: `reach_note` 추가(표 자체는 변화 없음).
- `tests/m2a/test_a_round4.py`(신규 4개), `m2a/notes/wsa_round4_profile_sweep.py`, `m2a/notes/wsa_round4_head_visibility.py`, `m2a/notes/img_a/round4_head_*.png`.

## skill_bench: 기준선 vs 최종 (각 칸 n=32, 주변 0 / 주변 3)
기준선 = `--legacy`(3라운드 스킬). 주변 0: `bench_base2.jsonl`(= 처음 측정한 `bench_base.jsonl`과 같은 47/192, 결정적 재현 확인), 최종 `bench_v6.jsonl`. 주변 3: 정의를 최종(벽 붙임) 기준으로 맞춘 `bench_base3.jsonl` vs `bench_v7.jsonl`.

|부품|주변0 기준선|주변0 최종|주변3 기준선|주변3 최종|
|---|---:|---:|---:|---:|
|P01|8|14 (44%)|7|8|
|P02|8|17 (53%)|4|6|
|P03|12|19 (59%)|7|10|
|P04|8|18 (56%)|9|15|
|P05|0|18 (56%)|0|14|
|P06|11|20 (63%)|10|22 (69%)|
|합계|47/192 (24%)|**106/192 (55%)**|37/192 (19%)|**75/192 (39%)**|

단계별 실패(합계):
|단계/코드|주변0 기준선|주변0 최종|주변3 기준선|주변3 최종|
|---|---:|---:|---:|---:|
|reach_pregrasp TIMEOUT|11|0|9|1|
|reach_pregrasp COLLISION|2|5|5|6|
|grasp_lift GRASP_SLIP|55|33|66|53|
|place IK_FAIL|51|17|50|7|
|place COLLISION(빈 자리 없음 포함)|14|5|12|34 (그중 기하적으로 빈 자리 없음 33)|
|place GRASP_SLIP|8|7|9|11|
|place TIMEOUT|0|3|0|1|
|judge(놓은 뒤 판정 탈락)|4|16|2|5|
- 목적·출발별(`bench_v5_summary.json`, 주변0+주변3 합, 주변3은 벽 붙임 이전 정의): 목적 T1 46/96, T2 51/96, T3 47/96, put_aside 18/96. 출발 center 54/96, right 46/96, left 35/96, 트레이 27/96.
- 주변3에서 "빈 자리 없음" 33회는 목적 트레이(또는 center_zone)에 이미 물체가 있어 판재가 들어갈 발자국이 기하적으로 없는 경우다(`place_free_yaws=0`). 이를 빼면 75/159(47%). 트레이 안쪽 폭 .13 m에 P01/P02 두 장(.12 m)을 넣으려면 먼저 놓인 판재가 벽에 붙고 yaw 1° 이내여야 한다(산수). center_zone(.08×.24)은 P01 하나만 들어간다.
- **목표(임의 지정) 미달**: 주변0 ≥80%는 6부품 모두 미달(44~63%), 주변3 ≥60%는 P06(69%)만 통과.

## 파지 게이트 (gate_grasp, 공식 방식, 측면 좁은 샘플, 좌우 10회씩)
|부품|성공|Wilson 95%|weld 시 엄지|실패|원자료|
|---|---:|---:|---:|---|---|
|P01|17/20|64.0–94.8%|15|GRASP_SLIP(lift) 3|`gate_round4_P01_P-gate_00-20.jsonl`|
|**P02**|17/20|64.0–94.8%|14|GRASP_SLIP(lift) 3|`gate_round4_P02_P-gate_00-20.jsonl`|
|**P03**|20/20|83.9–100%|20|-|`gate_round4_P03_P-gate_00-20.jsonl`|
|P04|19/20|76.4–99.1%|19|GRASP_SLIP(closure) 1|`gate_round4_P04_P-gate_00-20.jsonl`|
|**P05**|20/20|83.9–100%|20|-|`gate_round4_P05_P-gate_00-20.jsonl`|
|P06|20/20|83.9–100%|20|-|`gate_round4_P06_P-gate_00-20.jsonl`|
- P02/P03은 P01과 같은 기본 3지 프로파일과 중앙 판재 heading 우선순위를 그대로 쓴다(새 프로파일 없음). P01/P04/P06은 pregrasp 경유점 추가 후 회귀 확인용 재측정(3라운드 18/17/20과 CI 겹침).
- P05: 기본(중앙 정렬) 3지는 손이 테이블에 먼저 닿아 물체가 손가락 닫힘 영역 아래에 남고, 닫으면 손가락이 위로 지나가 weld 후 접촉 0 → SLIP(진단: palm 상대 y −.098, 허용 −.09). 스윕(`round4_sweep_P05.jsonl`, 12샘플씩): 기본 0/12, P04식 핀치 변형 18종 0~3/12, 3지 측면 오프셋 ±.02~.025에서 8~10/12 → −.02 채택(−.03은 1/12로 급락하므로 경계에서 떨어진 값, 임의 지정). P05 게이트의 lift 중 최소 접촉은 20회 모두 1개(weld가 붙잡는 상태)라 마찰 파지로 읽으면 안 된다.
- 게이트는 측면 영역 좁은 샘플이다. 벤치에서 P05는 트레이 출발 집기가 약하다(주변0 GRASP_SLIP 8 중 다수가 트레이·중앙).

## head 카메라 변경 (임의 지정, 실제 G1 헤드 카메라와 다름)
- 전: torso 기준 pos `(.095,0,.37)`, 아래로 46°, fovy 83 → 월드 높이 1.207 m(테이블 위 .31 m). 후: pos `(.095,0,.55)`(월드 1.387 m), 아래로 75°, fovy 83 유지, 몸통 고정 유지, 렌더 480×640·API 불변.
- 투영 확인(`cam.py` 방식, 결과 `round4_head_projection_after.txt`): 영역 3개·트레이 3개 꼭짓점 + 측면 영역 꼭짓점 6 cm 위까지 28개 점. 전: 8개 이미지 밖(측면 영역 바깥 y 쪽, 예 left_zone (−.20,.46) u=−169). 후: 0개 밖, 최소 여유 약 26 px. 탐색: 높이 .37/.45/.55/.65 × x 4값 × pitch 40~85° × fovy 83~130에서 fovy를 안 바꾸고 다 들어오는 가장 낮은 높이가 .55.
- 가시성(`round4_head_visibility.jsonl`, dev 10000~10079, perception_pose 후 세그멘테이션 픽셀): 512물체 중 0픽셀 46→0, 50픽셀 미만 86→0. 대신 물체당 픽셀 중앙값 2740→1415(멀어진 만큼 해상도 손해). 이미지 아래쪽 약 1/3에 로봇 머리 윗면이 보인다(`img_a/round4_head_L2_10000*.png`). 기본 자세에서는 손이 측면 영역 일부를 가리므로 인식 키프레임은 perception_pose 사용 전제.
- **G에 영향**: head 영상 기하가 바뀌었으므로 G의 DINOv2 kNN 갤러리·plateau 임계·지표는 재생성·재측정이 필요하다(추정). `tests/m2a` G 테스트는 통과.

## reach 표 재측정 (`reach_round4.jsonl`, 영역 3×3, 트레이 내부 .03 안쪽 3×3, 16 yaw, 저점·10 cm 위 IK)
|팔|left_zone|right_zone|center_zone|T1|T2|T3|
|---|---:|---:|---:|---:|---:|---:|
|left|9/9|3/9|9/9|9/9|9/9|7/9|
|right|3/9|9/9|9/9|7/9|9/9|9/9|
과반 규칙(임의 지정)으로는 기호 reach 표가 바뀌지 않는다(layout `reach`는 그대로, `reach_note`만 추가). 반대편 끝 트레이(left→T3, right→T1)는 점 2개가 정적 IK 불가라 개별 자세 `IK_FAIL`이 날 수 있다. 실행 시 거부는 표 기준으로만 한다.

## 테스트
`python -m pytest tests/m2a -q` → 152 passed, 1 skipped, 1 warning(Dash 플러그인). 신규 `test_a_round4.py`: head 투영 전 꼭짓점 이미지 안, 판재 놓기 yaw가 트레이 장축, 벤치 시행 결정성·팔 배정, reach 표 밖 트레이 거부 + T1 실제 배치 판정 통과.

## 남은 문제 (층별)
1. 파지(grasp_lift GRASP_SLIP, 최대 원인): 주변0 33, 주변3 53. weld 후 lift 중 손끝 접촉이 0개로 200 ms 이어져 해제되는 경우가 대부분. 트레이 안 판재(index+middle만 접촉)와 주변 물체가 손가락 옆에 있을 때 많다. 규칙(P-gate 정의)은 E·F와의 계약이라 바꾸지 않았다. 다음 후보: 트레이 안 판재 전용 접근(벽 쪽 대각), 닫힘 후 추가 조임, 주변 물체 있을 때 접근 heading에서 이웃 쪽 회피.
2. 놓기 후 판정: P04 put_aside는 놓기까지 간 10회 중 9회 쓰러짐(`bench_v4.jsonl`, `upright`, 9회 모두 하강 중 지지면 접촉 감지 안 됨 = 다월이 손 안에서 기운 것으로 추정). 트레이는 높이 판정이 너그러워 통과. P06 put_aside는 놓은 뒤 2~8 cm 미끄러짐(발자국 판정 탈락).
3. put_aside 공간: center_zone은 P01/P02 판재에 사실상 IK·기하 불가(폭 방향 손 yaw가 중앙에서 IK 실패, 판재 길이 때문에 yaw ±6° 밖은 안 들어감). E의 복구 순서(center → 그 팔 영역)를 유지해야 한다.
4. 트레이 용량: 안쪽 .24×.13에 판재 두 장은 여유 1 cm. 이미 들어 있는 물체가 비뚤면 빈 자리가 없다(주변3 33회). 트레이 안쪽 y를 .15로 넓히는 것을 메인/C에 제안(계획·생성기·판정 영향 있음, 결정 필요).
5. 트레이 출발 집기 27/96으로 가장 약함(GRASP_SLIP 35, pregrasp COLLISION 10). pregrasp TIMEOUT은 경유점으로 11→0이 됐으나 벽 충돌 거부가 남음.
6. 팔 링크 충돌 off(V-A D4)는 그대로.
7. 벤치 판정 상수·주변 물체 배치 규칙·시드는 임의 지정이고 n=32/칸이라 부품별 CI가 넓다(예: 18/32 → Wilson 약 39–71%).

## 면접 설명 (3줄)
- 무엇: 집기→놓기 1사이클을 부품×출발×목적×주변 물체로 고정 시드 384회 돌려 단계별 실패 코드를 세는 스킬 벤치를 만들고, 놓기를 "손 yaw·빈 자리·릴리스 높이"를 IK로 함께 탐색하는 방식으로 바꿨다.
- 왜: 계획·디스패처가 맞아도 전체 성공 0/60이었는데 원인이 어느 스킬 단계인지 숫자로 보이지 않았고, 집을 때 손목 방향을 놓을 때도 고정한 것이 IK 실패의 주원인이었다(place IK_FAIL 51→17).
- 대안 대비: 전체 에피소드 배치보다 빠르고 원인 분리가 명확하지만, 다물체 순서 효과·재계획은 보지 못한다. 탐색형 놓기는 IK 호출이 늘어(후보 최대 수십 회) 스킬 시간이 길어진다.

# A 작업 보고 5라운드

## 변경 파일과 트레이 폭
- `m2a/config/layout.json`: T1~T3 내부 `.24 × .13 → .24 × .14 m`(임의 지정). 폭 방향 외벽 간격 8 mm, 좌우 영역과 외벽 간격 4 mm, 중앙 영역과 외벽 x 간격 19 mm. 기존 reach 표/판정 허용치 미변경. 판재 두 장 폭 .12 기준 명목 여유 10→20 mm. 생성기·판정 코드 미수정.
- `m2a/sim/g1_manip_env.py`: 빈 손 파킹/복원에 충돌 미리보기, `m2a/sim/skills.py`: 접근·닫힘 요청 시점·정착 변경. `tests/m2a/test_a_round5.py`: 외벽·영역 비겹침 및 seed 10000 pregrasp→파킹→복원 회귀 테스트. `m2a/notes/wsa_round5_perception_return.py` 및 `m2a/notes/wsa_gate_raw/{round5_perception_return,bench_r5_final}.jsonl`: 재현/원자료.

## perception_pose 복귀
- dev 10000 L2 standard, 왼팔 pregrasp 성공 o0/o1/o2/o3/o6에서 전 버전 정지 재현. 목표 각 자체는 충돌이 없고 손 `z ≈ -0.171 m`(테이블 좌표). 그러나 관절 직선 보간 중 손/손가락이 테이블 상판, T1 벽·바닥에 걸렸다. 예: o0에서 어깨 피치 +25 Nm, 손목 피치 +5 Nm로 힘 한계에 도달하며 1200스텝 추가 후에도 손 z=.068 m. o2는 테이블 접촉, z=.041 m. 관절 한계나 닫힌 손 자체가 이 5건의 원인은 아니다.
- 현재 관절부터 같은 파킹 자세까지 실제 고정물/물체와의 손 충돌을 MuJoCo preview에서 확인한다. 직선 경로가 막히면 자세 유지 상승과 팔꿈치 경유 후보(임의 지정)로 그래프를 탐색하고, 경로가 없으면 RuntimeError. 이동은 물리 스텝으로만 수행하고 qpos/물체를 순간이동시키지 않는다. 관절 이동량에 따라 과속을 막고 경유점마다 안정화. 시그니처/토큰 형식과 빈손 제한 유지. 같은 o0/o1/o2/o3/o6 파킹 후 최대 q 오차 각각 약 .005/.005/.008/.002/.008 rad.
- 렌더 판정: 동일 상태에서 헤드 세그멘테이션을 정상/팔 가림 제거 2회 렌더하며, 정상 영상의 팔·손 픽셀과 팔 제거 영상의 물체 실루엣 교집합이 0이어야 성공. 이 지표는 물체를 안 가리는 팔 phantom을 직접 세지 않으므로 q 오차도 함께 제시. 측정은 개루프 pregrasp 성공 건만 해당, 실패/보유 상태로 일반화하지 않는다.

## 파지 미끄러짐 분류 및 변경
`bench_v6.jsonl` 주변0, `bench_v7.jsonl` 주변3 기준(두 파일 모두 `m2a/notes/wsa_gate_raw/`):
- `grasp_lift/GRASP_SLIP` 33/53. 부품 P01 6/10, P02 8/11, P03 3/5, P04 4/8, P05 8/15, P06 4/4. 출발 left 6/14, right 6/11, center 6/9, tray 15/19. 트레이 출발 중 판재의 미끄러짐은 두 주변 설정 모두 남는다.
- 닫힘(미부착) 16/16, 들어 올리기 17/37. 부착 손끝 검지+중지 13/23, 엄지+검지 3/11, 세 손가락 1/3; 미부착 16/16. 이는 실패 사례 내 집계로 손끝 조합만의 인과 증거는 아니다.
- 주변3 근접도(초기 장면 XY 중심 간 최근접 거리, 경계 8/12 cm 임의 지정, 파지 성공/미끄러짐만 분모): <8 cm 28/69, 8~12 cm 22/96, ≥12 cm 3/20. 위치·부품 혼입이 있어 상관만 보고한다.
- O0 이웃 방향 페널티(거리 12.5 cm/가중치 2.8 임의 지정), 트레이 판재는 가장 가까운 벽의 반대편에 12 mm 이동하는 접근과 기존 무이동 접근을 함께 탐색한다. 판재 좁은 폭 방향 우선, 기존 벽 충돌 미리보기 유지. 판재 상승 후보 6/12/24 mm(임의 지정). O3 접근은 이웃 GT를 사용하지 않는다. 닫힘 속도/순서는 유지하고, 명령이 최종 닫힘 값에 도달한 뒤에만 부착 요청. P-gate = GT 보조 weld 파지 근사. 부착/해제 판정 규칙과 P-oracle/legacy의 기존 부착 요청 시점은 변경하지 않았다.

## 배치 안정
- P04 put_aside에서 실제 다월 축(배치에 기존부터 쓰는 시뮬 GT 사용)이 수직이 되도록 최종 손 방향/오프셋을 함께 회전(최대 0.52 rad 임의 지정). 개방 뒤 35 mm 수직 후퇴를 먼저 시도(임의 지정)하고 기존 경유점으로 복귀. 손가락 순차 개방은 채택하지 않았다.
- P06은 놓기 직전 기존 제어 목표에서 .24 s 더 대기(임의 지정); 대기 중 부착이 풀리면 같은 실패 반환. 릴리스 시 물체 속도를 events `release_speed`에 추가.

## 테스트
`python -m pytest tests/m2a -q`: 171 passed, 1 skipped, 1 warning(Dash 플러그인), 23.92 s. C 범위 코드 수정 없음.

## 복귀 영상 및 스킬 벤치 결과
- `round5_perception_return.jsonl`: dev 10000~10011 L2 standard, 양팔 pregrasp 성공 직후 팔/손의 물체 가림 0픽셀: 직선 복귀 **13/31** → 수정 **31/31**. 최악 가림 2279→0픽셀. 최악 파킹 q 오차 1.660→0.009 rad, 복원 q 오차 최대 0.005 rad.
- 1사이클(O0, P-gate = GT 보조 weld 파지 근사). 기존 `bench_v6.jsonl`(주변0)·`bench_v7.jsonl`(주변3)와 현재 `bench_r5_final.jsonl`/`bench_r5_final_summary.json`의 동일 시드 집합 확인. 트레이 폭 변경으로 생성된 좌표·이웃 배치는 달라지며 이번 수치는 폭과 스킬 변경의 결합 효과다.

|부품|주변0 이전|주변0 현재|주변3 이전|주변3 현재|
|---|---:|---:|---:|---:|
|P01|14/32|20/32|8/32|15/32|
|P02|17/32|16/32|6/32|15/32|
|P03|19/32|20/32|10/32|14/32|
|P04|18/32|21/32|15/32|17/32|
|P05|18/32|19/32|14/32|14/32|
|P06|20/32|24/32|22/32|23/32|
|합계|106/192|120/192|75/192|98/192|

|단계 / 실패 코드|주변0 이전|주변0 현재|주변3 이전|주변3 현재|
|---|---:|---:|---:|---:|
|reach_pregrasp / COLLISION|5|3|6|6|
|reach_pregrasp / TIMEOUT|0|0|1|1|
|grasp_lift / GRASP_SLIP|33|31|53|42|
|place / COLLISION|5|2|34|22|
|place / GRASP_SLIP|7|10|11|4|
|place / IK_FAIL|17|12|7|8|
|place / TIMEOUT|3|2|1|1|
|judge|16|12|4|10|

- 주변3 배치 빈 자리 없음: 33→19건. 동일 기준으로 출발 트레이 최종 성공: 33/96→43/96. 기존 27/96은 주변 배치 정의가 다른 v5 비교라 제외한다.
- `P04` put_aside에서 판정까지 도달한 건 중 `upright` 탈락 9/10→12/14. 중간 실패로 표본 구성이 달라지고 직접 원인 분리는 하지 않았다.
- `P06` put_aside에서 판정까지 도달한 건 중 `footprint_inside` 탈락 6/11→6/13. 중간 실패로 표본 구성이 달라지고 직접 원인 분리는 하지 않았다.

## 남은 문제
- 목표(임의 지정) 주변0 ≥150/192, 주변3 ≥120/192 대비 주변0 120/192(미달), 주변3 98/192(미달). 남은 SLIP을 물체 축·접촉 방향별로 분리해 추가 튜닝해야 한다. 이번 작업에서는 GT 보조 weld 파지 근사 규칙 자체를 바꾸지 않았다.
- 파킹 측정은 열린 빈손의 reach_pregrasp 직후만 포함한다. 트레이 벽·물체가 모두 막는 상태에서 복원 경로 없음은 가능하며, O3 에피소드 호출부에서는 복원 예외 완화가 별도 과제다.

## 면접 설명
- 파킹을 단순 관절 보간에서 충돌을 확인하는 경유 경로로 바꿨고, 헤드 영상 픽셀 가림과 관절 오차를 함께 검증했다.
- 파지·설치는 고정 시드 벤치에서 실패를 손끝 조합과 단계로 나눠 분석했다.
- 규칙은 유지했지만 레이아웃과 스킬을 함께 바꾼 실험이므로 개별 효과까지 입증하지는 않는다.

# 6라운드 (2026-11-28, 작업자 A6)

모든 벤치 수치는 O0, **P-gate(GT 보조 weld 파지 근사)**다. 부착·해제 기준, 판정, 벤치 시드, 레이아웃은 그대로다. 실물 마찰 파지 성능으로 해석하지 않는다.

## 변경 파일·접근 변형
- `m2a/sim/skills.py`: 접근각 지정, 파지 닫힘·부착 요청, P04/P06 치우기 안정화 후보와 진단 이벤트. `tests/m2a/test_a_round6.py`: O0/O3 원통에서 명시 yaw 적용 및 유한값 검사(중간 병합). `m2a/notes/wsa_round6_release_diag.py`: 동일 시드 릴리스 추적. 보고/원자료는 `m2a/notes/wsa_report.md` 및 `m2a/notes/wsa_gate_raw/bench_r6_*.jsonl`/`*_summary.json`.
- 추가 인자: `SkillRunner.run(skill, arm, oid=None, target=None, *, obj_pose_T=None, approach=None)`. `approach`는 절대 테이블 yaw(rad). 지정 각만 후보로 허용(허용오차 0, 임의 지정), 그 각에서 높이·오프셋·IK·충돌 검사와 기존 점수 유지. `None`은 기존 접근 선택; O0는 GT oid 유지. O3 `grasp_lift`는 입력 자세로 다시 계획하므로 두 번 호출할 경우 같은 값을 각각 넘긴다. 선택한 실제 각은 `events['approach_yaw']`. 반대 방향은 `previous_yaw + math.pi`; 문자열 `flip`은 추가하지 않았다.
- 기존 `obj_pose_T['yaw']`는 박스의 후보 기준 yaw만 바꾸고 선택각을 보장하지 않으며, 원통 기준 yaw에는 사용되지 않는다. 접근 API는 메인에 즉시 전달했고 중간 병합됐다(`ada408b`, 메인 보고 기준).

## 배치 안정 진단 및 변경
원자료 `bench_r6_release_diag_baseline.jsonl` 및 `bench_r6_release_diag_tune.jsonl`. R5 put_aside 판정까지 간 P04 14건과 P06 13건을 고정해서 추적했다. `up`은 물체 대칭축 z 성분의 절댓값(1=수직), `touch`는 고정물 접촉이다. 진단으로 개방과 후퇴 시간대를 분리했지만 중력과 손끝 충격의 개별 인과까지 분리하지는 못했다.
- **P04**: 기존 2/14 통과. 릴리스 전 `up` 중앙값 .775, 개방 120 ms 및 본 후퇴 전 XY 이동 중앙값 21.7 mm(후퇴 중 12.5 mm). 예: seed 23520은 .752→.017, seed 24121은 .981→.396으로 손이 후퇴하기 전에 무너졌다. 기존 `z`는 대부분 .029~.033 m(직립 중심 .030 m)여서 높이만의 문제로 볼 수 없다. 이미 기울어 있고 개방 때 더 넘어지는 것이 관측됐다. 손끝 하중 해제와 중력이 기여한다는 것은 추정이다.
- **P06**: 기존 7/13 통과; footprint 탈락 6건은 릴리스 전 모두 접촉. 릴리스 전 `up` 중앙값 .876. XY 이동 중앙값은 개방 구간 18.0 mm, 후퇴 구간 2.1 mm. seed 25920은 본 후퇴 전에 102 mm 이동, 25921은 개방 111 mm + 후퇴 163 mm. 접촉만으로 바닥 지지가 안정적이라고 볼 수 없다.
- 후보 구현: P04/P06 put_aside의 계획에 실측 손 자세와 물체 축을 사용해 기울기를 보정. 바닥 위 3 mm부터 하강 후보 탐색, 추가 하강 최대 3 mm, 240 ms 정지 후 지지 재확인 및 `release_support` 기록, 중지→검지→엄지 순서(각 40 ms)로 개방하고 35 mm 수직 후퇴부터 시도. 수치 임의 지정. 무접촉 시 기존 높은 릴리스 fallback은 남아 있다.
- 고정 부분집합에서 P04 `up` .775→.996이나 접촉 없이 푼 건 3→10, 통과 2→3/14. P06 `up` .876→.994이나 통과 7→5/13(회귀). 기울기 보정이 손·테이블 저점 IK/충돌 조건을 어렵게 만들어 공중 릴리스로 이어지는 사례가 남았다(P04 일부 중심 높이 .07~.10 m). 개선 실패를 숨기지 않았고, 안정화 후보는 기본 동작으로 병합 권장하지 않는다.

## GRASP_SLIP 분류와 변경
`bench_r5_final.jsonl` 기준 `grasp_lift/GRASP_SLIP` 주변0/3 총 31/42회.
- 부품 P01 5/10, P02 9/7, P03 5/5, P04 4/4, P05 7/13, P06 1/3. 출발 왼쪽 3/14, 오른쪽 6/10, 중앙 6/8, 트레이 16/10.
- 부착 전 closure 13/22, 부착 후 lift 해제 18/20. 부착 손끝 없음 13/22, 검지+중지 8/8, 검지+엄지 0/4, 3지 10/8. 즉 3지 부착도 들어 올리는 동안 접촉을 잃었으며 손끝 수 자체는 안정성 보장이 아니다. R5 데이터에 정확한 weld 시간 값은 없어 closure/lift 구간과 부착 손끝으로 나눴다.
- 주변3 XY 최근접 거리 `<8`, `8~12`, `≥12 cm`(구간 임의 지정): 파지 성공 또는 SLIP까지 간 분모로 각각 25/75, 16/92, 1/18. 장면 초기 중심 거리이고 부품·위치가 섞여 있어 인과가 아니다.
- 두 큰 실패군을 겨냥한 후보: (1) 기본 프로파일이 첫 명령에서 열린 엄지 관절을 0 쪽으로 급히 이동시키던 대신 열린 상태부터 보간 (부착 전 실측 접촉 보존 목적). (2) 닫힘 최종값 이후 엄지와 대향 접촉부터 부착 요청, 없으면 끝 40 ms 동안 기존 2지 규칙 요청 허용(임의 지정). `weld_close_time_s` 진단 추가. GATE_RULES 및 `attach()`/해제 조건 변경 없음. `P-phys`, `P-oracle`, legacy 파지에 이 변경을 적용하지 않는다.

## 테스트 및 남은 문제
`python -m pytest tests/m2a -q`는 접근 API만 적용 시 177 passed, 1 skipped, 1 warning (28.61 s), 6라운드 후보 적용 시 177 passed, 1 skipped, 1 warning (43.59 s). 앞으로는 저점에서 손-테이블 간섭을 줄이는 접근/재파지 기하가 우선이며, 손가락별 힘·각속도 계측으로 개방 순서를 분리 검증할 필요가 있다. 고정 시드 벤치는 연속 다단계 및 B4 재시도 성능을 검증하지 않는다.

## 면접 설명
- 릴리스 전·개방 후·후퇴 후를 시뮬에서 각각 계측해, 쓰러짐이 후퇴보다 먼저 시작한 사례를 잡았다.
- 손과 물체의 실측 상대 자세로 보정했지만 탁상 저점에서 손과 환경이 간섭해 공중 릴리스가 늘었다. 자세 오차 줄이기와 실제 차분 배치 성공은 다른 문제였다.
- 재시도가 인식 pose를 바꾸지 않고 다른 손 방향을 시험할 수 있도록 API로 분리했다.

## skill_bench 동일 시드 전후

원자료: `m2a/notes/wsa_gate_raw/bench_r5_final.jsonl` ↔ `bench_r6_final.jsonl` 및 완료 시 각각의 `*_summary.json`. 동일 장면 명세 확인 384/384.

|부품|주변0 R5→R6|주변3 R5→R6|
|---|---:|---:|
|P01|20/32 → 18/32|15/32 → 14/32|
|P02|16/32 → 17/32|15/32 → 16/32|
|P03|20/32 → 18/32|14/32 → 14/32|
|P04|21/32 → 22/32|17/32 → 17/32|
|P05|19/32 → 21/32|14/32 → 14/32|
|P06|24/32 → 23/32|23/32 → 17/32|
|합계|120/192 → 119/192|98/192 → 92/192|

|고장 단계 / 코드|주변0 R5→R6|주변3 R5→R6|
|---|---:|---:|
|grasp_lift / GRASP_SLIP|31→37|42→46|
|judge|12→15|10→15|
|place / COLLISION|2→4|22→20|
|place / GRASP_SLIP|10→2|4→4|
|place / IK_FAIL|12→12|8→7|
|place / TIMEOUT|2→0|1→1|
|reach_pregrasp / COLLISION|3→3|6→6|
|reach_pregrasp / TIMEOUT|0→0|1→1|

- 주변0 closure: 미부착: 13→30.
- 주변0 lift: 부착 후 접촉 끊김: 18→7.
- 주변3 closure: 미부착: 22→35.
- 주변3 lift: 부착 후 접촉 끊김: 20→11.

- P04 put_aside `upright` 탈락(판정 도달만): 12/14→9/13.
- P06 put_aside `footprint_inside` 탈락(판정 도달만): 6/13→7/13.
- 트레이 출발 1사이클: 43/96→52/96.
- 목표(임의 지정) 주변0 ≥150/192: 미달; 주변3 ≥125/192: 미달.
- **병합 판단:** 이미 병합한 접근 API는 유지하고 파지·배치 후보 변경은 기본 동작에 병합하지 않는다. 파지 변경 후 부착 이후의 SLIP은 줄었지만 미부착이 더 크게 늘었다(두 변경 결합 실험으로 개별 원인 단정 불가). 트레이 출발은 개선됐으나 전체 7건 감소 및 주변3 P06 6건 감소를 상쇄하지 못했다. 진단과 원자료는 보존한다.

# 7라운드(연구실 PC)

- 사전 등록 (후보 실행 전): 튜닝 base seed 20400, 보류 base seed 30400 (임의 지정), 나머지 생성 규칙과 6 부품 × 4 출발 × 4 도착 × 2 주변 조건 × 2 반복 동일. 보류 384개 시드를 수치 오름차순, UTF-8 십진수 한 줄씩, LF 및 마지막 LF 포함으로 직렬화한 SHA-256: `f196c6abcdc69751931a4a0c62baee020c54dcfb59b7c1565795c3c116f7f4d1`.

## R7 기준선 및 후보
- 모든 수치는 O0, **P-gate(GT 보조 weld 파지 근사)**의 시뮬레이션 한 사이클이다. 실물 마찰 파지 성능이 아니다.
- 연구실 PC `ef486e0`(스킬은 `dcfbc07`과 동일), MuJoCo 3.17.0, NumPy 2.5.3, 반복 2, 작업자 3. R5와 시드·장면 명세·팔이 384/384 일치하지만 성공률은 주변0 `120→119/192`, 주변3 `98→100/192`. 마지막 A6 접근 API는 `approach=None`인 벤치의 후보를 바꾸지 않는다. 엔진·수치 환경 차이 가능성은 있지만 R5 환경을 이 PC에 고정해 차이를 재현하지 않았으므로 원인은 미확정이다. 이후에는 실측 연구실 기준선을 사용했다.
- 연구실 기준선 `grasp_lift/GRASP_SLIP` 32/44건(주변0/3) 중 닫힘 미부착 13/21건, 상승 중 19/23건. `place/IK_FAIL` 12/8건. 첫 후보는 전체 파지 실패가 아닌 상승 구간만 겨냥했다.
- 후보 `--continuous-lift`: 중간 상승 경유점 두 곳의 .40 s 정착을 생략하고 기존 .24 s 명령 보간을 연결한다(기존 400 ms × 2 제거). 마지막 정착·추종 검사, 경로 중 고정물 충돌 검사, weld 접촉 감시·해제·슬립 판정은 유지한다. 중간 두 점에서 정착 전 추종 오차를 평가하지 않으므로 추종과 종료 시점이 달라질 수 있다. 기존 폐루프 제어와 접촉은 그대로며 자이로/가속도 제어를 새로 구현한 것은 아니다.
- 후보는 벤치 옵션이며 P-gate의 비legacy 동작에만 적용한다. 기본 `SkillRunner`, P-phys, P-oracle, P-gate-strict, legacy, `GATE_RULES`, `attach()`, 해제 판정 및 독립 성공 판정을 변경하지 않았다.
- 원자료 `wsa_gate_raw/bench_r7_{base,continuous}_{0,3}.jsonl` 및 `bench_r7_screen_*.jsonl` 및 `_summary.json`. `wsa_r7_compare.ps1`이 시드·팔·장면 쌍체를 검증해 아래 표를 재생성한다.
- 재현: `systemd-run --user --unit=m2a-a7-repro -p MemoryMax=5G bash /home/user/work/rp_m2a_a7/m2a/notes/wsa_r7_run.sh all`. `baseline`, `test`, `tuning`, `screen`, `full <후보>`, `holdout <튜닝 통과 후보>`로 단계 선택 가능. `all`은 전체 테스트와 첫 튜닝만 수행하며 보류 결과는 생성하지 않는다. 벤치는 measure 락 아래 조건별 최대 290 s, 작업자 3. EGL 테스트는 measure → GPU 락 순서.

## 후보 간 쌍체 진단 및 후속 선별
- 첫 후보, 주변0: 성공→실패 11개 중 `grasp_lift/GRASP_SLIP` 3개, `place/COLLISION` 4개, `place/GRASP_SLIP` 1개, 독립 판정 3개. 실패→성공은 3개. 종점 설치 계획이 달라진 사례(seed 21800, 21920, 23640)와 슬롯·회전이 같아도 배치 결과가 달라진 사례(seed 23481, 24480, 25600)가 모두 있었다. 상승에서 바뀐 손-물체 상태가 이후 계획과 물리에 전달되는 경로와 일치하지만, 상승 종점의 상대 자세·각속도를 계측하지 않았으므로 단일 원인으로 확정하지 않는다.
- `short_hold`: 최저 상승 경유점 정착만 400→160 ms(임의 지정), 중간·최종 나머지 정착과 각 경유점 자체의 추종 검사를 유지. 첫 후보보다 손-물체 상태 변화를 제한하려는 변형이다.
- `lower_carry`: 기본 배치 계획이 없고 빈 슬롯은 존재할 때만 운반 기준 높이를 100→75 mm(임의 지정)로 낮춰 탐색. 물체 지지면·릴리스 높이·충돌 검사·정착 조건에는 손대지 않았다. 원래 계획이 있는 장면에는 개입하지 않는다.
- `short_hold` 선별 48개는 각 부품·주변 조건당 4개로, 반복 0에서 출발·도착 인덱스의 대각선, 주변3은 도착 인덱스 +1 순환으로 고정했다. 이 표본에 `place/IK_FAIL`이 없어 `lower_carry`는 별도로 튜닝 기준선의 해당 실패 전수(12/8건)만 선별한다. 이는 의도적으로 실패 조건에 한정한 비교이며 전체 성공률 표본이 아니다. 보류셋은 튜닝 통과 후보만 실행한다.

## R7 결과 자동 집계

### historical → base
- 주변 0: 동일 seed/장면/팔 192/192, 실패→성공 1, 성공→실패 2, stage 또는 reason 변경 5.
|부품|기준선|후보|순증|
|---|---:|---:|---:|
|P01|20/32|20/32|0|
|P02|16/32|16/32|0|
|P03|20/32|20/32|0|
|P04|21/32|20/32|-1|
|P05|19/32|19/32|0|
|P06|24/32|24/32|0|
|합계|120/192|119/192|-1|
|실패 단계/코드|기준선|후보|
|---|---:|---:|
|grasp_lift/GRASP_SLIP|31|32|
|judge|12|12|
|place/COLLISION|2|3|
|place/GRASP_SLIP|10|9|
|place/IK_FAIL|12|12|
|place/TIMEOUT|2|2|
|reach_pregrasp/COLLISION|3|3|
|grasp_lift/GRASP_SLIP (closure)|13|13|
|grasp_lift/GRASP_SLIP (lift)|18|19|
|grasp_lift/GRASP_SLIP (post_lift)|0|0|

- P04 put_aside, 판정 도달 중 upright 또는 footprint 실패: 6/7 → 6/7 (도달 집합은 같지 않을 수 있음).
- P06 put_aside, 판정 도달 중 upright 또는 footprint 실패: 5/7 → 5/7 (도달 집합은 같지 않을 수 있음).

- 주변 3: 동일 seed/장면/팔 192/192, 실패→성공 2, 성공→실패 0, stage 또는 reason 변경 5.
|부품|기준선|후보|순증|
|---|---:|---:|---:|
|P01|15/32|15/32|0|
|P02|15/32|15/32|0|
|P03|14/32|14/32|0|
|P04|17/32|18/32|1|
|P05|14/32|15/32|1|
|P06|23/32|23/32|0|
|합계|98/192|100/192|2|
|실패 단계/코드|기준선|후보|
|---|---:|---:|
|grasp_lift/GRASP_SLIP|42|44|
|judge|10|9|
|place/COLLISION|22|19|
|place/GRASP_SLIP|4|4|
|place/IK_FAIL|8|8|
|place/TIMEOUT|1|1|
|reach_pregrasp/COLLISION|6|6|
|reach_pregrasp/TIMEOUT|1|1|
|grasp_lift/GRASP_SLIP (closure)|22|21|
|grasp_lift/GRASP_SLIP (lift)|20|23|
|grasp_lift/GRASP_SLIP (post_lift)|0|0|

- P04 put_aside, 판정 도달 중 upright 또는 footprint 실패: 6/7 → 6/7 (도달 집합은 같지 않을 수 있음).
- P06 put_aside, 판정 도달 중 upright 또는 footprint 실패: 1/6 → 1/6 (도달 집합은 같지 않을 수 있음).


### base → continuous
- 주변 0: 동일 seed/장면/팔 192/192, 실패→성공 3, 성공→실패 11, stage 또는 reason 변경 25.
|부품|기준선|후보|순증|
|---|---:|---:|---:|
|P01|20/32|19/32|-1|
|P02|16/32|15/32|-1|
|P03|20/32|18/32|-2|
|P04|20/32|18/32|-2|
|P05|19/32|19/32|0|
|P06|24/32|22/32|-2|
|합계|119/192|111/192|-8|
|실패 단계/코드|기준선|후보|
|---|---:|---:|
|grasp_lift/GRASP_SLIP|32|30|
|judge|12|16|
|place/COLLISION|3|6|
|place/GRASP_SLIP|9|11|
|place/IK_FAIL|12|13|
|place/TIMEOUT|2|2|
|reach_pregrasp/COLLISION|3|3|
|grasp_lift/GRASP_SLIP (closure)|13|13|
|grasp_lift/GRASP_SLIP (lift)|19|17|
|grasp_lift/GRASP_SLIP (post_lift)|0|0|

- P04 put_aside, 판정 도달 중 upright 또는 footprint 실패: 6/7 → 6/7 (도달 집합은 같지 않을 수 있음).
- P06 put_aside, 판정 도달 중 upright 또는 footprint 실패: 5/7 → 5/7 (도달 집합은 같지 않을 수 있음).

- 주변 3: 동일 seed/장면/팔 192/192, 실패→성공 3, 성공→실패 3, stage 또는 reason 변경 15.
|부품|기준선|후보|순증|
|---|---:|---:|---:|
|P01|15/32|15/32|0|
|P02|15/32|16/32|1|
|P03|14/32|13/32|-1|
|P04|18/32|17/32|-1|
|P05|15/32|16/32|1|
|P06|23/32|23/32|0|
|합계|100/192|100/192|0|
|실패 단계/코드|기준선|후보|
|---|---:|---:|
|grasp_lift/GRASP_SLIP|44|36|
|judge|9|8|
|place/COLLISION|19|23|
|place/GRASP_SLIP|4|7|
|place/IK_FAIL|8|9|
|place/TIMEOUT|1|2|
|reach_pregrasp/COLLISION|6|6|
|reach_pregrasp/TIMEOUT|1|1|
|grasp_lift/GRASP_SLIP (closure)|21|21|
|grasp_lift/GRASP_SLIP (lift)|23|15|
|grasp_lift/GRASP_SLIP (post_lift)|0|0|

- P04 put_aside, 판정 도달 중 upright 또는 footprint 실패: 6/7 → 5/7 (도달 집합은 같지 않을 수 있음).
- P06 put_aside, 판정 도달 중 upright 또는 footprint 실패: 1/6 → 1/6 (도달 집합은 같지 않을 수 있음).


### base → vertical_upright
- 주변 0: 동일 seed/장면/팔 192/192, 실패→성공 6, 성공→실패 0, stage 또는 reason 변경 6.
|부품|기준선|후보|순증|
|---|---:|---:|---:|
|P01|20/32|20/32|0|
|P02|16/32|17/32|1|
|P03|20/32|21/32|1|
|P04|20/32|20/32|0|
|P05|19/32|19/32|0|
|P06|24/32|28/32|4|
|합계|119/192|125/192|6|
|실패 단계/코드|기준선|후보|
|---|---:|---:|
|grasp_lift/GRASP_SLIP|32|32|
|judge|12|9|
|place/COLLISION|3|3|
|place/GRASP_SLIP|9|7|
|place/IK_FAIL|12|12|
|place/TIMEOUT|2|1|
|reach_pregrasp/COLLISION|3|3|
|grasp_lift/GRASP_SLIP (closure)|13|13|
|grasp_lift/GRASP_SLIP (lift)|19|19|
|grasp_lift/GRASP_SLIP (post_lift)|0|0|

- P04 put_aside, 판정 도달 중 upright 또는 footprint 실패: 6/7 → 6/7 (도달 집합은 같지 않을 수 있음).
- P06 put_aside, 판정 도달 중 upright 또는 footprint 실패: 5/7 → 2/8 (도달 집합은 같지 않을 수 있음).

- 주변 3: 동일 seed/장면/팔 192/192, 실패→성공 1, 성공→실패 2, stage 또는 reason 변경 5.
|부품|기준선|후보|순증|
|---|---:|---:|---:|
|P01|15/32|15/32|0|
|P02|15/32|16/32|1|
|P03|14/32|14/32|0|
|P04|18/32|18/32|0|
|P05|15/32|15/32|0|
|P06|23/32|21/32|-2|
|합계|100/192|99/192|-1|
|실패 단계/코드|기준선|후보|
|---|---:|---:|
|grasp_lift/GRASP_SLIP|44|44|
|judge|9|8|
|place/COLLISION|19|19|
|place/GRASP_SLIP|4|5|
|place/IK_FAIL|8|8|
|place/TIMEOUT|1|2|
|reach_pregrasp/COLLISION|6|6|
|reach_pregrasp/TIMEOUT|1|1|
|grasp_lift/GRASP_SLIP (closure)|21|21|
|grasp_lift/GRASP_SLIP (lift)|23|23|
|grasp_lift/GRASP_SLIP (post_lift)|0|0|

- P04 put_aside, 판정 도달 중 upright 또는 footprint 실패: 6/7 → 5/6 (도달 집합은 같지 않을 수 있음).
- P06 put_aside, 판정 도달 중 upright 또는 footprint 실패: 1/6 → 2/5 (도달 집합은 같지 않을 수 있음).


### holdout_base → holdout_vertical_upright
- 주변 0: 완성된 쌍 없음(기준선 0, 후보 0).
- 주변 3: 완성된 쌍 없음(기준선 0, 후보 0).

### screen: short_hold
|주변|기준선|후보|실패→성공|성공→실패|lift SLIP 전→후|place IK_FAIL 전→후|
|---|---:|---:|---:|---:|---:|---:|
|0|16/24|16/24|0|0|5→5|0→0|
|3|12/24|11/24|0|1|4→4|0→0|

### screen: lower_carry
|주변|기준선|후보|실패→성공|성공→실패|lift SLIP 전→후|place IK_FAIL 전→후|
|---|---:|---:|---:|---:|---:|---:|
|0|0/12|1/12|1|0|0→0|12→11|
|3|0/8|0/8|0|0|0→0|8→8|

### screen: supported_upright
|주변|부품|기준선|후보|저점 보정 계획 사용|실패→성공 / 성공→실패|
|---|---|---:|---:|---:|---:|
|0|P04|1/8|1/8|3|0 / 0|
|0|P06|2/8|6/8|6|4 / 0|
|3|P04|1/8|1/8|2|0 / 0|
|3|P06|5/8|3/8|5|0 / 2|
### vertical-exit screens
|주변|후보|기준선|후보 성공|실패→성공 / 성공→실패|배치 충돌 전→후|수직 이탈 선택/미해결|
|---|---|---:|---:|---:|---:|---:|
|0|vertical_exit|14/30|14/30|0 / 0|3→3|0 / 3|
|3|vertical_exit|18/37|18/37|0 / 0|11→11|0 / 2|
|0|vertical_upright|14/30|18/30|4 / 0|3→3|0 / 3|
|3|vertical_upright|18/37|16/37|0 / 2|11→11|0 / 2|
|0|carry_bridge|14/30|14/30|0 / 0|3→3|0 / 3|
|3|carry_bridge|18/37|20/37|2 / 0|11→9|2 / 0|

## 테스트
- 224 passed, 2 skipped, 1 warning in 38.96s

## 채택·보류·남은 문제
- `continuous` 미채택. 튜닝 성공 주변0 119→111/192, 주변3 100→100/192. 목표 140/115 미달, 주변0 P03·P04·P06에서 각각 -2건으로 회귀 한도 초과. 실제 상승 중 SLIP은 19→17/23→15건으로 줄었으나 작업 성공 기준은 통과하지 못했다.
- 보류 384개는 미실행: 결합 후보가 자격을 통과하지 않았고, `bench_r7_holdout*` 파일도 생성되지 않았다.
- `short_hold` 미채택: 균형 48건 16→16/24 및 12→11/24, 상승 SLIP 5→5 및 4→4. `lower_carry` 미채택: 기존 배치 IK 실패 20건 중 1건만 성공(주변0 1/12, 주변3 0/8). 둘 다 전체 튜닝·보류로 넘기지 않았다.
- 기본 스킬은 유지한다. 다음 진단은 상승 종점의 손-물체 상대 자세·각속도와 배치 waypoint별 접촉 물체를 함께 로깅해, 배치 경로 변화와 동일 슬롯에서의 물리 차이를 분리하는 것이다. P04/P06 지지·릴리스 보정은 별도 개선이 필요하다.

## 후속: 상승 종료와 배치 실패 추적
- 사전 고정된 튜닝 진단 표본: 기존 `base`↔`continuous`에서 성공 여부가 바뀌고 한쪽이 place 또는 judge에서 실패한 장면, 그리고 모든 P04/P06 put_aside를 합쳐 주변0 26개·주변3 20개. `wsa_r7_trace_seeds_{0,3}.txt` 참조. 이는 원인 진단 표본이지 개선 판정을 위한 모집단이 아니다.
- 읽기 전용 계측 (`--trace-seeds`): 상승 종료에서 grip 기준 물체 위치·쿼터니언·상대 각속도, 배치 carry/descend 경유점에서 기존 충돌 판정을 일으킨 접촉 중 최대 침투 고정물·팔 링크, 개방 전/후/후퇴 후 물체 위치·축·각속도·고정물 접촉. 기존 4스텝 관측 주기, 물리·성공 판정은 변경하지 않는다.
- 재개: `systemd-run --user --unit=m2a-a7-trace-retry -p MemoryMax=5G bash /home/user/work/rp_m2a_a7/m2a/notes/wsa_r7_trace.sh`. 현재 유닛 `m2a-a7-trace`, 로그 `runs/a7_trace.log`. 4개 작은 샤드마다 measure 락 반환, 이미 완료된 샤드는 건너뛴다. POSH `wsa_r7_trace_report.ps1`로 기존 원자료와 재현 일치 및 진단 수치를 확인한다.

- 주변0 추적 26쌍은 원자료와 성공 및 고장 코드가 모두 재현됐다. 연속 상승으로 새로 실패한 충돌 4건 모두 carry 중 출발측 T1 또는 T3 벽에 손가락 링크가 닿았다. P04 두 건은 상승 종점 상대 회전 차 47.1–63.4°, P05/P06 두 건은 0.8–2.8°. 다음 운반 후보는 손목 자세만 재조정하기보다, 회전·수평 이동 전 출발 벽 위로 수직으로 빠져나오는 경로를 별도 가설로 시험할 필요가 있다.
- 주변3 추적 20쌍 역시 원자료와 성공·실패가 일치했다. 이 표본의 성공→배치/판정 실패 2건은 P04로, 23455는 상대 회전 76.3° 차와 `judge/settled`, 23656은 27.4° 차와 `place/TIMEOUT`이었다. 주변0과 달리 이 부분집합에서 새 carry 벽 충돌은 관측하지 않았다.
- 첫 기준선 샤드 주변0, P04 put_aside 판정 도달 7건 중 실패 6건은 개방 직전 모두 물체-테이블 접촉이 있었다. |up.z|는 개방 전에 약 .69–.98, 본 후퇴 전 개방 직후 .02–.79. 성공 23921은 .996→.994. P06 판정 실패 5건의 개방 직후 XY 이동은 19.6–111.2 mm였다. 일부는 개방 후 오히려 직립해 P04 기울어짐과 동일 원인으로 볼 수 없다.
- 새 후보 `supported_upright`: P04/P06의 비legacy P-gate 치우기에만 적용. 실측 grip 기준 물체 축·오프셋에서 기울기를 보정하고, 기존 6 mm 릴리스 높이와 기존 추가 하강을 모두 IK·손-고정물 사전검사 통과할 때만 사용한다. 조건을 못 맞추면 원래 계획으로 돌아가며, 보정 후보 자체에는 공중 릴리스 fallback이 없다. 후보에서 실제 저점 지지가 보장된다는 뜻은 아니다.
- 선별 표본은 튜닝셋의 P04/P06 put_aside 전수 32건(주변별 16개, 부품별 8개씩). 재개: `systemd-run --user --unit=m2a-a7-upright-retry -p MemoryMax=5G bash /home/user/work/rp_m2a_a7/m2a/notes/wsa_r7_upright.sh`. 실행 유닛 `m2a-a7-upright`, 로그 `runs/a7_upright.log`; 조건별 락 반환. 해당 후보는 두 부품·한 목적지만 바꾼다. 해당 16건을 모두 성공시켜도 주변0 최대 132/192(기준선 3/16), 주변3 최대 110/192(기준선 6/16)로 140/115에 못 미친다. 선별이 유망할 때 다른 개선과 결합해 재평가할 수 있는 국소 후보이다.

## 후속: 수직 이탈 단독 및 저점 보정 결합
- `vertical_exit`: 기존 첫 운반의 관절 보간 9점(임의 지정)에서 손-트레이 벽 간섭을 확인할 때만 실측 그립 방향과 XY를 유지한 상승 35/60/85 mm(임의 지정)를 2개 IK 점으로 탐색한다. 상승 자체 및 원래 첫 운반점으로의 이행을 모두 고정물 preview로 검사한다. 경로를 못 찾으면 기존 동작을 그대로 유지하며, 실제 실행 충돌·추종·weld 판정도 기존과 같다. 이 preview는 연속 충돌 보증 또는 들고 있는 물체의 벽 간섭 검사가 아니다.
- `vertical_upright`: 같은 수직 이탈과 기존 `supported_upright`를 결합. 후자는 주변0 P06 2→6/8이나, 주변3 P06은 5→3/8로 회귀해 단독 미채택(P04 두 조건 모두 1→1/8).
- 선별형 튜닝 시드 30/37개: P04/P06 치우기 전수 + 기존 배치 충돌(부품당 낮은 seed 2개까지) + 성공한 트레이 출발 및 트레이 도착 대조군(부품당 낮은 seed 2개까지). 선별은 의도적으로 표본을 골랐으므로 전체 성적의 표본 추정이 아니다.
- 중간 결과: 주변0 `vertical_exit` 14→14/30, 배치 충돌 3→3. 트레이 벽 검사에 걸린 3개에서 상승+이행 대체 경로는 한 건도 성립하지 않았다. 유망한 다음 가설은 현재 접촉을 억지로 허용하는 대신, lift 자체에서 검증된 상승 경로를 더 높게 연장하거나 기존 첫 운반점까지의 중간 관절 경로를 다시 푸는 것이다.
- 세션 재시작 시 순서: ① `systemd-run --user --unit=m2a-a7-vertical-r4 -p MemoryMax=5G bash /home/user/work/rp_m2a_a7/m2a/notes/wsa_r7_vertical.sh` ② `systemd-run --user --wait --unit=m2a-a7-pipeline-r4 -p MemoryMax=5G bash /home/user/work/rp_m2a_a7/m2a/notes/wsa_r7_vertical_pipeline.sh m2a-a7-vertical-r4`. 기존 활성 유닛 `m2a-a7-vertical-r3`, `m2a-a7-pipeline-r3`; 중복 시작 금지. 로그 `runs/a7_vertical.log`, `runs/a7_vertical_pipeline.log`, `runs/a7_full.log`.
- 파이프라인은 선별 4개 완료 후 결합 후보를 튜닝 192+192에서 실행하고, `r7_tuning_gate.py`에서 장면 쌍체·140/115·조건별 부품 회귀≤1을 모두 통과할 때만 holdout 파일을 생성한다. 튜닝 미달이나 원자료 불완전 시 보류는 열지 않는다.

## 결합 후보 최종 튜닝과 연결 재계획 선별
- `vertical_upright` 전수 384쌍에서 주변0 119→125/192, 주변3 100→99/192. 부품별로 주변0 P02 +1, P03 +1, P06 +4; 주변3 P02 +1, P06 -2. 140/115 두 수치 모두 미달, P06 주변3 회귀 허용 1 초과. 미채택. `r7_tuning_gate.py`가 두 조건을 탈락 처리해 보류는 열리지 않았다.
- `vertical_exit` 단독은 기존 30/37 시드에서 14→14/30 및 18→18/37, 배치 충돌 3→3 및 11→11. `vertical_upright` 선별은 14→18/30 및 18→16/37. 두 후보 모두 선별에서 수직 이탈 경로를 찾지 못했다(미해결 3/2건).
- 다음 가설 `carry_bridge`: 기존 첫 운반이 트레이 벽과 간섭한다고 preview가 확인한 경우만 두 사이를 직접 다시 연결한다. 원래 목표까지 XY 25/50% 지점, 두 끝점보다 35/65/95 mm 높은 점에서 손목 자세를 유지한 IK를 탐색(수치 임의 지정). 진입·재합류 경로 모두 고정물 검사를 통과할 때만 적용하고 실패 시 기존 운동으로 돌아간다. `supported_upright`와 결합하지 않고 단독으로 같은 선별 30/37개만 시험한다.
- 실행 유닛 `m2a-a7-bridge`, 로그 `runs/a7_bridge.log`, 원자료 `bench_r7_screen_carry_bridge_{0,3}*`. 재개 `systemd-run --user --unit=m2a-a7-bridge-retry -p MemoryMax=5G bash /home/user/work/rp_m2a_a7/m2a/notes/wsa_r7_bridge.sh`; 완료 샤드는 건너뛴다.

## 면접 설명
- 동일 장면·팔의 시드 쌍을 고정하고, 보류 시드 해시를 후보 실험 전에 기록했다.
- 상승 중 슬립 개선이 전체 배치로 전달되지 않아 부분 지표가 좋아도 후보를 채택하지 않았다.
- 슬롯이 바뀐 사례와 슬롯이 같아도 실패한 사례를 나눠, 다음 계측으로 필요한 변수를 특정했다.

## 8라운드 마감(집 PC, 2026-12-01): carry_bridge 전수와 스킬 동결
- 집 PC(WSL Ubuntu-24.04, RX 7600, 12코어), 코드 `8afd983`(이 브랜치), MuJoCo 3.17.0, 작업자 3, 반복 2. 같은 PC에서 기준선과 후보를 쌍으로 돌렸다(연구실 기준선 119/100과 PC 간 차이를 섞지 않기 위해). 원자료 `wsa_gate_raw/bench_r7_home_{base,carry_bridge}_{0,3}.jsonl`·`_summary.json`, 실행 스크립트 집 PC `~/m2a_tmp/a7_home.sh`(연구실 `wsa_r7_run.sh`의 경로·태그만 바꾼 것).
- 집 기준선은 주변0 120/192, 주변3 98/192로 R5 집 기록과 같다. 연구실 R7 기준선(119/100)과 장면 쌍체 비교 시 주변0 실패→성공 2·성공→실패 1, 주변3 0·2. 원인은 확정하지 않았다(엔진·수치 환경 차이 가능성).

|부품|주변0 기준선|주변0 carry_bridge|주변3 기준선|주변3 carry_bridge|
|---|---:|---:|---:|---:|
|P01|20/32|20/32|15/32|15/32|
|P02|16/32|17/32|15/32|16/32|
|P03|20/32|21/32|14/32|15/32|
|P04|21/32|21/32|17/32|18/32|
|P05|19/32|19/32|14/32|16/32|
|P06|24/32|24/32|23/32|24/32|
|합계|120/192|122/192|98/192|104/192|

- 쌍체(같은 시드·팔·장면 192쌍): 주변0 실패→성공 2, 성공→실패 0; 주변3 실패→성공 6, 성공→실패 0. 바뀐 실패는 모두 place 단계(주변0 26→24, 주변3 35→30); grasp_lift 실패 수는 그대로(31→31, 42→42).
- **판정: 미채택, 기본 스킬 동결.** 사전 등록 게이트(`r7_tuning_gate.py`: 140/115 이상 + 부품별 회귀 1 이하) 중 회귀 조건은 통과했지만 성공 수 목표에 미달했다. 사용자 결정(12-01)으로 규칙을 사후에 바꾸지 않았고 보류 384개는 열지 않았다(`bench_r7_holdout*` 없음). carry_bridge는 opt-in 후보(`--variant carry_bridge`)로 코드에 남긴다.
- 해석 한계: P-gate(GT 보조 weld 파지 근사) 시뮬레이션 한 사이클. 병목인 grasp_lift/GRASP_SLIP(주변0 31, 주변3 42)은 R7 어떤 후보로도 줄지 않았다.
- 면접 설명: 후보를 같은 PC·같은 장면 쌍으로 비교해 환경 차이를 분리했다. 회귀 0의 개선이었지만 사전 등록한 채택 기준에 못 미쳐 기준을 사후에 바꾸지 않고 동결했다. 대신 보류셋을 아껴 최종 판단의 신뢰도를 지켰다.

## 9라운드(집 PC, 발표 전 dev 개선)
- tuning 전용 단계별 trace 26개(lift-slip 10, closure-slip 10, 성공 6)를 추가했다. 매 sim-step의 대상 fingertip 집합, Dex3 q/ctrl/오차·속도, table-z 손목 속도/가속도, weld 상태를 읽기 전용으로 기록한다. P-gate는 **GT 보조 weld 파지 근사**이며 gate, 0.2 s grace, effort limit은 바꾸지 않았다.
- lift-slip 10/10은 0-contact에 도달했고 직전 마지막 단일 접촉은 index 9, middle 1이었다. 성공 6/6은 0-contact가 없었다. 실패 직전 |z 가속도| peak나 |q-ctrl|은 성공 대조보다 일관되게 크지 않아, 가속도 peak나 손가락 open drift를 단독 원인으로 지지하지 않았다.
- closure-slip에서는 P04 추적 2/2가 접촉 0, P05 5건은 대부분 0~1 finger이며 2건만 index+thumb가 잠시 겹쳤다. 접촉 동시성 부족이 직접 선행 신호였다.

### 후보와 screen
- `settle_close`: closure 뒤 0.30~0.50 s, qvel 임계 0.05 rad/s 대기 **(임의 지정)**.
- `slow_lift`: lift waypoint 0.24→0.48 s **(임의 지정)**.
- P05 offset 2×2 grid **(임의 지정)**에서 tuning P05 64건 합계가 가장 높은 `p05_m15_zp5`를 screen에 선택했지만, grid 자체도 주변0 19→22와 주변3 14→13으로 방향이 달랐다.

|주변|base|settle_close (f→o/o→f)|slow_lift (f→o/o→f)|p05_m15_zp5 (f→o/o→f)|
|---|---:|---:|---:|---:|
|0, 고정 62|31|31 (0/0)|32 (2/1)|33 (3/1)|
|3, 고정 84|42|40 (0/2)|41 (0/1)|39 (0/3)|

- 주변0 실패 분해(base→settle/slow/P05): closure 13→13/13/10, lift 18→18/15/18. slow는 place GRASP_SLIP 2, P05 후보는 place COLLISION 1이 새로 나타났다.
- 주변3 실패 분해: closure 22→22/22/19, lift 20→19/18/23. settle은 place COLLISION 1·judge 2, slow는 place COLLISION 2·judge 1, P05 후보는 place GRASP_SLIP 2·reach COLLISION 1이 생겼다.
- **full tuning 미실행**: “screen 개선 + 새 실패 없음”을 만족한 후보가 없었다. holdout과 90000~90099 seed도 사용하지 않았다. 상세 per-part 표와 원자료 목록은 `wsa_r9_results.md`, trace 분석은 `wsa_r9_trace.md`에 있다.
- **권고: 기본 SkillRunner 유지, 전 후보 미채택.** 단점은 settle이 지연만 추가하고, slow가 후속 place 회귀를 만들며, P05 offset이 clutter에 따라 반대 방향으로 작동한다는 점이다.

### 면접 설명
- 물리 실패를 step 단위 접촉·관절·손목 신호로 계측해, 가속도보다 접촉 기하가 먼저 무너지는 것을 확인했다.
- 후보를 실패 seed와 동수 성공 대조군에 쌍체 평가해 개선과 회귀를 동시에 계산했다.
- 일부 조건의 순증이 있어도 새 실패가 생기면 full tuning으로 넘기지 않아 기준을 사후 완화하지 않았다.

- 9라운드 최종 검증: `pytest tests/m2a -q` → **260 passed, 2 skipped, 1 warning in 34.84s**; `git diff --check` 통과.


### 9라운드 후속: weld 직후 약한 압착 고정
- `hold_on_attach`는 P-gate weld 부착 다음 제어 주기부터 각 closing 관절 ctrl을 `현재 q + closing 방향×δ`로 고정해 release까지 유지한다. gain·effort·gate·0.2 s grace·attach/release 로직은 그대로다.
- 고정 screen에서 δ 0.02/0.05/0.10 rad **(임의 지정)**를 비교했다.

|δ|주변0 base→후보, f→o/o→f|주변3 base→후보, f→o/o→f|합계|
|---:|---:|---:|---:|
|0.02|31→42, 14/3|42→52, 12/2|94/146|
|0.05|31→42, 13/2|42→53, 12/1|95/146|
|0.10|31→43, 13/1|42→54, 14/2|97/146|

- δ=0.10을 선택했다. 각 부품 성공→실패는 조건별 최대 1건이었다. 기존 lift-slip 10개 재추적에서 0-contact는 10/10→2/10, grasp_lift 성공은 0/10→10/10이었다.

|부품|주변0 home_base→후보|주변3 home_base→후보|
|---|---:|---:|
|P01|20→26|15→18|
|P02|16→23|15→21|
|P03|20→22|14→18|
|P04|21→22|17→22|
|P05|19→17|14→15|
|P06|24→28|23→25|
|합계|120→138, f→o/o→f 27/9|98→119, f→o/o→f 25/4|

- grasp_lift 실패는 주변0 31→16(closure/lift/post 13/18/0→13/1/2), 주변3 42→23(22/20/0→22/1/0)으로 감소했다.
- **미채택**: 이전 게이트 140/115 중 주변0 138로 미달했고 P05 주변0이 19→17로 부품별 회귀 허용 1을 초과했다. opt-in 후보로만 남긴다. 단점은 weld 후 상대 자세가 달라져 place 실패가 주변0 26→28, 주변3 35→36으로 늘 수 있다는 점이다.
- 검증: `pytest tests/m2a -q` → **264 passed, 2 skipped, 1 warning in 35.85s**; `git diff --check` 통과.

### 면접 설명
- weld 직후 목표를 현재 자세 근처로 고정해 과도한 계속 닫힘과 접촉 가장자리 이탈을 분리했다.
- 같은 실패 seed에서 0-contact가 10건에서 2건으로 줄어 가설을 직접 확인했다.
- 전체 성공은 크게 올랐지만 사전 게이트와 P05 회귀를 넘지 못해 기본값으로 채택하지 않았다.


### 9라운드 최종 후보: hold_on_attach_d10_noP05
- 직전 tuning full에서 P05 주변0이 19→17로 회귀한 근거에 따라, δ=0.10 **(임의 지정)**을 P05 외 부품에만 적용하고 P05는 baseline 동작으로 유지했다.

|부품|tuning 주변0 base→후보, f→o/o→f|tuning 주변3 base→후보, f→o/o→f|
|---|---:|---:|
|P01|20→26, 6/0|15→18, 4/1|
|P02|16→23, 8/1|15→21, 6/0|
|P03|20→22, 3/1|14→18, 4/0|
|P04|21→22, 3/2|17→22, 6/1|
|P05|19→19, 0/0|14→14, 0/0|
|P06|24→28, 6/2|23→25, 3/1|
|합계|120→140, 26/6|98→118, 23/3|

- 사전 등록 게이트 결과: 주변0 `140≥140`, 주변3 `118≥115`; 조건별 부품 delta 최저 0. **통과**. 기존 CLI 동작을 보존한 `r7_tuning_gate.py --base-tag r7_home_base --candidate-tag r9_full_hold_d10_noP05`로 판정했다.
- 보류 개봉 전 seed 384개 SHA-256은 `f196c6abcdc69751931a4a0c62baee020c54dcfb59b7c1565795c3c116f7f4d1`로 사전 등록값과 일치했다.

|부품|holdout 주변0 base→후보, f→o/o→f|holdout 주변3 base→후보, f→o/o→f|
|---|---:|---:|
|P01|24→28, 4/0|10→15, 5/0|
|P02|21→24, 3/0|11→16, 6/1|
|P03|23→24, 2/1|17→20, 3/0|
|P04|17→21, 6/2|20→27, 7/0|
|P05|23→23, 0/0|19→19, 0/0|
|P06|25→30, 6/1|26→27, 2/1|
|합계|133→150, 21/4|103→124, 23/2|

- holdout 실패 변화: 주변0 grasp closure/lift/post `12/17/0→12/0/2`, place `15→22`, judge `13→4`; 주변3 `23/18/0→23/0/1`, place `39→42`, judge `8→1`.
- dev 장면 단위 평가는 환경변수 `M2A_SKILL_VARIANT=hold_on_attach_d10_noP05`일 때만 후보 runner를 사용한다. 기본값은 그대로이며 `--final-test`에서는 이 환경변수를 거부한다.
- **권고: 기본값 채택을 권고한다.** tuning과 사전 등록 holdout 모두 성공이 증가했고 P05는 완전히 보존됐다. 단점은 파지 자세 변화로 place 실패가 tuning 주변0 26→27·주변3 35→38, holdout 주변0 15→22·주변3 39→42로 증가했다는 점이다.
- 검증: `pytest tests/m2a -q` → **267 passed, 2 skipped, 1 warning in 36.15s**; `git diff --check` 통과.

### 면접 설명
- 튜닝에서 회귀한 P05만 baseline으로 되돌려 부품별 조건부 후보를 만들었다.
- 사전 등록 게이트를 통과한 뒤에만 해시가 고정된 보류셋을 한 번 열어 일반화를 검증했다.
- 보류셋에서도 성공이 증가했지만 배치 실패 증가는 단점으로 함께 공개하고 기본 채택 여부를 판단했다.

## 9라운드 장면 단위 dev 확인 (메인, 2026-12-02 15:57)
- dev 10000~10059(L1 48·L2 12, 상황 5종), 같은 커밋에서 R7 동결 스킬 vs R9(`M2A_SKILL_VARIANT=hold_on_attach_d10_noP05`), 작업자 4, P-gate. 원자료 집 PC `runs/r9dev-{r7,r9}-{O3-knn,O0}`, 요약 `m2a/notes/wsr9_dev60_r7_vs_r9.json`, 스크립트 `m2a/notes/wsr9/r9dev.sh`.

|구성|성공 R7→R9 (/60)|R9 Wilson 95%|성공 차 95%|평균 진행 R7→R9|진행 차 95%|
|---|---:|---|---|---:|---|
|B0-script/O3|3→2|[.009,.114]|[−.083,+.033]|.233→.307|[+.018,+.129]|
|B1/O3|1→4|[.026,.159]|[.000,+.117]|.189→.327|[+.080,+.203]|
|B4/O3|0→0|[0,.060]|[0,0]|.138→.200|[+.031,+.093]|
|B1/O0|2→8|[.069,.242]|[+.033,+.183]|.266→.407|[+.081,+.205]|
- 진행도는 네 구성 모두 유의하게 개선, 성공은 B1/O0만 유의(+0.10). 실패 이동: GRASP_SLIP 감소(B1/O3 37→23), IK_FAIL 증가(14→24) — 더 많이 집으면서 이후 운반·놓기 도달 실패가 드러남.
- R9 계획 게이트(B1/O3 장면 성공 ≥15%, 임의 지정)는 미달(6.7%). 봉인 test는 R7 동결판으로 이미 1회 실행됐고, R9는 **test 이후 dev 개선**으로만 보고한다.

### r9_bridge 사전 등록(결과 실행 전)
- 후보 `r9_bridge`는 `hold_on_attach_d10_noP05`와 기존 opt-in `carry_bridge`만 결합한다. P05에는 hold를 적용하지 않고, carry_bridge는 모든 부품에서 원래 조건·탐색값·fallback을 그대로 사용한다.
- 비교 기준은 home_base가 아니라 R9 tuning 원자료 `bench_r9_full_hold_d10_noP05_{0,3}.jsonl`이다.
- **튜닝 통과 기준(결과 확인 전 고정):** (a) 주변0·주변3 합계 성공이 각각 R9보다 같거나 크고 둘 중 하나는 증가, (b) 각 조건의 부품별 성공 수 변화가 모두 -1 이상. 두 조건을 모두 만족해야 통과다.
- 통과 여부와 무관하게 보류셋은 열지 않는다. 이미 R9 후보로 한 번 사용한 holdout과 test seed는 이번 후보에 사용하지 않는다.


### r9_bridge 결과
`r9_bridge`는 R9 hold와 기존 carry_bridge만 결합했으며, 사전 등록 뒤 tuning seed만 실행했다.

|부품|home_base→bridge 주변0, f→o/o→f|home_base→bridge 주변3, f→o/o→f|
|---|---:|---:|
|P01|20→26, 6/0|15→18, 4/1|
|P02|16→23, 8/1|15→21, 6/0|
|P03|20→23, 4/1|14→18, 4/0|
|P04|21→23, 3/1|17→23, 7/1|
|P05|19→19, 0/0|14→16, 2/0|
|P06|24→29, 6/1|23→25, 3/1|
|합계|120→143, 27/4|98→121, 26/3|

|부품|R9→bridge 주변0, f→o/o→f|R9→bridge 주변3, f→o/o→f|
|---|---:|---:|
|P01|26→26, 0/0|18→18, 0/0|
|P02|23→23, 0/0|21→21, 0/0|
|P03|22→23, 1/0|18→18, 0/0|
|P04|22→23, 1/0|22→23, 1/0|
|P05|19→19, 0/0|14→16, 2/0|
|P06|28→29, 1/0|25→25, 0/0|
|합계|140→143, 3/0|118→121, 3/0|

- 실패 분해(home/R9/bridge): 주변0 closure `13/13/13`, lift `18/1/1`, place COLLISION `2/3/3`, IK_FAIL `12/16/16`, place 기타 `12/8/5`, judge `12/6/6`; 주변3 closure `22/22/22`, lift `20/1/1`, COLLISION `22/27/24`, IK_FAIL `8/9/9`, place 기타 `5/2/2`, judge `10/6/6`.
- **사전 등록 판정: 튜닝 통과.** 두 조건 모두 R9보다 +3, 성공→실패 0, 부품별 최저 변화 0이었다. 사전 등록대로 holdout과 test seed는 사용하지 않았다.
- dev opt-in은 `M2A_SKILL_VARIANT=r9_bridge`; 기본값과 `--final-test` 거부 가드는 유지한다.
- **권고: R9 다음 dev 후보로 채택.** 단점은 조건부 preview·IK와 0.4 s bridge waypoint가 추가되고, 주변0 place COLLISION/IK_FAIL은 R9 대비 줄지 않았다는 점이다.
- 검증: `pytest tests/m2a -q` → **269 passed, 2 skipped, 1 warning in 36.52s**; `git diff --check` 통과.

### 면접 설명
- 파지 개선 뒤 늘어난 운반 시도에 기존 벽 회피 경로를 조합해 새 회귀 없이 후속 실패를 줄였다.
- 결과 전에 R9 비감소·부품별 -1 한도를 고정하고 같은 seed 쌍으로 비교했다.
- 두 clutter 모두 +3, 성공→실패 0으로 통과했지만 이미 사용한 보류셋은 재사용하지 않았다.

### r9_bridge 장면 단위 dev 확인 (메인, 2026-12-02 18:20)
- dev 10000~10059, B1, 같은 커밋 쌍체(R7 / R9 / r9_bridge). 요약 `m2a/notes/wsr9_dev60_r9bridge.json`, 스크립트 `wsr9/r9bdev.sh`.
|인식|성공 R7→R9→r9_bridge (/60)|평균 진행 R7→R9→r9_bridge|r9_bridge−R9 진행 95%|
|---|---:|---:|---|
|O3-knn|1→4→4|.189→.327→.327|[0.000, 0.000]|
|O0|2→8→6|.266→.407→.394|[−0.029, 0.000]|
- 사전 기준(튜닝 합계 증가·부품 회귀 ≥−1·dev B1/O3 진행이 R9 이상)은 형식상 충족. 그러나 dev 장면에서 O3는 R9와 완전히 동일(운반 경로 재연결이 거의 작동하지 않은 것으로 추정), O0는 비유의 하락. **단순성을 위해 데모·dev 기본은 R9 유지, r9_bridge는 opt-in**으로 둔다(사전 기준 충족에도 채택하지 않은 판단과 이유를 여기 기록).
- W1 장면 게이트(B1/O3 ≥15%, 임의 지정)는 R9 6.7%로 미달. 남은 주 실패: 놓기 충돌(IK_FAIL로 집계) 약 25건, 닫힘 단계 GRASP_SLIP 약 20건(/60장면).