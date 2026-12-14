import os,sys,json,io,logging
sys.path.insert(0,'/home/user/work/robot_percept/bench/verify_d15')
import mock_dds as M
srv=M.start();port=srv.server_port
os.environ['DDS_API_BASE']=f'http://127.0.0.1:{port}'
from perception import gdino15_api as G
import requests,cv2,numpy as np
jpg=cv2.imencode('.jpg',np.zeros((480,640,3),np.uint8))[1].tobytes()
def run(label,env,mode='ok',prompt='cup',src='simulation',timeout=3):
    for k in('DDS_API_TOKEN','RP_GDINO15_ALLOW_UPLOAD'):os.environ.pop(k,None)
    os.environ.update(env);M.MODE['m']=mode;M.LOG.clear()
    c=G.GroundingDino15(timeout=timeout,poll_interval=.05)
    try:r=c.detect(jpg,prompt,source=src);out=('OK',len(r['objects']),r['model'],r['sam_used'],r['source'])
    except G.APIError as e:out=('ERR',e.code,e.status)
    except Exception as e:out=('CRASH',type(e).__name__,str(e)[:80])
    print(f'{label:28s}',out,'net_calls=',len(M.LOG))
    return M.LOG[:]
T={'DDS_API_TOKEN':'DUMMYTOKEN123','RP_GDINO15_ALLOW_UPLOAD':'1'}
run('no token',{'RP_GDINO15_ALLOW_UPLOAD':'1'})
run('no upload flag',{'DDS_API_TOKEN':'DUMMYTOKEN123'})
run('real camera',T,src='real')
run('no flags both',{})
log=run('ok',T)
for m,p,h,b in log:
    print(m,p,{k:v for k,v in h.items() if k in('Token','Idempotency-Key','Content-Type')},(None if b is None else {k:(v if k!='image' else v[:30]) for k,v in b.items()}))
for mode in('401','429','retry','garbage','failed','badres','tokenleak'):run(mode,T,mode)
run('timeout hang',T,'hang',timeout=2)
run('running forever',T,'running_forever',timeout=1.5)
run('korean unknown',T,prompt='ㅋㅋㅋ')
run('bad base env',{**T,'DDS_API_BASE':'http://evil.com:80'})
os.environ['DDS_API_BASE']=f'http://127.0.0.1:{port}'
print('sys.modules sam/fp:',[m for m in sys.modules if any(x in m.lower() for x in('sam2','foundationpose','torch','perception.grounding'))])
