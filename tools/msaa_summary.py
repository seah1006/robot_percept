"""Summarize msaa_audit output, without modifying historical benchmark data."""
import json
from pathlib import Path
import numpy as np
ROOT=Path(__file__).resolve().parents[1]
d=json.loads((ROOT/'bench/msaa/audit.json').read_text()); rows=d['rows']
lines=['# MSAA 영향 재평가 (I-MS, 2026-11-16)','', '[시뮬GT] 교정 GT 재채점, SAM2/FP 재추론 0회. 기존 입력으로 저장된 SAM 마스크를 고정하여 GT만 교체. 모든 렌더는 measure→gpu 락/240초 제한.','', '## 1. 진단', '| 데이터 | 물체 | N | off4 추가오염px 합/최대 | off4 LCC 밖 합 | off0 LCC 밖 합 | bbox 면적비 최대 |','|-|-|-:|-:|-:|-:|-:|']
groups={}
for r in rows:groups.setdefault((r['dataset'],r['object']),[]).append(r)
def area(b):return (b[2]-b[0])*(b[3]-b[1]) if b else 0
for (ds,obj),rs in groups.items():
    lines.append(f"| {ds} | {obj} | {len(rs)} | {sum(r['false_id_pixels'] for r in rs)}/{max(r['false_id_pixels'] for r in rs)} | {sum(r['old']['outside_largest'] for r in rs)} | {sum(r['new']['outside_largest'] for r in rs)} | {max(area(r['old']['bbox'])/max(area(r['new']['bbox']),1) for r in rs):.3f} |")
lines+=['','- offsamples0은 ID 색 혼합 자체를 방지. largest connected component 후처리는 실제 가림으로 떨어진 물체 조각을 버리고, 본체에 붙은 오염을 제거 못하므로 채택하지 않음.','- 원본 live model/data를 사용하되 전용 Renderer context 생성 시에만 샘플0, finally 원복. RGB/depth context MSAA4 유지.','', '## 2. 재채점 (평균 IoU)', '| 데이터 | 물체 | N | 기존 GT | 교정 GT | 클릭 변경 | overlap 선택 변경 |','|-|-|-:|-:|-:|-:|-:|']
for (ds,obj),rs in groups.items():
    lines.append(f"| {ds} | {obj} | {len(rs)} | {np.mean([r['old_iou'] for r in rs]):.6f} | {np.mean([r['new_iou'] for r in rs]):.6f} | {sum(r['old_click']!=r['new_click'] for r in rs)}/{len(rs)} | {sum(r['overlap_choice_changed'] for r in rs)}/{len(rs)} |")
lines+=['','- 웹 overlap은 web/app.py select_at의 mask&seg 최대 overlap 규칙을 저장 SAM 마스크에 적용. replay가 모두 단일물체 장면이므로 다중물체 오선택 안정성 일반화 불가.','- HANDOFF mustard pose 30/30은 pose 원자료 독립 재계산 수치이며 mask IoU 성공 개수가 아님. 여기서 pose 재추론/집기 재실행하지 않음. 교정 클릭·depth로 재추론 시 pose 성공률 보장 못함.','- fp_n30_r3 replay 28/30만 존재. 없는 2개를 임의 복원/대체하지 않음. r3_gpu 파일럿 등 replay 없는 결과는 SAM 마스크가 없어 재채점 불가 [blocked: 저장 SAM 마스크 없음].','', '## 3. RGB / depth / 렌더 비용']
lines += [f"- 동일 상태 RGB 변경: {sum(r['rgb_changed_bytes'] for r in rows)} byte / {len(rows)}장.",f"- 저장 RGB 대비 현재 RGB 변경: {sum(r['saved_rgb_changed_bytes'] for r in rows)} byte. 저장 GT 대비 재생 legacy GT 변경: {sum(r['saved_gt_vs_current_legacy_pixels'] for r in rows)} pixel.",f"- depth 변경: 합 {sum(r['depth_changed_pixels'] for r in rows)}px, 장당 최대 {max(r['depth_changed_pixels'] for r in rows)}px. 원시 depth 렌더 context 불변이며 최종 segmentation 경계 0 마스킹만 변화."]
a=np.array(rows[0]['paired_render_ms']); diff=a[:,1]-a[:,0]; rng=np.random.default_rng(0); ci=np.percentile(np.mean(rng.choice(diff,(10000,len(diff))),axis=1),[2.5,97.5])
lines += [f"- 640×480 RGB+depth+seg {len(a)}쌍: legacy 평균 {a[:,0].mean():.3f}ms → 교정 {a[:,1].mean():.3f}ms, 평균 증가 {diff.mean():.3f}ms (paired bootstrap95% {ci[0]:.3f}~{ci[1]:.3f}ms).",'- RGB-only 및 segmentation=False는 추가 Renderer 생성/렌더 호출 0회. 웹은 seg 필요 시에만 분리 pass. 30fps 전체 웹 달성 여부는 별도 통합측정 대상(이 측정은 full RGB-D+seg 경로).']
lines += ['', '## 4. 환경 / 원자료',f"- 측정시각: {d['context']['time']}",f"- load: {d['context']['load'].strip()}",'- '+d['context']['concurrent'],'- 원자료: bench/msaa/audit.json; 측정도구 tools/msaa_audit.py; 집계 tools/msaa_summary.py.','- GPU 정보:', '```',d['context']['gpu'],'```','','## 5. 자체 검사','- /tmp/msaa_tests.log 참고. 전체 pytest는 검증자 소유, 구현자는 tests/test_seg_msaa.py만 실행.','- 커밋 없음, web/* 미변경.','']
(ROOT/'notes/msaa_results.md').write_text('\n'.join(lines))
print('rows',len(rows),'render_delta',diff.mean(),'CI',ci)
