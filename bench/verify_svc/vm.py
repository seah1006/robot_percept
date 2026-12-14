import os, sys, tempfile, stat, time, glob, threading
from types import SimpleNamespace as NS
tmp=tempfile.mkdtemp(); os.environ['HOME']=tmp
import requests
def boom(*a,**k): raise AssertionError('NET')
requests.Session.post=boom; requests.Session.get=boom
os.environ.pop('DDS_API_TOKEN',None)
import perception.object_memory as om
from perception.object_memory import ObjectMemory, MemoryScanner
R=[]
def chk(n,ok,i=''): R.append((n,bool(ok))); print(('PASS ' if ok else 'FAIL ')+n,i)
db=os.path.join(tmp,'m','mem.sqlite3'); th=os.path.join(tmp,'m','th')
m=ObjectMemory(db,thumbs_dir=th)
chk('db 600', stat.S_IMODE(os.stat(db).st_mode)==0o600 and stat.S_IMODE(os.stat(os.path.dirname(db)).st_mode)==0o700)
now=1_800_000_000.
obj=lambda l,b=(10,10,50,50),s=.8: dict(label=l,bbox=list(b),score=s)
m.record([obj('cup')],'webcam',(480,640),'IDEA-Research/grounding-dino-tiny',ts=now-7200)
m.record([obj('cup',(400,300,450,350),.9)],'webcam',(480,640),'IDEA-Research/grounding-dino-tiny',ts=now-300)
r=m.last_seen('cup','webcam',now=now)
chk('latest + region + rel time', r['last_seen']['region_desc']=='오른쪽 아래' and '5분 전' in r['answer'] and len(r['history'])==2, r['answer'])
chk('model shown', 'grounding-dino-tiny' in r['answer'])
for q in ['컵','cup','blue cup','Cup','컵 ','mug','머그컵','내 컵','컵 어디 있어','컵이 어디 있어?','where is my cup','cup.']:
    try: x=m.last_seen(q,'webcam',now=now); print('  Q',repr(q),'->', bool(x['last_seen']))
    except Exception as e: print('  Q',repr(q),'-> EXC',type(e).__name__,str(e)[:60])
chk('korean 컵 hit', m.last_seen('컵','webcam',now=now)['last_seen'] is not None)
chk('no record msg', '기록이 없' in m.last_seen('banana','webcam')['answer'])
# relative times
for age,exp in [(2,'방금'),(30,'30초'),(3600*3,'3시간'),(86400*2,'2일')]:
    m.record([obj('pen')],'webcam',(480,640),'t',ts=now-age)
    a=m.last_seen('pen','webcam',now=now)['answer']; chk('reltime %s'%age, exp in a, a)
    m.forget('pen')
# source separation
m.record([obj('cup')],'simulation',(480,640),'t',ts=now-10)
chk('source separation', m.last_seen('cup','webcam',now=now)['last_seen']['source']=='webcam' and m.last_seen('cup','simulation',now=now)['last_seen']['source']=='simulation')
# prune retention
n=m.prune(3600,now=now); chk('prune old', n==1 and len(m.last_seen('cup','webcam',history_limit=10,now=now)['history'])==1, n)
chk('forget', m.forget('cup')==2 and m.last_seen('cup')['last_seen'] is None)
# validation
for bad in [dict(label='cup',bbox=[0,0,999,5],score=.5), dict(label='cup',bbox=[0,0,5,5],score=float('nan')), dict(label='cup',bbox=[0,0,5,5],score=2)]:
    try: m.record([bad],'webcam',(480,640),'t'); chk('reject bad',False)
    except ValueError: chk('reject bad',True)
