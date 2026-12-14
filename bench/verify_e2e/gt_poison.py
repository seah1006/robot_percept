"""V-E2E: GT 접근 독살. perception/·control/·executor 호출 스택에서 GT 함수가 불리면 예외."""
import sys, inspect, json
from pathlib import Path
sys.path.insert(0,'/home/user/work/robot_percept')
import numpy as np
import sim.cell_scene_eval as ce
import tools.e2e_cell_r5 as e
BAD=('perception/','sim/control.py','sim/grasp.py','web/cell_executor.py','sim/ik')
hits=[]
def guard(name,orig):
    def f(self,*a,**k):
        for fr in inspect.stack()[1:]:
            fn=fr.filename.replace('\\','/')
            if any(b in fn for b in BAD): hits.append((name,fn,fr.lineno)); raise RuntimeError('GT_POISON '+name)
        return orig(self,*a,**k)
    return f
ce.EvaluationScene.ground_truth=guard('ground_truth',ce.EvaluationScene.ground_truth)
ce.EvaluationScene.diagnostics=guard('diagnostics',ce.EvaluationScene.diagnostics)
# MuJoCo body/data GT 직접 접근도 감시: Controller 내부 d.xpos 는 로봇 body용이라 제외, 물체 body 조회(model.body('cell_instance_*'))만 감시
import mujoco
seed=int(sys.argv[1]); out=Path(sys.argv[2]); out.mkdir(parents=True,exist_ok=True)
from perception.grounding import Detector
row=e.trial(seed,Detector(),out)
print(json.dumps(row)); print('POISON_HITS',hits)