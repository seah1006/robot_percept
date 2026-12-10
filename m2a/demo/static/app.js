const $=id=>document.getElementById(id);let job=null,cursor=0,timer=null,parseTimer=null;
const koReason=JSON.parse($('reasonKo').textContent);
const reason=code=>code?(koReason[code]?`${code} (${koReason[code]})`:code):'';
const counts=items=>Object.entries(items||{}).sort(([a],[b])=>a.localeCompare(b)).map(([part,n])=>`${part} ×${n}`).join(', ')||'없음';
function node(tag,text='',cls=''){const n=document.createElement(tag);n.textContent=text;if(cls)n.className=cls;return n}
const koSkill={reach_pregrasp:'접근',grasp_lift:'파지·들어올리기',transport_place:'운반·놓기',put_aside:'치우기'};
function err(msg){$('error').textContent=msg;$('error').hidden=!msg}
async function scene(){const r=await fetch(`/api/scene/${$('seed').value}`),d=await r.json();if(!r.ok)return err(d.error);$('sceneLevel').textContent=d.level;$('sceneSituation').textContent=d.situation;err('');await parseGoal()}
function goalRows(d){
  const rows=Object.fromEntries(d.trays.map(t=>[t.tray,counts(Object.fromEntries(t.parts.map(p=>[p.part,p.count])))]));
  return Object.assign(rows,{'사용 팔':d.allowed_arms.map(a=>a==='left'?'왼팔':'오른팔').join(', '),
    '제외 부품':d.excluded_parts.join(', '),'금지 트레이':d.unusable_trays.join(', '),
    '트레이 순서':d.order.map(group=>group.join(' + ')).join(' → '),'우선 부품':d.priority_parts.join(', ')});
}
function summarize(d){
  const title=node('b',d.ok?'해석 완료':`${reason(d.fail_code)||'입력 오류'}: ${d.error}`);
  return d.ok?[title,...Object.entries(goalRows(d)).map(([key,value])=>node('div',`${key}: ${value||'없음'}`))]:[title];
}
async function parseGoal(){clearTimeout(parseTimer);parseTimer=setTimeout(async()=>{const r=await fetch('/api/parse',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({seed:+$('seed').value,instruction:$('instruction').value})}),d=await r.json();$('parseBox').className='parse '+(d.ok?'ok':'bad');$('parseBox').replaceChildren(...summarize(d));$('rawGoal').textContent=JSON.stringify(d.raw||d,null,2);$('run').disabled=!d.ok;if(!d.ok)err(d.error||'지시 해석 실패');else err('')},180)}
function line(text,cls=''){const li=document.createElement('li');li.textContent=text;if(cls)li.className=cls;$('timeline').appendChild(li);$('timeline').scrollTop=$('timeline').scrollHeight}
function eventLine(e){
  if(e.type==='started')line(`실행 시작: seed ${e.seed}, ${e.level}/${e.situation}, ${e.config}/${e.perception}/${e.skill_version}`);
  if(e.type==='plan')line(`계획 #${e.plan_no}: ${e.ok?e.actions.join(' → '):'실패 '+e.reason}`);
  if(e.type==='skill_start')line(`스킬 #${e.skill_no} 시작: ${koSkill[e.skill]||e.skill} · ${e.arm} · ${e.oid||''}`);
  if(e.type==='skill_result')line(`스킬 #${e.skill_no} ${e.ok?'성공':'실패'}${e.reason_code?' · '+reason(e.reason_code):''}`,e.ok?'':'bad');
  if(e.type==='replan'){
    const code=e.raw_trigger?.reason_code||e.raw_trigger?.fail_code;
    const label=e.trigger===code?reason(code):[reason(e.trigger),reason(code)].filter(Boolean).join(' · ');
    line(`재계획 #${e.plan_no}: ${label}`,'replan');
  }
  if(e.type==='error')line(`오류: ${[reason(e.code),e.message].filter(Boolean).join(' · ')}`,'bad');
  if(e.type==='cancelled')line(e.message,'bad');
}
function final(r){
  $('finalPanel').hidden=false;$('rerun').hidden=false;
  $('verdict').className='verdict '+(r.success?'ok':'bad');
  const codes=[r.fail_code,r.raw_reason_code===r.fail_code?null:r.raw_reason_code].filter(Boolean).map(reason);
  $('verdict').textContent=r.success?'성공':['실패',...codes].join(' · ');
  $('metrics').replaceChildren(...[`엄격 판정: ${r.strict?'충족':'불충족'}`,`진행률: ${(r.avg_progress*100).toFixed(1)}%`,
    `경과: ${r.elapsed_s}초`,`재계획: ${r.replans}회`,`스킬: ${r.num_skills}회`].map(x=>node('span',x)));
  const short={};
  $('trayRows').replaceChildren(...Object.entries(r.per_tray).map(([t,v])=>{
    for(const [p,n] of Object.entries(v.requested||{})){const d=n-((v.expected||{})[p]||0);if(d>0)short[p]=(short[p]||0)+d}
    const row=node('tr');row.append(...[t,counts(v.requested),counts(v.expected),counts(v.actual),v.ok?'충족':'불일치'].map(x=>node('td',x)));return row;
  }));
  const s=Object.keys(short).length?counts(short):'';
  $('shortNote').textContent=s?`장면에 없는 부품(${s})은 담지 않고 부족으로 보고해야 성공으로 판정합니다(기대 = 장면에 있는 부품 기준).`:'';
  $('shortNote').hidden=!s;
}
function renderComparison(results){
  const goals=results.map(r=>r.goal.ok?goalRows(r.goal):{});
  const keys=[...new Set(goals.flatMap(g=>Object.keys(g)))].sort((a,b)=>{
    const group=key=>/^T[0-9]+$/.test(key)?0:1;
    return group(a)-group(b);
  });
  const actions=results.map(r=>r.plan?.actions||[]);
  const n=Math.max(...actions.map(a=>a.length));
  const columns=results.map((r,side)=>{
    const card=node('article','','compare-column');
    card.append(node('h3',`${side===0?'A':'B'}. ${r.instruction||'빈 지시'}`),node('h4','해석 목표'));
    if(!r.goal.ok)card.append(node('p',`${reason(r.goal.fail_code)}: ${r.goal.error}`,'compare-difference'));
    const goal=node('ul');
    if(r.goal.ok){
      for(const k of keys){
        const changed=goals[side][k]!==goals[1-side][k];
        goal.append(node('li',`${k}: ${goals[side][k]||'없음'}${changed?' (다름)':''}`,changed?'compare-difference':''));
      }
    }
    card.append(goal,node('h4','B1 행동열'),node('p',r.plan?.ok?'계획 생성 성공':r.plan?`${reason('PLAN_VIOLATION')}: ${r.plan.reason}`:'계획하지 않음'));
    const list=node('ol');
    for(let i=0;i<n;i++){
      const changed=JSON.stringify(actions[side][i])!==JSON.stringify(actions[1-side][i]);
      list.append(node('li',`${r.action_text[i]||'행동 없음'}${changed?' (다름)':''}`,changed?'compare-difference':''));
    }
    if(n===0)card.append(node('p','계획 행동 없음'));
    card.append(list,node('p',r.verification?`독립 검증 ${r.verification.ok?'통과':'실패'}`:'독립 검증하지 않음'));
    if(r.verification?.violations.length)card.append(node('p',r.verification.violations.map(v=>typeof v==='string'?v:v.code).join(', ')));
    return card;
  });
  $('comparison').replaceChildren(...columns);$('comparison').hidden=false;
}
$('compareRun').onclick=async()=>{
  $('compareRun').disabled=true;$('compareStatus').textContent='비교 중';$('comparison').hidden=true;
  try{
    const start=performance.now();
    const r=await fetch('/api/compare',{method:'POST',headers:{'Content-Type':'application/json'},
      body:JSON.stringify({seed:+$('seed').value,instructions:[$('compareA').value,$('compareB').value]})});
    const d=await r.json(),elapsed=(performance.now()-start)/1000;
    if(!r.ok)throw Error(d.error);
    renderComparison(d.results);
    $('compareStatus').textContent=`seed ${d.seed} · 응답 ${elapsed.toFixed(3)}초 · 서버 처리 ${d.elapsed_s.toFixed(3)}초`;
  }catch(e){$('compareStatus').textContent=`비교 실패: ${e.message}`}
  finally{$('compareRun').disabled=false}
};
async function poll(){if(!job)return;try{const r=await fetch(`/api/jobs/${job}?since=${cursor}`),d=await r.json();cursor=d.next;d.events.forEach(eventLine);if(d.frame_seq){$('front').src=`/api/jobs/${job}/frame/front.jpg?v=${d.frame_seq}`;$('head').src=`/api/jobs/${job}/frame/head.jpg?v=${d.frame_seq}`}if(d.state==='complete'){stop('complete','완료');final(d.result)}else if(d.state==='error'){stop('error','오류');err(d.error?.message||'워커 오류')}else if(d.state==='cancelled'){stop('error','취소됨')}else timer=setTimeout(poll,350)}catch(e){err('상태 조회 실패: '+e);timer=setTimeout(poll,1000)}}
function stop(cls,text){clearTimeout(timer);$('status').className='status '+cls;$('status').textContent=text;$('run').disabled=false;$('cancel').disabled=true}
$('run').onclick=async()=>{err('');$('finalPanel').hidden=true;$('rerun').hidden=true;$('timeline').innerHTML='';cursor=0;const body={seed:+$('seed').value,instruction:$('instruction').value,config:$('config').value,perception:$('perception').value,skill_version:$('skill').value,perturb_enabled:$('perturbEnabled').checked,perturb_kind:$('perturbKind').value,after_skill:+$('afterSkill').value};const r=await fetch('/api/jobs',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)}),d=await r.json();if(!r.ok)return err((d.fail_code?reason(d.fail_code)+': ':'')+d.error);job=d.job_id;$('run').disabled=true;$('cancel').disabled=false;$('status').className='status running';$('status').textContent='실행 중';poll()};
$('cancel').onclick=async()=>{if(job)await fetch(`/api/jobs/${job}/cancel`,{method:'POST'})};$('rerun').onclick=()=>{$('finalPanel').hidden=true;$('instruction').focus();window.scrollTo({top:0,behavior:'smooth'})};$('seed').onchange=scene;$('instruction').oninput=parseGoal;document.querySelectorAll('.example').forEach(b=>b.onclick=()=>{$('instruction').value=b.dataset.text;parseGoal()});document.querySelectorAll('.seed-chip').forEach(b=>b.onclick=()=>{$('seed').value=b.dataset.seed;$('instruction').value=b.dataset.text;$('skill').value=b.dataset.skill;$('config').value=b.dataset.config;$('perception').value=b.dataset.perception;scene()});scene();
