import json,urllib.request,time
B='http://127.0.0.1:5097'
def req(p,d=None):
    r=urllib.request.Request(B+p,None if d is None else json.dumps(d).encode(),{'Content-Type':'application/json'})
    try:x=urllib.request.urlopen(r,timeout=60);return x.status,json.load(x)
    except urllib.error.HTTPError as e:return e.code,json.load(e)
print('pick before mode',req('/gdino15/pick',{'bbox':[351,177,416,284],'label':'mustard bottle'}))
print('mode',req('/gdino15/mode',{'enabled':True}))
c,d=req('/gdino15/detect',{'prompt':'mustard bottle'});print('detect',c,[ (o['label'],o['bbox']) for o in d.get('objects',[])],d.get('detection_id'))
o=d['objects'][0]
print('pick bad bbox',req('/gdino15/pick',{'bbox':[1,2,3,4],'label':'mustard bottle','detection_id':d['detection_id']}))
c,p=req('/gdino15/pick',{'bbox':o['bbox'],'label':o['label'],'detection_id':d['detection_id']});print('pick',c,{k:v for k,v in p.items() if k!='T_cam_obj'})
for i in range(30):
    time.sleep(2);s=req('/status')[1]
    if i%3==0:print(i,s.get('state'),s.get('phase'),s.get('held_object'),(s.get('last_command') or {}))
    if s.get('held_object'):break
s=req('/status')[1];print('final held',s.get('held_object'),s.get('phase'))
print('reuse id',req('/gdino15/pick',{'bbox':o['bbox'],'label':o['label'],'detection_id':d['detection_id']}))
