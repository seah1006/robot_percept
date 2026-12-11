"""녹화 전용 실행: 데모 워커를 서버 없이 돌려 고프레임·고해상도 프레임을 남긴다.

사용: python tools/m2a/record_demo.py OUT_DIR [--seed 10016] [--fps 30] [--size 1280x960]
dev seed만 허용(워커가 검사). 기본 웹 데모 동작은 바꾸지 않는다.
"""
import argparse, json, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from m2a.demo.worker import worker_entry
from m2a.demo.app import scene_info


class _Q:
    def __init__(self): self.events = []
    def put(self, e):
        self.events.append(e)
        if e['type'] in ('plan', 'skill_result', 'complete', 'error'):
            print(e['type'], {k: e[k] for k in e if k in ('plan_no', 'skill_no', 'ok', 'reason_code', 'code', 'message')}, flush=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('out'); ap.add_argument('--seed', type=int, default=10016)
    ap.add_argument('--instruction', default='1단계만'); ap.add_argument('--fps', type=float, default=30)
    ap.add_argument('--size', default='1280x960')
    ap.add_argument('--config', default='B1', choices=['B1', 'B4'])
    ap.add_argument('--perturb', default=None, help='kind:after_skill, 예 drop:2 (teleport|drop)')
    a = ap.parse_args()
    w, h = (int(v) for v in a.size.split('x'))
    seed, level, situation, _ = scene_info(a.seed)
    payload = {'seed': seed, 'level': level, 'situation': situation, 'config': a.config, 'perception': 'O0',
               'skill_version': 'R9', 'instruction': a.instruction, 'split': 'dev',
               'frame_interval_s': 1 / a.fps, 'record_size': [w, h]}
    if a.perturb:
        kind, after = a.perturb.split(':')
        if kind not in ('teleport', 'drop'): raise SystemExit('perturb kind는 teleport|drop')
        payload['perturb'] = {'kind': kind, 'after_skill': int(after)}
    q = _Q(); t0 = time.perf_counter()
    worker_entry(payload, q, Path(a.out))
    done = [e for e in q.events if e['type'] == 'complete']
    print(json.dumps({'elapsed_s': round(time.perf_counter() - t0, 1), 'frames': done[0]['result']['frame_seq'] if done else None,
                      'success': done[0]['result']['success'] if done else None,
                      'replans': done[0]['result']['replans'] if done else None, 'fail_code': done[0]['result']['fail_code'] if done else None,
                      'perturbation': done[0]['result']['perturbation'] if done else None}, ensure_ascii=False))
    return 0 if done else 1


if __name__ == '__main__':
    raise SystemExit(main())