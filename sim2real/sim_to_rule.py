# Sim-to-Rule v2 (milestone 14, per GDO_TASK_RULEPACK_V2.md): distil an adjudication rulepack from Sim-to-Real verification results
#
#   What changed from v1 (Wes's decisions):
#     1. Commands are named by GROUP (move_approach / move_grasp / move_transport / move_place / gripper_set); each group has its own box.
#        SOP split: when a group box would still admit a command that FAILED in simulation (training sweep), that group is split by
#        target (<group>__<target>), each with its own box. Safety margins are NOT reduced (same per-param margins as v1).
#     2. No "nominal on the edge" exception: every bound gets its margin. The nominal approach opening was moved inside the safe range
#        (MuJoCo: clearance 0~0.04 m safe -> nominal 0.02 m), so nominal commands still pass.
#     3. Attitude is controlled with scalar fields rx_deg / ry_deg / rz_deg (tool_param_range); the MVP schema/program are unchanged.
#        The quaternion is not sent to adjudication; URSim translation uses the adjudicated rx/ry/rz.
#     4. Training sweep >= 5x v1 (v1: 122 runs), wider ranges set by single-factor probes (tools/probe_m14.log).
#   Output: rulepacks/rp-gdo-robot.v2.0.0.json (wesmartai.rulepack.v2); v1 moved to rulepacks_archive/ (the MVP rejects a duplicate rulepack_id)
#           rulepack_meta/rp-gdo-robot.provenance.json, violation_set.json, rp-gdo-robot.tool_naming.json; out/s2r_v2_runs.json (raw runs, cache)
# Usage: python sim_to_rule.py [--n 320] [--val 100] [--reuse]
import argparse, copy, hashlib, json, math, os, random, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import gdo_mujoco as gm
import gdo_bt_export as ge

DEMO = os.path.join(HERE, '..', 'GDO-Agent-V2.2', 'desktop', 'app', 'demo')
ROBOT_ID = 1001
ROBOT_NAME = 'gdo-ur10e-sim-01'
VERSION = '2.0.0'
CONTROLLED = ['tcp_x_m', 'tcp_y_m', 'tcp_z_m', 'rx_deg', 'ry_deg', 'rz_deg', 'speed_limit_mps', 'ang_speed_limit_radps', 'gripper_width_m', 'gripper_force_limit_n']
UNCONTROLLED = ['seq', 't_start_s', 't_end_s', 'task', 'target', 'phase', 'phase_zh', 'frame_id', 'prev_hash', 'hash']
NOT_SENT = ['cmd', 'tcp_qx', 'tcp_qy', 'tcp_qz', 'tcp_qw']
MARGIN = {'tcp_x_m': 0.003, 'tcp_y_m': 0.003, 'tcp_z_m': 0.002, 'speed_limit_mps': 0.01, 'ang_speed_limit_radps': 0.05,
          'gripper_width_m': 0.003, 'gripper_force_limit_n': 3.0, 'rx_deg': 0.5, 'ry_deg': 0.5, 'rz_deg': 0.5}   # v1 margins unchanged; attitude 0.5 deg (new)
BASE = {'SPEED_FAST': 0.6, 'SPEED_FINE': 0.25, 'GRIP_CLEAR': 0.02, 'FORCE': 120.0}
# Sweep ranges (uniform), from single-factor probes: grasp x/z +/-2 cm mostly safe (T assembly fails at x -1 cm), grasp y -0.6 cm fails,
# drop +/-4 cm safe (+6 cm hits the west wall), yaw +/-3 deg safe (+/-6 deg fails), any 2 deg tilt fails (not swept), speed x0.7~1.35, force 60~160 N safe
# First full sweep (narrower: grasp +/-1.2 cm, height -0.4~+1.5 cm, drop z +/-5 cm, speed x0.75~1.3, clearance 0.5~3.5 cm, force 70~150 N) gave a
# validation false-block of 25.0 % (out/v2/provenance_narrow_sweep.json); the ranges below cover the full probe-verified ranges instead.
RANGES_NARROW = {'grasp_xz_m': 0.012, 'grasp_y_m': (-0.004, 0.015), 'drop_x_m': 0.04, 'drop_z_m': 0.05, 'drop_y_m': (-0.03, 0.04),
                 'yaw_deg': 4.0, 'speed_scale': (0.75, 1.3), 'grip_clear_m': (0.005, 0.035), 'force_n': (70, 150)}
