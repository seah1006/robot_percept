import json,urllib.request,cv2,numpy as np,time
B='http://127.0.0.1:5097'
def req(p,d=None,raw=None,ct='application/json'):
    r=urllib.request.Request(B+p,raw if raw is not None else (None if d is None else json.dumps(d).encode()),{'Content-Type':ct})
    try:x=urllib.request.urlopen(r,timeout=20);return x.status,x.read()
    except urllib.error.HTTPError as e:return e.code,e.read()
def st():
    s=json.loads(req('/teleop/status')[1]);return {k:s.get(k) for k in('enabled','preview_age_ms','preview_count')},json.loads(req('/status')[1])
t0,s0=st();print('before',t0,s0.get('teleop_enabled'),s0.get('state'))
print('detect webcam, no preview',req('/gdino15/detect',{'prompt':'person','source':'webcam'}))
print('mode on',req('/gdino15/mode',{'enabled':True}))
img=np.full((480,640,3),90,np.uint8);cv2.rectangle(img,(200,100),(400,400),(0,200,0),-1);jpg=cv2.imencode('.jpg',img)[1].tobytes()
print('post preview',req('/teleop/preview',raw=jpg,ct='image/jpeg'))
t1,s1=st();print('after',t1,s1.get('teleop_enabled'),s1.get('state'),s1.get('active_command'))
n=0;resp=urllib.request.urlopen(B+'/teleop/preview.mjpg',timeout=10);buf=resp.read(1500);print('mjpg bytes',len(buf),b'--frame' in buf);resp.close()
c,b=req('/gdino15/detect',{'prompt':'person','source':'webcam'});d=json.loads(b);print('detect webcam',c,d.get('source_badge'),d.get('pick_allowed'),[o['label'] for o in d.get('objects',[])],d.get('detected_at'),d.get('width'),d.get('height'))
print('pick webcam',req('/gdino15/pick',{'bbox':d['objects'][0]['bbox'],'label':d['objects'][0]['label'],'detection_id':d['detection_id']}))
print('teleop enable in gd15 mode',req('/teleop/mode',{'enabled':True}))
t2,s2=st();print('end',t2,s2.get('teleop_enabled'),s2.get('state'),s2.get('held_object'))
print('mode off',req('/gdino15/mode',{'enabled':False}))
print('teleop enable after off',req('/teleop/mode',{'enabled':True})[0], req('/teleop/mode',{'enabled':False})[0])
