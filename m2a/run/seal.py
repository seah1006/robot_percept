"""Create and verify the one-time M2A sealed-test scene manifest."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import subprocess

from m2a.scene import generator

SPLIT_STARTS = {'dev': 10000, 'test': 90000}
SITUATIONS = ('standard', 'missing', 'pretray', 'stacked', 'reach')
PREREGISTERED = [
    {'config': 'B0-script', 'perception': 'O3-knn', 'excluded': False},
    {'config': 'B1', 'perception': 'O3-knn', 'excluded': False},
    {'config': 'B1c', 'perception': 'O3-knn', 'excluded': False},
    {'config': 'learned-policy', 'perception': 'O3-knn', 'excluded': True,
     'reason': 'd_eval2 15.3 G2: dev L0 paired 40 scenes ACT(30k) 15/40 vs IK 35/40, diff -0.50 '
               '[bootstrap95 -0.65,-0.35]; learned policy reported as dev result only (wsf_report 8라운드)'},
    {'config': 'B4', 'perception': 'O3-knn', 'excluded': False},
    {'config': 'B1', 'perception': 'O0', 'excluded': False},
]
GRASP_MODE = 'P-gate'
R = 3


def assignment(seed, split):
    """Return the preregistered mixed level and five-way situation assignment."""
    if split not in SPLIT_STARTS:
        raise ValueError(f'unsupported split: {split!r}')
    start, end = generator.SPLITS[split]
    if not start <= seed <= end:
        raise ValueError(f'seed {seed} does not belong to split {split!r}')
    offset = seed - start
    situation = SITUATIONS[offset % len(SITUATIONS)]
    level = 'L2' if offset % 6 == 0 or offset % 30 == 13 else 'L1'
    return level, situation


def canonical_bytes(data):
    return json.dumps(data, sort_keys=True, separators=(',', ':'), ensure_ascii=False,
                      allow_nan=False).encode('utf-8')


def canonical_sha256(data):
    return hashlib.sha256(canonical_bytes(data)).hexdigest()


def _git(*args):
    return subprocess.check_output(['git', *args], text=True).strip()


def _require_clean():
    status = _git('status', '--porcelain')
    if status:
        raise RuntimeError('sealed test requires a clean git tree')


def _generator_sha256():
    return hashlib.sha256(Path(generator.__file__).read_bytes()).hexdigest()


def _scene_entries():
    entries = []
    for seed in range(90000, 90100):
        level, situation = assignment(seed, 'test')
        spec = generator.generate(seed, level, situation, 'test', final_test=True)
        entries.append({'seed': seed, 'level': level, 'situation': situation,
                        'spec_sha256': canonical_sha256(spec)})
    return entries


def _overall(entries):
    ordered = ''.join(entry['spec_sha256'] for entry in entries)
    return hashlib.sha256(ordered.encode('ascii')).hexdigest()


def create(out_path):
    out_path = Path(out_path)
    if out_path.exists():
        raise FileExistsError(f'refusing to overwrite existing seal manifest: {out_path}')
    _require_clean()
    entries = _scene_entries()
    manifest = {
        'schema': 'm2a.test-seal.v1',
        'split': 'test',
        'scenes': entries,
        'overall_sha256': _overall(entries),
        'commit': _git('rev-parse', 'HEAD'),
        'preregistered': PREREGISTERED,
        'grasp_mode': GRASP_MODE,
        'R': R,
        'created_utc': datetime.now(timezone.utc).isoformat(),
        'generator_sha256': _generator_sha256(),
    }
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_bytes(canonical_bytes(manifest) + b'\n')
    return manifest


def _head_matches(recorded, head, manifest_path):
    if recorded == head:
        return True
    try:
        if _git('merge-base', recorded, head) != recorded:
            return False
        root = Path(_git('rev-parse', '--show-toplevel')).resolve()
        manifest_rel = manifest_path.resolve().relative_to(root).as_posix()
        changed = _git('diff', '--name-only', f'{recorded}..{head}').splitlines()
    except (OSError, ValueError, subprocess.CalledProcessError, AssertionError):
        return False
    allowed_prefix = 'm2a/notes/wse_seal_runs/'
    return bool(changed) and all(path == manifest_rel or path.startswith(allowed_prefix) for path in changed)


def verify(manifest_path):
    manifest_path = Path(manifest_path)
    _require_clean()
    try:
        manifest = json.loads(manifest_path.read_text(encoding='utf-8'))
    except (OSError, json.JSONDecodeError) as exc:
        raise RuntimeError(f'cannot read seal manifest: {manifest_path}') from exc
    commit = _git('rev-parse', 'HEAD')
    if not _head_matches(manifest.get('commit'), commit, manifest_path):
        raise RuntimeError(f'seal commit mismatch: manifest={manifest.get("commit")!r}, HEAD={commit!r}')
    if manifest.get('generator_sha256') != _generator_sha256():
        raise RuntimeError('seal generator module hash mismatch')
    entries = _scene_entries()
    recorded = manifest.get('scenes')
    if recorded != entries:
        raise RuntimeError('seal scene specification hash mismatch')
    overall = _overall(entries)
    if manifest.get('overall_sha256') != overall:
        raise RuntimeError('seal overall hash mismatch')
    if manifest.get('preregistered') != PREREGISTERED or manifest.get('grasp_mode') != GRASP_MODE or manifest.get('R') != R:
        raise RuntimeError('seal preregistration metadata mismatch')
    return manifest


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='command', required=True)
    create_parser = commands.add_parser('create')
    create_parser.add_argument('--out', type=Path, required=True)
    verify_parser = commands.add_parser('verify')
    verify_parser.add_argument('--manifest', type=Path, required=True)
    args = parser.parse_args(argv)
    if args.command == 'create':
        create(args.out)
    else:
        verify(args.manifest)


if __name__ == '__main__':
    main()
