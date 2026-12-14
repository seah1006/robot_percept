import json,urllib.request,numpy as np,itertools
B='http://127.0.0.1:5097'
def get(p):return json.load(urllib.request.urlopen(B+p))
def post(p,d):
    r=urllib.request.Request(B+p,json.dumps(d).encode(),{'Content-Type':'application/json'})
    try:x=urllib.request.urlopen(r);return x.status,json.load(x)
    except urllib.error.HTTPError as e:return e.code,json.load(e)
s=get('/status');K=np.array(s['camera_K']);T=np.array(s['T_world_cam']);o=get('/objects')['objects']['mustard']
Two=np.array(o['T_world_obj']);b=np.array(o['bounds'])
pts=np.array([Two@np.r_[c,1] for c in itertools.product(*zip(b[0],b[1]))])[:,:3]
pc=(np.linalg.inv(T)@np.c_[pts,np.ones(8)].T)[:3];uv=(K@pc);uv=(uv[:2]/uv[2]).T
bbox=[uv[:,0].min()+.5,uv[:,1].min()+.5,uv[:,0].max()+.5,uv[:,1].max()+.5]
print('bbox',[round(v,1) for v in bbox],'GT world',Two[:3,3].round(4))
for lab in('mustard bottle','머스타드','mustard'):
    c,r=post('/gdino15/localize',{'bbox':bbox,'label':lab});print(lab,c,{k:r.get(k) for k in('xyz','position_reference','source_badge','sam_used','gt_assist','error','label')})
    if c==200:print('  err_xy_mm',(np.array(r['xyz'][:2])-Two[:2,3])*1000,'z',r['xyz'][2])
for d in({'bbox':bbox,'label':'unicorn'},{'bbox':[5,5,1,1],'label':'mustard bottle'},{'bbox':[0,0,9999,9999],'label':'mustard bottle'},{'bbox':'x','label':'mustard bottle'},{'bbox':bbox},{'bbox':[float('nan')]*4,'label':'mustard bottle'}):
    try:print(d.get('label'),str(d.get('bbox'))[:30],post('/gdino15/localize',d))
    except Exception as e:print('EXC',type(e).__name__,e)
import urllib.request
print(get('/status')['selected_object'])
