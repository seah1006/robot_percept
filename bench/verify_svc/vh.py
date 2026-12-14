import os, sys, json, tempfile, stat, glob
from types import SimpleNamespace as NS
from datetime import datetime, timedelta, timezone
tmp = tempfile.mkdtemp()
os.environ['HOME']=tmp  # keep ledger default path inside tmp
os.environ['DDS_API_TOKEN']='SECRETTOKEN123'
os.environ['RP_GDINO15_ALLOW_UPLOAD']='1'
os.environ.pop('RP_DDS_DAILY_CAP',None)
import requests
def boom(*a,**k): raise AssertionError('REAL NETWORK CALL')
requests.Session.post=boom; requests.Session.get=boom
import socket
from perception.interfaces import Frame, FrameMeta
from perception.hybrid_detector import HybridDetector
from perception.dds_usage import DDSUsage, DailyCapExceeded
R=[]
def chk(name, ok, info=''):
    R.append((name, bool(ok))); print(('PASS ' if ok else 'FAIL ')+name, info)
meta=FrameMeta(frame_id='f',generation=0,source='simulation',capture_at=None,received_at=0.,mirrored=False,calibration_id=None,width=16,height=16,overlay_present=False)
frame=Frame(meta=meta, rgb=bytes(16*16*3))
def det(s): return NS(detection_id='d',query_id='0',canonical_class='cup',score=s,box_xyxy=(1,1,5,5))
class Local:
    def __init__(s,scores): s.scores=scores; s.n=0
    def detect(s,f,q): s.n+=1; return [det(x) for x in s.scores]
class Cloud:
    def __init__(s,fail=None): s.n=0; s.fail=fail
    def detect(s,jpeg,prompt,source='simulation',model='pro'):
        s.n+=1
        assert jpeg[:2]==b'\xff\xd8'
        if s.fail: raise s.fail
        return dict(ok=True,objects=[dict(bbox=[0,0,9,9],label='cup',score=.9)],model='x')
led=os.path.join(tmp,'led.jsonl')
u=DDSUsage(led)
# A
L,C=Local([.95,.2]),Cloud()
h=HybridDetector(local=L,cloud=C,usage=u,allow_cloud=True)
r=h.detect(frame,'컵')
chk('A local accepted, no cloud', r['decided_by']=='local' and C.n==0 and r['model']=='IDEA-Research/grounding-dino-tiny' and not r['cloud_called'] and r['reason']=='LOCAL_ACCEPTED', (r['decided_by'],r['model'],r['prompt']))
chk('A objects labelled local', all(o['decided_by']=='local' and 'tiny' in o['model'] for o in r['objects']))
chk('A 미튜닝 표기', r['policy_status']=='미튜닝')
chk('A ledger 0', u.summary()['total_calls']==0)
dump=json.dumps(r,ensure_ascii=False)
chk('A no "1.5" label in tiny result', '1.5' not in dump and 'Dino-1' not in dump)
# B allow_cloud False
L,C=Local([.3]),Cloud()
r=HybridDetector(local=L,cloud=C,usage=u).detect(frame,'cup')
chk('B uncertain+cloud disabled -> local', r['decided_by']=='local' and C.n==0 and r['reason']=='CLOUD_DISABLED' and u.summary()['total_calls']==0, r['reason'])
# G empty
r=HybridDetector(local=Local([]),cloud=Cloud(),usage=u).detect(frame,'cup')
chk('G empty local uncertain', r['local_accepted'] is False)
# margin
L,C=Local([.9,.85]),Cloud()
r=HybridDetector(local=L,cloud=C,usage=u,allow_cloud=True).detect(frame,'cup')
chk('M margin small -> cloud', C.n==1 and r['decided_by']=='cloud', r['reason'])
chk('M model name pro', r['model']=='GroundingDino-1.5-Pro' and all(o['decided_by']=='cloud' for o in r['objects']), r['model'])
chk('M ledger 1 + success', u.summary()['total_calls']==1 and u.summary()['successful_calls']==1)
# two confident legit objects (same class)
L,C=Local([.95,.9]),Cloud()
r=HybridDetector(local=L,cloud=C,usage=u,allow_cloud=True).detect(frame,'cup')
print('INFO two confident same-class objects (.95,.9) -> decided_by',r['decided_by'])
# C near-boundary
for s,exp in [([.7],'local'),([.69],'cloud')]:
    C=Cloud(); r=HybridDetector(local=Local(s),cloud=C,usage=DDSUsage(os.path.join(tmp,'b%s.jsonl'%s[0])),allow_cloud=True).detect(frame,'cup')
    chk('C threshold %s'%s, r['decided_by']==exp, r['decided_by'])
