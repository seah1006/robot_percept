import json,random,math,subprocess,sys
from pathlib import Path
sys.path.insert(0,'.')
import tools.eval_g15 as E
out=Path('/tmp/v15m');rng=random.Random(7)
V=json.load(open('config/vocab_ko_en.yaml'))['phrases'];P=E.prompt()
def gt(split):
    t={}
    paths=['bench/g1/tune_span_corrected.json'] if split=='tune' else [f'bench/g1/selection_eval_part{i}.json' for i in range(4)]
    for p in paths:
        for r in json.load(open(p))['records']:t[r['seed']]=r['targets']
    return t
def mk(split,seeds):
    G=gt(split)
    for s in seeds:
        objs=[]
        for t in G[s]:
            if t['box'] and rng.random()<.7:
                b=[float(x)+rng.uniform(-4,4) for x in t['box']];b=[max(0,b[0]),max(0,b[1]),min(640,b[2]),min(480,b[3])]
                lab=V[t['class_id']] if rng.random()<.8 else t['class_id']
                objs.append(dict(bbox=b,label=lab,score=rng.uniform(.3,.95)))
        for _ in range(rng.randint(0,3)):
            x=rng.uniform(0,500);y=rng.uniform(0,380);objs.append(dict(bbox=[x,y,x+rng.uniform(10,100),y+rng.uniform(10,80)],label=rng.choice(list(V.values())),score=rng.uniform(.05,.9)))
        objs.append(dict(bbox=[1,1,5,5],label='unknown thing',score=.9))
        E.save(E.rawpath(out,split,s),dict(schema_version=1,split=split,seed=s,model=E.MODEL,prompt=P,request=dict(model=E.MODEL,prompt=P,bbox_threshold=.05,iou_threshold=.8),response=dict(ok=True,objects=objs),objects=objs,latency_ms=1,frame_sha256='x',frame_size=[640,480],timestamp='t',source='[시뮬인식]',gt_assist=False))
mk('tune',range(1000,1020));mk('eval',range(100000,100030))
def run(*a):
    r=subprocess.run([sys.executable,'tools/eval_g15.py',*a,'--out',str(out)],capture_output=True,text=True);return r
print(run('--score','--split','eval','--start','100000','--count','30').stderr.strip())
r=run('--freeze');print('freeze rc',r.returncode,r.stderr[-200:]);fz=json.load(open(out/'freeze.json'));pol=fz['policy'];print(pol)
r=run('--score','--split','eval','--start','100000','--count','30');print('score rc',r.returncode,r.stderr[-200:])
sc=json.load(open(out/'score_eval_100000_30.json'))
# independent
def norm(s):return ''.join(c if c.isalnum() else ' ' for c in s.lower()).split()
def iou(a,b):
    i=max(0,min(a[2],b[2])-max(a[0],b[0]))*max(0,min(a[3],b[3])-max(a[1],b[1]));return i/((a[2]-a[0])*(a[3]-a[1])+(b[2]-b[0])*(b[3]-b[1])-i)
def mapc(l):
    for k,p in V.items():
        if norm(l)==norm(p):return k
def mine(seeds,GT,pol):
    ok=n=ao=an=0
    for s in seeds:
        d=json.load(open(E.rawpath(out,'eval',s)));best={}
        for o in d['objects']:
            c=mapc(o['label']);b=[min(max(o['bbox'][0],0),640),min(max(o['bbox'][1],0),480),min(max(o['bbox'][2],0),640),min(max(o['bbox'][3],0),480)]
            if c is None or o['score']<pol['score_threshold']:continue
            if (b[2]-b[0])*(b[3]-b[1])/(640*480)>pol['area_cap']:continue
            if c not in best or o['score']>best[c][0]:best[c]=(o['score'],b)
        for c in V:
            ts=[t for t in GT[s] if t['class_id']==c]
            if not ts:an+=1;ao+=c not in best
            for t in ts:
                n+=1;ok+=bool(c in best and t['box'] and iou(best[c][1],t['box'])>=.5)
    return ok,n,ao,an
G=gt('eval');ss=list(range(100000,100030))
for name,sub in (('include_all',ss),('exclude_preseen_10',[x for x in ss if x>=100010])):
    m=mine(sub,G,pol);g=sc['groups'][name]
    print(name,'mine',m,'tool',g['selection']['correct'],g['selection']['n'],g['absent_specificity']['correct'],g['absent_specificity']['n'])
# tamper: edit tune raw after freeze
p=E.rawpath(out,'tune',1000);t=p.read_text();p.write_text(t.replace('"score": ','"score":  ',1))
r=run('--score','--split','eval','--start','100000','--count','30');print('tamper tune rc',r.returncode,r.stderr.strip()[-120:]);p.write_text(t)
# bbox just outside frame
import copy
d=json.load(open(E.rawpath(out,'eval',100000)));d['response']['objects']=[dict(bbox=[600,400,640.4,480.2],label='red mug',score=.9)]
print('slightly-outside box kept?',E.select(d,dict(score_threshold=.1,area_cap=1.)))
print('bare labels',[E.map_label(x) for x in ('bottle','box','cup','mug','Red Mug','blue box.','small box')])
