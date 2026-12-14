// Robot Percept UI 스크립트
// 모션: Motion (motiondivision/motion, vanilla build) — Magic UI / Motion Primitives 의 효과를 참고해 재구성
const $ = s => document.querySelector(s);
const M = window.Motion;                       // 없으면 CSS 만으로 동작
const reduce = matchMedia('(prefers-reduced-motion: reduce)').matches;
if (M && !reduce) document.documentElement.classList.add('js-motion');
const video = $('#video'), wrap = $('#video-wrap');

// ---------- 등장 애니메이션 (Magic UI "Blur Fade" 느낌) ----------
if (M && !reduce) {
  M.animate('.reveal', { opacity: [0, 1], y: [14, 0], filter: ['blur(6px)', 'blur(0px)'] },
            { duration: .6, delay: M.stagger(.07), ease: [.2, .8, .2, 1] });
}

// ---------- 배경 격자 셀 반짝임 (Magic UI "Animated Grid Pattern") ----------
(function gridCells () {
  const grid = document.querySelector('.bg-grid'); if (!grid || reduce) return;
  for (let i = 0; i < 14; i++) {
    const c = document.createElement('span'); c.className = 'cell'; grid.appendChild(c);
    const relocate = () => { c.style.left = (Math.floor(Math.random() * 40) * 44 + 1) + 'px'; c.style.top = (Math.floor(Math.random() * 22) * 44 + 1) + 'px'; };
    const loop = () => {
      relocate();
      if (M) M.animate(c, { opacity: [0, .9, 0] }, { duration: 3 + Math.random() * 3, ease: 'easeInOut' }).then(loop);
      else { c.style.opacity = .5; setTimeout(loop, 4000); }
    };
    setTimeout(loop, i * 500);
  }
})();

// ---------- 토스트 (alert 대체) ----------
function toast (msg, kind = 'info') {
  const t = document.createElement('div'); t.className = 'toast ' + kind; t.textContent = msg; $('#toasts').appendChild(t);
  if (M) M.animate(t, { opacity: [0, 1], x: [30, 0], scale: [.96, 1] }, { type: 'spring', stiffness: 400, damping: 28 });
  setTimeout(() => {
    if (M) M.animate(t, { opacity: 0, x: 30 }, { duration: .25 }).then(() => t.remove()); else t.remove();
  }, kind === 'err' ? 5000 : 3000);
}

async function post (url, body) {
  const opt = { method: 'POST' };
  if (body !== undefined) { opt.headers = { 'Content-Type': 'application/json' }; opt.body = JSON.stringify(body); }
  const r = await fetch(url, opt), j = await r.json();
  if (!r.ok || j.ok === false) throw new Error(j.error || r.statusText);
  return j;
}

// 버튼 누름 반응 (spring)
document.querySelectorAll('.btn').forEach(b => b.addEventListener('pointerdown', () => {
  if (M && !reduce) M.animate(b, { scale: [.95, 1] }, { type: 'spring', stiffness: 500, damping: 15 });
}));

function busy (on, text = '처리 중') { $('#busy').classList.toggle('show', on); $('#busy-text').textContent = text; }

// ---------- 클릭: 물체 선택 / 놓기 위치 ----------
let placeMode = false;
function setPlaceMode (on) {
  placeMode = on;
  wrap.classList.toggle('place-mode', on);
  $('#place-click').classList.toggle('active', on);
  $('#place-click span').textContent = on ? '취소' : '놓기 위치 클릭';
}
$('#place-click').onclick = () => setPlaceMode(!placeMode);

function ripple (px, py, place) {
  const r = document.createElement('span'); r.className = 'ripple' + (place ? ' place' : '');
  r.style.left = px + 'px'; r.style.top = py + 'px'; wrap.appendChild(r);
  if (M) M.animate(r, { scale: [1, 6], opacity: [1, 0] }, { duration: .7, ease: 'easeOut' }).then(() => r.remove());
  else setTimeout(() => r.remove(), 600);
}

