"""M2A 발표용 Flask 웹앱."""
from __future__ import annotations
import argparse, json, multiprocessing as mp, queue, threading, time, uuid
from copy import deepcopy
from pathlib import Path
from flask import Flask, abort, jsonify, render_template, request, send_file
from m2a.plan.parser_ko import parse
from m2a.run.seal import assignment
from m2a.scene.generator import generate
from .worker import DEV_MAX, DEV_MIN, worker_entry

CONDITION='시뮬레이션 · P-gate(GT 보조 weld 파지 근사) · O0=GT 인식 / O3=렌더 예측 인식'
TIMEOUT_S=180
QUICK_SCENES=[10011,10013,10016]

def validate_seed(value):
    try: seed=int(value)
    except (TypeError,ValueError): raise ValueError('seed는 정수여야 합니다')
    if 90000<=seed<=90099: raise ValueError('test seed 90000~90099는 데모에서 사용할 수 없습니다')
    if not DEV_MIN<=seed<=DEV_MAX: raise ValueError('dev seed는 10000~10199만 허용합니다')
    return seed

def scene_info(value):
    seed=validate_seed(value); level,situation=assignment(seed,'dev')
    return seed,level,situation,generate(seed,level,situation,'dev',final_test=False)

def goal_view(goal):
    if goal.get('ok') is False: return {'ok':False,'fail_code':'LANG_MISPARSE','error':goal['error'],'raw':goal}
    return {'ok':True,'trays':[{'tray':t,'parts':[{'part':p,'count':n} for p,n in ps.items()]} for t,ps in goal.get('trays',{}).items()],'allowed_arms':goal.get('allowed_arms',[]),'excluded_parts':goal.get('excluded_parts',[]),'unusable_trays':goal.get('unusable_trays',[]),'order':goal.get('step_order',[]),'priority_parts':goal.get('priority_parts',[]),'raw':goal}

class JobManager:
    def __init__(self,root=None,timeout_s=TIMEOUT_S,target=worker_entry):
        self.root=Path(root or Path.home()/'m2a_data'/'demo_jobs'); self.root.mkdir(parents=True,exist_ok=True)
        self.timeout_s=timeout_s; self.target=target; self.lock=threading.RLock(); self.jobs={}; self.active=None; self.ctx=mp.get_context('spawn')
    def start(self,payload):
        with self.lock:
            if self.active and self.jobs.get(self.active,{}).get('state') in ('queued','running'): raise RuntimeError('이미 실행 중인 에피소드가 있습니다. 완료하거나 취소한 뒤 다시 실행하세요')
            jid=uuid.uuid4().hex[:12]; job_dir=self.root/jid; job_dir.mkdir(parents=True,exist_ok=False); q=self.ctx.Queue()
            proc=self.ctx.Process(target=self.target,args=(deepcopy(payload),q,str(job_dir)),daemon=True)
            job={'id':jid,'state':'queued','events':[],'frame_seq':0,'created':time.time(),'payload':deepcopy(payload),'process':proc,'queue':q,'dir':job_dir,'result':None,'error':None}
            self.jobs[jid]=job; self.active=jid; proc.start(); job['state']='running'; threading.Thread(target=self._monitor,args=(jid,),daemon=True).start(); return jid
    def _monitor(self,jid):
        job=self.jobs[jid]; proc,q=job['process'],job['queue']; deadline=time.monotonic()+self.timeout_s; terminal=False
        while not terminal:
            if time.monotonic()>=deadline and proc.is_alive():
                proc.terminate(); proc.join(3)
                with self.lock:
                    job['state']='error'; job['error']={'code':'TIMEOUT','message':f'{self.timeout_s}초 시간 초과'}; job['events'].append({'type':'error',**job['error'],'at':time.time()})
                break
            try: event=q.get(timeout=.1)
            except queue.Empty:
                if not proc.is_alive(): break
                continue
            with self.lock:
                job['events'].append(event)
                if len(job['events'])>1000: job['events']=job['events'][-1000:]
                if event['type']=='frame': job['frame_seq']=event['seq']
                elif event['type']=='complete': job['state']='complete'; job['result']=event['result']; terminal=True
                elif event['type']=='error': job['state']='error'; job['error']={'code':event.get('code'),'message':event.get('message')}; terminal=True
        proc.join(2)
        with self.lock:
            if job['state']=='running':
                job['state']='error'; job['error']={'code':'WORKER_EXIT','message':f'워커가 결과 없이 종료되었습니다 (exit {proc.exitcode})'}; job['events'].append({'type':'error',**job['error'],'at':time.time()})
            if self.active==jid: self.active=None
    def cancel(self,jid):
        with self.lock:
            job=self.jobs.get(jid)
            if not job: raise KeyError(jid)
            if job['state'] not in ('queued','running'): return False
            proc=job['process']
            if proc.is_alive(): proc.terminate(); proc.join(3)
            job['state']='cancelled'; job['events'].append({'type':'cancelled','at':time.time(),'message':'사용자가 실행을 취소했습니다'})
            if self.active==jid: self.active=None
            return True
    def public(self,jid,since=0):
        with self.lock:
            job=self.jobs.get(jid)
            if not job: raise KeyError(jid)
            events=job['events'][since:]
            return {'id':jid,'state':job['state'],'events':events,'next':since+len(events),'frame_seq':job['frame_seq'],'result':job['result'],'error':job['error'],'payload':job['payload']}

