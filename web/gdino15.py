"""Simulation-only bbox endpoints, independent of segmentation and pose backends."""
import base64,threading,time,uuid
from collections import deque
import numpy as np
import cv2
from flask import Blueprint,jsonify,request
from perception.gdino15_api import GroundingDino15,APIError,availability,normalize_prompt,resolve_model
from perception.box_tracker import MultiBoxTracker
from perception.dds_usage import DDSUsage,DailyCapExceeded
from perception.gdino15_cache import DetectionCache

def create_blueprint(runtime,client=None,preview_provider=None,usage=None,memory=None):
 bp=Blueprint('gdino15',__name__);detector=client or GroundingDino15();lock=threading.Lock();history={};selections={}
 cache=DetectionCache()
 usage=usage or DDSUsage();tracking={};track_lock=threading.RLock();track_epoch=[0]
 def reset_tracking():
  with track_lock:
   track_epoch[0]+=1;tracking.clear()
 def track_payload():
  rows=tracking.get('objects',[])
  due=tracking.get('failed',False) or bool(rows) and tracking['tracker'].needs_redetect
  return dict(ok=True,active=bool(rows),detection_id=tracking.get('id'),image=tracking.get('image'),objects=rows,needs_redetect=bool(due),lost=bool(due),age_frames=max((o['age_frames'] for o in rows),default=0),message='추적 끊김 · 다시 탐지하세요' if due else '추적 중(LK)')
 @bp.get('/gdino15/usage')
 def usage_status():
  try:return jsonify(ok=True,**usage.summary(),dashboard_url='https://cloud.deepdataspace.com/dashboard/usage')
  except Exception:return jsonify(ok=False,error='USAGE_UNAVAILABLE',message='사용량 장부를 확인할 수 없습니다'),503
 @bp.post('/gdino15/tracking/reset')
 def tracking_reset():
  reset_tracking();return jsonify(ok=True)
 @bp.get('/gdino15/tracking')
 def tracking_update():
  with track_lock:
   if not tracking:return jsonify(ok=True,active=False,objects=[],needs_redetect=False)
   if request.args.get('detection_id')!=tracking['id']:return jsonify(ok=False,error='STALE_DETECTION'),409
   if tracking.get('failed') or tracking['tracker'].needs_redetect:return jsonify(track_payload())
   try:
    if tracking['source']=='webcam':
     pre=preview_provider() if preview_provider else None
     if not pre or not pre.get('jpeg') or not 0<=time.monotonic()-pre.get('at',0)<=3:raise ValueError('preview')
     if pre['at']==tracking.get('frame_at'):return jsonify(track_payload())
     frame=cv2.imdecode(np.frombuffer(pre['jpeg'],np.uint8),cv2.IMREAD_COLOR);tracking['frame_at']=pre['at']
    else:
     if not runtime.status.get('ready') or tracking['generation']!=getattr(runtime,'generation',None):raise ValueError('source')
     frame=cv2.cvtColor(runtime.frame(rgb_only=True),cv2.COLOR_RGB2BGR)
    tracking['objects']=tracking['tracker'].update(frame)
    if tracking['source']=='simulation':
     ok,jpeg=cv2.imencode('.jpg',frame)
     if ok:tracking['image']='data:image/jpeg;base64,'+base64.b64encode(jpeg).decode('ascii')
   except Exception:tracking['failed']=True
   return jsonify(track_payload())
 @bp.post("/gdino15/mode")
 def mode():
  data=request.get_json(silent=True)
  if not isinstance(data,dict) or type(data.get("enabled")) is not bool:return jsonify(ok=False,error="INVALID_INPUT"),400
  if data.get("service") not in (None,"hybrid","memory"):return jsonify(ok=False,error="INVALID_INPUT"),400
  if data["enabled"] and runtime.status.get("teleop_enabled"):return jsonify(ok=False,error="따라하기 중지 후 전환하세요"),409
  if data["enabled"]:
   cell=runtime.cell.snapshot()
   if cell.get("owner") or cell.get("stop_latched"):return jsonify(ok=False,error="OWNER_CONFLICT"),409
   if runtime.status.get("active_command") or runtime.status.get("held_object"):return jsonify(ok=False,error="ROBOT_BUSY"),409
   runtime.drop()
  reset_tracking()
  runtime.status["gdino15_active"]=data["enabled"]
  runtime.status["services_active"]=data.get("service") if data["enabled"] else None
  return jsonify(ok=True)
 @bp.get('/gdino15/status')
 def status():return jsonify(availability(request.args.get('source','simulation'),request.args.get('model','pro')))
 @bp.get('/gdino15/history')
 def results():return jsonify(ok=True,results={k:list(v) for k,v in history.items()})
 @bp.post('/gdino15/detect')
 def detect():
  data=request.get_json(silent=True)
  if not isinstance(data,dict) or set(data)-{'prompt','source','model','force'}:return jsonify(ok=False,error='INVALID_INPUT'),400
  if type(data.get('force',False)) is not bool:return jsonify(ok=False,error='INVALID_INPUT'),400
  source=data.get('source','simulation');model=data.get('model','pro')
  if not isinstance(source,str) or not isinstance(model,str):return jsonify(ok=False,error='INVALID_INPUT'),400
  if source not in ('simulation','webcam'):return jsonify(ok=False,error='INVALID_INPUT'),400
  state=availability(source,model)
  if not state['ready']:return jsonify(ok=False,**state),503 if state['error']=='TOKEN_NOT_CONFIGURED' else 403
  if not lock.acquire(blocking=False):return jsonify(ok=False,error='DETECTION_BUSY'),409
  try:
   reset_tracking();epoch=track_epoch[0]
   captured_wall=time.time();captured_at=time.monotonic();captured_generation=getattr(runtime,'generation',None)
   if source=='webcam':
    pre=preview_provider() if preview_provider else None
    if not pre or not pre.get('jpeg') or not 0<=time.monotonic()-pre.get('at',0)<=3:return jsonify(ok=False,error='NO_FRESH_WEBCAM_PREVIEW'),409
    captured_wall-=max(0,time.monotonic()-pre['at'])
    # Same tracker JPEG as MJPEG: no additional horizontal mirror.
    bgr=cv2.imdecode(np.frombuffer(pre['jpeg'],dtype=np.uint8),cv2.IMREAD_COLOR)
    if bgr is None:return jsonify(ok=False,error='INVALID_IMAGE'),400
    rgb=cv2.cvtColor(bgr,cv2.COLOR_BGR2RGB)
   else:
    if not dict(runtime.status).get('ready'):return jsonify(ok=False,error='SIM_NOT_READY'),409
    capture=dict(runtime.status)
    rgb=runtime.frame(rgb_only=True)
   if max(rgb.shape[:2])>1536:return jsonify(ok=False,error='IMAGE_TOO_LARGE'),400
   ok,encoded=cv2.imencode('.jpg',cv2.cvtColor(rgb,cv2.COLOR_RGB2BGR))
   if not ok:return jsonify(ok=False,error='IMAGE_ENCODING_FAILED'),500
   prompt=normalize_prompt(data.get('prompt'),source=source)
   actual_model=resolve_model(model)
   result=cache.get(rgb,prompt,actual_model,source,force=data.get('force',False))
   if result is None:
    result=usage.execute(actual_model,lambda:detector.detect(encoded.tobytes(),prompt,source=source,model=model))
    result.update(cache_hit=False,cached_from=None,cache_badge='')
    cache.put(rgb,prompt,actual_model,source,result)
   if memory is not None:
    try:memory.record(result['objects'],source,rgb.shape,result['model'])
    except Exception:result['memory_recorded']=False
   result['prompt']=prompt
   result.update(image='data:image/jpeg;base64,'+base64.b64encode(encoded).decode('ascii'),width=rgb.shape[1],height=rgb.shape[0])
   result.update(detected_at=captured_wall,detection_id=uuid.uuid4().hex,source_kind=source,source_badge='[실물웹캠]' if source=='webcam' else '[시뮬인식]',pick_allowed=source=='simulation')
   selections.clear()
   selections[result['detection_id']]=dict(source=source,objects=result['objects'],at=captured_at,rgb=rgb.copy(),state=capture if source=='simulation' else {},generation=captured_generation)
   with track_lock:
    if epoch==track_epoch[0]:
     try:
      tracker=MultiBoxTracker(max_age_frames=120,max_age_seconds=30.)
      tracker.init(cv2.cvtColor(rgb,cv2.COLOR_RGB2BGR),[dict(o,id=i) for i,o in enumerate(result['objects'])])
      rows=[dict(t._result(),id=i) for i,t in tracker.trackers.items()]
      tracking.update(tracker=tracker,objects=rows,id=result['detection_id'],source=source,generation=captured_generation,frame_at=pre['at'] if source=='webcam' else None)
      result['tracking']=track_payload()
     except Exception:result['tracking']=dict(ok=True,active=False,needs_redetect=True,lost=True,objects=[],message='추적 끊김 · 다시 탐지하세요')
   record={k:v for k,v in result.items() if k!='image'};record['recorded_at']=time.time()
   history.setdefault(result['model'],deque(maxlen=30)).append(record)
   return jsonify(result)
  except DailyCapExceeded:return jsonify(ok=False,error='DAILY_CAP_REACHED',message='오늘 DDS 호출 상한에 도달했습니다. 내일 다시 시도하세요'),409
  except APIError as exc:return jsonify(ok=False,error=exc.code,message=str(exc),unsupported_words=exc.unsupported_words),exc.status
  except Exception:return jsonify(ok=False,error='DETECTION_FAILED'),502
  finally:lock.release()
 @bp.post('/gdino15/pick')
 def pick():
  from .gdino15_localize import estimate_pick_pose
  data=request.get_json(silent=True)
  if not isinstance(data,dict) or not {'bbox','label'}<=set(data) or set(data)-{'bbox','label','detection_id'}:return jsonify(ok=False,error='INVALID_INPUT'),400
  if data.get('detection_id') is not None and not isinstance(data['detection_id'],str):return jsonify(ok=False,error='INVALID_INPUT'),400
  cell=runtime.cell.snapshot();st=dict(runtime.status)
  if cell.get('owner') or cell.get('stop_latched'):return jsonify(ok=False,error='OWNER_CONFLICT'),409
  if st.get('services_active'):return jsonify(ok=False,error='SERVICE_MODE_NO_PICK'),409
  if not st.get('gdino15_active'):return jsonify(ok=False,error='GDINO15_MODE_REQUIRED'),409
  if st.get('teleop_enabled') or (getattr(runtime,'_g1_requested',lambda:False)()):return jsonify(ok=False,error='MODE_CONFLICT'),409
  if st.get('active_command') or st.get('held_object') or st.get('state') not in (None,'ready') or getattr(runtime,'outstanding',{}):return jsonify(ok=False,error='ROBOT_BUSY'),409
  if not st.get('ready'):return jsonify(ok=False,error='SIM_NOT_READY'),409
  rec=selections.get(data.get('detection_id')) if data.get('detection_id') else next(iter(selections.values()),None)
  if rec and rec['source']!='simulation':return jsonify(ok=False,error='REAL_SOURCE_NO_PICK'),409
  if not rec or not any(o.get('label')==data['label'] and o.get('bbox')==data['bbox'] for o in rec['objects']):return jsonify(ok=False,error='STALE_DETECTION'),409
  old=rec['state']
  if (time.monotonic()-rec['at']>30 or rec['generation']!=getattr(runtime,'generation',None)
      or old.get('scene_generation')!=st.get('scene_generation') or old.get('last_command')!=st.get('last_command')
      or old.get('camera')!=st.get('camera') or st.get('frame_seq',-1)<old.get('frame_seq',-1)
      or old.get('camera_K')!=st.get('camera_K') or old.get('T_world_cam')!=st.get('T_world_cam')):return jsonify(ok=False,error='STALE_DETECTION'),409
  rgb=runtime.frame(rgb_only=True)
  # RGB-only motion rejection, never inspect object GT poses. Idle renderer noise tolerated.
  if rgb.shape!=rec['rgb'].shape or np.mean(np.max(np.abs(rgb.astype(float)-rec['rgb'].astype(float)),axis=2)>20)>.002:return jsonify(ok=False,error='STALE_DETECTION'),409
  try:
   result=estimate_pick_pose(data['bbox'],data['label'],old.get('camera_K'),old.get('T_world_cam'),rgb.shape[1],rgb.shape[0],list(st.get('objects',{})))
   cid=runtime.send('pick',name=result['target'],T_cam_obj=result['T_cam_obj'],gt_assist=False)
   selections.clear()
   return jsonify(ok=True,command_id=cid,**result),202
  except APIError as exc:return jsonify(ok=False,error=exc.code,message=str(exc)),exc.status
 @bp.post("/gdino15/localize")
 def localize():
  from .gdino15_localize import localize_from_bbox
  data=request.get_json(silent=True)
  if not isinstance(data,dict) or set(data)!={"bbox","label"}:return jsonify(ok=False,error="INVALID_INPUT"),400
  try:
   st=dict(runtime.status)
   if not st.get("ready"):return jsonify(ok=False,error="SIM_NOT_READY"),409
   rgb=runtime.frame(rgb_only=True)
   result=localize_from_bbox(data["bbox"],data["label"],st.get("camera_K"),st.get("T_world_cam"),rgb.shape[1],rgb.shape[0])
   return jsonify(result)
  except APIError as exc:return jsonify(ok=False,error=exc.code,message=str(exc)),exc.status
  except Exception:return jsonify(ok=False,error="LOCALIZATION_FAILED"),500
 return bp
