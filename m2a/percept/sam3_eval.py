"""Dev-only SAM 3 proposal evaluation against visible GT masks."""
import argparse, json, time
from collections import Counter, defaultdict
from pathlib import Path
import numpy as np
from m2a.common import load_layout
from m2a.percept.geometry import backproject
from m2a.percept.sam3_adapter import DEFAULT_PROMPTS, _Sam3Runtime, mask_iou, table_region
from m2a.percept.v1 import box_iou, box_of, plateau_proposals


def match(pred, gt):
    pairs=sorted(((box_iou(box_of(p),box_of(g)),i,j) for i,p in enumerate(pred) for j,g in enumerate(gt)),reverse=True)
    out=[]; pi=set(); gi=set()
    for score,i,j in pairs:
        if score>=.5 and i not in pi and j not in gi:
            out.append((i,j,mask_iou(pred[i],gt[j]))); pi.add(i); gi.add(j)
    return out


def fuse(plateau,sam,duplicate_iou=.50):
    """Plateau-first union; duplicate_iou=.50 is 임의 지정."""
    out=list(plateau)
    for mask in sam:
        if not any(mask_iou(mask,old)>=duplicate_iou for old in out): out.append(mask)
    return out


def accumulator(): return dict(gt=0,visible=0,predictions=0,tp=0,ious=[],by_part=defaultdict(Counter))

def add(acc,predictions,gt_all,gt_masks,gt_parts):
    pairs=match(predictions,gt_masks); acc['gt']+=len(gt_all); acc['visible']+=len(gt_masks)
    acc['predictions']+=len(predictions); acc['tp']+=len(pairs); acc['ious'].extend(x[2] for x in pairs)
    matched={j for _,j,_ in pairs}; allc=Counter(gt_all); visc=Counter(gt_parts); matc=Counter(gt_parts[j] for j in matched)
    for pid in allc:
        acc['by_part'][pid]['gt']+=allc[pid]; acc['by_part'][pid]['visible']+=visc[pid]; acc['by_part'][pid]['tp']+=matc[pid]

def summary(acc):
    gt,vis,pred,tp=(acc[k] for k in ('gt','visible','predictions','tp'))
    return dict(gt=gt,visible=vis,predictions=pred,tp=tp,recall_all=tp/gt if gt else None,
        recall_visible=tp/vis if vis else None,precision=tp/pred if pred else None,
        mask_iou_tp=float(np.mean(acc['ious'])) if acc['ious'] else None,
        per_part={p:dict(v,recall_all=v['tp']/v['gt'] if v['gt'] else None,
            recall_visible=v['tp']/v['visible'] if v['visible'] else None) for p,v in sorted(acc['by_part'].items())})

def overlay(path,rgb,masks,title):
    from PIL import Image,ImageDraw
    image=rgb.astype(np.float32).copy(); colors=np.asarray([[239,83,80],[66,165,245],[102,187,106],[255,202,40],[171,71,188],[255,112,67],[38,198,218],[141,110,99]])
    for i,mask in enumerate(masks): image[mask]=image[mask]*.45+colors[i%len(colors)]*.55
    im=Image.fromarray(np.clip(image,0,255).astype(np.uint8)); canvas=Image.new('RGB',(im.width,im.height+28),'white'); canvas.paste(im,(0,28)); ImageDraw.Draw(canvas).text((8,7),title,fill='black'); canvas.save(path)

