# WSE test seal

## 목적

`test` 100개 장면을 한 번만 생성·실행하고, 장면 생성 코드·scene hash·사전등록 구성을 고정한다. 학습 정책 항목은 `excluded=true`이며 `reason`은 메인 에이전트가 seal 생성 전에 확정한다.

## 실행 순서

아래 run-id는 식별용 임의 지정 값이다. 각 batch가 만든 `.started` marker는 다음 실행 전에 반드시 커밋한다.

```bash
# 1. clean tree에서 seal 생성 후 manifest 커밋
python -m m2a.run.seal create --out m2a/notes/wse_test_seal.json
git add m2a/notes/wse_test_seal.json
git commit -m "m2a: add sealed test manifest"

# 2. seal 검증
python -m m2a.run.seal verify --manifest m2a/notes/wse_test_seal.json

# 3. 사전등록된 비제외 구성 5개를 각각 한 번 실행
python -m m2a.run.batch --final-test --seal m2a/notes/wse_test_seal.json --start 90000 --end 90099 --configs B0-script --perception O3-knn --run-id wse-test-b0-o3

git add m2a/notes/wse_seal_runs/B0-script__O3-knn.started && git commit -m "m2a: mark B0-script O3 test started"
python -m m2a.run.batch --final-test --seal m2a/notes/wse_test_seal.json --start 90000 --end 90099 --configs B1 --perception O3-knn --run-id wse-test-b1-o3
git add m2a/notes/wse_seal_runs/B1__O3-knn.started && git commit -m "m2a: mark B1 O3 test started"

python -m m2a.run.batch --final-test --seal m2a/notes/wse_test_seal.json --start 90000 --end 90099 --configs B1c --perception O3-knn --run-id wse-test-b1c-o3
git add m2a/notes/wse_seal_runs/B1c__O3-knn.started && git commit -m "m2a: mark B1c O3 test started"

python -m m2a.run.batch --final-test --seal m2a/notes/wse_test_seal.json --start 90000 --end 90099 --configs B4 --perception O3-knn --run-id wse-test-b4-o3
git add m2a/notes/wse_seal_runs/B4__O3-knn.started && git commit -m "m2a: mark B4 O3 test started"

python -m m2a.run.batch --final-test --seal m2a/notes/wse_test_seal.json --start 90000 --end 90099 --configs B1 --perception O0 --run-id wse-test-b1-o0
git add m2a/notes/wse_seal_runs/B1__O0.started && git commit -m "m2a: mark B1 O0 test started"
```

## 고정 항목과 run-once 규칙

- seed는 정확히 `90000..90099`, level/situation은 seal assignment, `grasp_mode=P-gate`, `R=3`으로 고정한다.
- 허용 pair는 manifest의 `preregistered` 중 `excluded=false`인 항목뿐이다.
- manifest는 생성 당시 코드 commit을 기록한다. 이후에는 manifest와 `.started` marker만 추가한 후속 commit만 허용한다.
- batch 시작 시 `<config>__<perception>.started`를 `O_EXCL`로 원자 생성한다. marker가 있으면 재실행하지 않으며 marker 자체를 커밋한다.

## 면접 설명

테스트 seed를 hash manifest로 봉인해 개발 중 test leakage와 장면 변경을 차단했습니다.
사전등록 구성과 원자적 run-once marker로 선택적 재실행에 따른 결과 편향을 막았습니다.
대신 seal 이후 구성 변경이 어렵지만, 최종 평가의 재현성과 감사 가능성을 우선했습니다.