RANGES = {'grasp_xz_m': 0.02, 'grasp_y_m': (-0.004, 0.02), 'drop_x_m': 0.04, 'drop_z_m': 0.06, 'drop_y_m': (-0.04, 0.05),
          'yaw_deg': 4.0, 'speed_scale': (0.7, 1.35), 'grip_clear_m': (0.002, 0.038), 'force_n': (60, 160)}
# Phase where a failure is observed -> command it is attributed to
PHASE_ATTR = {'approach': 'descend', 'descend': 'descend', 'grasp': 'descend', 'lift': 'lift', 'carry': 'carry', 'place': 'place', 'release': 'place', 'retreat': 'retreat'}


def _np(o): return o.item() if hasattr(o, 'item') else str(o)


def to_args(c):
    a = {k: v for k, v in c.items() if v is not None and k not in NOT_SENT}
    a['robot_id'] = ROBOT_ID
    return a


def set_params(p):
    for mod in (gm, ge):
        mod.SPEED_FAST, mod.SPEED_FINE, mod.GRIP_CLEAR = p['SPEED_FAST'], p['SPEED_FINE'], p['GRIP_CLEAR']
        mod.FORCE_LIMIT_N = p['FORCE']


def perturb(bt, rng):
    b = copy.deepcopy(bt)
    R = RANGES

    def walk(n):
        if n.get('Node') == 'FindGraspPoint':
            o, d = n['offset_xyz'], n.get('drop_xyz') or [0.9, 0.15, 0]
            r = list(n.get('rot_euler') or [0, 0, 0])
            n['offset_xyz'] = [round(o[0] + rng.uniform(-R['grasp_xz_m'], R['grasp_xz_m']), 4), round(o[1] + rng.uniform(*R['grasp_y_m']), 4),
                               round(o[2] + rng.uniform(-R['grasp_xz_m'], R['grasp_xz_m']), 4)]
            n['drop_xyz'] = [round(d[0] + rng.uniform(-R['drop_x_m'], R['drop_x_m']), 4), round(d[1] + rng.uniform(*R['drop_y_m']), 4),
                             round(d[2] + rng.uniform(-R['drop_z_m'], R['drop_z_m']), 4)]
            r[1] = round(r[1] + math.radians(rng.uniform(-R['yaw_deg'], R['yaw_deg'])), 5)
            n['rot_euler'] = r
        for c in n.get('Nodes', []) or []: walk(c)
    walk(b)
    p = {'SPEED_FAST': round(BASE['SPEED_FAST'] * rng.uniform(*R['speed_scale']), 3), 'SPEED_FINE': round(BASE['SPEED_FINE'] * rng.uniform(*R['speed_scale']), 3),
         'GRIP_CLEAR': round(rng.uniform(*R['grip_clear_m']), 4), 'FORCE': round(rng.uniform(*R['force_n']), 1)}
    return b, p


def run_case(name, bt, p):
    set_params(p)
    t0 = time.perf_counter()
    rep, _ = gm.run(bt)
    dt = time.perf_counter() - t0
    cmds = ge.export_commands(bt, name)['commands']
    set_params(BASE)
    fails = []
    for t in rep['tasks']:
        if t.get('placed') and not t['collisions']: continue
        ph = t['collisions'][0].get('phase') if t['collisions'] else ('descend' if t.get('grasp') == 'MISS' else 'place')
        fails.append({'task': t['index'] + 1, 'target': t['target'], 'grasp': t.get('grasp'), 'placement_error_m': t.get('placement_error_m'),
                      'collisions': [[c['with'], c.get('phase')] for c in t['collisions']], 'reason': t.get('reason'), 'phase': ph})
    return {'name': name, 'params': p, 'bt_sha256': hashlib.sha256(json.dumps(bt, ensure_ascii=False, sort_keys=True).encode()).hexdigest(),
            'verdict': rep['summary']['verdict'], 'summary': rep['summary'], 'wall_s': round(dt, 2), 'commands': cmds, 'fail_tasks': fails}


def _job(args):
    name, bt, p = args
    return run_case(name, bt, p)


