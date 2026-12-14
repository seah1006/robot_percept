import json,hashlib,math,re,os,sys
from pathlib import Path
sys.path.insert(0,'.')
R=Path('bench/g15');V=json.load(open('config/vocab_ko_en.yaml'))['phrases']
sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
fz=json.load(open(R/'freeze.json'));pol=fz['policy']
print('== seal')
ft=os.path.getmtime(R/'freeze.json');print('freeze mtime',ft,'code mtime<freeze',os.path.getmtime('tools/eval_g15.py')<ft,'tests',os.path.getmtime('tools/eval_g15.py'))
print('tune raw hash match',all(sha(R/'raw'/f'tune_{s}.json')==h for s,h in fz['tune_raw'].items()),len(fz['tune_raw']))
ev=[os.path.getmtime(R/'raw'/f'eval_{s}.json') for s in range(100000,100030)];print('first eval raw - freeze (s)',min(ev)-ft)
print('max tune raw mtime<freeze',max(os.path.getmtime(R/'raw'/f'tune_{s}.json') for s in range(1000,1020))<ft)
import tools.eval_g15 as E
print('freeze code hash == current',fz['provenance']['code']==sha('tools/eval_g15.py'))
# ledger
L=[json.loads(l) for l in open(os.path.expanduser('~/.local/state/robot_percept/dds_usage.jsonl'))]
calls=[l for l in L if l['event']=='call'];comp=[l for l in L if l['event']=='completion']
print('ledger calls',len(calls),'completions',len(comp),'success',sum(c['success'] for c in comp),'models',{c['model'] for c in calls})
# score file
sc=json.load(open(R/'score_eval_100000_30.json'));print('score freeze sha match',sc['freeze_sha256']==fz['sha256'],'raw hashes match',all(sha(R/'raw'/f'eval_{s}.json')==h for s,h in sc['raw_hashes'].items()))
# independent rescoring
def norm(s):return ' '.join(re.sub(r'[^a-z0-9]+',' ',s.lower()).split())
pn={norm(p):k for k,p in V.items()}
def iou(a,b):
    i=max(0,min(a[2],b[2])-max(a[0],b[0]))*max(0,min(a[3],b[3])-max(a[1],b[1]));return i/((a[2]-a[0])*(a[3]-a[1])+(b[2]-b[0])*(b[3]-b[1])-i)
G={}
for i in range(4):
    for r in json.load(open(f'bench/g1/selection_eval_part{i}.json'))['records']:G[r['seed']]=r
def picks15(seed):
    d=json.load(open(R/'raw'/f'eval_{seed}.json'));best={};allobj=[]
    for o in d['response']['objects']:
        c=pn.get(norm(o['label']));b=[min(max(x,0),m) for x,m in zip(o['bbox'],(640,480,640,480))]
        allobj.append((c,o['label'],o['score'],b))
        if c is None or b[2]<=b[0] or b[3]<=b[1] or o['score']<pol['score_threshold']:continue
        if (b[2]-b[0])*(b[3]-b[1])/(640*480)>pol['area_cap']:continue
        if c not in best or o['score']>best[c][0]:best[c]=(o['score'],b)
    return best,allobj
v2=json.load(open('bench/g1/selection_freeze_v2r.json'))['selected'];print('v2r',v2)
def picksg1(seed):
    r=G[seed];best={}
    for c in V:
        rows=[x for x in r['predictions'][v2['mode']+'/'+c] if x['score']>=v2['threshold']]
        if rows:m=max(rows,key=lambda x:x['score']);best[c]=(m['score'],m['box'])
    return best
def wil(k,n):
    z=1.959963984540054;p=k/n;d=1+z*z/n;c=(p+z*z/(2*n))/d;h=z*math.sqrt(p*(1-p)/n+z*z/(4*n*n))/d;return round(c-h,4),round(c+h,4)
pairs={'both':0,'only15':0,'onlyTiny':0,'neither':0};ab={'both':0,'only15':0,'onlyTiny':0,'neither':0}
cnt={'15':[0,0,0,0,0,0],'t':[0,0,0,0,0,0]};fails=[]
sub={'all':list(range(100000,100030)),'ex10':list(range(100010,100030))}
res={}
for name,ss in sub.items():
    pairs={'both':0,'only15':0,'onlyTiny':0,'neither':0};ab=dict(pairs);k15=kt=n=a15=at=an=0;nd=wp=0;pn_=0;fl=[]
    for s in ss:
        b15,allobj=picks15(s);bt=picksg1(s);T=G[s]['targets']
        for c in V:
            ts=[t for t in T if t['class_id']==c]
            if not ts:
                g=c not in b15;t_=c not in bt;an+=1;a15+=g;at+=t_
                ab['both' if g and t_ else 'only15' if g else 'onlyTiny' if t_ else 'neither']+=1
                continue
            for t in ts:
                g=bool(c in b15 and t['box'] and iou(b15[c][1],t['box'])>=.5);t_=bool(c in bt and t['box'] and iou(bt[c][1],t['box'])>=.5)
                n+=1;k15+=g;kt+=t_
                pairs['both' if g and t_ else 'only15' if g else 'onlyTiny' if t_ else 'neither']+=1
                if not g:
                    if c not in b15:nd+=1;kind='no_detection'
                    else:wp+=1;kind='wrong_present'
                    fl.append((s,t['instance_id'],c,kind,t['box'],b15.get(c),[(o[0],o[1],round(o[2],2),[round(x) for x in o[3]],round(iou(o[3],t['box']),2) if t['box'] else None) for o in allobj if t['box'] and iou(o[3],t['box'])>=.3]))
    b,c_=pairs['only15'],pairs['onlyTiny'];m=sum(sorted([b,c_])[:0]) 
    # exact McNemar two-sided binomial
    nn=b+c_;kk=min(b,c_);from math import comb
    p=min(1,2*sum(comb(nn,i) for i in range(kk+1))/2**nn) if nn else 1
    res[name]=dict(n=n,sel15=(k15,wil(k15,n)),selTiny=(kt,wil(kt,n)),pairs=pairs,mcnemar_p=round(p,4),absent15=(a15,an),absentTiny=(at,an),absent_pairs=ab,nodet=nd,wrong=wp)
    if name=='all':fails=fl
print(json.dumps(res,ensure_ascii=False,indent=1))
print('tool score',sc['groups']['include_all']['selection'],sc['groups']['include_all']['absent_specificity'],sc['groups']['exclude_preseen_10']['selection'],sc['groups']['exclude_preseen_10']['absent_specificity'])
# crosscheck G1 stored tasks correct
bad=0
for s in sub['all']:
    for t in G[s]['tasks']:
        if t['mode']==v2['mode']:pass
print('== fails (all 30)',len(fails))
import collections
print(collections.Counter((f[2],f[3]) for f in fails))
for f in fails[:40]:print(f)
json.dump(res,open('bench/verify_g15/pair_compare.json','w'),ensure_ascii=False,indent=1)
