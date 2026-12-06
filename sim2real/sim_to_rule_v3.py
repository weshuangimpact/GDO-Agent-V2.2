# Sim-to-Rule v3 (milestone 15, GDO_TASK_RULEPACK_V3.md): no simulation-failure command may lie inside a rule box.
#
# Stages (each cached under out/v3/, so a stage can be rerun alone):
#   fidelity   replay the exported commands of sweep runs with cmd_replay and compare with the BT-runner verdict
#   attribute  failure attribution of every failed task of the sweeps (train + validation, narrow + wide):
#                (a) single-command failure: substitute ONLY the attributed command into the nominal command list (every other
#                    command fixed at its nominal value) and replay -> still fails.  If the attributed command passes alone,
#                    every other command of the failed task is tried alone the same way (re-attribution).
#                (b) cross-command / sequence failure: every command of the failed task passes alone.  Sub-classes:
#                    (b1) same task: substituting all commands of the failed task together fails;
#                    (b2) sequence: the failed task's commands together pass; the failure needs other tasks' commands.
#   build      boxes = v2 envelope of the safe training commands (same margins) -> cut so that no (a) command (train and
#                validation) is inside; a cut puts the bound one safety margin inside the failure value (margins not reduced).
#   sample     every box: all corners of its non-constant controlled parameters + Latin hypercube interior points, replayed for
#                every nominal command the box covers (every object / task).  A failing point in a box shared by several
#                objects -> split that box by object; in a per-object box -> cut it like an (a) command.  Repeat until every
#                sampled point passes.
#   finalize   write rulepacks/rp-gdo-robot.v3.0.0.json + provenance + violation set; archive v2.
# Usage: python sim_to_rule_v3.py fidelity|attribute|build|sample|finalize|all
import copy, hashlib, itertools, json, math, os, random, sys, time
from multiprocessing import Pool

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import gdo_mujoco as gm
import gdo_bt_export as ge
import cmd_replay as cr
import sim_to_rule as s2

OUT = os.path.join(HERE, 'out', 'v3')
os.makedirs(OUT, exist_ok=True)
VERSION = '3.0.0'
WORKERS = int(os.environ.get('GDO_S2R_WORKERS', '3'))   # milestone 15: 6 workers ran the machine low on memory; default 3
BT_NAMES = ('bt_pass', 'bt_sequence')
EXEC_GRIPPER = ['gripper_width_m', 'gripper_force_limit_n']      # executed fields of a gripper_set


def load_runs():
    N = json.load(open(os.path.join(HERE, 'out', 's2r_v2_runs_narrow.json'), encoding='utf-8'))
    W = json.load(open(os.path.join(HERE, 'out', 's2r_v2_runs_wide.json'), encoding='utf-8'))
    sets = {}
    for tag, C in (('N', N), ('W', W)):
        for part in ('train', 'val'):
            for r in C[part]:
                r['name'] = f'{tag}:{r["name"]}'
                for c in r['commands']: c['cmd'] = ge.GROUP[c['phase']]
            sets[f'{tag}_{part}'] = C[part]
    return sets


_NOM = {}
def nominal(bt_name):
    if bt_name not in _NOM:
        bt = json.load(open(os.path.join(s2.DEMO, f'{bt_name}.json'), encoding='utf-8'))
        _NOM[bt_name] = ge.export_commands(bt, bt_name)['commands']
    return _NOM[bt_name]


def bt_of(run_name): return run_name.split(':', 1)[-1].split('#')[0]


def substitute(nom, subs):
    """subs: {(task, phase): command-like dict}; only controlled fields are copied (the command identity stays nominal)"""
    out = []
    for c in nom:
        s = subs.get((c['task'], c['phase']))
        if s is None: out.append(c); continue
        x = dict(c)
        for k in s2.CONTROLLED: x[k] = s[k]
        out.append(x)
    return out


def verdict_of(cmds):
    r = cr.replay(cmds, use_cache=True, early_exit=True)   # identical verdicts, ~2.3x faster (checked against the plain replay)
    return r['summary']['verdict'], [(t['target'], bool(t.get('placed')), [e['with'] for e in t['collisions']], t.get('grasp')) for t in r['tasks']]


