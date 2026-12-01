import json
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
import numpy as np
import torch
from m2a.percept.models import DinoSmall
from m2a.percept.eval import gallery
from argparse import Namespace
assert torch.cuda.is_available()
embed=DinoSmall('cuda',112)
z=embed([np.zeros((112,112,3),dtype=np.uint8)])
assert z.shape==(1,384) and np.isfinite(z).all()
# Exercise the actual gallery builder, isolated smoke output, train seed0 only.
root=Path.home()/'m2a_data/percept_v2'
source=root/'train/0.npz'
result=dict(cuda=True,gpu=torch.cuda.get_device_name(0),embedding_shape=list(z.shape))
if source.exists():
    ids,emb=gallery(Namespace(gallery=Path.home()/'m2a_data/f5/gallery_smoke.npz',root=root,train_root=None,train_count=1),embed)
    assert len(ids)>0 and len(ids)==len(emb)
    result['gallery_crops']=len(ids)
else:
    smoke=Path.home()/'m2a_data/f5/gallery_smoke_input'
    (smoke/'train').mkdir(parents=True,exist_ok=True)
    np.savez(smoke/'train/0.npz',rgb=np.zeros((112,112,3),np.uint8),part_ids=np.array(['P03']),masks=np.ones((1,112,112),bool))
    ids,emb=gallery(Namespace(gallery=Path.home()/'m2a_data/f5/gallery_smoke.npz',root=smoke,train_root=None,train_count=1),embed)
    assert len(ids)==1 and emb.shape==(1,384)
    result['gallery_crops']=len(ids)
    result['input']='synthetic smoke only, not production train gallery'
(Path.home()/'m2a_data/f5/gallery_smoke_result.json').write_text(json.dumps(result,indent=2))
print(json.dumps(result),flush=True)