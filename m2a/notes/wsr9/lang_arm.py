"""R9 W3/W4 dev experiments (no test seeds): language changes the plan/outcome, and arm assignment.

  python -m m2a.notes.wsr9.lang_arm symbolic OUT.json      # parse accuracy + plan/verify per instruction, language-ablation
  python -m m2a.notes.wsr9.lang_arm exec-lang OUT.json     # B1/O0 execution: same scenes, different instructions
  python -m m2a.notes.wsr9.lang_arm exec-arm OUT.json      # B1/O0 execution: arm_mode auto / left / right
All runs: P-gate (GT 보조 weld 파지 근사), O0 (GT 인식), dev split only.
"""
import json, sys, multiprocessing as mp
from collections import Counter, defaultdict
from pathlib import Path
from m2a.common import M2A, load_layout
from m2a.run.seal import assignment

VARIANTS = json.loads((M2A / 'plan' / 'instructions_variants.json').read_text(encoding='utf-8'))
EXEC_INSTR = ['2단계만', '다월은 빼고', '오른손만 써', '왼손만 써', '왼쪽 트레이 쓰지 마', '긴 판재부터']  # 6 templates (임의 지정)
DEV = range(10000, 10200)


def _strip(g):
    return {k: v for k, v in (g or {}).items() if k != 'source_text'}


def symbolic_eval(out, n_scenes=100):
    from m2a.scene.generator import generate
    from m2a.scene.symbolic import symbolic
    from m2a.plan import parser_ko, planner, verifier
    layout = load_layout()
    parse = [dict(id=v['id'], text=v['text'], ok=_strip(parser_ko.parse(v['text'])) == _strip(v['expected_goal'])) for v in VARIANTS]
    rows = []
    for seed in list(DEV)[:n_scenes]:
        level, sit = assignment(seed, 'dev')
        spec = generate(seed, level, sit, 'dev', layout=layout)
        st = symbolic(spec, layout)
        dgoal = spec['expected']['goal']
        dplan = planner.plan(st, dgoal, layout)
        for v in VARIANTS:
            g = parser_ko.parse(v['text'], product=spec['product'])
            p = planner.plan(st, g, layout)
            p_ok = bool(p['ok'] and verifier.verify(st, g, p, layout)['ok'])
            abl = bool(dplan['ok'] and verifier.verify(st, g, dplan, layout)['ok'])  # language removed: default plan judged by the instruction
            rows.append(dict(seed=seed, level=level, situation=sit, id=v['id'], text=v['text'], plan_ok=p_ok,
                             plan_reason=None if p['ok'] else p.get('reason'), default_plan_satisfies=abl,
                             plan_differs=bool(p['ok'] and dplan['ok'] and p['actions'] != dplan['actions'])))
    by = defaultdict(list)
    for r in rows: by[r['id']].append(r)
    table = []
    for v in VARIANTS:
        rs = by[v['id']]; n = len(rs)
        table.append(dict(id=v['id'], text=v['text'], parse_ok=next(p['ok'] for p in parse if p['id'] == v['id']),
                          plan_ok=sum(r['plan_ok'] for r in rs), n=n,
                          default_plan_satisfies=sum(r['default_plan_satisfies'] for r in rs),
                          plan_differs=sum(r['plan_differs'] for r in rs),
                          infeasible_reasons=dict(Counter(r['plan_reason'] for r in rs if not r['plan_ok']))))
    summary = dict(parse_ok=f"{sum(p['ok'] for p in parse)}/{len(parse)}", scenes=n_scenes,
                   plan_ok=f"{sum(r['plan_ok'] for r in rows)}/{len(rows)}",
                   default_plan_satisfies=f"{sum(r['default_plan_satisfies'] for r in rows)}/{len(rows)}",
                   plan_differs=f"{sum(r['plan_differs'] for r in rows)}/{len(rows)}")
    Path(out).write_text(json.dumps(dict(summary=summary, table=table, rows=rows), ensure_ascii=False, indent=1))
    print(json.dumps(summary, ensure_ascii=False))
    for t in table:
        print(f"{t['id']} {t['text']:<28} parse={'O' if t['parse_ok'] else 'X'} plan {t['plan_ok']}/{t['n']} "
              f"no-lang-satisfies {t['default_plan_satisfies']}/{t['n']} differs {t['plan_differs']}/{t['n']}")


