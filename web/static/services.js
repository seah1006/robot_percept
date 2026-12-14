// Independent service tabs, no SAM/click/pick path.
(() => {
 const el=id=>document.getElementById(id);
 let active=null,timer=null,epoch=0,abort=null;
 const api=async(path,data,signal)=>{const r=await fetch(path,{method:data===undefined?'GET':'POST',headers:{'Content-Type':'application/json'},body:data===undefined?undefined:JSON.stringify(data),signal});const j=await r.json();if(!r.ok||j.ok===false)throw Error(j.error||'SERVICE_ERROR');return j;};
 function clean(){epoch++;if(timer!==null)clearTimeout(timer);timer=null;if(abort)abort.abort();abort=null;}
 async function status(e){
  if(e!==epoch||!active)return;
  try{const j=await api('/services/status');if(e!==epoch)return;
   const s=j.scanner;
   if(active==='hybrid'){const u=await api('/gdino15/usage');if(e!==epoch)return;el('hybrid-usage').textContent=u.cap_warning?'경고: '+u.cap_warning:'';}
   el('memory-status').textContent=`${s.running?'실행 중':'중지'} · 마지막 스캔 ${j.last_scan_at?new Date(j.last_scan_at*1000).toLocaleTimeString():'없음'} · 기록 ${s.records}건 · 클라우드 ${s.cloud_calls}회 · Tiny ${j.local_state}${j.local_error?' · '+j.local_error:''}${s.last_error?' · 스캔 오류 '+s.last_error:''}`;
   if(j.local_state==='loading')el('hybrid-status').textContent='로컬 Tiny GPU 모델 로딩 중';
  }catch(e){}if(e===epoch)timer=setTimeout(()=>status(e),1000);
 }
 for(const name of ['hybrid','memory'])el('mode-'+name).onclick=()=>window.rpSwitchMode(true,name);
 window.addEventListener('rp-mode',ev=>{clean();active=ev.detail.service;for(const name of ['hybrid','memory']){el(name+'-panel').hidden=active!==name;el('mode-'+name).setAttribute('aria-selected',String(active===name));el('mode-'+name).classList.toggle('active',active===name);}if(active)status(epoch);});
 window.addEventListener('pagehide',clean);
 async function runHybrid(force=false){
  if(el('hybrid-detect').disabled)return;
  const e=epoch;abort=new AbortController();el('hybrid-detect').disabled=true;el('hybrid-status').textContent='Tiny 로딩 / 탐지 중 (첫 요청은 시간이 걸립니다)';
  try{const j=await api('/services/hybrid/detect',{prompt:el('hybrid-prompt').value,source:el('hybrid-source').value,force},abort.signal);if(e!==epoch)return;
   el('hybrid-status').textContent=`${j.cache_hit?'캐시 재사용(0원) · '+new Date(j.cached_from*1000).toLocaleTimeString()+' · ':''}로컬 점수 ${j.local_scores.join(', ')} · 클라우드 호출 ${j.cloud_called?'예':'아니오'} · 로컬 채택 ${j.local_accepted?'예':'아니오'} · ${j.reason} · 지연(ms) 로컬 ${j.latency_ms.local} / 인코딩 ${j.latency_ms.encoding} / 클라우드 ${j.latency_ms.cloud} / 전체 ${j.latency_ms.total}${j.memory_recorded?'':' · 기억 저장 실패'}`;
   el('hybrid-results').replaceChildren();j.objects.forEach(o=>{const badge=document.createElement('p');badge.className='tag';badge.textContent=`${o.label} · ${(o.score*100).toFixed(1)}% · ${o.decision_badge}`;el('hybrid-results').appendChild(badge);});
   const canvas=el('hybrid-canvas'),ctx=canvas.getContext('2d'),img=new Image();canvas.width=j.width;canvas.height=j.height;img.onload=()=>{if(e!==epoch)return;ctx.drawImage(img,0,0);ctx.lineWidth=2;ctx.font='16px sans-serif';j.objects.forEach(o=>{const [x1,y1,x2,y2]=o.bbox;ctx.strokeStyle=o.decided_by==='cloud'?'#ffb44d':'#35e5b4';ctx.fillStyle=ctx.strokeStyle;ctx.strokeRect(x1,y1,x2-x1,y2-y1);ctx.fillText(o.label,x1,Math.max(18,y1-5));});};img.src=j.image;
  }catch(err){if(e===epoch)el('hybrid-status').textContent='오류: '+err.message;}finally{el('hybrid-detect').disabled=false;}
 };
 el('hybrid-detect').onclick=()=>runHybrid(false);
 el('hybrid-force').onclick=()=>runHybrid(true);
 async function ask(){const j=await api('/services/memory/query',{query:el('memory-query').value});el('memory-answer').textContent=j.answer;el('memory-history').replaceChildren();j.history.forEach(row=>{const tr=document.createElement('tr');for(const value of [new Date(row.ts*1000).toLocaleString(),row.label_en,row.source+' / '+row.region_desc,row.model]){const td=document.createElement('td');td.textContent=value;tr.appendChild(td);}el('memory-history').appendChild(tr);});}
 const action=(id,fn)=>{el(id).onclick=async()=>{try{await fn();}catch(e){el('memory-answer').textContent='오류: '+e.message;}};};
 action('memory-ask',ask);
 action('memory-start',()=>api('/services/memory/start',{watchlist:el('memory-watchlist').value,interval_s:Number(el('memory-interval').value),source:el('memory-source').value}));
 action('memory-stop',()=>api('/services/memory/stop',{}));
 action('memory-forget',async()=>{const label=el('memory-label').value.trim();if(!label)throw Error('삭제할 라벨을 입력하세요');const j=await api('/services/memory/forget',{label});el('memory-answer').textContent=j.deleted+'건 삭제';el('memory-history').replaceChildren();});
 action('memory-forget-all',async()=>{const j=await api('/services/memory/forget',{label:'all'});el('memory-answer').textContent=j.deleted+'건 삭제';el('memory-history').replaceChildren();});
})();