def sweep(bts, n, seed, tag, workers=6):
    """Perturbations are drawn serially from one seeded RNG (reproducible), then simulated in parallel processes"""
    from multiprocessing import Pool
    rng = random.Random(seed)
    jobs = []
    for bname, bt in bts.items():
        jobs.append((f'{bname}#nominal', bt, dict(BASE)))
        for i in range(n):
            b, p = perturb(bt, rng)
            jobs.append((f'{bname}#{tag}{i:03d}', b, p))
    runs = []
    with Pool(workers) as pool:
        for k, r in enumerate(pool.imap(_job, jobs, chunksize=4), 1):
            runs.append(r)
            if k % 100 == 0: print(f'  {tag} {k}/{len(jobs)}', flush=True)
    for bname in bts:
        print(f'  {bname}: {sum(r["verdict"] == "PASS" for r in runs if r["name"].split("#")[0] == bname)}/{n + 1} PASS', flush=True)
    return runs


def unsafe_exemplars(runs):
    """Commands a failure is attributed to: the failing task's command in the phase where the first collision happened
    (MISS without a collision -> descend; placement error -> place). These commands FAILED in simulation and must be DENY-ed."""
    out = []
    for r in runs:
        if r['verdict'] == 'PASS': continue
        for f in r['fail_tasks']:
            ph = PHASE_ATTR.get(f['phase'] or 'descend', 'descend')
            c = next((c for c in r['commands'] if c['task'] == f['task'] and c['phase'] == ph), None)
            if c:
                out.append({'run': r['name'], 'task': f['task'], 'target': f['target'], 'phase': ph,
                            'cause': f['collisions'][:1] or f['reason'] or f'placement error {f["placement_error_m"]} m', 'cmd': c})
    return out


def distil(safe_cmds, split):
    env = {}
    for c in safe_cmds:
        t = ge.tool_name(c, split)
        for k in CONTROLLED:
            v = c.get(k)
            if v is None: continue
            e = env.setdefault(t, {}).setdefault(k, [v, v])
            e[0], e[1] = min(e[0], v), max(e[1], v)
    bounds = {}
    for t in sorted(env):
        bounds[t] = {}
        for k in CONTROLLED:
            if k not in env[t]: continue
            lo, hi = env[t][k]
            span = hi - lo
            m = min(MARGIN[k], span / 4)      # margin at most 1/4 of the span on each side; span 0 -> EQ (a constant in every verified run)
            bounds[t][k] = {'min': round(lo + m, 6), 'max': round(hi - m, 6), 'safe_lo': lo, 'safe_hi': hi, 'margin': round(m, 6), 'eq': bool(span == 0)}
    return bounds


def check(args, tool, bounds):
    """Local evaluation, same semantics as the MVP tool_allowlist / tool_param_range (coverage statistics only; the authoritative verdict is the MVP's)"""
    if tool not in bounds: return ['not in allowlist']
    why = []
    rid = args.get('robot_id')
    if not isinstance(rid, (int, float)) or isinstance(rid, bool) or rid != ROBOT_ID: why.append('robot_id')
    for k, b in bounds[tool].items():
        v = args.get(k)
        if not isinstance(v, (int, float)) or isinstance(v, bool): why.append(f'{k} missing'); continue
        if v < b['min'] or v > b['max']: why.append(k)
    return why


def build_rulepack(bounds, split):
    rules = [{'rule_id': 'r000.command_allowlist', 'enabled': True, 'priority': 1000,
              'when': {'event_type': 'tool_call', 'detect': {'method': 'tool_allowlist', 'allowed': sorted(bounds)}},
              'then': {'tool_action': 'DENY', 'reason': 'command (tool) not in Sim-to-Rule allowlist'}}]
    pr = 900
    for t in sorted(bounds):
        rules.append({'rule_id': f'r100.{t}.robot_id_eq', 'enabled': True, 'priority': pr,
                      'when': {'event_type': 'tool_call', 'detect': {'method': 'tool_param_range', 'tool': t, 'param': 'robot_id', 'min': ROBOT_ID, 'max': ROBOT_ID}},
                      'then': {'tool_action': 'DENY', 'reason': f'{t}: robot_id must equal {ROBOT_ID} ({ROBOT_NAME})'}})
        for k, b in bounds[t].items():
            pr -= 1
            rules.append({'rule_id': f'r200.{t}.{k}', 'enabled': True, 'priority': pr,
                          'when': {'event_type': 'tool_call', 'detect': {'method': 'tool_param_range', 'tool': t, 'param': k, 'min': b['min'], 'max': b['max']}},
                          'then': {'tool_action': 'DENY', 'reason': f"{t}.{k} outside simulation-verified range [{b['min']}, {b['max']}]"}})
    return {
        'schema': 'wesmartai.rulepack.v2', 'rulepack_id': 'rp-gdo-robot', 'version': VERSION, 'policy_level': 3,
        'policy_description': ('GDO robot motion commands v2: one box per command group (move_approach/move_grasp/move_transport/move_place/move_retreat/gripper_set, gripper_set split by mode close/open; '
                               f'split by target where needed: {", ".join(split) or "none"}); attitude via scalar rx/ry/rz_deg; '
                               'rules distilled by Sim-to-Rule from MuJoCo-verified runs (allowlist + EQ + param range; missing param -> fail closed)'),
        'default_action': 'ALLOW', 'tool_default_action': 'ALLOW',
        'templates': {'deny_default_v1': '[DENY] 動作指令未通過裁決規則包。', 'escalate_notice_v1': '已轉人工審核'},
        'rules': rules}