def _job(args):
    key, cmds = args
    v, detail = verdict_of(cmds)
    return key, v, detail


def pool_map(jobs, label):
    """Run replays in parallel. Every result is appended to out/v3/ckpt_<label>.jsonl as it arrives, so a stopped run resumes
    where it left off (keys already in the checkpoint are not replayed again)."""
    ck = os.path.join(OUT, f'ckpt_{label}.jsonl')
    res = {}
    if os.path.exists(ck):
        for line in open(ck, encoding='utf-8'):
            try: k, v, d = json.loads(line)
            except ValueError: continue          # a line cut off by a stop
            res[tuple(k)] = (v, d)
    todo = [(k, c) for k, c in jobs if tuple(json.loads(json.dumps(list(k)))) not in res]
    if res: print(f'  {label}: resumed {len(jobs) - len(todo)}/{len(jobs)} from checkpoint', flush=True)
    t0 = time.time()
    if todo:
        with Pool(WORKERS) as p, open(ck, 'a', encoding='utf-8') as fo:
            for n, (key, v, d) in enumerate(p.imap_unordered(_job, iter(todo), chunksize=2), 1):
                kk = tuple(json.loads(json.dumps(list(key))))
                res[kk] = (v, d)
                fo.write(json.dumps([list(key), v, d], ensure_ascii=False) + chr(10)); fo.flush()
                if n % 100 == 0: print(f'  {label} {n}/{len(todo)}  {time.time() - t0:.0f}s', flush=True)
    return {k: res[tuple(json.loads(json.dumps(list(k))))] for k, _ in jobs}