let clickBusy = false;
video.addEventListener('click', async e => {
  if(document.body.classList.contains('gd15-mode')) return;
  if (clickBusy) { toast('이전 클릭을 처리하는 중이에요. 잠시만 기다려 주세요'); return; }
  const rect = video.getBoundingClientRect();
  const x = (e.clientX - rect.left) * video.naturalWidth / rect.width;
  const y = (e.clientY - rect.top) * video.naturalHeight / rect.height;
  ripple(e.clientX - wrap.getBoundingClientRect().left, e.clientY - wrap.getBoundingClientRect().top, placeMode);
  const mode = placeMode ? 'place' : 'select';
  clickBusy = true;
  busy(true, mode === 'place' ? '놓을 위치로 이동 중' : 'SAM2 분할 · FoundationPose 등록 중');
  try {
    const j = await post('/click', { x, y, mode });
    if (mode === 'place') toast('놓기 명령을 보냈어요', 'ok');
    else toast(`${j.object} 선택 · 오차 ${j.error_mm.toFixed(1)}mm / ${j.error_deg.toFixed(1)}°`, 'ok');
    setPlaceMode(false);
  } catch (err) { toast(err.message, 'err'); }
  finally { busy(false); clickBusy = false; }
});

$('#pick').onclick = () => post('/robot/pick', {}).then(() => toast('집기 시작', 'ok')).catch(e => toast(e.message, 'err'));
$('#place').onclick = () => post('/robot/place', {}).then(() => toast('놓기 시작', 'ok')).catch(e => toast(e.message, 'err'));
$('#reset').onclick = () => post('/reset').then(() => toast('리셋했어요')).catch(e => toast(e.message, 'err'));
$('#randomize').onclick = () => post('/scene/randomize').then(() => toast('장면을 랜덤 배치했어요')).catch(e => toast(e.message, 'err'));
$('#cad').onchange = async e => {
  const file = e.target.files[0]; if (!file) return;
  const f = new FormData(); f.append('file', file); busy(true, `${file.name} 변환 중`);
  try {
    const r = await fetch('/cad/upload', { method: 'POST', body: f }), j = await r.json();
    if (!r.ok) throw new Error(j.error); toast(`${j.name} 추가 완료`, 'ok');
  } catch (err) { toast(err.message, 'err'); }
  finally { busy(false); e.target.value = ''; }
};

// ---------- 숫자 티커 (Magic UI "Number Ticker") ----------
function ticker (el, value, digits = 1) {
  if (value == null || !isFinite(value)) { el.textContent = '-'; el.dataset.v = 0; el.className = ''; return; }
  const from = parseFloat(el.dataset.v) || 0; el.dataset.v = value;
  if (M && !reduce && Math.abs(from - value) > 1e-6)
    M.animate(from, value, { duration: .5, ease: 'easeOut', onUpdate: v => { el.textContent = v.toFixed(digits); } });
  else el.textContent = value.toFixed(digits);
}
const grade = (el, v, good, mid) => { el.className = v == null ? '' : v <= good ? 'good' : v <= mid ? 'mid' : 'bad'; };

// ---------- 단계 표시 ----------
const ORDER = ['select', 'register', 'track', 'pick', 'place'];
function stepFrom (s) {
  const ph = s.phase || 'idle';
  if (ph.startsWith('pick')) return 'pick';
  if (ph.startsWith('place')) return 'place';
  if (s.held_object) return 'place';
  if (s.selected_object && s.tracking_state === 'tracking') return 'track';
  if (s.selected_object) return 'register';
  return 'select';
}
function renderSteps (cur) {
  const idx = ORDER.indexOf(cur);
  document.querySelectorAll('.step').forEach((el, i) => { el.classList.toggle('active', i === idx); el.classList.toggle('done', i < idx); });
  document.querySelectorAll('.bar').forEach((el, i) => el.classList.toggle('done', i < idx));
}

