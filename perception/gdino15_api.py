"""Cloud-only Grounding DINO 1.5 bbox client. No SAM/FP imports."""
import base64,json,math,os,re,time,uuid,stat,warnings
from pathlib import Path
import requests
MODEL='GroundingDino-1.5-Pro'
EDGE_MODEL='GroundingDino-1.5-Edge'
MESSAGES={'TOKEN_NOT_CONFIGURED':'1.5 API 토큰 미설정','UPLOAD_NOT_APPROVED':'시뮬 프레임 외부 전송 승인 필요','REAL_FRAME_BLOCKED':'실물 카메라 프레임 전송 차단'}
class APIError(Exception):
 def __init__(self,code,status=502,unsupported_words=None):
  self.code,self.status=code,status
  self.unsupported_words=list(unsupported_words or [])
  message=('사전에 없는 단어: '+', '.join(self.unsupported_words)+'. 영어로 입력하거나 다른 표현을 써 주세요' if self.unsupported_words else MESSAGES.get(code,code))
  super().__init__(message)
def read_token():
 token=os.getenv('DDS_API_TOKEN','').strip()
 if token:return token
 p=Path(os.getenv('DDS_API_TOKEN_FILE') or '~/.config/robot_percept/dds_token').expanduser()
 try:
  if stat.S_IMODE(p.stat().st_mode)!=0o600:warnings.warn('DDS token file permissions should be 600',RuntimeWarning)
  return p.read_text().strip()
 except (OSError,UnicodeError):return ''
def resolve_model(selection='pro'):
 if selection=='pro':return MODEL
 if selection=='edge':
  model=os.getenv('RP_GDINO15_EDGE_MODEL',EDGE_MODEL).strip()
  if not re.fullmatch(r'GroundingDino-1[.]5-[A-Za-z0-9_-]+',model) or model==MODEL:raise APIError('EDGE_MODEL_NOT_CONFIGURED',400)
  return model
 raise APIError('INVALID_MODEL',400)
def availability(source='simulation',model='pro'):
 code=('REAL_FRAME_BLOCKED' if source not in ('simulation','webcam') or source=='webcam' and os.getenv('RP_GDINO15_ALLOW_REAL')!='1' else 'TOKEN_NOT_CONFIGURED' if not read_token() else 'UPLOAD_NOT_APPROVED' if source=='simulation' and os.getenv('RP_GDINO15_ALLOW_UPLOAD')!='1' else None)
 try:actual=resolve_model(model)
 except APIError as exc:actual=None;code=code or exc.code
 try:edge_actual=resolve_model('edge')
 except APIError:edge_actual=None
 return dict(ready=code is None,error=code,message=MESSAGES.get(code,code or '준비됨'),model=actual,source='실물웹캠' if source=='webcam' else '시뮬인식',sam_used=False,edge_model=edge_actual)
