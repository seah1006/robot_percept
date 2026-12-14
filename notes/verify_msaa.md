# V-MS 검증 (MSAA seg 전용 context) - 재개판, 2026-11-16

## 판정: 조건부 PASS (재현 가능한 범위만) / 렌더 시간은 NEEDS WORK(미재현, blocked)
- 부모 공지(사용자 5080 테스트 시작)로 새 렌더 시간 측정은 하지 않음. 구현자 +0.626ms CI[-0.596,1.837]은 독립 재현 못 함.

## 코드 리뷰 (sim/env.py, git diff b80d817 대비 변경은 seg 경로+close만)
- seg 전용 Renderer는 offsamples=0으로 생성 후 finally로 원복, 기존 _renderer(RGB/depth)는 손대지 않음. 테스트에서 offsamples==4 유지 확인.
- close()가 seg/RGB 둘 다 해제, reset 재컴파일 시 _compile->close로 seg_renderer None 됨(테스트 확인). 기본 경로 호환 OK(segmentation=False면 seg renderer 생성 안 함).
- 경미: seg Renderer가 두 번째 GL context라 메모리/생성 비용 추가(첫 seg 호출 시 1회). 문서화 권장.

## 독립 재현 (원본 b80d817 env.py를 bench/verify_msaa/env_b80d817.py로 추출, 저장 replay 43개 재채점, SAM 재추론 0)
| 항목 | 구현자 | 직접 재현 |
|-|-|-|
| RGB old vs new byte | 0/43 | 0 (저장 RGB 대비도 0) |
| 저장 GT vs 재생 legacy GT | 0 | 0 |
| depth 변화 합/장당 최대 | 1479 / 54 | 1479 / 54 (저장 depth 대비 동일 1479) |
| seg 차이 | - | 1397px (신규 물체px 1396 추가, 1 감소, 타 ID 변화 0) |
| mustard28 IoU | .426495→.427840 | .426495→.427840 |
| smoke mustard | .830399→.837849 | .830399→.837849 |
| smoke box | .940613→.960838 | .940613→.960838 |
| smoke cup | .974704→.988964 | .974704→.988964 |
| 클릭 좌표 변화 | 6/43 (4+1+1+0) | 6/43 (4,1,1,0) |
| overlap 선택 변화 | 0/43 | 0/43 (둘 다 overlap 0 사례 없음) |
| tests/test_seg_msaa.py | 2 PASS | 2 passed (21.5s) |
- 참고: depth 최대 절대변화 1.98m는 경계 픽셀이 0(무효)로 마스킹되는 값 차이이며 원시 depth 렌더 변화 아님.
- 한계: replay는 모두 단일 물체 장면이라 overlap 선택 안정성 일반화 불가. 파일럿/누락 replay 2개 재채점 blocked(저장 마스크 없음). 이 결과로 r1~r3 전체가 틀렸다고 단정 못 함(Panda 43장은 경계 픽셀 차이뿐, 먼 오염/bbox 부풀림 0).
- 원자료/스크립트: bench/verify_msaa/v_part.py, v_agg.py, v_part_*.json, v_run5/6.sh.

## 재개점
- 렌더 시간 재현만 남음(사용자 테스트 종료 공지 후 락 안 30쌍 교차 측정). 이전 baseline_head*.json은 경쟁 오염 INVALID 파일 존재.