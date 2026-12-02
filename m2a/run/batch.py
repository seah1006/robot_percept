"""Parallel dev-only evaluation. Example: python -m m2a.run.batch --start 10000 --end 10059."""
import argparse
from collections import Counter, defaultdict
import hashlib
import itertools
import json
import math
import multiprocessing as mp
import os
from pathlib import Path
import re
import subprocess
from datetime import datetime, timezone
from statistics import mean

from m2a.common import load_layout, load_steps
from .episode import CONFIGS, run_episode
from .retry import RETRY_LIMIT, RETRY_R
from . import seal

SITUATIONS = seal.SITUATIONS
STREAMS = ('episodes', 'plan', 'scene_graph', 'timing')
PERCEPTIONS = ('O0', 'fake-O3', 'O3-depth', 'O3-knn')
from .o3_config import CROP_SIZE, GALLERY, GALLERY_SHA256, GALLERY_VERSION, load_gallery
_ENV = _LAYOUT = _O3 = None
SEAL_RUNS_DIR = Path('m2a/notes/wse_seal_runs')
SKILL_VARIANT_ENV = 'M2A_SKILL_VARIANT'
DEV_SKILL_VARIANTS = ('hold_on_attach_d10_noP05', 'r9_bridge')


def _skill_runner_factory():
    variant = os.environ.get(SKILL_VARIANT_ENV)
    if not variant:
        return None
    if variant not in DEV_SKILL_VARIANTS:
        raise ValueError(f'unsupported {SKILL_VARIANT_ENV}: {variant}')
    from m2a.sim.skills import _HoldOnAttachD10NoP05Runner, _R9BridgeRunner
    return {'hold_on_attach_d10_noP05': _HoldOnAttachD10NoP05Runner,
            'r9_bridge': _R9BridgeRunner}[variant]


def _init(mode='O0'):
    global _ENV, _LAYOUT, _O3
    from m2a.sim.g1_manip_env import G1ManipEnv
    _LAYOUT = load_layout()
    _ENV = G1ManipEnv(_LAYOUT)
    if mode.startswith('O3'):
        from m2a.common import load_parts
        from m2a.percept.o3 import O3
        embedder = gallery = None
        if mode == 'O3-knn':  # DINOv2-S runs in its own CPU process (EGL render and model stay apart)
            from .embed_server import SubprocessEmbedder
            embedder = SubprocessEmbedder()
            gallery = load_gallery()
        _O3 = O3(layout=_LAYOUT, parts=load_parts(), embedder=embedder, gallery=gallery)


def _job(args):
    if len(args) == 11:
        seed, level, situation, config, R, perturb, grasp_mode, prune, mode, reobserve, assign = args
        split, final_test = 'dev', False
    else:
        seed, level, situation, config, R, perturb, grasp_mode, prune, mode, reobserve, assign, split, final_test = args
    perception = None
    if mode == 'fake-O3':
        from .perception import NoisyGTPerception
        perception = NoisyGTPerception(seed=seed)  # sigma_xy 4 mm, sigma_yaw 0.05 rad (임의 지정)
    elif mode.startswith('O3'):
        from .o3_perception import O3Perception
        capacity = Counter()
        if assign:
            for step in load_steps()['steps']:
                capacity.update(step['parts'])
        perception = O3Perception(o3=_O3, board_capacity=capacity, reobserve_missing=reobserve)
    return run_episode(seed, split, level, situation, config, R=R, perturb=perturb, prune_reach=prune, perception=perception,
                       grasp_mode=grasp_mode, env=_ENV, layout=_LAYOUT, final_test=final_test,
                       runner_factory=_skill_runner_factory())


def wilson(successes, total):
    if not total:
        return None
    p, z = successes / total, 1.959963984540054
    div = 1 + z*z/total
    center = (p + z*z/(2*total))/div
    half = z*math.sqrt(p*(1-p)/total + z*z/(4*total*total))/div
    return [max(0., center-half), min(1., center+half)]