# repo path
try: ObjectMemory('/home/user/work/robot_percept/x.sqlite3'); chk('repo path rejected',False)
except ValueError: chk('repo path rejected',True)
# thumbnails default off
from perception.interfaces import Frame, FrameMeta
meta=FrameMeta(frame_id='f',generation=0,source='webcam',capture_at=None,received_at=0.,mirrored=False,calibration_id=None,width=64,height=64,overlay_present=False)
fr=Frame(meta=meta,rgb=bytes([200])*(64*64*3))
m.record([obj('cup')],'webcam',(64,64),'t',frame=fr)
chk('thumb default off', not glob.glob(th+'/*'))
m2=ObjectMemory(db,thumbs_dir=th,thumbnails=True); m2.record([obj('cup')],'webcam',(64,64),'t',frame=fr)
f=glob.glob(th+'/*.jpg'); chk('thumb on 600/700', len(f)==1 and stat.S_IMODE(os.stat(f[0]).st_mode)==0o600 and stat.S_IMODE(os.stat(th).st_mode)==0o700)
m2.forget('cup'); chk('thumb deleted with forget', not glob.glob(th+'/*.jpg'))
# scanner
class Loc:
    def __init__(s): s.n=0
    def detect(s,f,q): s.n+=1; return [NS(detection_id='d',query_id='0',canonical_class=q[0]['phrase'],score=.9,box_xyxy=(1,1,20,20))]
L=Loc(); calls=[]
sc=MemoryScanner(L,lambda:(calls.append(1),fr)[1],['cup'],interval_s=.05,memory=m,model='IDEA-Research/grounding-dino-tiny')
chk('scanner not started at init', sc.status()['running'] is False and L.n==0)
sc.start(); time.sleep(.5); st=sc.status(); chk('scanner running', st['running'] and st['cycles']>=3 and st['cloud_calls']==0, st)
sc.start(); chk('double start ok', threading.active_count()<5)
st=sc.stop(); c=L.n; time.sleep(.3); chk('stopped', not st['running'] and L.n==c)
chk('scanner records (dedup)', len(m.last_seen('cup','webcam',history_limit=50)['history'])<=2, len(m.last_seen('cup','webcam',history_limit=50)['history']))
# cloud default
class Cl:
    is_cloud=True
    def detect(s,f,q): raise AssertionError('cloud')
for kw in [dict(),dict(allow_cloud=True)]:
    try: MemoryScanner(Cl(),lambda:fr,['cup'],memory=m,**kw); chk('cloud rejected %s'%kw,False)
    except ValueError: chk('cloud rejected %s'%kw,True)
from perception.gdino15_api import GroundingDino15
try: MemoryScanner(GroundingDino15(),lambda:fr,['cup'],memory=m); chk('real GroundingDino15 rejected',False)
except ValueError: chk('real GroundingDino15 rejected',True)
# hybrid slip
from perception.hybrid_detector import HybridDetector
class Cloud:
    n=0
    def detect(s,j,p,source='simulation',model='pro'): Cloud.n+=1; return dict(ok=True,objects=[],model='x')
os.environ.update(DDS_API_TOKEN='tok',RP_GDINO15_ALLOW_UPLOAD='1')
hy=HybridDetector(local=NS(detect=lambda f,q:[]),cloud=Cloud(),allow_cloud=True)
try:
    s2=MemoryScanner(hy,lambda:fr,['cup'],interval_s=.05,memory=m,source='simulation'); print('INFO hybrid(allow_cloud) accepted, is_cloud=',s2.is_cloud)
    s2.start(); time.sleep(.4); s2.stop(); print('INFO hybrid cloud calls via scanner:',Cloud.n,'scanner cloud_calls stat:',s2.status()['cloud_calls'])
except Exception as e: print('INFO hybrid rejected',type(e).__name__)
# default-constructed scanner: local Detector only (no instantiate to avoid GPU)
import inspect; src=inspect.getsource(MemoryScanner.__init__); chk('default detector is local Detector', 'from perception.grounding import Detector' in src)
chk('no sam2/FP', not [x for x in sys.modules if 'sam2' in x.lower() or 'foundationpose' in x.lower()])
# sightings unbounded growth in scanner
print('INFO scanner never calls prune(sightings) -> retention manual only:', 'prune(' not in inspect.getsource(MemoryScanner._run).replace('_prune_thumbs',''))
print('SUMMARY',sum(o for _,o in R),'/',len(R),[n for n,o in R if not o])