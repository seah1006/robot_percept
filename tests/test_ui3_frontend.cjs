// Mock-only UI regression: no server, DDS, camera, or simulator access.
const fs = require('fs'), vm = require('vm'), assert = require('node:assert/strict');
const path = require('path');
const root = process.env.RP_UI3_ROOT || path.resolve(__dirname, '..');
const source = fs.readFileSync(path.join(root, 'web/static/app.js'), 'utf8');
const html = fs.readFileSync(path.join(root, 'web/templates/index.html'), 'utf8');
const elements = new Map(), labels = [], calls = [];
let next = 0;
function el(id) {
  if (elements.has(id)) return elements.get(id);
  const e = {hidden:false,value:'',disabled:false,style:{},attrs:{},textContent:'',width:640,height:480,
    classList:{toggle(){},add(){},remove(){},contains(){return false;}},
    setAttribute(k,v){this.attrs[k]=v;},getAttribute(k){return this.attrs[k];},
    removeAttribute(k){delete this.attrs[k];delete this[k];},replaceChildren(){},appendChild(){},
    getContext(){return {clearRect(){},drawImage(){},strokeRect(){},fillText(s){labels.push(s);}};}};
  elements.set(id,e);return e;
}
const $ = el;
el('#gd15-panel').hidden=true;el('#gd15-source').value='simulation';el('#gd15-model').value='pro';
const detected = {ok:true,detection_id:'mock',source_kind:'simulation',detected_at:Date.now()/1000,
  width:120,height:90,image:'mock:image',source_badge:'mock',model:'mock',latency_ms:1,
  objects:[{label:'bottle',score:.93,bbox:[1,2,40,50]},{label:'cup',score:.87,bbox:[50,2,90,50]}]};
const tracked = {ok:true,active:true,needs_redetect:false,age_frames:7,
  objects:[{id:1,label:'cup',score:1,bbox:[51,3,91,51]},{id:0,label:'bottle',score:1,bbox:[2,3,41,51]}]};
const context = {$,console,URLSearchParams,AbortController,Date,Number,String,Error,
  document:{body:el('body'),querySelectorAll(){return [];},createElement(){return el('button'+ ++next);}},
  window:{addEventListener(){},dispatchEvent(){}},CustomEvent:class{constructor(name,options){this.detail=options.detail;}},
  video:el('video'),post:async()=>({}),toast(){},
  Image:class{set src(v){if(this.onload)this.onload();}},
  setTimeout(){return ++next;},clearTimeout(){},setInterval(){return ++next;},clearInterval(){},
  fetch:async(url)=>{calls.push(url);let data={ready:true,message:'ok'};
    if(url==='/gdino15/detect')data=detected;
    else if(url.startsWith('/gdino15/tracking?'))data=tracked;
    else if(url==='/gdino15/usage')data={today_calls:0,total_calls:0,cost_per_call:null};
    return {ok:true,json:async()=>data};}
};
vm.runInNewContext(source.slice(source.indexOf('// Independent bbox tab:')),context);
(async()=>{
  for(const [on,service,title] of [
    [true,null,'Grounding DINO 1.5 · DeepDataSpace API · SAM/FP 미사용'],
    [true,'hybrid','Tiny(로컬) → 1.5(클라우드) 혼합'],
    [true,'memory','로컬 Tiny 감시 · 목격 기록'],
    [false,null,'SAM2.1 · FoundationPose · MuJoCo Franka Panda']]){
    await context.window.rpSwitchMode(on,service);assert.equal(el('.subtitle').textContent,title);
  }
  await context.window.rpSwitchMode(true);
  await el('#gd15-detect').onclick();await new Promise(setImmediate);
  assert(labels.includes('1. cup 0.87'));assert(labels.includes('2. bottle 0.93'));
  assert(!labels.some(s=>s.endsWith('1.00')));
  assert.equal(el('#gd15-track-state').textContent,'추적 LK 7프레임');
  assert(html.includes('<p id="gd15-track-state" class="hint" role="status">'));
  assert(html.includes('이 탭은 로컬 Tiny 결과를 우선 사용하고 불확실할 때만 Grounding DINO 1.5를 호출합니다. 1.5 단독 결과는 "Grounding DINO 1.5" 탭에서 확인하세요.'));
  assert(!html.includes('교수님 요구'));
  assert(!calls.some(url=>url==='/click'||url==='/teleop/mode'));
  console.log('PASS I-UI3: 4 tab subtitles, detection scores with reordered tracker IDs, separate LK hint, hybrid guidance');
})().catch(e=>{console.error(e);process.exitCode=1;});
