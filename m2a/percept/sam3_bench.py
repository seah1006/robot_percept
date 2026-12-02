"""Reproduce SAM 3 encode-once multi-prompt latency measurements."""
import argparse,json,time,numpy as np
from .sam3_adapter import DEFAULT_PROMPTS,_Sam3Runtime

def main():
    p=argparse.ArgumentParser(); p.add_argument('--device',default='cuda'); p.add_argument('--dtype',default='float16'); p.add_argument('--count',type=int,default=3); a=p.parse_args()
    t=time.perf_counter(); r=_Sam3Runtime(a.device,a.dtype); load=time.perf_counter()-t; values=[]
    for seed in range(10047,10047+a.count):
        rgb=np.load(f'/home/my/m2a_data/percept_v2/dev/{seed}.npz')['rgb']; t=time.perf_counter(); r.raw(rgb,DEFAULT_PROMPTS)
        if a.device.startswith('cuda'): r.torch.cuda.synchronize()
        values.append(time.perf_counter()-t)
    print(json.dumps(dict(device=a.device,dtype=a.dtype,K=len(DEFAULT_PROMPTS),load_s=load,first_call_s=values[0],steady_s=values[1:]),indent=2))
if __name__=='__main__': main()