def aggregate(rows):
    groups = defaultdict(list)
    for row in rows:
        groups[row['config'], row['situation']].append(row)
    out = []
    for (config, situation), items in sorted(groups.items()):
        n = len(items)
        count = lambda key: sum(bool(i['judge'][key]) for i in items)
        successes = count('success')
        out.append(dict(config=config, situation=situation, n=n, success=successes,
                        success_rate=successes/n, wilson_95=wilson(successes, n),
                        strict_success=count('strict_success'), strict_success_rate=count('strict_success')/n,
                        avg_progress=mean(i['judge']['avg_progress'] for i in items),
                        false_completion=count('false_completion'),
                        misid_episodes=sum(bool(i.get('percept', {}).get('misid')) for i in items),
                        misid_grasps=sum(i.get('percept', {}).get('misid', 0) for i in items),
                        raw_reason_codes=dict(Counter(i.get('raw_reason_code') for i in items if i.get('raw_reason_code'))),
                        fail_codes=dict(Counter(i['fail_code'] for i in items if i['fail_code'])),
                        mean_episode_ms=mean(i['episode_ms'] for i in items),
                        mean_replans=mean(i['replans'] for i in items)))
    return out


def _json(data):
    return json.dumps(data, ensure_ascii=False, allow_nan=False)


class RunLog:
    def __init__(self, root, config):
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=False)
        (self.root/'config.json').write_text(_json(config)+'\n', encoding='utf-8')
        for stream in STREAMS:
            (self.root/f'{stream}.jsonl').touch()
        self.rows = []
        self._save(complete=False)

    def _save(self, complete):
        tmp = self.root/'result.json.tmp'
        tmp.write_text(_json(dict(complete=complete, episodes=self.rows, aggregate=aggregate(self.rows)))+'\n',
                       encoding='utf-8')
        tmp.replace(self.root/'result.json')

    def append(self, result):
        for stream in STREAMS:
            with (self.root/f'{stream}.jsonl').open('a', encoding='utf-8') as f:
                for record in result['logs'][stream]:
                    f.write(_json(record)+'\n')
        self.rows.append({k: v for k, v in result.items() if k != 'logs'})
        self._save(complete=False)

    def finish(self):
        self._save(complete=True)


def _table(aggregates):
    print('구성 | 상황 | 성공 [Wilson 95% CI] | 엄격 | 진행 | 거짓 완료 | 실패 | 평균 ms')
    for row in aggregates:
        lo, hi = row['wilson_95']
        n = row['n']
        print(f"{row['config']} | {row['situation']} | {row['success']}/{n} [{lo:.1%}, {hi:.1%}]"
              f" | {row['strict_success']}/{n} | {row['avg_progress']:.3f} | {row['false_completion']}"
              f" | {row['fail_codes']} | {row['mean_episode_ms']:.0f}")