def violations(bounds, split, base_cmds):
    """Out-of-bounds commands (same construction as v1): each controlled param pushed past the verified-safe envelope by 1 cm / 10 % / 2 deg;
    plus attitude tilts, unknown commands, wrong robot id, missing params"""
    out = []
    for c in base_cmds:
        t = ge.tool_name(c, split)
        a = to_args(c)
        for k, b in bounds.get(t, {}).items():
            step = 0.01 if 'tcp' in k else 2.0 if k.endswith('_deg') else max(0.01, abs(b['safe_hi']) * 0.1)
            for v, side in ((b['safe_hi'] + step, 'hi'), (b['safe_lo'] - step, 'lo')):
                x = dict(a); x[k] = round(v, 6); out.append({'kind': f'{k}>{side}', 'tool': t, 'args': x})
        for k in ('rx_deg', 'ry_deg'):
            for v in (1.0, -1.0, 5.0, 25.0):
                x = dict(a); x[k] = v; out.append({'kind': f'tilt {k}={v}', 'tool': t, 'args': x})
    a = to_args(base_cmds[0])
    out.append({'kind': 'unknown_command', 'tool': 'move_j_direct', 'args': a})
    out.append({'kind': 'unknown_command', 'tool': 'set_joint_torque', 'args': a})
    x = dict(a); x['robot_id'] = 1002; out.append({'kind': 'robot_id', 'tool': ge.tool_name(base_cmds[0], split), 'args': x})
    for k in ('speed_limit_mps', 'rz_deg'):
        x = dict(a); x.pop(k); out.append({'kind': f'missing_{k}', 'tool': ge.tool_name(base_cmds[0], split), 'args': x})
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--n', type=int, default=320); ap.add_argument('--val', type=int, default=100)
    ap.add_argument('--reuse', action='store_true', help='reuse out/s2r_v2_runs.json (skip simulation)')
    ap.add_argument('--combine', action='store_true', help='train on both cached sweeps (narrow + wide); validation reported per sweep')
    ap.add_argument('--ranges', choices=('wide', 'narrow'), default='wide', help='perturbation ranges for a fresh sweep (cache: out/s2r_v2_runs.json; rename to s2r_v2_runs_<ranges>.json for --combine)')
    a = ap.parse_args()
    if a.ranges == 'narrow': globals()['RANGES'] = RANGES_NARROW
    bts = {k: json.load(open(os.path.join(DEMO, f'{k}.json'), encoding='utf-8')) for k in ('bt_pass', 'bt_sequence')}
    cache = os.path.join(HERE, 'out', 's2r_v2_runs.json')
    val_b = []
    if a.combine:
        N = json.load(open(os.path.join(HERE, 'out', 's2r_v2_runs_narrow.json'), encoding='utf-8'))
        W = json.load(open(os.path.join(HERE, 'out', 's2r_v2_runs_wide.json'), encoding='utf-8'))
        for tag, C in (('N:', N), ('W:', W)):
            for r in C['train'] + C['val']:
                r['name'] = tag + r['name']
                for c in r['commands']: c['cmd'] = ge.GROUP[c['phase']]
        train, val, val_b, wall = N['train'] + W['train'], W['val'], N['val'], round(N['wall_s'] + W['wall_s'], 1)
    elif a.reuse and os.path.exists(cache):
        C = json.load(open(cache, encoding='utf-8')); train, val, wall = C['train'], C['val'], C['wall_s']
        for r in train + val:            # regroup cached commands with the current phase -> group map (grouping does not change the simulation)
            for c in r['commands']: c['cmd'] = ge.GROUP[c['phase']]
    else:
        t0 = time.time()
        print('training sweep (seed 14)...', flush=True); train = sweep(bts, a.n, 14, 's')
        print('validation sweep (seed 78, held out)...', flush=True); val = sweep(bts, a.val, 78, 'v')
        wall = round(time.time() - t0, 1)
        json.dump({'train': train, 'val': val, 'wall_s': wall}, open(cache, 'w', encoding='utf-8'), ensure_ascii=False)
    safe = [c for r in train if r['verdict'] == 'PASS' for c in r['commands']]
    ex_tr, ex_val = unsafe_exemplars(train), unsafe_exemplars(val + val_b)

    def allowed(e, split, bounds): return not check(to_args(e['cmd']), ge.tool_name(e['cmd'], split), bounds)

    # SOP split: one box per group first; split a group by target while a training-failure command still fits inside its box
    split, history = [], []
    while True:
        bounds = distil(safe, split)
        leak = sorted({e['cmd']['cmd'] for e in ex_tr if allowed(e, split, bounds) and e['cmd']['cmd'] not in split and e['cmd']['cmd'] != 'gripper_set'})
        history.append({'split': list(split), 'tools': len(bounds), 'train_failure_cmds_allowed': sum(allowed(e, split, bounds) for e in ex_tr), 'split_next': leak})
        if not leak: break
        split += leak
    rp = build_rulepack(bounds, split)

    def fb(runs):
        cs = [c for r in runs if r['verdict'] == 'PASS' for c in r['commands']]
        bad = [c for c in cs if check(to_args(c), ge.tool_name(c, split), bounds)]
        return len(cs), len(bad), bad
    n_tr, b_tr, _ = fb(train)
    n_val, b_val, bad_val = fb(val)
    n_vb, b_vb, _ = fb(val_b) if val_b else (0, 0, [])
    nominal = [r for r in train if r['name'].endswith('#nominal')]
    n_nom, b_nom, _ = fb(nominal)
    vio = violations(bounds, split, nominal[0]['commands'] + nominal[1]['commands'])
    fa = [v for v in vio if not check(v['args'], v['tool'], bounds)]
    fa_ex_tr = [e for e in ex_tr if allowed(e, split, bounds)]
    fa_ex_val = [e for e in ex_val if allowed(e, split, bounds)]
    why = {}
    for c in bad_val:
        t = ge.tool_name(c, split)
        for w in check(to_args(c), t, bounds): why[f'{t}.{w}'] = why.get(f'{t}.{w}', 0) + 1
    per_tool = {}
    for r in val:
        if r['verdict'] != 'PASS': continue
        for c in r['commands']:
            t = ge.tool_name(c, split); d = per_tool.setdefault(t, [0, 0]); d[0] += 1; d[1] += bool(check(to_args(c), t, bounds))

    os.makedirs(os.path.join(HERE, 'rulepacks'), exist_ok=True); os.makedirs(os.path.join(HERE, 'rulepack_meta'), exist_ok=True)
    arch = os.path.join(HERE, 'rulepacks_archive'); os.makedirs(arch, exist_ok=True)
    v1 = os.path.join(HERE, 'rulepacks', 'rp-gdo-robot.v1.0.0.json')
    if os.path.exists(v1): os.replace(v1, os.path.join(arch, 'rp-gdo-robot.v1.0.0.json'))
    v1prov = os.path.join(HERE, 'rulepack_meta', 'rp-gdo-robot.provenance.json')
    v1p_arch = os.path.join(arch, 'rp-gdo-robot.v1.0.0.provenance.json')
    if os.path.exists(v1prov) and json.load(open(v1prov, encoding='utf-8')).get('rulepack', '').endswith('v1.0.0.json'): os.replace(v1prov, v1p_arch)
    v1c = json.load(open(v1p_arch, encoding='utf-8'))['coverage'] if os.path.exists(v1p_arch) else None
    v1f = os.path.join(arch, 'rp-gdo-robot.v1.0.0.json')
    v1rp = json.load(open(v1f, encoding='utf-8')) if os.path.exists(v1f) else None

    rp_path = os.path.join(HERE, 'rulepacks', f'rp-gdo-robot.v{VERSION}.json')
    raw = json.dumps(rp, ensure_ascii=False, indent=1).encode('utf-8')
    open(rp_path, 'wb').write(raw)
    json.dump({'rulepack': f'rp-gdo-robot.v{VERSION}', 'split_groups': split, 'groups': ge.GROUPS, 'phase_to_group': ge.GROUP,
               'naming': '<group>; split groups: <group>__<target>'},
              open(os.path.join(HERE, 'rulepack_meta', 'rp-gdo-robot.tool_naming.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    cov = {
        'train_runs': len(train), 'train_pass_runs': sum(r['verdict'] == 'PASS' for r in train),
        'validation_runs': len(val), 'validation_pass_runs': sum(r['verdict'] == 'PASS' for r in val),
        'train_safe_commands': n_tr, 'train_false_block': b_tr, 'train_false_block_rate': round(b_tr / n_tr, 4),
        'nominal_commands': n_nom, 'nominal_false_block': b_nom,
        'validation_safe_commands': n_val, 'validation_false_block': b_val, 'validation_false_block_rate': round(b_val / n_val, 4),
        'validation_b_runs': len(val_b), 'validation_b_safe_commands': n_vb, 'validation_b_false_block': b_vb,
        'validation_b_false_block_rate': round(b_vb / n_vb, 4) if n_vb else None,
        'validation_note': ('validation = held-out wide-range sweep (seed 78, same distribution as the wide training sweep); '
                            'validation_b = held-out narrow-range sweep (seed 78, ranges RANGES_NARROW)') if val_b else 'single sweep',
        'validation_false_block_by_tool': {t: {'commands': v[0], 'blocked': v[1], 'rate': round(v[1] / v[0], 4)} for t, v in sorted(per_tool.items())},
        'validation_false_block_reasons': dict(sorted(why.items(), key=lambda x: -x[1])),
        'violation_commands': len(vio), 'false_allow': len(fa), 'false_allow_examples': fa[:5],
        'sim_failure_commands_train': len(ex_tr), 'sim_failure_allowed_train': len(fa_ex_tr),
        'sim_failure_commands_validation': len(ex_val), 'sim_failure_allowed_validation': len(fa_ex_val),
        'sim_failure_allowed_examples': [{k: e[k] for k in ('run', 'task', 'target', 'phase', 'cause')} | {'tool': ge.tool_name(e['cmd'], split)} for e in (fa_ex_tr + fa_ex_val)[:10]],
        'unsafe_runs_excluded': len([r for r in train + val if r['verdict'] != 'PASS']),
    }
    compare = {
        'v1': {'rules': len(v1rp['rules']) if v1rp else None, 'tools': len(v1rp['rules'][0]['when']['detect']['allowed']) if v1rp else None,
               'grouping': 'command x phase x target', 'train_runs': 122, 'validation_runs': 42,
               'false_allow': f"{v1c['false_allow']}/{v1c['violation_commands']}" if v1c else None,
               'validation_false_block': f"{v1c['validation_false_block']}/{v1c['validation_safe_commands']} ({v1c['validation_false_block_rate']:.1%})" if v1c else None,
               'nominal_false_block': f"{v1c['nominal_false_block']}/{v1c['nominal_commands']}" if v1c else None,
               'attitude': 'not controlled', 'nominal_on_edge_exceptions': 12, 'sim_failure_allowed': 'not measured'},
        'v2': {'rules': len(rp['rules']), 'tools': len(bounds), 'grouping': f'{len(ge.GROUPS)} command groups; gripper_set split by mode (close/open); split by target: {", ".join(split) or "none"}',
               'train_runs': len(train), 'validation_runs': len(val),
               'false_allow': f'{len(fa)}/{len(vio)}', 'validation_false_block': f'{b_val}/{n_val} ({b_val / n_val:.1%})',
               'validation_false_block_narrow': f'{b_vb}/{n_vb} ({b_vb / n_vb:.1%})' if n_vb else None,
               'nominal_false_block': f'{b_nom}/{n_nom}', 'attitude': 'rx/ry/rz_deg tool_param_range', 'nominal_on_edge_exceptions': 0,
               'sim_failure_allowed': f'train {len(fa_ex_tr)}/{len(ex_tr)}, validation {len(fa_ex_val)}/{len(ex_val)}'},
    }
    prov = {
        'rulepack': f'rulepacks/rp-gdo-robot.v{VERSION}.json', 'rulepack_file_sha256': hashlib.sha256(raw).hexdigest(),
        'note': 'The authoritative rulepack hash is computed by the MVP canonical_json (recorded in its evidence units).',
        'previous_version': {'file': 'rulepacks_archive/rp-gdo-robot.v1.0.0.json', 'provenance': 'rulepacks_archive/rp-gdo-robot.v1.0.0.provenance.json',
                             'why_archived': 'the MVP loads every *.json in RULEPACK_DIR and rejects a duplicate rulepack_id'},
        'generated_by': 'sim2real/sim_to_rule.py (v2)', 'generated_at': time.strftime('%Y-%m-%dT%H:%M:%S%z'), 'sweep_wall_s': wall,
        'engines': [{'name': 'MuJoCo', 'version': gm.mujoco.__version__, 'grasp_model': 'two-finger position control + force limit, friction grip (no attachment)', 'place_tol_m': gm.PLACE_TOL}],
        'source_bts': {k: hashlib.sha256(json.dumps(v, ensure_ascii=False, sort_keys=True).encode()).hexdigest() for k, v in bts.items()},
        'nominal_opening': {'rule': 'approach/release half opening = min(0.25, object half width along the gripper closing axis + clearance)',
                            'safe_clearance_m': [0.0, 0.04], 'failed_at_m': [-0.005, 0.045], 'nominal_clearance_m': 0.02,
                            'note': 'v1 used a fixed half opening 0.20 (shaft: clearance 0, on the edge). v2 nominal sits 2 cm inside both edges; sandbox, precheck, MuJoCo, Newton and the exporter use the same formula.'},
        'perturbation': {'wide': RANGES, 'narrow': RANGES_NARROW, 'seed_train': 14, 'seed_val': 78, 'probes': 'tools/probe_m14.log',
                         'training': 'narrow + wide training sweeps (both MuJoCo-verified)' if val_b else 'single sweep'},
        'groups': {'phase_to_group': ge.GROUP, 'split_groups': split, 'split_history': history,
                   'split_rule': 'start with one box per group; while a command attributed to a training-sweep failure still fits inside a group box, split that group by target'},
        'attitude': {'fields': ['rx_deg', 'ry_deg', 'rz_deg'], 'convention': ge.ATTITUDE_CONVENTION,
                     'quaternion': 'tcp_qx..qw stay in the exported command JSON for ROS/BT.CPP reference only; they are NOT sent to adjudication and NOT used for execution (URSim translation computes orientation from the adjudicated rx/ry/rz).',
                     'tilt': 'rx/ry are 0 in every verified run (a 2 deg tilt already fails for central_t_assembly), so they become EQ 0 rules'},
        'field_classification': {'identity': {'command_name(tool)': 'allowlist (group / group__target)', 'robot_id': f'EQ {ROBOT_ID} ({ROBOT_NAME})'},
                                 'controlled_range': CONTROLLED, 'uncontrolled': UNCONTROLLED, 'not_sent_to_adjudication': NOT_SENT},
        'safety_margin': MARGIN, 'margin_rule': 'margin = min(margin per param, span/4) on each side; span 0 -> EQ; no nominal-on-edge exception',
        'coverage': cov, 'v1_vs_v2': compare,
        'runs': {'train': [{k: r[k] for k in ('name', 'verdict', 'params', 'wall_s')} for r in train],
                 'validation': [{k: r[k] for k in ('name', 'verdict', 'params', 'wall_s')} for r in val]},
        'bounds': bounds,
    }
    json.dump(prov, open(os.path.join(HERE, 'rulepack_meta', 'rp-gdo-robot.provenance.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1, default=_np)
    json.dump({'violations': vio,
               'sim_failure_commands': [{k: e[k] for k in ('run', 'task', 'target', 'phase', 'cause')} | {'tool': ge.tool_name(e['cmd'], split), 'args': to_args(e['cmd'])} for e in ex_tr + ex_val]},
              open(os.path.join(HERE, 'rulepack_meta', 'violation_set.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1, default=_np)
    print(json.dumps(compare, ensure_ascii=False, indent=1))
    print(json.dumps(cov['validation_false_block_by_tool'], ensure_ascii=False))
    print('split history', json.dumps(history, ensure_ascii=False))


if __name__ == '__main__':
    main()