def normalize_prompt(text,source='simulation'):
 """Translate detection text only; never mutate the frozen pick vocabulary."""
 if not isinstance(text,str) or not text.strip() or len(text)>1000:raise APIError('INVALID_PROMPT',400)
 if source not in ('simulation','webcam'):raise APIError('INVALID_INPUT',400)
 root=Path(__file__).resolve().parents[1]/'config'
 general=json.loads((root/'vocab_ko_en_general.yaml').read_text(encoding='utf-8'))
 nouns=dict(general['aliases']);modifiers=general['modifiers']
 if source=='simulation':
  sim=json.loads((root/'vocab_ko_en.yaml').read_text(encoding='utf-8'))
  nouns.update({word:sim['phrases'].get(label,label) for word,label in sim['aliases'].items()})
 # Only remove a recognized request at the end, not arbitrary unknown Korean.
 text=text.strip()
 tail=r'(?:\s*(?:좀|제발))?\s*(?:어디\s*(?:있어|있나요|있니|있습니까)|찾아\s*(?:주세요|줘요|줘|주십시오|줄래|줄래요)?|찾아|보여\s*(?:주세요|줘)|탐지해\s*(?:주세요|줘)?|검출해\s*(?:주세요|줘)?)[?!.\s]*$'
 text=re.sub(tail,'',text).strip()
 words=sorted(set(nouns)|set(modifiers),key=len,reverse=True)
 pattern=re.compile('|'.join(re.escape(word) for word in words))
 # Compare general meanings before simulation colors are applied. Thus a
 # standalone '병' (pink bottle in sim) is absorbed by 'mustard bottle'.
 colors={'red','blue','yellow','green','pink','purple','orange','black','white','gray','brown','cyan','transparent'}
 parts=[];part_keys=[];pending=[];pending_keys=[];unknown=[];pos=0
 def flush():
  if pending:
   phrase=' '.join(pending).strip()
   if phrase and phrase not in parts:
    parts.append(phrase);part_keys.append(' '.join(pending_keys).lower())
   pending.clear();pending_keys.clear()
 while pos<len(text):
  char=text[pos]
  if char.isspace():pos+=1;continue
  if char in '.,;!?/、，。':flush();pos+=1;continue
  match=pattern.match(text,pos)
  # Do not translate an English alias inside an English word (e.g. PC case).
  if match and (not match.group()[0].isascii() or match.end()==len(text) or not text[match.end()].isalnum()):
   word=match.group();pos=match.end()
   if word in modifiers:
    pending.append(modifiers[word]);pending_keys.append(modifiers[word]);continue
   noun=nouns[word]
   # Explicit user color wins over the simulation's implicit color, even
   # when identical; retain non-color attributes such as 'small'.
   if any(token.lower() in colors for token in pending):
    noun=' '.join(token for token in noun.split() if token.lower() not in colors)
   pending.append(noun);pending_keys.append(general['aliases'].get(word,noun));flush()
   particle=re.match(r'(?:이랑|하고|이든|이나|랑|와|과|을|를|은|는|이|가|도)',text[pos:])
   if particle:pos+=particle.end()
   continue
  english=re.match(r"[A-Za-z0-9][A-Za-z0-9_'\-]*",text[pos:])
  if english:
   word=english.group();pos+=english.end()
   if word.lower() in ('and','or'):flush()
   else:pending.append(word);pending_keys.append(word)
   particle=re.match(r'(?:이랑|하고|랑|와|과|을|를|은|는|이|가|도)',text[pos:])
   if particle:flush();pos+=particle.end()
   continue
  korean=re.match(r'[가-힣ㄱ-ㆎᄀ-ᇿꥠ-꥿ힰ-퟿]+',text[pos:])
  if korean:
   word=korean.group();pos+=korean.end()
   if word not in unknown:unknown.append(word)
   continue
  # Preserve other non-Korean text for English passthrough.
  pending.append(char);pending_keys.append(char);pos+=1
 flush()
 if unknown:raise APIError('UNKNOWN_KOREAN_PROMPT',400,unknown)
 if not parts:raise APIError('INVALID_PROMPT',400)
 # A bare head noun adds no target beyond an already requested compound.
 # Use general keys so simulation-only colors cannot hide the duplicate.
 parts=[phrase for i,phrase in enumerate(parts)
        if not any(key!=part_keys[i] and len(key.split())>1
                   and part_keys[i]==key.split()[-1] for key in part_keys)]
 return ' . '.join(parts)+' .'