def _create_seal_markers(configs, perception, run_id, commit):
    SEAL_RUNS_DIR.mkdir(parents=True, exist_ok=True)
    paths = [SEAL_RUNS_DIR/f'{config}__{perception}.started' for config in configs]
    existing = next((path for path in paths if path.exists()), None)
    if existing is not None:
        raise FileExistsError(f'sealed test already started: {existing}')
    created = []
    payload = _json({'run_id': run_id, 'commit': commit,
                     'started_utc': datetime.now(timezone.utc).isoformat()}) + '\n'
    try:
        for path in paths:
            fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o644)
            created.append(path)
            with os.fdopen(fd, 'w', encoding='utf-8') as stream:
                stream.write(payload)
    except FileExistsError:
        for path in created:
            path.unlink(missing_ok=True)
        raise
    return paths


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--start', type=int, default=10000)
    p.add_argument('--end', type=int, default=10059, help='inclusive')
    p.add_argument('--configs', nargs='+', choices=CONFIGS + ('learned-policy',), default=['B0-script', 'B1', 'B4'])
    p.add_argument('--situations', nargs='+', choices=SITUATIONS, default=SITUATIONS)
    p.add_argument('--level', choices=('L0', 'L1', 'L2', 'mixed'), default='mixed')
    p.add_argument('--workers', type=int, choices=range(1, 7), default=6)
    p.add_argument('--R', type=int, default=3)
    p.add_argument('--retry-R', type=int, default=RETRY_R, help='B4r replan budget on L1/L2')
    p.add_argument('--grasp-mode', default='P-gate', choices=('P-gate', 'P-gate-strict', 'P-phys', 'P-oracle'))
    p.add_argument('--no-prune', action='store_true', help='B4 ablation: do not prune failed (arm, location) from reach')
    p.add_argument('--fake-o3', action='store_true', help='alias of --perception fake-O3')
    p.add_argument('--perception', choices=PERCEPTIONS, default='O0',
                   help='O0=GT perception; fake-O3=GT+noise (not real perception); O3-depth=real O3 depth+catalog (CPU); '
                        'O3-knn=real O3 + DINOv2-S kNN (separate CPU process)')
    p.add_argument('--no-reobserve-missing', action='store_true', help='O3 ablation: report from first observation')
    p.add_argument('--no-board-assignment', action='store_true', help='O3 ablation: use raw P01/P02 labels')
    p.add_argument('--skill-label', default='A4 중간판', help='label of the skill-layer version being measured (recorded only)')
    p.add_argument('--perturb', choices=('drop', 'teleport', 'alternate'))
    p.add_argument('--after-skill', type=int)
    p.add_argument('--runs-dir', type=Path, default=Path('runs'))
    p.add_argument('--run-id', default=datetime.now(timezone.utc).strftime('m2a-e-%Y%m%dT%H%M%S%fZ'))
    p.add_argument('--final-test', action='store_true', help='run the one-time sealed test set')
    p.add_argument('--seal', type=Path, help='sealed-test manifest')
    args = p.parse_args(argv)
    skill_variant = os.environ.get(SKILL_VARIANT_ENV)
    if skill_variant and skill_variant not in DEV_SKILL_VARIANTS:
        p.error(f'unsupported {SKILL_VARIANT_ENV}: {skill_variant}')
    if args.final_test and skill_variant:
        p.error(f'--final-test does not allow {SKILL_VARIANT_ENV}')
    if args.final_test:
        if (args.start, args.end) != (90000, 90099):
            p.error('final test requires the complete seed range 90000..90099')
        if args.seal is None:
            p.error('--final-test requires --seal')
    elif not 10000 <= args.start <= args.end <= 10199:
        p.error('dev seeds only: 10000 <= start <= end <= 10199')
    if not re.fullmatch(r'[A-Za-z0-9_-]+', args.run_id) or min(args.R, args.retry_R) < 0:
        p.error('invalid --run-id or --R')
    if args.after_skill is not None and (not args.perturb or args.after_skill < 1):
        p.error('--after-skill requires a disturbance and must be positive')
    if len(set(args.configs)) != len(args.configs) or len(set(args.situations)) != len(args.situations):
        p.error('duplicate configuration/situation')
    if args.fake_o3:
        args.perception = 'fake-O3'
    seal_manifest = None
    if args.final_test:
        registered = {(item['config'], item['perception']): item for item in seal.PREREGISTERED}
        for requested in ((config, args.perception) for config in args.configs):
            item = registered.get(requested)
            if item is None:
                p.error(f'not preregistered for sealed test: {requested[0]}/{requested[1]}')
            if item.get('excluded'):
                p.error(f'excluded from sealed test: {requested[0]}/{requested[1]}')
        if args.R != seal.R or args.grasp_mode != seal.GRASP_MODE:
            p.error(f'final test requires --R {seal.R} and --grasp-mode {seal.GRASP_MODE}')
        if args.level != 'mixed' or tuple(args.situations) != SITUATIONS:
            p.error('final test requires --level mixed and all five situations')
        if args.perturb or args.no_prune or args.no_reobserve_missing or args.no_board_assignment:
            p.error('final test does not allow perturbation or ablation flags')
        try:
            seal_manifest = seal.verify(args.seal)
        except (OSError, ValueError, RuntimeError) as exc:
            p.error(str(exc))
    split = 'test' if args.final_test else 'dev'
    jobs = []
    for seed, config in itertools.product(range(args.start, args.end+1), args.configs):
        offset = seed - seal.SPLIT_STARTS[split]
        mixed_level, assigned_situation = seal.assignment(seed, split)
        sit = assigned_situation if tuple(args.situations) == SITUATIONS else args.situations[offset % len(args.situations)]
        # 48 L1 + 12 L2 over the default 60 dev seeds (임의 지정).
        level = mixed_level if args.level == 'mixed' else args.level
        pert = None
        if args.perturb:
            kind = ('drop' if offset % 2 == 0 else 'teleport') if args.perturb == 'alternate' else args.perturb
            pert = {'kind': kind, 'after_skill': args.after_skill or (2 if kind == 'drop' else 1)}
        job = (seed, level, sit, config, args.retry_R if config == 'B4r' and level != 'L0' else args.R, pert,
               args.grasp_mode, not args.no_prune, args.perception,
               not args.no_reobserve_missing, not args.no_board_assignment)
        jobs.append(job + ((split, True) if args.final_test else ()))
    try:
        commit = subprocess.check_output(['git', 'rev-parse', 'HEAD'], text=True).strip()
    except (OSError, subprocess.CalledProcessError):
        commit = None
    layout_sha = hashlib.sha256(_json(load_layout()).encode('utf-8')).hexdigest()
    cli_config = vars(args).copy()
    if not args.final_test:
        cli_config.pop('final_test')
        cli_config.pop('seal')
    config = cli_config | {'runs_dir': str(args.runs_dir), 'observation': args.perception, 'split': split,
                           'commit': commit, 'layout_sha256': layout_sha, 'jobs': jobs, 'retry_per_object': RETRY_LIMIT,
                           'skill_variant': skill_variant,
                           'evaluation_label': 'DEBUG: P-oracle, 성능 아님' if args.grasp_mode == 'P-oracle'
                           else f"{'O0(GT 인식)' if args.perception == 'O0' else args.perception + '(시뮬 렌더 예측 인식(무질감))' if args.perception.startswith('O3') else args.perception}; "
                           + (f'P-gate(GT 보조 weld 파지 근사); 스킬 {args.skill_label}' if args.grasp_mode == 'P-gate' else args.grasp_mode)}
    if seal_manifest is not None:
        config['seal'] = str(args.seal)
        config['seal_manifest_sha256'] = hashlib.sha256(args.seal.read_bytes()).hexdigest()
        config['seal_overall_sha256'] = seal_manifest['overall_sha256']
    if args.perception == 'O3-knn':
        load_gallery()  # fail once in the parent; Pool would respawn failing initializers
        config['gallery'] = dict(path=GALLERY, version=GALLERY_VERSION, sha256=GALLERY_SHA256, crop_size=CROP_SIZE)
    if args.final_test:
        try:
            _create_seal_markers(args.configs, args.perception, args.run_id, commit)
        except FileExistsError as exc:
            p.error(str(exc))
    log = RunLog(args.runs_dir/args.run_id, config)
    print(log.root, flush=True)
    if args.grasp_mode == 'P-oracle':
        print('DEBUG: P-oracle, 성능 아님', flush=True)
    with mp.get_context('spawn').Pool(args.workers, initializer=_init, initargs=(args.perception,)) as pool:
        for result in pool.imap_unordered(_job, jobs):
            log.append(result)
    log.finish()
    _table(aggregate(log.rows))


if __name__ == '__main__':
    main()
