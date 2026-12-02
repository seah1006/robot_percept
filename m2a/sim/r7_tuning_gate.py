"""Check complete, paired R7 tuning results before opening the holdout."""
import argparse
from collections import Counter
import json

from m2a.common import M2A
from .skill_bench import PARTS

TARGETS = {0: 140, 3: 115}


def compare(before, after, clutter):
    def index(rows):
        counts = Counter(r['part_id'] for r in rows)
        keyed = {r['seed']: r for r in rows}
        if (len(rows) != 192 or len(keyed) != 192 or counts != {p: 32 for p in PARTS} or
                any(r['clutter'] != clutter or r.get('excluded') or r['stage'] == 'error' for r in rows)):
            raise ValueError('incomplete or invalid tuning shard')
        return keyed

    b, a = index(before), index(after)
    if b.keys() != a.keys() or any((a[k]['arm'], a[k]['spec']) != (b[k]['arm'], b[k]['spec']) for k in a):
        raise ValueError('mismatched scene, seed or arm')
    wins = Counter(r['part_id'] for r in after if r['ok'])
    old = Counter(r['part_id'] for r in before if r['ok'])
    return sum(wins.values()), {p: wins[p] - old[p] for p in PARTS}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('variant')
    ap.add_argument('--base-tag', help='complete bench tag without the bench_ prefix')
    ap.add_argument('--candidate-tag', help='complete bench tag without the bench_ prefix')
    args = ap.parse_args(argv)
    base_tag = args.base_tag or 'r7_base'
    candidate_tag = args.candidate_tag or f'r7_{args.variant}'
    raw = M2A / 'notes' / 'wsa_gate_raw'
    passed = True
    for clutter, target in TARGETS.items():
        before, after = ([json.loads(line) for line in (raw / f'bench_{tag}_{clutter}.jsonl').read_text(encoding='utf-8').splitlines()]
                         for tag in (base_tag, candidate_tag))
        success, deltas = compare(before, after, clutter)
        ok = success >= target and min(deltas.values()) >= -1
        print(f'clutter={clutter}: {success}/192 (target {target}); deltas {deltas}; passed={ok}')
        passed &= ok
    return 0 if passed else 1


if __name__ == '__main__':
    raise SystemExit(main())