class GroundingDino15:
 def __init__(self,http=None,timeout=90,poll_interval=.5):
  self.http=http or requests.Session();self.timeout=timeout;self.poll_interval=poll_interval
 def detect(self,jpeg,prompt,source='simulation',bbox_threshold=.25,iou_threshold=.8,model='pro'):
  state=availability(source,model)
  if not state['ready']:raise APIError(state['error'],503 if state['error']=='TOKEN_NOT_CONFIGURED' else 403)
  prompt=normalize_prompt(prompt,source=source)
  for value in (bbox_threshold,iou_threshold):
   if type(value) not in (int,float) or not math.isfinite(value) or not 0<=value<=1:raise APIError('INVALID_THRESHOLD',400)
  if not isinstance(jpeg,bytes) or not jpeg:raise APIError('INVALID_IMAGE',400)
  actual_model=resolve_model(model);token=read_token();headers={'Token':token,'Content-Type':'application/json','Idempotency-Key':uuid.uuid4().hex};start=time.monotonic();deadline=start+self.timeout
  base=os.getenv('DDS_API_BASE','https://api.deepdataspace.com').rstrip('/')
  # Override only allows loopback mock servers, never arbitrary token exfiltration.
  if base!='https://api.deepdataspace.com' and not re.fullmatch(r'http://(127\.0\.0\.1|localhost):[0-9]+',base):raise APIError('INVALID_API_BASE',400)
  def call(method,url,**kwargs):
   left=deadline-time.monotonic()
   if left<=0:raise APIError('API_TIMEOUT',504)
   try:
    rsp=getattr(self.http,method)(url,headers=headers if method=='post' else {'Token':token},timeout=min(5,left),allow_redirects=False,**kwargs)
    if rsp.status_code in (401,403):raise APIError('API_AUTH_FAILED')
    if rsp.status_code==429:raise APIError('API_RATE_LIMITED',429)
    if rsp.status_code!=200:raise APIError('API_HTTP_ERROR')
    data=rsp.json()
    if isinstance(data,dict) and data.get('code')==202001:raise APIError('API_RETRY',503)
    if not isinstance(data,dict) or data.get('code')!=0 or not isinstance(data.get('data'),dict):raise APIError('API_INVALID_RESPONSE')
    return data['data']
   except requests.Timeout:raise APIError('API_TIMEOUT',504) from None
   except APIError:raise
   except Exception:raise APIError('API_INVALID_RESPONSE') from None
  data=call('post',base+'/v2/task/grounding_dino/detection',json={'model':actual_model,'image':'data:image/jpeg;base64,'+base64.b64encode(jpeg).decode('ascii'),'prompt':{'type':'text','text':prompt},'targets':['bbox'],'bbox_threshold':bbox_threshold,'iou_threshold':iou_threshold})
  task=data.get('task_uuid')
  if not isinstance(task,str) or not re.fullmatch('[A-Za-z0-9_-]{1,128}',task):raise APIError('API_INVALID_RESPONSE')
  while True:
   data=call('get',base+'/v2/task_status/'+task);status=data.get('status')
   if status=='success':break
   if status=='failed':raise APIError('API_TASK_FAILED')
   if status not in ('waiting','running','triggering'):raise APIError('API_INVALID_RESPONSE')
   time.sleep(min(self.poll_interval,max(0,deadline-time.monotonic())))
  result=data.get('result')
  if not isinstance(result,dict) or not isinstance(result.get('objects'),list):raise APIError('API_INVALID_RESPONSE')
  objects=[]
  for obj in result['objects']:
   try:
    box=obj['bbox'];score=obj['score'];label=obj['category']
    if len(box)!=4 or not all(type(v) in (float,int) and math.isfinite(v) for v in box) or not(box[0]<box[2] and box[1]<box[3]):raise ValueError()
    if type(score) not in (float,int) or not math.isfinite(score) or not 0<=score<=1 or not isinstance(label,str) or token in label:raise ValueError()
    objects.append(dict(bbox=list(box),label=label[:200],score=score))
   except Exception:raise APIError('API_INVALID_RESPONSE') from None
  return dict(ok=True,objects=objects,model=actual_model,model_selection=model,latency_ms=round((time.monotonic()-start)*1000,1),source='실물웹캠' if source=='webcam' else '시뮬인식',source_badge='[실물웹캠]' if source=='webcam' else '[시뮬인식]',sam_used=False,prompt=prompt.replace(token,'[redacted]'))