# ---------------- stage: fidelity ----------------
def stage_fidelity(n=120):
    sets = load_runs()
    rng = random.Random(5)
    pool = sets['W_train'] + sets['N_train']
    pick = rng.sample(pool, n)
    jobs = [(r['name'], r['commands']) for r in pick]
    res = pool_map(jobs, 'fidelity')
    rows, agree, task_agree, tasks = [], 0, 0, 0
    for r in pick:
        v, d = res[r['name']]
        agree += v == r['verdict']
        fails = {f['task'] for f in r['fail_tasks']}
        for i, t in enumerate(d, 1):
            tasks += 1; task_agree += ((i in fails) == (not t[1] or bool(t[2])))
        if v != r['verdict']: rows.append({'run': r['name'], 'bt_runner': r['verdict'], 'replay': v, 'fail_tasks': r['fail_tasks'], 'replay_tasks': d})
    out = {'runs': n, 'verdict_agree': agree, 'task_outcome_agree': f'{task_agree}/{tasks}', 'disagree': rows,
           'pass_runs': sum(r['verdict'] == 'PASS' for r in pick)}
    json.dump(out, open(os.path.join(OUT, 'replay_fidelity.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print(json.dumps({k: out[k] for k in ('runs', 'pass_runs', 'verdict_agree', 'task_outcome_agree')}), len(rows), 'disagree')


# ---------------- stage: attribute ----------------
def same_controlled(a, b): return all(a.get(k) == b.get(k) for k in s2.CONTROLLED)


def failed_tasks(sets):
    out = []
    for part, runs in sets.items():
        for r in runs:
            if r['verdict'] == 'PASS': continue
            for f in r['fail_tasks']:
                ph = s2.PHASE_ATTR.get(f['phase'] or 'descend', 'descend')
                out.append({'set': part, 'run': r['name'], 'bt': bt_of(r['name']), 'task': f['task'], 'target': f['target'], 'attributed_phase': ph,
                            'cause': f['collisions'][:1] or f['reason'] or f'placement error {f["placement_error_m"]} m',
                            'cmds': [c for c in r['commands'] if c['task'] == f['task']]})
    return out


def stage_attribute(sets=None, out_name='attribution.json'):
    sets = sets or load_runs()
    F = failed_tasks(sets)
    print('failed tasks', len(F), {k: sum(f['set'] == k for f in F) for k in sets}, flush=True)
    jobs = []
    for i, f in enumerate(F):
        nom = nominal(f['bt'])
        for c in f['cmds']:
            n0 = next(x for x in nom if x['task'] == c['task'] and x['phase'] == c['phase'])
            if same_controlled(c, n0): continue
            jobs.append(((i, c['phase']), substitute(nom, {(c['task'], c['phase']): c})))
    print('single-command replays', len(jobs), flush=True)
    tag = '' if out_name == 'attribution.json' else '_' + out_name.replace('attribution_', '').replace('.json', '')   # own checkpoint per attribution set
    single = pool_map(jobs, 'single' + tag)
    jobs2 = []
    for i, f in enumerate(F):
        if not any(single.get((i, c['phase']), ('PASS',))[0] == 'FAIL' for c in f['cmds']):
            jobs2.append(((i, 'ALL'), substitute(nominal(f['bt']), {(c['task'], c['phase']): c for c in f['cmds']})))
    print('whole-task replays', len(jobs2), flush=True)
    whole = pool_map(jobs2, 'task' + tag)
    rows = []
    for i, f in enumerate(F):
        alone = [c['phase'] for c in f['cmds'] if single.get((i, c['phase']), ('PASS',))[0] == 'FAIL']
        if alone: cls = 'a'
        else: cls = 'b1' if whole[(i, 'ALL')][0] == 'FAIL' else 'b2'
        rows.append({k: f[k] for k in ('set', 'run', 'bt', 'task', 'target', 'attributed_phase', 'cause')} | {
            'class': cls, 'fails_alone': alone, 'attributed_fails_alone': f['attributed_phase'] in alone,
            'single_detail': {c['phase']: single[(i, c['phase'])][1] for c in f['cmds'] if (i, c['phase']) in single and single[(i, c['phase'])][0] == 'FAIL'},
            'whole_task': whole[(i, 'ALL')][0] if (i, 'ALL') in whole else None,
            'cmds': {c['phase']: {k: c[k] for k in s2.CONTROLLED} for c in f['cmds']}})
    json.dump({'method': ('single = substitute ONE command of the failed task into the nominal command list of the same BT (every other command '
                          'at its nominal value) and replay in MuJoCo (cmd_replay); a = at least one command fails alone; '
                          'b1 = no command fails alone but the commands of the failed task together fail; b2 = the commands of the failed task together pass '
                          '(the failure needs the perturbed commands of other tasks, i.e. sequence level)'),
               'rows': rows}, open(os.path.join(OUT, out_name), 'w', encoding='utf-8'), ensure_ascii=False, indent=1, default=s2._np)
    from collections import Counter
    print(Counter(r['class'] for r in rows), Counter((r['set'], r['class']) for r in rows))


# ---------------- stage: build + sample ----------------
SPLIT_V2 = {'move_grasp': ['target'], 'move_place': ['target'], 'move_retreat': ['target']}
KEY_ORDER = ['phase', 'target', 'yaw']
yaw_bucket = lambda c: int(round(c['rz_deg'] / 15.0) * 15)


def base_of(tool): return tool.split('__')[0] + ('__' + tool.split('__')[1] if tool.startswith('gripper_set__') else '')


def as_cmd(vals, phase, target, task):
    c = {k: vals[k] for k in s2.CONTROLLED}
    c.update(cmd=ge.GROUP[phase], phase=phase, target=target, task=task)
    return c


def inside(c, tool, bounds): return tool in bounds and not s2.check(s2.to_args(c), tool, bounds)


def cut_dims(tool, box):
    keys = EXEC_GRIPPER if tool.startswith('gripper_set') else s2.CONTROLLED
    return [k for k in keys if k in box and not box[k]['eq']]


def instances(split):
    """nominal commands of both demo BTs, by tool name (the contexts a box is verified in)"""
    out = {}
    for b in BT_NAMES:
        for c in nominal(b):
            out.setdefault(ge.tool_name(c, split), []).append((b, c))
    return out


def cut(tool, bounds, f, safe_t, nom_t, log):
    """shrink the box of `tool` so that failure command f is outside: one bound moves to one safety margin inside f's value.
    Choose the cut that keeps the most verified-safe training commands; keep every nominal command inside when possible."""
    box = bounds[tool]
    best = None
    for k in cut_dims(tool, box):
        v = f[k]; m = s2.MARGIN[k]
        for side, nb in (('max', round(v - m, 6)), ('min', round(v + m, 6))):
            trial = copy.deepcopy(box); trial[k][side] = nb
            if trial[k]['min'] > trial[k]['max']: continue
            tb = {tool: trial}
            keep = sum(inside(c, tool, tb) for c in safe_t)
            nom_ok = all(inside(c, tool, tb) for c in nom_t)
            score = (nom_ok, keep)
            if best is None or score > best[0]: best = (score, k, side, nb, trial)
    if best is None:
        log.append({'tool': tool, 'cut': None, 'note': 'no feasible cut', 'failure': {k: f[k] for k in s2.CONTROLLED}})
        return
    (nom_ok, keep), k, side, nb, trial = best
    log.append({'tool': tool, 'param': k, 'side': side, 'from': box[k][side], 'to': nb, 'failure_value': f[k], 'safe_kept': keep,
                'safe_before': sum(inside(c, tool, {tool: box}) for c in safe_t), 'nominal_kept': nom_ok})
    bounds[tool] = trial


def add_split(split, tool, key):
    b = base_of(tool)
    ks = set(split.get(b, [])) | {key}
    split[b] = [k for k in KEY_ORDER if k in ks]


def build(safe, known, split):
    """v2 envelope (same margins) -> split shared boxes that hold a known failure -> cut every known failure out"""
    split = copy.deepcopy(split)
    split_log = []
    while True:
        bounds = s2.distil(safe, split)
        inst = instances(split)
        ch = False
        for f in known:
            t = ge.tool_name(f, split)
            if inside(f, t, bounds) and len({c['target'] for _, c in inst.get(t, [])}) > 1:
                add_split(split, t, 'target'); split_log.append({'tool': t, 'split_by': 'target', 'reason': 'known failure command inside a box shared by several objects', 'failure_from': f.get('_src')}); ch = True
                break
        if not ch: break
    safe_by = {}
    for c in safe: safe_by.setdefault(ge.tool_name(c, split), []).append(c)
    cuts = []
    for f in known:
        t = ge.tool_name(f, split)
        if inside(f, t, bounds):
            cut(t, bounds, f, safe_by.get(t, []), [c for _, c in inst.get(t, [])], cuts)
            cuts[-1]['failure_from'] = f.get('_src')
    return bounds, split, cuts, split_log


def lhs(dims, box, n, rng):
    cols = {}
    for k in dims:
        lo, hi = box[k]['min'], box[k]['max']
        st = [(i + rng.random()) / n for i in range(n)]; rng.shuffle(st)
        cols[k] = [round(lo + s * (hi - lo), 6) for s in st]
    return [{k: cols[k][i] for k in dims} for i in range(n)]


def sample_points(tool, box, n_lhs, rng):
    dims = cut_dims(tool, box)
    corners = [dict(zip(dims, vals)) for vals in itertools.product(*[(box[k]['min'], box[k]['max']) for k in dims])]
    return dims, [('corner', p) for p in corners] + [('lhs', p) for p in lhs(dims, box, n_lhs, rng)]


def sample_jobs(tools, bounds, split, n_lhs, seed):
    rng = random.Random(seed)
    inst = instances(split)
    jobs, meta = [], {}
    for t in sorted(tools):
        dims, pts = sample_points(t, bounds[t], n_lhs, rng)
        for bname, c in inst.get(t, []):
            for j, (kind, p) in enumerate(pts):
                x = dict(c); x.update(p)
                key = (t, bname, c['task'], c['phase'], j)
                meta[key] = {'kind': kind, 'cmd': x}
                jobs.append((key, substitute(nominal(bname), {(c['task'], c['phase']): x})))
    return jobs, meta


def a_commands():
    A = json.load(open(os.path.join(OUT, 'attribution.json'), encoding='utf-8'))['rows']
    known = []
    for r in A:
        for ph in r['fails_alone']:
            c = as_cmd(r['cmds'][ph], ph, r['target'], r['task']); c['_src'] = f"{r['run']} task {r['task']} {ph} ({r['set']})"
            known.append(c)
    return A, known


def stage_boxes(n_lhs=32, max_rounds=int(os.environ.get("GDO_S2R_MAX_ROUNDS", "40"))):
    sets = load_runs()
    safe = [c for part in ('N_train', 'W_train') for r in sets[part] if r['verdict'] == 'PASS' for c in r['commands']]
    A, known = a_commands()
    print('safe training commands', len(safe), '| (a) commands (train + validation)', len(known), flush=True)
    split = copy.deepcopy(SPLIT_V2)
    verified = {}           # tool -> bounds verified by an all-PASS sampling round
    rounds = []
    for rd in range(1, max_rounds + 1):
        bounds, split2, cuts, split_log = build(safe, known, split)
        todo = [t for t in bounds if verified.get(t) != bounds[t]]
        fresh = not todo           # every box verified -> one more round with fresh points on ALL boxes (the reported final check)
        if fresh: todo = list(bounds)
        jobs, meta = sample_jobs(todo, bounds, split2, n_lhs, 1000 + rd)
        print(f'round {rd}: {len(bounds)} boxes, sampling {len(todo)} boxes, {len(jobs)} replays', flush=True)
        res = pool_map(jobs, f'r{rd}')
        fails = [(k, meta[k]) for k in res if res[k][0] == 'FAIL']
        per = {}
        for k in res: d = per.setdefault(k[0], [0, 0]); d[0] += 1; d[1] += res[k][0] == 'FAIL'
        new_split = copy.deepcopy(split2); split_events = []
        inst = instances(split2)
        for t in sorted({k[0] for k, _ in fails}):
            tg = {c['target'] for _, c in inst.get(t, [])}; phs = {c['phase'] for _, c in inst.get(t, [])}
            if len(tg) > 1: add_split(new_split, t, 'target'); split_events.append({'tool': t, 'split_by': 'target'})
            elif len(phs) > 1: add_split(new_split, t, 'phase'); split_events.append({'tool': t, 'split_by': 'phase'})
            elif len({yaw_bucket(c) for _, c in inst.get(t, [])}) > 1:   # one object, several nominal yaws: no axis-aligned box holds both nominals without the mixed corners
                add_split(new_split, t, 'yaw'); split_events.append({'tool': t, 'split_by': 'yaw'})
        for k, m in fails:
            c = dict(m['cmd']); c['_src'] = f'interior sample round {rd}: {k[0]} in {k[1]} task {k[2]} {k[3]} ({m["kind"]})'
            known.append(c)
        for t in todo:
            if per.get(t, [0, 0])[1] == 0: verified[t] = bounds[t]
        rounds.append({'round': rd, 'boxes': len(bounds), 'sampled_boxes': len(todo), 'replays': len(jobs), 'failed_points': len(fails),
                       'per_box': {t: {'points': v[0], 'failed': v[1]} for t, v in sorted(per.items())}, 'split_events': split_events,
                       'cuts_in_build': len(cuts), 'split': split2})
        print(f'  failed points {len(fails)} in {sorted({k[0] for k, _ in fails})}; split events {split_events}', flush=True)
        split = new_split
        rounds[-1]['fresh_check_all_boxes'] = fresh
        if fresh and not fails:
            final_res, final_meta = res, meta
            break
        json.dump({'rounds': rounds}, open(os.path.join(OUT, 'boxes_progress.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1, default=s2._np)
    else:
        final_res = final_meta = None
    bounds, split, cuts, split_log = build(safe, known, split)
    if final_res is None:      # did not converge within max_rounds: still report a fresh check
        jobs, final_meta = sample_jobs(list(bounds), bounds, split, n_lhs, 4242)
        final_res = pool_map(jobs, 'final')
    res, meta = final_res, final_meta
    final = {}
    for k in res:
        d = final.setdefault(k[0], {'points': 0, 'failed': 0, 'corners': 0, 'lhs': 0, 'contexts': set()})
        d['points'] += 1; d['failed'] += res[k][0] == 'FAIL'; d[meta[k]['kind'] + 's' if meta[k]['kind'] == 'corner' else 'lhs'] += 1
        d['contexts'].add(f'{k[1]} task {k[2]} {k[3]}')
    final_fail = [{'key': list(k), 'kind': meta[k]['kind'], 'detail': res[k][1], 'cmd': {kk: meta[k]['cmd'][kk] for kk in s2.CONTROLLED}} for k in res if res[k][0] == 'FAIL']
    for d in final.values(): d['contexts'] = sorted(d['contexts'])
    json.dump({'split': split, 'bounds': bounds, 'cuts': cuts, 'split_log': split_log, 'rounds': rounds, 'final_check': final,
               'final_check_failures': final_fail, 'known_failures': [{kk: v for kk, v in f.items()} for f in known],
               'n_lhs': n_lhs, 'converged': not final_fail},
              open(os.path.join(OUT, 'boxes.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1, default=s2._np)
    print('final check failures', len(final_fail), '| boxes', len(bounds), '| split', split)


# ---------------- stage: held-out test sweep (never used to build the boxes) ----------------
def stage_test(n=100, seed=99):
    cache = os.path.join(HERE, 'out', 's2r_v3_runs_test.json')
    if not os.path.exists(cache):
        bts = {k: json.load(open(os.path.join(s2.DEMO, f'{k}.json'), encoding='utf-8')) for k in BT_NAMES}
        t0 = time.time()
        print(f'held-out test sweep (wide ranges, seed {seed})...', flush=True)
        runs = s2.sweep(bts, n, seed, 't', workers=WORKERS)
        json.dump({'test': runs, 'wall_s': round(time.time() - t0, 1), 'seed': seed, 'ranges': s2.RANGES}, open(cache, 'w', encoding='utf-8'), ensure_ascii=False)
    T = json.load(open(cache, encoding='utf-8'))['test']
    for r in T:
        r['name'] = 'T:' + r['name'] if not r['name'].startswith('T:') else r['name']
        for c in r['commands']: c['cmd'] = ge.GROUP[c['phase']]
    stage_attribute({'T_test': T}, 'attribution_test.json')


# ---------------- stage: interior sampling of the v2 boxes (comparison only) ----------------
def stage_v2sample(n_lhs=32):
    arch = os.path.join(HERE, 'rulepacks_archive', 'rp-gdo-robot.v2.0.0.provenance.json')
    p = arch if os.path.exists(arch) else os.path.join(HERE, 'rulepack_meta', 'rp-gdo-robot.provenance.json')
    P = json.load(open(p, encoding='utf-8'))
    assert P['rulepack'].endswith('v2.0.0.json'), P['rulepack']
    bounds, split = P['bounds'], P['groups']['split_groups']
    jobs, meta = sample_jobs(list(bounds), bounds, split, n_lhs, 4242)
    print('v2 interior sampling', len(jobs), 'replays', flush=True)
    res = pool_map(jobs, 'v2')
    per = {}
    for k in res:
        d = per.setdefault(k[0], {'points': 0, 'failed': 0}); d['points'] += 1; d['failed'] += res[k][0] == 'FAIL'
    json.dump({'split': split, 'per_box': per, 'points': len(res), 'failed': sum(v['failed'] for v in per.values()),
               'failures': [{'key': list(k), 'kind': meta[k]['kind'], 'detail': res[k][1]} for k in res if res[k][0] == 'FAIL'][:200]},
              open(os.path.join(OUT, 'v2_interior_sampling.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1, default=s2._np)
    print({t: v for t, v in sorted(per.items())})


if __name__ == '__main__':
    st = sys.argv[1] if len(sys.argv) > 1 else 'all'
    {'fidelity': stage_fidelity, 'attribute': stage_attribute, 'boxes': stage_boxes, 'test': stage_test, 'v2sample': stage_v2sample}[st]()
