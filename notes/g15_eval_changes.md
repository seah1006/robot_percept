# I-EV15: Grounding DINO 1.5 비용 절감 평가 하네스

## 변경 범위
- 신규 `tools/eval_g15.py`, `tests/test_eval_g15.py`, 이 문서만 작성. 기존 perception/sim/web/config/bench/g1 파일 수정 없음. 커밋 없음.
- 모델 `GroundingDino-1.5-Pro`, `[시뮬인식]`, GT 보조 OFF. 장면 첫 RGB 640x480 JPEG, config phrases 9개 삽입 순서 고정, 장면당 1회 요청.
- 실제 DDS 호출 **0회**, 렌더 **0회**. 테스트는 detect mock/가짜 JPEG만 사용. 브라우저/5080/웹캠/rp_test 접근 없음.

## 호출 및 저장
- 계획은 네트워크/장부/렌더 없이 호출 수와 가정 0.1 CNY 비용을 출력. tune20=20회/2 CNY, eval30=30회/3 CNY. 실제 cached 파일 수에 따라 감소.
- `--run`에는 `--max-calls N` 필수, 미저장 전체 장면 수가 N 초과면 호출 전 일괄 거절. `RP_GDINO15_ALLOW_UPLOAD=1`과 DDS 토큰 필수.
- `GroundingDino15.detect()` 공개 반환값 전체를 `response`에 보존. objects 별도 복사, request model/prompt/threshold, latency, 전송 JPEG sha256, 크기, UTC 시각도 저장. raw=`bench/g15/raw/<split>_<seed>.json`.
- 주의: 기존 읽기 전용 API 클라이언트가 서버 category를 label로 변환하고 서버 내부 task envelope를 반환하지 않음. 따라서 원응답은 **공개 detect 반환값 전체**이며, 서버 HTTP envelope/변환 전 category는 기존 클라이언트 계약상 접근 불가. 채점기는 category/label 양쪽 지원.
- raw 존재하면 provenance 확인 후 재호출 0회. flock으로 같은 output 수집 직렬화. 호출 직전 pending 파일을 남겨 실패/중단 후 자동 재호출도 차단. pending이 있으면 장부/서버를 사람이 확인해야 재개 가능. 정상 raw 저장 후 pending 삭제.
- DDSUsage.execute 사용, reserve/complete 및 일일 상한 준수. 기본 장부 경로는 기존 DDSUsage 기본값, `RP_DDS_USAGE_PATH`로 명시 변경 가능. 테스트는 HOME 및 RP_DDS_USAGE_PATH를 tmp 격리.
- 이미지 파일을 저장하지 않으므로 bench/g15/frames 생성 없음. 기존 .gitignore에 frames 규칙은 없으며 기존 파일 수정 금지 때문에 추가하지 않음.

## GT와 정책
- G1 실행형 스크립트는 import 시 argparse/모델 추론 부작용이 있어 import하지 않음. 동일 생성 함수 `sim.cell_scene.scene_plan`을 import하여 장면 instance/class를 검증하고, G1 corrected GT outputs를 읽기 전용으로 재사용.
- tune GT: `bench/g1/tune_span_corrected.json`; eval GT: `selection_eval_part0..3.json`의 targets. MSAA 교정 GT, invisible box=None은 오답. eval100 지시300/absence620을 테스트에서 확인.
- 1.5 전용 exact phrase/class category 매핑, 클래스별 score top-1, IoU>=.5. Tiny span-min/4% cap을 적용하지 않음.
- 후보: score .10/.20/.25/.30/.35/.40/.50/.60/.70/.80/.90 × area cap 1/.25/.10. 수집 API bbox threshold .05, IoU threshold .8 고정.
- tune1000..1019의 20개 raw만으로 specificity>=.85 후보 중 선택 정확도 최대, specificity 최대, 큰 cap, 낮은 threshold 순 tie break. eligible 없으면 freeze 거부.
- freeze.json에 후보 전부/선택 정책/UTC 시각/해시/코드·vocab·scene·GT·tune raw 해시 기록. freeze 기존 파일 덮어쓰기 금지. eval raw를 열기 전 freeze 및 소스/GT/tune raw seal 검증. 이것은 실수 방지 봉인이며 악의적 파일 재작성 방지 서명은 아님.
- eval 전체 및 사전열람100000..100009 제외를 병기, selection/absence Wilson95, wrong/no-detection/duplicate 지표. 같은 장면 다중 지시 상관 미보정 CI 한계 및 Tiny와 **다른 실험**임을 출력.
- 부분 집계는 complete=false. eval100 전체는 `--score --split eval`로 수행. score는 저장 raw/기존 GT만 사용하고 네트워크/렌더 없음.