// ---------- 로그 (새 항목 슬라이드 인) ----------
let lastLogKey = '';
function renderLogs (logs) {
  const key = logs.map(l => l.time + l.message).join('|'); if (key === lastLogKey) return;
  const prevTop = lastLogKey.split('|')[0]; lastLogKey = key;
  $('#logs').innerHTML = logs.map(l => `<div class="log"><span class="time">${l.time}</span><span>${l.message}</span></div>`).join('');
  const first = $('#logs .log');
  if (first && (logs[0].time + logs[0].message) !== prevTop) {
    first.classList.add('new');
    if (M && !reduce) M.animate(first, { opacity: [0, 1], x: [-12, 0] }, { duration: .35 });
    setTimeout(() => first.classList.remove('new'), 1500);
  }
}

// ---------- 상태 폴링 ----------
async function status (pushed) {
  try {
    const s = pushed || await fetch('/status').then(r => r.json());
    window.dispatchEvent(new CustomEvent('robot-status', {detail: s}));
    const pill = $('#health-pill'); pill.classList.toggle('ok', !!s.ready); pill.classList.remove('bad');
    $('#health').textContent = s.ready ? (s.state === 'busy' ? '로봇 동작 중' : '연결됨') : '시작 중';
    $('#state').textContent = s.state || '-';
    $('#phase').textContent = s.phase || '-';
    $('#selected').textContent = s.selected_object || '-';
    $('#tracking').innerHTML = !s.selected_object ? '-' : s.tracking_state === 'paused'
      ? '<span class="badge warn">일시정지 (로봇 동작/집은 상태)</span>' : '<span class="badge ok">추적 중</span>';
    $('#fps').textContent = `${(s.fps || 0).toFixed ? (s.fps || 0).toFixed(1) : s.fps} FPS`;
    $('#hud-fps').textContent = `${Number(s.fps || 0).toFixed(1)} FPS`;
    const hp = $('#hud-phase'); hp.textContent = s.phase || 'idle'; hp.classList.toggle('live', (s.phase || 'idle') !== 'idle');
    $('#perception').textContent = (s.perception === 'fp' ? 'SAM2 + FoundationPose' : 'stub') + (s.perception_warning ? ' · ' + s.perception_warning : '');

    const p = s.pose;
    ticker($('#err-mm'), p ? p.error_mm : null, 1); grade($('#err-mm'), p ? p.error_mm : null, 5, 15);
    ticker($('#err-deg'), p ? p.error_deg : null, 1); grade($('#err-deg'), p ? p.error_deg : null, 3, 10);
    const iou = p && p.mask_iou != null ? p.mask_iou * 100 : null;
    ticker($('#iou'), iou, 1);
    const ring = $('#iou-ring'); ring.style.strokeDashoffset = 113.1 * (1 - (iou || 0) / 100);
    ring.style.stroke = iou == null ? 'var(--accent)' : iou > 80 ? 'var(--ok)' : iou > 50 ? 'var(--warn)' : 'var(--bad)';
    ticker($('#track-fps'), p ? (p.tracking_fps || 0) : null, 1);
    const sam = p ? p.sam_ms : null, reg = p ? p.register_ms : null;
    $('#t-sam').style.width = sam ? Math.min(100, sam / 30) + '%' : '0'; $('#t-sam-v').textContent = sam ? `${sam.toFixed(0)} ms` : '-';
    $('#t-reg').style.width = reg ? Math.min(100, reg / 50) + '%' : '0'; $('#t-reg-v').textContent = reg ? `${(reg / 1000).toFixed(2)} s` : '-';

    if (s.gpu) {
      $('#gpu').textContent = `${s.gpu.util}% · ${s.gpu.memory_used_mb}/${s.gpu.memory_total_mb} MB`;
      $('#gpu-mem').style.width = (100 * s.gpu.memory_used_mb / s.gpu.memory_total_mb) + '%';
    } else $('#gpu').textContent = 'N/A';

    const robotBusy = s.state === 'busy';
    ['#pick', '#place', '#place-click', '#reset', '#randomize'].forEach(id => { $(id).disabled = robotBusy; });
    renderSteps(stepFrom(s));
    renderLogs(s.logs || []);
    if (s.error && s.error !== window.__lastErr) { window.__lastErr = s.error; toast(s.error, 'err'); }
  } catch (e) {
    $('#health').textContent = '연결 끊김'; $('#health-pill').classList.add('bad');
  }
}
setInterval(() => { if (!window.rpStatusPushHealthy?.()) status(); }, 333);
window.addEventListener('robot-push', e => status(e.detail)); status();