def create_app(*,manager=None,job_root=None,worker_target=worker_entry,timeout_s=TIMEOUT_S):
    app=Flask(__name__); app.config['JSON_AS_ASCII']=False; mgr=manager or JobManager(job_root,timeout_s,worker_target); app.extensions['m2a_jobs']=mgr
    variants=json.loads((Path(__file__).parents[1]/'plan'/'instructions_variants.json').read_text(encoding='utf-8')); examples=[v['text'] for v in variants]
    @app.get('/')
    def index():
        quick=[{'seed':s,'level':assignment(s,'dev')[0],'situation':assignment(s,'dev')[1]} for s in QUICK_SCENES]
        return render_template('index.html',condition=CONDITION,examples=examples,quick=quick,timeout_s=timeout_s)
    @app.get('/api/scene/<int:seed>')
    def api_scene(seed):
        try:
            seed,level,situation,_=scene_info(seed); return jsonify(ok=True,seed=seed,level=level,situation=situation)
        except ValueError as exc: return jsonify(ok=False,error=str(exc)),400
    @app.post('/api/parse')
    def api_parse():
        data=request.get_json(silent=True) or {}
        try: seed,level,situation,spec=scene_info(data.get('seed'))
        except ValueError as exc: return jsonify(ok=False,error=str(exc)),400
        text=data.get('instruction'); goal=deepcopy(spec['expected']['goal']) if not text else parse(text,product=spec['product'])
        if not text and goal.get('ok') is not False: goal['source_text']='지시 없음(장면 기본 목표)'
        view=goal_view(goal); return jsonify(seed=seed,level=level,situation=situation,**view),(200 if view['ok'] else 422)
    @app.post('/api/jobs')
    def api_start():
        data=request.get_json(silent=True) or {}
        try:
            seed,level,situation,spec=scene_info(data.get('seed')); config=data.get('config','B1'); perception=data.get('perception','O0'); skill=data.get('skill_version','R7')
            if config not in ('B1','B4','B0-script'): raise ValueError('지원하지 않는 config입니다')
            if perception not in ('O0','O3-knn'): raise ValueError('지원하지 않는 perception입니다')
            if skill not in ('R7','R9'): raise ValueError('지원하지 않는 skill version입니다')
            instr=(data.get('instruction') or '').strip()
            if instr:
                parsed=parse(instr,product=spec['product'])
                if parsed.get('ok') is False: return jsonify(ok=False,fail_code='LANG_MISPARSE',error=parsed['error'],parsed=parsed),422
            perturb=None
            if data.get('perturb_enabled'):
                kind=data.get('perturb_kind','teleport'); after=int(data.get('after_skill',1))
                if kind not in ('teleport','drop') or after<1: raise ValueError('교란은 teleport/drop 및 1 이상의 스킬 번호만 허용합니다')
                perturb={'kind':kind,'after_skill':after}
            payload={'seed':seed,'split':'dev','final_test':False,'level':level,'situation':situation,'config':config,'perception':perception,'skill_version':skill,'instruction':instr or None,'perturb':perturb}
            jid=mgr.start(payload); return jsonify(ok=True,job_id=jid,level=level,situation=situation),202
        except (ValueError,RuntimeError) as exc: return jsonify(ok=False,error=str(exc)),409 if isinstance(exc,RuntimeError) else 400
    @app.get('/api/jobs/<jid>')
    def api_job(jid):
        try: return jsonify(mgr.public(jid,max(0,int(request.args.get('since',0)))))
        except (KeyError,ValueError): return jsonify(ok=False,error='job을 찾을 수 없습니다'),404
    @app.post('/api/jobs/<jid>/cancel')
    def api_cancel(jid):
        try: return jsonify(ok=True,cancelled=mgr.cancel(jid))
        except KeyError: return jsonify(ok=False,error='job을 찾을 수 없습니다'),404
    @app.get('/api/jobs/<jid>/frame/<camera>.jpg')
    def api_frame(jid,camera):
        if camera not in ('front','head'): abort(404)
        try: job=mgr.jobs[jid]
        except KeyError: abort(404)
        path=job['dir']/'frames'/f'{camera}.jpg'
        if not path.exists(): abort(404)
        return send_file(path,mimetype='image/jpeg',max_age=0)
    return app

def main(argv=None):
    ap=argparse.ArgumentParser(description='M2A 발표용 로컬 웹 데모'); ap.add_argument('--host',default='127.0.0.1'); ap.add_argument('--port',type=int,default=5091); args=ap.parse_args(argv)
    create_app().run(host=args.host,port=args.port,threaded=True,use_reloader=False)
if __name__=='__main__': main()
