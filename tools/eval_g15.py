"""Scene-once DDS evaluation. Offline tuning and sealed evaluation."""
import argparse
from datetime import datetime, timezone
import fcntl
import hashlib
import io
import json
import math
import os
from pathlib import Path
import re
import time
ROOT=Path(__file__).resolve().parents[1]
MODEL='GroundingDino-1.5-Pro'
OUT=ROOT/'bench/g15'

def now(): return datetime.now(timezone.utc).isoformat()
def filehash(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def digest(v): return hashlib.sha256(json.dumps(v,sort_keys=True,ensure_ascii=False,allow_nan=False).encode()).hexdigest()
def vocab(): return json.loads((ROOT/'config/vocab_ko_en.yaml').read_text())['phrases']
def prompt(): return ' . '.join(vocab().values())+' .'
def save(p,d):
    p=Path(p);p.parent.mkdir(parents=True,exist_ok=True)
    tmp=p.with_suffix('.tmp');tmp.write_text(json.dumps(d,ensure_ascii=False,indent=2,allow_nan=False));tmp.replace(p)
def rawpath(out,split,seed): return Path(out)/'raw'/f'{split}_{seed}.json'
def seeds_for(split,start=None,count=None):
    lo,hi=(1000,1020) if split=='tune' else (100000,100100)
    start=lo if start is None else start;count=hi-start if count is None else count
    if count<1 or start<lo or start+count>hi: raise ValueError('split seed range exceeded')
    return list(range(start,start+count))
def load(out,split,seed):
    d=json.loads(rawpath(out,split,seed).read_text())
    if (d['model']!=MODEL or d['split']!=split or d['seed']!=seed or d['prompt']!=prompt()
        or d['frame_size']!=[640,480] or d['request']['bbox_threshold']!=.05
        or not isinstance(d['response']['objects'],list)): raise ValueError('raw provenance mismatch')
    return d

def plan(out,split,seeds):
    missing=[s for s in seeds if not rawpath(out,split,s).exists()]
    return dict(model=MODEL,source='[시뮬인식]',gt_assist=False,split=split,scenes=len(seeds),cached=len(seeds)-len(missing),expected_calls=len(missing),estimated_cost_cny=round(.1*len(missing),2),cost_note='가정 0.1 CNY/장, 공식 청구액 아님',missing=missing)

def render(seed):
    from sim.cell_scene_eval import open_evaluation_scene
    from PIL import Image
    scene=open_evaluation_scene(seed,640,480)
    try:
        image=Image.fromarray(scene.rgb());stream=io.BytesIO();image.save(stream,format='JPEG',quality=95)
        return stream.getvalue(),list(image.size)
    finally: scene.close()

def collect(out,split,seeds,max_calls,client=None,renderer=None,ledger=None):
    from perception.gdino15_api import GroundingDino15,read_token
    from perception.dds_usage import DDSUsage
    if max_calls is None or max_calls<0: raise ValueError('--run requires --max-calls N >= 0')
    out=Path(out);out.mkdir(parents=True,exist_ok=True)
    with (out/'.collect.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX)
        p=plan(out,split,seeds)
        for s in seeds:
            if rawpath(out,split,s).exists(): load(out,split,s)
        if p['expected_calls']>max_calls: raise ValueError('max-calls exceeded; no calls made')
        if not p['missing']: return p
        if os.getenv('RP_GDINO15_ALLOW_UPLOAD')!='1' or not read_token(): raise ValueError('upload approval and DDS token required')
        client=client or GroundingDino15();renderer=renderer or render
        ledger=ledger or DDSUsage(path=os.getenv('RP_DDS_USAGE_PATH') or None)
        for seed in p['missing']:
            target=rawpath(out,split,seed);pending=target.with_suffix('.pending.json')
            if pending.exists(): raise RuntimeError('unresolved prior attempt: inspect ledger; automatic retry blocked')
            jpeg,size=renderer(seed)
            request=dict(model=MODEL,prompt=prompt(),bbox_threshold=.05,iou_threshold=.8)
            save(pending,dict(timestamp=now(),split=split,seed=seed,request=request))
            start=time.perf_counter()
            response=ledger.execute(MODEL,lambda:client.detect(jpeg,prompt(),source='simulation',bbox_threshold=.05,iou_threshold=.8,model='pro'))
            save(target,dict(schema_version=1,split=split,seed=seed,model=MODEL,prompt=prompt(),request=request,response=response,objects=response['objects'],latency_ms=(time.perf_counter()-start)*1000,frame_sha256=hashlib.sha256(jpeg).hexdigest(),frame_size=size,timestamp=now(),source='[시뮬인식]',gt_assist=False))
            load(out,split,seed);pending.unlink()
        return plan(out,split,seeds)

def normalize(s): return re.sub(r'[^a-z0-9]+',' ',s.lower()).strip()
def map_label(label):
    if not isinstance(label,str): return None
    for cls,phrase in vocab().items():
        if normalize(label)==normalize(phrase): return cls
    return None

def iou(a,b):
    inter=max(0,min(a[2],b[2])-max(a[0],b[0]))*max(0,min(a[3],b[3])-max(a[1],b[1]))
    return inter/max(1e-9,(a[2]-a[0])*(a[3]-a[1])+(b[2]-b[0])*(b[3]-b[1])-inter)

def select(d,policy):
    picks={};w,h=d['frame_size']
    for obj in d['response']['objects']:
        cls=map_label(obj.get('category',obj.get('label')));box=obj.get('bbox');score=obj.get('score')
        if cls is None or not isinstance(box,list) or len(box)!=4: continue
        if not all(type(x) in (int,float) and math.isfinite(x) for x in box): continue
        if type(score) not in (int,float) or not math.isfinite(score) or not 0<=score<=1: continue
        a,b,c,e=box
        if not (a<c and b<e): continue
        a,b,c,e=max(0,min(w,a)),max(0,min(h,b)),max(0,min(w,c)),max(0,min(h,e))
        if not (a<c and b<e): continue
        box=[a,b,c,e]
        if score<policy['score_threshold'] or (c-a)*(e-b)/(w*h)>policy['area_cap']: continue
        if cls not in picks or score>picks[cls]['score']: picks[cls]=dict(box=box,score=score)
    return picks

def truth_records(split):
    # Executable G1 script has import-time inference. Reuse corrected saved GT
    # plus the same scene generator, not that unsafe executable module.
    from sim.cell_scene import scene_plan
    paths=[ROOT/'bench/g1/tune_span_corrected.json'] if split=='tune' else [ROOT/f'bench/g1/selection_eval_part{i}.json' for i in range(4)]
    truth={}
    for p in paths:
        for r in json.loads(p.read_text())['records']:
            targets=r['targets'];generated=scene_plan(r['seed'])['objects']
            if [(t['instance_id'],t['class_id']) for t in targets]!=[(t['instance_id'],t['class_id']) for t in generated]: raise ValueError('G1 scene/GT mismatch')
            truth[r['seed']]=targets
    return truth

def stat(k,n):
    if not n: return dict(correct=k,n=n,estimate=None,wilson95=None)
    z=1.959963984540054;p=k/n;den=1+z*z/n;center=(p+z*z/(2*n))/den;half=z*math.sqrt(p*(1-p)/n+z*z/(4*n*n))/den
    return dict(correct=k,n=n,estimate=p,wilson95=[center-half,center+half])
def metrics(rows,truth,policy):
    ok=n=absok=absn=wrong=nodet=dupn=dupok=unmapped=ambiguous=0
    for r in rows:
        targets=truth[r['seed']];picks=select(r,policy)
        for obj in r['response']['objects']:
            label=obj.get('category',obj.get('label'))
            if map_label(label) is None:
                if isinstance(label,str) and normalize(label) in {normalize(k) for k in vocab()}: ambiguous+=1
                else: unmapped+=1
        for cls in vocab():
            ts=[t for t in targets if t['class_id']==cls];pick=picks.get(cls)
            if not ts: absn+=1;absok+=pick is None
            for t in ts:
                good=bool(pick and t['box'] and iou(pick['box'],t['box'])>=.5)
                n+=1;ok+=good;nodet+=pick is None;wrong+=pick is not None and not good
                if len(ts)>1: dupn+=1;dupok+=good
    return dict(selection=stat(ok,n),absent_specificity=stat(absok,absn),wrong_present=wrong,no_detection=nodet,wrong_total=wrong+absn-absok,duplicate_same_color=stat(dupok,dupn),unmapped_labels=unmapped,ambiguous_labels=ambiguous)

def provenance():
    return dict(code=filehash(__file__),vocab=filehash(ROOT/'config/vocab_ko_en.yaml'),scene=filehash(ROOT/'sim/cell_scene.py'),tune_gt=filehash(ROOT/'bench/g1/tune_span_corrected.json'),eval_gt=[filehash(ROOT/f'bench/g1/selection_eval_part{i}.json') for i in range(4)])
def freeze(out):
    out=Path(out);path=out/'freeze.json'
    if path.exists(): raise ValueError('freeze exists; refuse overwrite')
    seeds=seeds_for('tune');rows=[load(out,'tune',s) for s in seeds];truth=truth_records('tune');candidates=[]
    # 1.5 policy: score and optional broad area caps, never Tiny span/4% rules.
    for threshold in (.1,.2,.25,.3,.35,.4,.5,.6,.7,.8,.9):
        for cap in (1.,.25,.1):
            policy=dict(score_threshold=threshold,area_cap=cap,label_mapping='exact_phrase_only_v2',box_units='pixels')
            candidates.append(dict(policy=policy,metrics=metrics(rows,truth,policy)))
    eligible=[c for c in candidates if c['metrics']['absent_specificity']['estimate']>=.85]
    if not eligible: raise ValueError('no tune candidate reaches specificity .85; do not inspect eval')
    best=max(eligible,key=lambda c:(c['metrics']['selection']['estimate'],c['metrics']['absent_specificity']['estimate'],c['policy']['area_cap'],-c['policy']['score_threshold']))
    data=dict(schema_version=1,model=MODEL,frozen_at=now(),policy=best['policy'],objective='tune specificity >= .85 then max selection, specificity, larger cap, lower threshold',candidates=candidates,provenance=provenance(),tune_raw={str(s):filehash(rawpath(out,'tune',s)) for s in seeds})
    data['sha256']=digest(data);save(path,data);return data

def verify_freeze(out):
    path=Path(out)/'freeze.json'
    if not path.exists(): raise ValueError('eval scoring forbidden without freeze')
    d=json.loads(path.read_text());checksum=d.pop('sha256')
    if digest(d)!=checksum or d['provenance']!=provenance(): raise ValueError('freeze seal/code/GT mismatch')
    if d['tune_raw']!={str(s):filehash(rawpath(out,'tune',s)) for s in seeds_for('tune')}: raise ValueError('tune raw changed after freeze')
    d['sha256']=checksum;return d

def score(out,split,seeds):
    frozen=verify_freeze(out)  # Must precede ANY eval raw parsing.
    rows=[load(out,split,s) for s in seeds];truth=truth_records(split)
    groups={'include_all':metrics(rows,truth,frozen['policy'])}
    if split=='eval': groups['exclude_preseen_10']=metrics([r for r in rows if r['seed']>=100010],truth,frozen['policy'])
    result=dict(model=MODEL,source='[시뮬인식]',gt_assist=False,split=split,scenes=len(rows),complete=seeds==seeds_for(split),freeze_sha256=frozen['sha256'],scored_at=now(),groups=groups,raw_hashes={str(s):filehash(rawpath(out,split,s)) for s in seeds},ci_note='지시 단위 Wilson 95%는 기술적 구간. 같은 장면 다중 지시 상관 미보정.',comparison_note='Tiny G1과는 다른 실험. 동일 장면/지시/GT, 클래스별 top-1 IoU>=0.5.',latency_note='장면당 1회 API 지연. 지시별 반복 추론 지연과 다름.')
    save(Path(out)/f'score_{split}_{seeds[0]}_{len(seeds)}.json',result);return result

def main(argv=None):
    ap=argparse.ArgumentParser(description=__doc__);mode=ap.add_mutually_exclusive_group(required=True)
    for name in ('plan','run','score','freeze'): mode.add_argument('--'+name,action='store_true')
    ap.add_argument('--split',choices=['tune','eval'],default='tune');ap.add_argument('--start',type=int);ap.add_argument('--count',type=int);ap.add_argument('--max-calls',type=int);ap.add_argument('--out',type=Path,default=OUT)
    args=ap.parse_args(argv)
    try:
        seeds=seeds_for(args.split,args.start,args.count)
        if args.plan: result=plan(args.out,args.split,seeds)
        elif args.run: result=collect(args.out,args.split,seeds,args.max_calls)
        elif args.freeze:
            if args.split!='tune': raise ValueError('freeze uses tune only')
            result=freeze(args.out)
        else: result=score(args.out,args.split,seeds)
        print(json.dumps(result,ensure_ascii=False,indent=2))
    except (ValueError,RuntimeError,OSError,KeyError) as exc: ap.exit(2,f'{type(exc).__name__}: {exc}\n')
if __name__=='__main__': main()