## 실행 예시 (부모 검토 후 직접 실행)
공통 WSL 환경:
```sh
source /home/user/anaconda3/etc/profile.d/conda.sh
conda activate robot_percept_g0c
cd /home/user/work/robot_percept
source sim_test/gl_env.sh
export PYTHONPATH=/home/user/work/robot_percept
export LD_LIBRARY_PATH=$CONDA_PREFIX/lib:${LD_LIBRARY_PATH:-}
```
계획:
```sh
python tools/eval_g15.py --plan --split tune --count 20
python tools/eval_g15.py --plan --split eval --start 100000 --count 30
```
수집은 upload 승인과 토큰을 부모가 별도 설정한 뒤, 렌더 GPU 이중 락 하에서만 실행:
```sh
flock -w 900 /tmp/rp_measure.lock -c 'flock -w 900 /tmp/rp_gpu.lock -c "python tools/eval_g15.py --run --split tune --count 20 --max-calls 20"'
python tools/eval_g15.py --freeze --split tune
python tools/eval_g15.py --score --split tune
flock -w 900 /tmp/rp_measure.lock -c 'flock -w 900 /tmp/rp_gpu.lock -c "python tools/eval_g15.py --run --split eval --start 100000 --count 30 --max-calls 30"'
# 동일 방식으로 나머지 eval 장면 수집. 일일 기본 상한50 준수, cap 임의 증액 금지.
python tools/eval_g15.py --score --split eval
# 30장 부분 결과가 필요하면 --start 100000 --count 30 추가, complete=false.
```
`--out <별도 경로>`로 독립 실험 가능. 실제 cap/비용 확인은 기존 DDSUsage 장부 및 공식 대시보드 사용.

## 검증
- robot_percept_g0c, gl_env.sh, 절대 PYTHONPATH, measure flock 안에서 `pytest -q tests/test_eval_g15.py`: **13 passed, 1 warning, 3.63s**.
- 검증 항목: raw 전체 반환값 저장/재개0호출, max-calls 누락·초과 차단, freeze 없이 eval 거부, category/label 매핑, Wilson/지표, 장부 call+completion, 일일상한, 실패 pending/중복호출 차단, upload gate, G1 GT 지시300/absence620, freeze/tune seal 변조 거부, plan CLI.
- warning은 기존 dash pytest plugin deprecated hook. 실제 API/렌더/전체 회귀 미실시.

## 미완 및 재개 지점
- V-EV15 독립 검증 대기. 실제 tune/eval API 수집, freeze 생성, 1.5 실제 수치 산출은 의도적으로 미실행. 부모가 검토 후 실행.
- 최초 실제 응답의 bbox가 pixels인지 API 계약과 함께 확인해야 함(현재 기존 클라이언트와 동일 bbox pixel 가정). out-of-frame/잘못된 수치는 채점에서 제외.
- API public response 이전의 HTTP 원봉투 저장이 필수라면 perception 파일 수정 금지 범위 내에서는 별도 승인/클라이언트 계약 확장이 필요. 현재 공개 detect 반환값 전체를 보존함.
- 현재 score 출력 지연은 장면당 의미 설명만 포함, raw에 장면별 latency_ms 모두 보존. Tiny 지시별 지연과 직접 비교 금지.

## V-EV15 1차 수정
- D1: 유효한 양의 bbox는 프레임 경계로 clip한 뒤 면적/IoU 판정. 소수점 경계 초과도 정상 처리.
- D2: 클래스 키 단독 fallback 삭제. 고정 9개 phrase 전체 일치만 매핑. 단독 클래스 키는 ambiguous_labels, 나머지 미매핑은 unmapped_labels로 각 그룹 결과에 기록(서로 배타적 카운트).
- 정책 매핑 버전 exact_phrase_only_v2. 이 수정 후 freeze 생성 필요.
- eval30은 complete=False이며 지시90/대상없음186. eval100의 300/620과 혼동 금지.
- 위 기존 정책 설명 중 exact phrase/class는 이 수정으로 exact phrase only로 대체. out-of-frame은 clip 후 퇴화하면 제외.

- V-EV15 수정 후 최종 자체 테스트: 15 passed, 1 warning, 3.89s (measure flock, HOME/RP tmp 격리). 실제 DDS/렌더 계속 0.
