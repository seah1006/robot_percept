# V-G15 검증 (Grounding DINO 1.5 비용 절감 하네스, 검증자 Claude)

판정: **NEEDS WORK** (I-EV15 산출물 미도착: tools/eval_g15.py, tests/test_eval_g15.py, bench/g15/, notes/g15_eval_changes.md 모두 부재. HEAD b80d817, 11-17 11:16 KST).

## 기준선 (G1, 커밋 53d2ba0)
- 장면: sim.cell_scene_eval.open_evaluation_scene(seed,640,480); tune 1000~1019, eval 100000~100099(사전열람 100000~100009 제외 집계 병기). GT는 quality.offsamples=0 재렌더 후 instance 박스(MSAA4 오염 회피). 어휘 config/vocab_ko_en.yaml 9종 고정.
- 지시: 장면의 대상 instance마다 1개(eval100에서 300개), 대상 없음 질의는 장면에 없는 클래스 x 장면(620개).
- 선택 정답: 해당 클래스 후보 중 최고점 1개의 IoU>=0.5 (GT box None이면 오답). 대상 없음 정상 거절: 해당 클래스 후보 0개. 선택률 Wilson 95% z=1.959963984540054(장면 상관 미보정). 중복 동일색 인스턴스는 별도 집계.
- G1 수치(비교용, 다른 실험): v1 69.33%/거절 37.26%; v2r 60.00% [54.36,65.38]/거절 89.19% (포함100), 제외10: 61.48%/501/558.
- 봉인 선례: freeze 파일 sha256, raw 파트 해시를 결과 파싱 이전에 기록, 1회 채점 거부 로직.
- 확인 대상 G1 코드 재사용점: iou/wilson/rows 함수는 bench/g1 스크립트 안에 복붙 형태(모듈 아님) -> G15가 import 재사용인지 재구현인지 확인 필요.
- 안전: ~/.local/state/robot_percept 장부 디렉터리 존재(HOME 격리 테스트 확인 대상).

## 재개점
I-EV15 도착 후 항목 1~6 수행(지시/GT 동일성, 비용 통제, 봉인, 라벨 매핑, mock 독립 재계산, 테스트 재실행 flock). 도착 메시지는 부모 경유 필요.

## 1차 검증 (11-17, tools/eval_g15.py 180줄 + tests 13건, 코드 읽기 + 실행; 실제 DDS 0, 렌더 0)
- [재현] 전용 테스트 flock 안 13 passed 3.37s. 테스트 전후 ~/.local/state/robot_percept/dds_usage.jsonl 2줄 sha256 28db4776... 불변. 테스트는 HOME·RP_DDS_USAGE_PATH를 tmp로 격리(코드 확인).
- [재현] --plan tune20 = 20호출/2.0CNY(가정치 명시), eval 100000+30 = 30호출. --run에 --max-calls 없으면 거부, --max-calls 5(필요 20) 거부 "no calls made", 업로드 플래그/토큰 없으면 거부, freeze 없이 --score eval 거부. 장부 불변(호출 0).
- [재현] mock raw(tune20+eval30, 결과 편향 없는 난수) 독립 재계산(bench/verify_g15/mock_recompute.py): freeze 정책 th.3 cap1.0; eval include_all 선택 56/90, 대상없음 170/186, exclude10 38/60·114/124 모두 도구와 일치. freeze 후 tune raw 1바이트 변조 → 점수 거부. freeze는 tune raw만 읽음(코드 경로 확인), freeze.json sha가 정책+후보+provenance(코드 파일 해시·어휘·scene·GT 해시)를 덮음.
- 지시·GT: G1 corrected tune/eval GT 저장본 + scene_plan 재검증으로 동일(코드 재사용은 import가 아닌 저장본 재사용; iou/wilson은 재구현, 수치 동일 확인). eval 30장이면 지시 90/대상없음 186(300/620은 100장 기준).
## 결함
- D1 [재현] 프레임을 소수점만큼 벗어난 box(예 [600,400,640.4,480.2])를 통째로 버림(0<=a<c<=w). 클립해야 함. 실제 API는 가장자리 근처 박스에서 흔함.
- D2 [재현] 라벨 매핑이 클래스 키 단독 일치도 허용: 'bottle'→pink bottle(mustard bottle과 모호), 'box'→blue box(small box와 모호), 'cup','mug'. 1.5가 구문 일부만 반환하면 오매핑. 모호 라벨은 버리고 건수를 raw/score에 기록해야 함. 매핑 불가 건수 기록도 없음.
- D3 notes/g15_eval_changes.md 미작성(도착 시 확인), score 결과에 eval30은 complete=False·지시 수가 G1과 다름을 명시 필요.
- D4 참고: --run 기본 장부는 실제 ~/.local/state 사용(의도). RP_DDS_DAILY_CAP 기본값이 50 미만이면 실행 중 중단 -> 실행 전 확인.
판정: NEEDS WORK (D1·D2 수정 + 노트 도착 시 PASS 후보). 재개점: D1/D2 수정본 재실행(테스트, mock_recompute.py), notes 확인.

