"""Presentation preflight: call the worker directly, without Flask."""
from __future__ import annotations

import argparse
import json
import time
from pathlib import Path
from tempfile import mkdtemp

from m2a.run.seal import assignment
from .presentation import DEFAULT_CONFIG, DEFAULT_INSTRUCTION, DEFAULT_PERCEPTION, DEFAULT_SEED, DEFAULT_SKILL
from .worker import DEV_MAX, DEV_MIN, worker_entry

FIRST_LIMIT_S = 10  # 임의 지정
TOTAL_LIMIT_S = 60  # 임의 지정


class Timings:
    def __init__(self):
        self.started = time.perf_counter()
        self.first = self.terminal = None
        self.frames = 0

    def put(self, event):
        if event['type'] == 'frame':
            if self.first is None:
                self.first = time.perf_counter() - self.started
            self.frames = event['seq']
        if event['type'] in ('complete', 'error'):
            self.terminal = event


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--seed', type=int, default=DEFAULT_SEED)
    args = parser.parse_args(argv)
    if not DEV_MIN <= args.seed <= DEV_MAX:
        parser.error(f'dev seed {DEV_MIN}~{DEV_MAX}만 허용합니다')
    level, situation = assignment(args.seed, 'dev')
    root = Path.home() / 'm2a_data' / 'demo_checks'
    root.mkdir(parents=True, exist_ok=True)
    job = Path(mkdtemp(prefix=f'{args.seed}_', dir=root))
    payload = dict(seed=args.seed, split='dev', final_test=False, level=level, situation=situation,
                   config=DEFAULT_CONFIG, perception=DEFAULT_PERCEPTION, skill_version=DEFAULT_SKILL,
                   instruction=DEFAULT_INSTRUCTION)
    timings = Timings()
    worker_entry(payload, timings, job)
    elapsed = time.perf_counter() - timings.started
    terminal = timings.terminal or {}
    result = terminal.get('result', {})
    success = result.get('success', False)
    passed = success and timings.first is not None and timings.first <= FIRST_LIMIT_S and elapsed <= TOTAL_LIMIT_S
    print(json.dumps(dict(seed=args.seed, first_frame_s=None if timings.first is None else round(timings.first, 3),
                          elapsed_s=round(elapsed, 3), success=success, strict=result.get('strict'),
                          frame_seq=timings.frames, jpeg_count=len(list((job / 'frames' / 'seq').glob('*.jpg'))),
                          fail_code=result.get('fail_code') or terminal.get('code'),
                          message=terminal.get('message'), passed=passed, job_dir=str(job)), ensure_ascii=False))
    return 0 if passed else 1


if __name__ == '__main__':
    raise SystemExit(main())