_ENV = _LAYOUT = None


def _init():
    global _ENV, _LAYOUT
    from m2a.sim.g1_manip_env import G1ManipEnv
    _LAYOUT = load_layout(); _ENV = G1ManipEnv(_LAYOUT)


def _job(a):
    from m2a.run.episode import run_episode
    seed, level, sit, instr, arm = a
    r = run_episode(seed, 'dev', level, sit, 'B1', instr=instr, arm_mode=arm, grasp_mode='P-gate', env=_ENV, layout=_LAYOUT)
    j = r['judge']
    return dict(seed=seed, level=level, situation=sit, instr=instr, arm_mode=arm, success=bool(j['success']),
                progress=float(j.get('avg_progress', 0)), fail=r['fail_code'], termination=r.get('termination'),
                actual={t: v.get('actual') for t, v in (j.get('per_tray') or {}).items()},
                events=len(r['events']), replans=r.get('replans'), episode_ms=r['episode_ms'])


def _run(jobs, workers=4):
    with mp.get_context('spawn').Pool(workers, initializer=_init) as pool:
        return pool.map(_job, jobs, chunksize=1)


def _agg(rows, key):
    out = {}
    for k in dict.fromkeys(r[key] for r in rows):
        rs = [r for r in rows if r[key] == k]
        out[str(k)] = dict(n=len(rs), success=sum(r['success'] for r in rs), progress=round(sum(r['progress'] for r in rs) / len(rs), 3),
                           fails=dict(Counter(r['fail'] for r in rs if not r['success'])))
    return out


def exec_lang(out, n=20):
    seeds = [s for s in DEV if assignment(s, 'dev') == ('L1', 'standard')][:n]
    jobs = [(s, 'L1', 'standard', instr, 'auto') for s in seeds for instr in [None] + EXEC_INSTR]
    rows = _run(jobs)
    # does the executed final tray state change with the instruction? (same scene, vs no instruction)
    base = {r['seed']: r['actual'] for r in rows if r['instr'] is None}
    for r in rows:
        r['final_differs_from_no_instr'] = r['instr'] is not None and r['actual'] != base[r['seed']]
    agg = _agg(rows, 'instr')
    for k, v in agg.items():
        v['final_differs'] = sum(r['final_differs_from_no_instr'] for r in rows if str(r['instr']) == k)
    Path(out).write_text(json.dumps(dict(seeds=seeds, by_instruction=agg, rows=rows), ensure_ascii=False, indent=1))
    for k, v in agg.items():
        print(f"{k:<14} success {v['success']}/{v['n']} progress {v['progress']} final_differs {v['final_differs']} fails {v['fails']}")


def exec_arm(out, start=10000, end=10059):
    jobs = [(s, *assignment(s, 'dev'), None, arm) for s in range(start, end + 1) for arm in ('auto', 'left', 'right')]
    rows = _run(jobs)
    agg = _agg(rows, 'arm_mode')
    # paired: scenes where auto succeeds but a one-arm mode fails, and vice versa
    by = defaultdict(dict)
    for r in rows: by[r['seed']][r['arm_mode']] = r
    for m in ('left', 'right'):
        agg[m]['paired_only_auto'] = sum(1 for s in by if by[s]['auto']['success'] and not by[s][m]['success'])
        agg[m]['paired_only_one_arm'] = sum(1 for s in by if by[s][m]['success'] and not by[s]['auto']['success'])
        agg[m]['progress_diff_vs_auto'] = round(sum(by[s][m]['progress'] - by[s]['auto']['progress'] for s in by) / len(by), 3)
        agg[m]['plan_infeasible'] = sum(1 for s in by if (by[s][m]['termination'] or '').startswith(('unreachable', 'unlocated')))
    Path(out).write_text(json.dumps(dict(range=[start, end], by_arm=agg, rows=rows), ensure_ascii=False, indent=1))
    for k, v in agg.items():
        print(k, json.dumps(v, ensure_ascii=False))


if __name__ == '__main__':
    mode, out = sys.argv[1], sys.argv[2]
    dict(symbolic=symbolic_eval, **{'exec-lang': exec_lang, 'exec-arm': exec_arm})[mode](out)