## 2차 재검증 (11-17, D1/D2 수정본, 정책 라벨 exact_phrase_only_v2)
- [재현] 테스트 flock 안 15 passed 4.05s, 장부 2줄 28db4776... 불변(실DDS 0). D1: [600,400,640.4,480.2] -> [600,400,640,480] 클립 유지. D2: 'bottle','box','cup','mug' 포함 클래스 키 단독 및 'small box' 전부 None; 'Red Mug'->mug, 'blue box.'->box. 점수 결과에 ambiguous_labels 11(클래스 키 라벨)/unmapped_labels 30('unknown thing' 30건) = mock 주입과 정확히 일치.
- [재현] 독립 재계산(전체 구문만 매핑+클립으로 갱신): include_all 선택 47/90, 대상없음 170/186; exclude10 33/60, 114/124 도구와 일치. freeze 후 tune raw 변조 거부, freeze 전 eval 채점 거부, raw 30 존재 시 plan 호출 0, --max-calls 없으면 거부. complete=False, "다른 실험" 문구 확인.
- 판정: **PASS** (하네스 한정, 실제 호출 결과 근거 아님). 코드는 freeze 전 확정(코드 해시가 봉인에 포함). 재개점: 실제 raw 생성 후 오프라인 재채점·봉인 감사(freeze 시각 < eval raw 수집·열람).

## 3차 실데이터 감사 (11-17, 저장 raw만, 추가 호출 0; bench/verify_g15/audit_real.py, pair_compare.json)
- 봉인 [재현]: freeze mtime 11:27:59, tune raw 20개 mtime 11:26:31~11:27:35(모두 freeze 이전), eval raw 첫 파일 11:28:53(freeze 54초 뒤)~11:30:26, score 11:30:29. eval raw가 freeze 시점에 존재하지 않았으므로 정책 선택이 열람 불가. freeze.tune_raw 20 해시 모두 현재 파일과 일치, freeze의 코드 해시=현재 eval_g15.py(수정 mtime < freeze), score의 freeze sha·eval raw 30 해시 일치. 정책 score .25/area .25, label exact_phrase_only_v2.
- 장부: call 51/completion 51(전부 success, 모델 GroundingDino-1.5-Pro). 이번 50회 + 기존 1쌍(11-17 11:08 이전) = 102줄. raw 50개와 일치.
- 독립 재채점(내 코드, 클립·전체구문 매핑): 선택 52/90 Wilson[.4746,.6746], 대상없음 169/186; 사전열람 제외 37/60[.4902,.7291]·113/124. 도구 값과 일치.
- 같은 30장 Tiny v2r(저장 predictions, th .35 span-min) 재집계: 선택 52/90 동일, 거절 157/186(제외10: 38/60, 105/124).
  - 지시 쌍(전체 90): 둘 다 41 / 1.5만 11 / Tiny만 11 / 둘 다 틀림 27, McNemar 정확검정 p=1.0. 제외10(60): 31/6/7/16, p=1.0.
  - 대상 없음 쌍(186): 둘 다 거절 148 / 1.5만 21 / Tiny만 9 / 둘 다 실패 8, p≈0.043(전체), 제외10 101/12/4/7 p≈0.077. 기술적(장면 상관 미보정), 다중검정 보정 없음.
- 실패 38건(no_detection 29, wrong_present 9) 전수 raw 확인: (a) no_detection 대부분은 박스는 IoU 0.8~0.94로 정확한데 클래스 라벨이 다른 쪽: can→'red mug'(13건 중 다수 점수 .33~.5), box/small_box→'cyan block'(IoU .65~.94), block→'purple ball' 등. 위치는 맞고 의미 라벨 혼동. (b) wrong_present 9건 중 8건은 같은 클래스 2개 이상 장면에서 최고점이 다른 인스턴스(정답 박스 IoU .8+ 후보가 점수 약간 낮음, 예 .62 vs .64, .35 vs .358). 동일 색 중복 지시는 top-1 구조상 상한. 1건(100022 block)은 큰 박스 오검출 IoU .4. 
- 해석: 1.5와 Tiny는 이 30장에서 선택률이 통계적으로 구분되지 않음(52 vs 52). 1.5는 대상 없음 거절이 약간 높음(90.9 vs 84.4%). 정책 자유도는 tune 20장에서 정함(정책 선택 근거 약함), 장면 30장·인스턴스 90 표본 한계.