def main():
    ap=argparse.ArgumentParser(); ap.add_argument('--root',type=Path,default=Path('~/m2a_data/percept_v2').expanduser()); ap.add_argument('--out-root',type=Path,default=Path('~/m2a_data/percept_sam3').expanduser()); ap.add_argument('--summary',type=Path,default=Path('m2a/notes/wsg4_eval.json')); ap.add_argument('--device',default='cuda'); ap.add_argument('--dtype',default='float16'); ap.add_argument('--offset',type=int,default=0); ap.add_argument('--count',type=int,default=100); args=ap.parse_args()
    if not 0<=args.offset<args.offset+args.count<=100: ap.error('dev offset/count must stay in 0..100')
    layout=load_layout(); runtime=_Sam3Runtime(args.device,args.dtype); args.out_root.mkdir(parents=True,exist_ok=True); (args.out_root/'raw').mkdir(exist_ok=True); (args.out_root/'overlays').mkdir(exist_ok=True)
    acc={k:accumulator() for k in ('plateau','sam3','fusion')}; rows=[]; candidates=[]
    for seed in range(10000+args.offset,10000+args.offset+args.count):
        with np.load(args.root/'dev'/f'{seed}.npz') as d:
            rgb,depth,K,T=np.asarray(d['rgb']),np.asarray(d['depth']),np.asarray(d['K']),np.asarray(d['T_table_cam']); robot=np.asarray(d['robot_mask'],bool); cloud=backproject(depth,K,T)
            plateau=[p['mask'] for p in plateau_proposals(depth,cloud,layout,exclude=robot)]; table=table_region(depth,K,T,layout['table']['size_xy'])
            t=time.perf_counter(); sam,scores,labels=runtime.segment(rgb,DEFAULT_PROMPTS,table_mask=table,robot_mask=robot); latency=time.perf_counter()-t; fusion=fuse(plateau,sam)
            visible_idx=[i for i,m in enumerate(d['masks']) if m.any()]; gt_masks=[np.asarray(d['masks'][i],bool) for i in visible_idx]; gt_parts=[str(d['part_ids'][i]) for i in visible_idx]; gt_all=[str(x) for x in d['part_ids']]
            scene={}
            for name,pred in [('plateau',plateau),('sam3',list(sam)),('fusion',fusion)]:
                pairs=match(pred,gt_masks); add(acc[name],pred,gt_all,gt_masks,gt_parts); scene[name]=dict(predictions=len(pred),tp=len(pairs),recall=len(pairs)/max(len(gt_masks),1),mean_iou=float(np.mean([x[2] for x in pairs])) if pairs else None)
            row=dict(seed=seed,latency_s=latency,**scene); rows.append(row); np.savez_compressed(args.out_root/'raw'/f'{seed}.npz',masks=sam,scores=scores,labels=labels); candidates.append((scene['sam3']['recall'],seed,rgb.copy(),sam.copy(),scene['fusion']['tp']-scene['plateau']['tp'])); print(json.dumps(row),flush=True)
    result={k:summary(v) for k,v in acc.items()}; lats=[r['latency_s'] for r in rows]; result['config']=dict(split='dev',seeds=[10000+args.offset,9999+args.offset+args.count],prompts=list(DEFAULT_PROMPTS),matching='greedy box IoU >= 0.5 (same as percept/eval.py)',latency_s=dict(p50=float(np.percentile(lats,50)),p95=float(np.percentile(lats,95))))
    args.summary.write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8'); (args.out_root/'raw'/'rows.jsonl').write_text(''.join(json.dumps(r)+'\n' for r in rows),encoding='utf-8')
    candidates.sort(key=lambda x:x[0]); worst,best=candidates[0],candidates[-1]; rescued=max(candidates,key=lambda x:x[4]); overlay(args.out_root/'overlays'/f'failure_{worst[1]}.png',worst[2],worst[3],f'SAM 3 failure seed {worst[1]} recall {worst[0]:.2f}'); overlay(args.out_root/'overlays'/f'good_{best[1]}.png',best[2],best[3],f'SAM 3 good seed {best[1]} recall {best[0]:.2f}'); overlay(args.out_root/'overlays'/f'fusion_{rescued[1]}.png',rescued[2],rescued[3],f'Fusion candidate seed {rescued[1]} SAM masks'); print(json.dumps(result,indent=2))
if __name__=='__main__': main()
