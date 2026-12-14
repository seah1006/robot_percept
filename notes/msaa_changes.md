# MSAA 수정 기록 (I-MS, 2026-11-16)
1. sim/env.py: RGB/depth 원래 context 유지. seg 전용 Renderer 생성 시에만 offsamples=0으로 설정하고 finally 원복. 같은 live model/data 사용, reset 재컴파일/close 시 두 context 해제.
2. tools/msaa_audit.py: 저장 SAM 마스크 재추론 없이 corrected GT 재채점, old/new bbox·연결성분·클릭·overlap·RGB/depth·paired latency 기록.
3. tests/test_seg_msaa.py: RGB 바이트/seg0 reference/연결성/bbox/depth-only 불변/close/reset 검사 2개.
4. web/*, perception/cell_adapter.py 미변경. 커밋 없음.

## 재개 지점
- 감사 exec1065: measure→gpu 이중락 timeout240. /tmp/msaa_audit.log, bench/msaa/audit.json(진행 중에도 갱신).
- 자체 pytest exec1066: 같은 이중락 timeout60. /tmp/msaa_tests.log.
- V-MS AYbdVVSjS3lZmCrd에 묶음1 전달. 검증자가 먼저 시작한 baseline은 코드 수정과 겹쳐 old/new 모두 corrected가 될 수 있음을 통보.
- 다음: audit 결과 요약 notes/msaa_results.md, 측정 큰 경우 옵션화 검토. 저장 replay 43개 발견.

## 최종 재개 지점
- 감사/자체테스트 완료 원자료: bench/msaa/audit.json, /tmp/msaa_tests.log. 결과 notes/msaa_results.md.
- 검증자 V-MS 독립 검증 및 전체 회귀 판정 대기. 저장 마스크 없는 과거 파일럿 재추론은 미실시.

- 최종 자체 테스트 2/2 PASS(10.40s), warning1(기존 dash plugin). 신규 회귀 관측0, 전체 suite 미실시(검증자 소유).
- 성능차 +0.626ms CI[-0.596,1.837]로 큰 증가 미입증, 교정 기본ON 유지.