// ---- 스트림 자동 재연결: 서버 재시작/일시 끊김 뒤 영상이 깨진 아이콘으로 남지 않게 ----
function reconnectStream (img) {
  if (!img || img.dataset.reconnect) return;
  img.dataset.reconnect = '1';
  img.addEventListener('error', () => {
    const base = (img.getAttribute('src') || '').split('&_r=')[0].split('?_r=')[0];
    if (!base) return;
    setTimeout(() => { img.src = base + (base.includes('?') ? '&' : '?') + '_r=' + Date.now(); }, 1500);
  });
}
document.querySelectorAll('img').forEach(reconnectStream);
new MutationObserver(() => document.querySelectorAll('img').forEach(reconnectStream))
  .observe(document.body, { childList: true, subtree: true });

// Independent bbox tab: pick uses /gdino15/pick only, never /click or FP.
(() => {
 const legacy=$('#mode-legacy'),tab=$('#mode-gd15'),panel=$('#gd15-panel');
 let ready=false,running=false,result=null,selected=-1,image=null,previewTimer=null,previewEpoch=0,trackTimer=null,trackEpoch=0,tracked=null,trackAbort=null;
 const button=$('#gd15-detect'),canvas=$('#gd15-canvas'),ctx=canvas.getContext('2d');
 function webcamActive(){return !panel.hidden && $('#gd15-source').value==='webcam';}
 function syncPreview(){
  const live=webcamActive(),preview=$('#gd15-preview'),frame=$('#gd15-frame');
  previewEpoch++;if(previewTimer!==null){clearInterval(previewTimer);previewTimer=null;}
  frame.classList.toggle('webcam',live);preview.hidden=!live;$('#gd15-preview-state').hidden=!live;
  if(!live){preview.removeAttribute('src');frame.classList.remove('preview-missing');canvas.style.opacity='1';draw();return;}
  frame.classList.add('preview-missing');preview.src='/teleop/preview.mjpg';
  const epoch=previewEpoch;let checking=false,lastFresh=0;
  async function check(){if(checking)return;checking=true;try{
   const r=await fetch('/teleop/status',{cache:'no-store'});if(!r.ok)throw Error('preview');const s=await r.json();
   if(epoch!==previewEpoch)return;
   const fresh=Number.isFinite(s.preview_age_ms)&&s.preview_age_ms<=3000;
   if(fresh)lastFresh=Date.now();frame.classList.toggle('preview-missing',!fresh);$('#gd15-preview-state').hidden=fresh;
  }catch(e){if(epoch===previewEpoch && Date.now()-lastFresh>=3000){frame.classList.add('preview-missing');$('#gd15-preview-state').hidden=false;}}
  finally{checking=false;}}
  previewTimer=setInterval(()=>{check();draw();},500);check();
 }
 async function state(){
  try{const r=await fetch('/gdino15/status?'+new URLSearchParams({source:$('#gd15-source').value,model:$('#gd15-model').value})),s=await r.json();ready=s.ready;$('#gd15-status').textContent=s.message;}
  catch(e){ready=false;$('#gd15-status').textContent='1.5 API 설정 조회 실패';}
  button.disabled=!ready||running;$('#gd15-force').disabled=!ready||running;
 }
 $('#gd15-source').onchange=()=>{clearResult();resetTracking().catch(()=>{});const real=$('#gd15-source').value==='webcam';$('#gd15-real-warning').hidden=!real;$('#gd15-source-badge').textContent=real?'[실물웹캠]':'[시뮬인식]';syncPreview();state();};
 $('#gd15-model').onchange=()=>{clearResult();resetTracking().catch(()=>{});state();};
 async function switchMode(on,service=null){
  if(on && (document.body.classList.contains("teleop-comparing") || $("#h-mode")?.value === "g1")){toast("따라하기를 중지하고 Panda로 전환한 뒤 1.5 탭을 선택하세요", "err");return;}
  try{await post("/gdino15/mode", {enabled:on,service});}catch(e){toast(e.message,"err");return;}
  $(".subtitle").textContent=!on?"SAM2.1 · FoundationPose · MuJoCo Franka Panda":service==="hybrid"?"Tiny(로컬) → 1.5(클라우드) 혼합":service==="memory"?"로컬 Tiny 감시 · 목격 기록":"Grounding DINO 1.5 · DeepDataSpace API · SAM/FP 미사용";
  document.body.classList.toggle('gd15-mode',on);panel.hidden=!on||!!service;
  tab.setAttribute('aria-selected',String(on&&!service));legacy.setAttribute('aria-selected',String(!on));
  tab.classList.toggle('active',on&&!service);legacy.classList.toggle('active',!on);
  clearResult();syncPreview();if(on&&!service){state();loadUsage();}
  if(on){video.removeAttribute('src');}else if(!video.getAttribute('src')){video.src='/video?gt=1';}
  window.dispatchEvent(new CustomEvent('rp-mode',{detail:{service:on?service:null,on}}));
 }
 window.rpSwitchMode=switchMode;
 legacy.onclick=()=>switchMode(false);tab.onclick=()=>switchMode(true);
 function clearResult(){stopTracking();$("#gd15-pick").disabled=true;result=null;selected=-1;image=null;ctx.clearRect(0,0,canvas.width,canvas.height);canvas.style.opacity="1";$("#gd15-results").replaceChildren();$("#gd15-meta").textContent="탐지 전 · SAM / SAM2 / FoundationPose 미사용";}

 function stopTracking(){trackEpoch++;if(trackTimer!==null)clearTimeout(trackTimer);trackTimer=null;if(trackAbort)trackAbort.abort();trackAbort=null;tracked=null;$('#gd15-track-state').textContent='';}
 async function resetTracking(){await fetch('/gdino15/tracking/reset',{method:'POST'});}
 async function loadUsage(){try{const r=await fetch('/gdino15/usage',{cache:'no-store'}),u=await r.json();if(!r.ok)throw Error();$('#gd15-usage').textContent=`오늘 ${u.today_calls}회${u.cap_warning?' · 경고: '+u.cap_warning:''} · 누적 ${u.total_calls}회 · ${u.cost_per_call===null?'단가 미설정 · 대시보드에서 확인':'추정 사용액 '+u.estimated_total_cost+' / 추정 잔액 '+(u.estimated_balance??'미설정')+' (단가 '+u.cost_per_call+' 가정·로컬 집계, 공식 청구액 아님)'}`;}catch(e){$('#gd15-usage').textContent='사용량 조회 실패 · 대시보드에서 확인';}}
 function startTracking(){const epoch=trackEpoch,id=result.detection_id;
  async function poll(){if(epoch!==trackEpoch||panel.hidden)return;trackAbort=new AbortController();try{
   const r=await fetch('/gdino15/tracking?'+new URLSearchParams({detection_id:id}),{cache:'no-store',signal:trackAbort.signal}),t=await r.json();if(epoch!==trackEpoch)return;
   if(!r.ok||!t.active)throw Error();tracked=t;
   $('#gd15-track-state').textContent=t.needs_redetect?'추적 끊김 · 다시 탐지하세요':`추적 LK ${t.age_frames}프레임`;
   if(t.image){const next=new Image();next.onload=()=>{if(epoch===trackEpoch){image=next;draw();}};next.src=t.image;}draw();
   if(t.needs_redetect)return;
  }catch(e){if(epoch!==trackEpoch)return;tracked={needs_redetect:true};$('#gd15-track-state').textContent='추적 끊김 · 다시 탐지하세요';draw();return;}
  finally{if(epoch===trackEpoch)trackAbort=null;}
  trackTimer=setTimeout(poll,140);
  }poll();
 }
 window.addEventListener('pagehide',()=>{stopTracking();if(previewTimer!==null)clearInterval(previewTimer);fetch('/gdino15/tracking/reset',{method:'POST',keepalive:true}).catch(()=>{});});
 function draw(){
  ctx.clearRect(0,0,canvas.width,canvas.height);if(!result)return;
  const live=result.source_kind==='webcam';
  if(!live){if(!image)return;ctx.drawImage(image,0,0,canvas.width,canvas.height);}
  const trackingLive=tracked?.active&&!tracked.needs_redetect;canvas.style.opacity=!trackingLive && (tracked?.needs_redetect||Date.now()/1000-result.detected_at>10)?'.35':'1';
  if(live&&!trackingLive){ctx.fillStyle='#fff';ctx.font='16px sans-serif';ctx.fillText('탐지 시점 '+new Date(result.detected_at*1000).toLocaleTimeString('ko-KR',{hour12:false})+' 기준',8,24);}
  (trackingLive?tracked.objects:result.objects).forEach((o,i)=>{const detection=result.objects[trackingLive?o.id:i];if(!detection)return;const [x1,y1,x2,y2]=o.bbox;ctx.strokeStyle=i===selected?'#ffcf40':'#35e5b4';ctx.lineWidth=i===selected?4:2;ctx.strokeRect(x1,y1,x2-x1,y2-y1);ctx.fillStyle=ctx.strokeStyle;ctx.font='15px sans-serif';ctx.fillText(`${i+1}. ${detection.label} ${detection.score.toFixed(2)}`,Math.max(0,x1),Math.max(18,y1-5));});
 }
 function select(i){selected=i;$("#gd15-pick").disabled=!(result?.source_kind==="simulation" && $("#gd15-source").value==="simulation");document.querySelectorAll('.gd15-box').forEach((b,k)=>b.classList.toggle('active',k===i));draw();}
 canvas.onclick=e=>{if(!result)return;const r=canvas.getBoundingClientRect(),x=(e.clientX-r.left)*canvas.width/r.width,y=(e.clientY-r.top)*canvas.height/r.height;const i=(tracked?.active&&!tracked.needs_redetect?tracked.objects:result.objects).findIndex(o=>x>=o.bbox[0]&&x<=o.bbox[2]&&y>=o.bbox[1]&&y<=o.bbox[3]);if(i>=0)select(i);};
 async function runDetect(force=false){
  if(running||!ready)return;
  clearResult();const detectEpoch=trackEpoch;running=true;button.disabled=true;$('#gd15-force').disabled=true;$("#gd15-source").disabled=true;$("#gd15-model").disabled=true;$('#gd15-status').textContent='1.5 클라우드 탐지 중';
  try{
   await resetTracking();if(detectEpoch!==trackEpoch)return;
   const r=await fetch('/gdino15/detect',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({prompt:$('#gd15-prompt').value,source:$('#gd15-source').value,model:$('#gd15-model').value,force})}),j=await r.json();
   if(detectEpoch!==trackEpoch)return;
   if(!r.ok||!j.ok){const error=new Error(j.error||'DETECTION_FAILED');error.unsupportedWords=j.unsupported_words;throw error;}
   result=j;selected=-1;canvas.width=j.width;canvas.height=j.height;
   if(j.source_kind==='webcam'){draw();}else{image=new Image();const current=result;image.onload=()=>{if(result===current)draw();};image.src=j.image;}
   $('#gd15-meta').textContent=`${j.cache_hit?'캐시 재사용(0원) · '+new Date(j.cached_from*1000).toLocaleTimeString()+' · ':''}${j.source_badge} ${j.model} · ${j.latency_ms} ms · SAM 미사용 · ${j.objects.length}개 · 실제 전송 프롬프트: ${j.prompt}`;
   $('#gd15-results').replaceChildren();j.objects.forEach((o,i)=>{const b=document.createElement('button');b.className='btn gd15-box';b.textContent=`${i+1}. ${o.label} · ${(o.score*100).toFixed(1)}% · [${o.bbox.join(', ')}]`;b.onclick=()=>select(i);$('#gd15-results').appendChild(b);});
   $('#gd15-status').textContent=j.objects.length?'박스 또는 목록을 클릭하여 선택하세요':'탐지 결과 없음';if(j.objects.length)startTracking();
  }catch(e){clearResult();const messages={DAILY_CAP_REACHED:'오늘 DDS 호출 상한에 도달했습니다. 내일 다시 시도하세요',TOKEN_NOT_CONFIGURED:'1.5 API 토큰 미설정',REAL_FRAME_BLOCKED:'웹캠 전송 차단: RP_GDINO15_ALLOW_REAL=1 필요',NO_FRESH_WEBCAM_PREVIEW:'최근 트래커 미리보기가 없습니다. 미리보기 전송을 켜세요',EDGE_MODEL_NOT_CONFIGURED:'Edge 모델명 설정 오류: RP_GDINO15_EDGE_MODEL의 1.5 모델명을 확인하세요',UPLOAD_NOT_APPROVED:'시뮬 프레임 외부 전송 승인 필요',API_AUTH_FAILED:'1.5 API 인증 실패',API_RATE_LIMITED:'요청이 많습니다. 잠시 후 재시도하세요',API_TIMEOUT:'1.5 API 응답 시간 초과',API_RETRY:'API가 재시도를 요청했습니다',API_INVALID_RESPONSE:'API 응답 형식이 올바르지 않습니다',API_HTTP_ERROR:'1.5 API 서버 오류',API_TASK_FAILED:'1.5 탐지 작업 실패',INVALID_PROMPT:'물체 이름을 입력하세요',UNKNOWN_KOREAN_PROMPT:'지원하는 물체 이름 또는 영어 지시를 입력하세요',SIM_NOT_READY:'시뮬레이션 준비 중',DETECTION_BUSY:'다른 탐지를 처리 중입니다',IMAGE_TOO_LARGE:'프레임은 최대 1536픽셀입니다',DETECTION_FAILED:'탐지에 실패했습니다'};$('#gd15-status').textContent=(e.message==='UNKNOWN_KOREAN_PROMPT'&&Array.isArray(e.unsupportedWords)&&e.unsupportedWords.length?'사전에 없는 단어: '+e.unsupportedWords.join(', ')+'. 영어로 입력하거나 다른 표현을 써 주세요':messages[e.message]||'서버 응답을 처리하지 못했습니다. 다시 시도하세요');}
  finally{loadUsage();running=false;button.disabled=!ready;$('#gd15-force').disabled=!ready;$("#gd15-source").disabled=false;$("#gd15-model").disabled=false;}
 };
 button.onclick=()=>runDetect(false);
 $('#gd15-force').onclick=()=>runDetect(true);
 $('#gd15-pick').onclick=async()=>{
  if(!result || selected<0 || result.source_kind!=='simulation')return;
  const o=result.objects[selected];$('#gd15-pick').disabled=true;
  try{
   const r=await fetch('/gdino15/pick',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({bbox:o.bbox,label:o.label,detection_id:result.detection_id})}),j=await r.json();
   if(!r.ok || !j.ok)throw new Error(j.error || 'PICK_FAILED');
   $('#gd15-status').textContent='[시뮬인식] 집기 명령 접수: '+j.command_id+' · yaw 미관측, upright 가정 · SAM 미사용';
  }catch(e){const m={OWNER_CONFLICT:'셀이 점유 중이거나 정지 상태입니다',GDINO15_MODE_REQUIRED:'1.5 탭에서만 집기 가능합니다',MODE_CONFLICT:'따라하기/G1을 먼저 중지하세요',ROBOT_BUSY:'로봇이 작업 중입니다',REAL_SOURCE_NO_PICK:'웹캠 결과로는 집기할 수 없습니다',STALE_DETECTION:'장면이 변경되었거나 30초가 지났습니다. 다시 탐지하세요',AMBIGUOUS:'같은 라벨 물체가 여러 개입니다. 집기를 거부했습니다',TARGET_NOT_FOUND:'장면에서 정확히 일치하는 물체 이름을 찾지 못했습니다',SIM_NOT_READY:'시뮬레이션 준비 중입니다',INVALID_INPUT:'선택 박스 입력이 잘못되었습니다'};$('#gd15-status').textContent=m[e.message] || '집기 요청 실패. 다시 탐지하세요';}
 };
 state();loadUsage();
})();
