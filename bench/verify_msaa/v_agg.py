import json,glob,numpy as np
rows=sum([json.load(open(f)) for f in sorted(glob.glob('bench/verify_msaa/v_part_*.json'))],[])
def agg(sel,tag):
    r=[x for x in rows if sel(x)]
    if r: print(tag,len(r),'iou_saved %.6f old %.6f new %.6f'%tuple(np.mean([x[k] for x in r]) for k in('iou_saved','iou_old','iou_new')))
agg(lambda x:x['ds']=='fp_n30_r3','mustard28')
for o in('mustard','box','cup'): agg(lambda x,o=o:x['ds']=='fp_smoke_v1' and x['obj']==o,'smoke '+o)
print('N',len(rows),'rgb_old_new',sum(x['rgb_old_new'] for x in rows),'files',sum(x['rgb_old_new']>0 for x in rows),'rgb_saved_new',sum(x['rgb_saved_new'] for x in rows))
print('gt_saved_vs_old',sum(x['gt_saved_vs_old'] for x in rows),'depth sum',sum(x['depth_px'] for x in rows),'max',max(x['depth_px'] for x in rows),'depth_saved_new',sum(x['depth_saved_new_px'] for x in rows),'depthmax_m',max(x['depth_max'] for x in rows))
print('seg px diff',sum(x['seg_px'] for x in rows),'other_ids',sum(x['other_ids_diff'] for x in rows),'new_extra',sum(x['new_extra'] for x in rows),'old_extra(missing in new)',sum(x['old_extra'] for x in rows))
print('click old!=new',sum(x['click_old']!=x['click_new'] for x in rows),'saved!=old',sum(x['click_saved']!=x['click_old'] for x in rows))
for ds in('fp_n30_r3','fp_smoke_v1'):
  for o in('mustard','box','cup'):
    r=[x for x in rows if x['ds']==ds and x['obj']==o]
    if r: print(ds,o,len(r),'click chg',sum(x['click_old']!=x['click_new'] for x in r))
print('overlap changed',sum(x['ov_old']!=x['ov_new'] for x in rows),'zero-overlap old/new',sum(not x['ov_old'] for x in rows),sum(not x['ov_new'] for x in rows))