# D cap
os.environ['RP_DDS_DAILY_CAP']='2'
u2=DDSUsage(os.path.join(tmp,'cap.jsonl')); C=Cloud()
hh=HybridDetector(local=Local([.2]),cloud=C,usage=u2,allow_cloud=True)
rs=[hh.detect(frame,'cup') for _ in range(4)]
chk('D cap 2 -> cloud calls 2', C.n==2 and [x['decided_by'] for x in rs]==['cloud','cloud','local','local'], [x['reason'] for x in rs])
chk('D cap reason', rs[2]['reason']=='DAILY_CAP_EXCEEDED' and rs[2]['model']=='IDEA-Research/grounding-dino-tiny' and rs[2]['objects'] and rs[2]['objects'][0]['decided_by']=='local')
chk('D ledger total 2', u2.summary()['total_calls']==2)
# day rollover
now=[datetime(2026,11,16,23,59,tzinfo=timezone.utc)]
u3=DDSUsage(os.path.join(tmp,'day.jsonl'),clock=lambda: now[0])
u3.execute('GroundingDino-1.5-Pro',lambda:{'ok':True}); u3.execute('GroundingDino-1.5-Pro',lambda:{'ok':True})
try: u3.execute('GroundingDino-1.5-Pro',lambda:{'ok':True}); capped=False
except DailyCapExceeded: capped=True
now[0]+=timedelta(minutes=5)
u3.execute('GroundingDino-1.5-Pro',lambda:{'ok':True})
s=u3.summary()
chk('D day rollover resets', capped and s['today_calls']==1 and s['total_calls']==3, s)
# failure counted
os.environ['RP_DDS_DAILY_CAP']='5'
u4=DDSUsage(os.path.join(tmp,'f.jsonl')); C=Cloud(fail=RuntimeError('Token SECRETTOKEN123 leaked'))
r=HybridDetector(local=Local([.2]),cloud=C,usage=u4,allow_cloud=True).detect(frame,'cup')
raw=open(os.path.join(tmp,'f.jsonl')).read()
chk('E cloud failure -> local, counted, no leak', r['decided_by']=='local' and r['reason']=='CLOUD_FAILED' and u4.summary()['failed_calls']==1 and 'SECRET' not in json.dumps(r)+raw)
# KeyboardInterrupt-like pending
class Crash(BaseException): pass
u5=DDSUsage(os.path.join(tmp,'c.jsonl'))
try: u5.execute('GroundingDino-1.5-Pro',lambda:(_ for _ in ()).throw(Crash()))
except Crash: pass
chk('E BaseException counted failed', u5.summary()['failed_calls']==1)
cid=u5.reserve('GroundingDino-1.5-Pro')
s=u5.summary(); chk('E reserved-only pending counted', s['pending_calls']==1 and s['total_calls']==2)
# I no token
tok=os.environ.pop('DDS_API_TOKEN'); os.environ['DDS_API_TOKEN_FILE']='/nonexistent'
C=Cloud(); r=HybridDetector(local=Local([.2]),cloud=C,usage=DDSUsage(os.path.join(tmp,'n.jsonl')),allow_cloud=True).detect(frame,'cup')
chk('I no token -> local, no call', C.n==0 and r['reason']=='TOKEN_NOT_CONFIGURED', r['reason'])
os.environ['DDS_API_TOKEN']=tok
# webcam blocked
C=Cloud(); r=HybridDetector(local=Local([.2]),cloud=C,usage=DDSUsage(os.path.join(tmp,'w.jsonl')),allow_cloud=True).detect(frame,'cup',source='webcam')
chk('W webcam cloud blocked by default', C.n==0 and r['reason']=='REAL_FRAME_BLOCKED', r['reason'])
# perms & cost
os.environ['RP_DDS_COST_PER_CALL']='0.01'; os.environ['RP_DDS_START_BALANCE']='1.00'
s=u2.summary()
chk('cost est', s['estimated_balance']=='0.98' and '추정' in s['cost_status'] and s['balance_status'], s)
fm=stat.S_IMODE(os.stat(os.path.join(tmp,'cap.jsonl')).st_mode)
chk('ledger mode 600', fm==0o600, oct(fm))
os.environ.pop('RP_DDS_COST_PER_CALL'); os.environ.pop('RP_DDS_START_BALANCE')
s=u2.summary(); chk('no cost -> 미설정', s['estimated_balance'] is None and '미설정' in s['cost_status'])
# default path
os.environ.pop('RP_DDS_DAILY_CAP')
u6=DDSUsage(); chk('default path', str(u6.path)==os.path.join(tmp,'.local/state/robot_percept/dds_usage.jsonl'), u6.path)
u6.execute('GroundingDino-1.5-Pro',lambda:{'ok':True})
chk('default dir 700', stat.S_IMODE(os.stat(u6.path.parent).st_mode)==0o700, oct(stat.S_IMODE(os.stat(u6.path.parent).st_mode)))
print('INFO cap unset ->', u6.summary()['daily_cap'], '(unlimited)')
try: DDSUsage(led).reserve('evil'); chk('model allowlist',False)
except ValueError: chk('model allowlist',True)
chk('no sam2/FoundationPose', not [m for m in sys.modules if 'sam2' in m.lower() or 'foundationpose' in m.lower()])
chk('no torch loaded', 'torch' not in sys.modules)
print('SUMMARY', sum(o for _,o in R),'/',len(R)); print([n for n,o in R if not o])