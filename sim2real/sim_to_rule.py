# Sim-to-Rule (milestone 13, per AMEND §2.2): distil an adjudication rulepack from Sim-to-Real verification results
#
#   Input: execution records of BTs judged PASS by MuJoCo (and Newton, if feasible) plus a parameter perturbation sweep
#          (grasp offset, drop position, speed, gripper opening, grip force sampled within a reasonable range).
#          Every command of a PASS run counts as a "simulation-verified safe" sample.
#   Field classification (Sim-to-Rule SOP):
#          identity fields (command name, robot id)  -> allowlist / EQ
#          controlled params (TCP x/y/z, speed, gripper opening, grip force) -> min/max
#          everything else (seq, time, target, quaternion, hashes...) -> not controlled
#   Asymmetric conservatism: rule bounds sit entirely inside the verified-safe envelope, shrunk by a safety margin
#          (false blocks acceptable, false allows not).
#   Output: rulepacks/rp-gdo-robot.v1.0.0.json (wesmartai.rulepack.v2; tool_allowlist + tool_param_range)
#           rulepack_meta/rp-gdo-robot.provenance.json (sidecar: sources, runs, engines, margins, coverage)
#           The MVP loads every *.json in RULEPACK_DIR as a rulepack, so the sidecar lives in another folder.
# Usage: python sim_to_rule.py [--n 40] [--val 20]
import argparse, copy, hashlib, json, os, random, sys, time
from importlib import reload

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import gdo_mujoco as gm
import gdo_bt_export as ge

DEMO = os.path.join(HERE, '..', 'GDO-Agent-V2.2', 'desktop', 'app', 'demo')
ROBOT_ID = 1001             # gdo-ur10e-sim-01 (rulepack v2 has no string EQ, so the robot id is numeric with min = max)
ROBOT_NAME = 'gdo-ur10e-sim-01'
CONTROLLED = ['tcp_x_m', 'tcp_y_m', 'tcp_z_m', 'speed_limit_mps', 'ang_speed_limit_radps', 'gripper_width_m', 'gripper_force_limit_n']
UNCONTROLLED = ['seq', 't_start_s', 't_end_s', 'task', 'target', 'phase_zh', 'frame_id', 'tcp_qx', 'tcp_qy', 'tcp_qz', 'tcp_qw', 'prev_hash', 'hash']
MARGIN = {'tcp_x_m': 0.003, 'tcp_y_m': 0.003, 'tcp_z_m': 0.002, 'speed_limit_mps': 0.01, 'ang_speed_limit_radps': 0.05,
          'gripper_width_m': 0.003, 'gripper_force_limit_n': 3.0}
BASE = {'SPEED_FAST': 0.6, 'SPEED_FINE': 0.25, 'GRIP_OPEN': 0.2, 'FORCE': 120.0}


def tool_name(c): return f"{c['cmd']}_{c['phase']}__{c['target']}"   # command name x phase x object -> each (phase, object) gets its own envelope (most conservative)


def to_args(c):
    """One command -> tool-call arguments (flat key-value; None dropped; robot id appended)"""
    a = {k: v for k, v in c.items() if v is not None and k not in ('cmd', 'phase')}
    a['robot_id'] = ROBOT_ID
    return a


def set_params(p):
    for mod in (gm, ge):
        mod.SPEED_FAST, mod.SPEED_FINE, mod.GRIP_OPEN = p['SPEED_FAST'], p['SPEED_FINE'], p['GRIP_OPEN']
        mod.FORCE_LIMIT_N = p['FORCE']


def perturb(bt, rng, scale=1.0):
    """Perturb within a reasonable range (the first sweep showed: grasp 0.5 cm lower -> fingers hit the bin floor, opening below 0.2 -> shaft grasp misses,
    so the ranges were narrowed to the neighbourhood of the nominal values; samples that still FAIL are excluded):
    grasp point +/-0.6 cm horizontal, height -0.4~+0.5 cm; drop point +/-3 cm horizontal, height +/-2 cm; speed x0.85~1.1; half opening 0.2~0.21; force 100~140 N"""
    b = copy.deepcopy(bt)
    def walk(n):
        if n.get('Node') == 'FindGraspPoint':
            o, d = n['offset_xyz'], n.get('drop_xyz') or [0.9, 0.15, 0]
            n['offset_xyz'] = [round(o[0] + rng.uniform(-0.006, 0.006) * scale, 4), round(o[1] + rng.uniform(-0.004, 0.005) * scale, 4), round(o[2] + rng.uniform(-0.006, 0.006) * scale, 4)]
            n['drop_xyz'] = [round(d[0] + rng.uniform(-0.03, 0.03) * scale, 4), round(d[1] + rng.uniform(-0.02, 0.02) * scale, 4), round(d[2] + rng.uniform(-0.03, 0.03) * scale, 4)]
        for c in n.get('Nodes', []) or []: walk(c)
    walk(b)
    p = {'SPEED_FAST': round(BASE['SPEED_FAST'] * rng.uniform(0.85, 1.1), 3), 'SPEED_FINE': round(BASE['SPEED_FINE'] * rng.uniform(0.85, 1.1), 3),
         'GRIP_OPEN': round(rng.uniform(0.2, 0.21), 3), 'FORCE': round(rng.uniform(100, 140), 1)}
    return b, p


def run_case(name, bt, p, engine='mujoco'):
    set_params(p)
    t0 = time.perf_counter()
    rep, _ = gm.run(bt)
    dt = time.perf_counter() - t0
    cmds = ge.export_commands(bt, name)['commands']
    set_params(BASE)
    return {'name': name, 'engine': engine, 'params': p, 'bt_sha256': hashlib.sha256(json.dumps(bt, ensure_ascii=False, sort_keys=True).encode()).hexdigest(),
            'verdict': rep['summary']['verdict'], 'summary': rep['summary'], 'wall_s': round(dt, 2), 'commands': cmds,
            'fail_tasks': [{'target': t['target'], 'grasp': t.get('grasp'), 'placement_error_m': t.get('placement_error_m'), 'collisions': [c['with'] for c in t['collisions']], 'reason': t.get('reason')}
                           for t in rep['tasks'] if not t.get('placed') or t['collisions']]}


def sweep(bts, n, seed, tag):
    rng = random.Random(seed)
    runs = []
    for bname, bt in bts.items():
        runs.append(run_case(f'{bname}#nominal', bt, dict(BASE)))
        for i in range(n):
            b, p = perturb(bt, rng)
            runs.append(run_case(f'{bname}#{tag}{i:02d}', b, p))
        print(f'  {bname}: {sum(r["verdict"] == "PASS" for r in runs if r["name"].split("#")[0] == bname)}/{n + 1} PASS', flush=True)
    return runs


def distil(safe_cmds, nominal_cmds=()):
    """Per tool (command name x phase), per controlled param: verified-safe envelope [lo, hi] shrunk by the margin; constants (span 0) -> EQ"""
    env = {}
    for c in safe_cmds:
        t = tool_name(c)
        for k in CONTROLLED:
            v = c.get(k)
            if v is None: continue
            e = env.setdefault(t, {}).setdefault(k, [v, v])
            e[0], e[1] = min(e[0], v), max(e[1], v)
    nom = {}
    for c in nominal_cmds:
        for k in CONTROLLED:
            if c.get(k) is not None: nom.setdefault(tool_name(c), {}).setdefault(k, set()).add(c[k])
    rules, bounds = [], {}
    for t in sorted(env):
        bounds[t] = {}
        for k in CONTROLLED:
            if k not in env[t]: continue
            lo, hi = env[t][k]
            span = hi - lo
            m = min(MARGIN[k], span / 4)      # margin at most 1/4 of the span on each side, so the range never inverts
            nv = nom.get(t, {}).get(k, set())
            m_lo = 0.0 if lo in nv else m      # exception: a bound that equals a nominal value verified directly in simulation gets no margin on that side (recorded in provenance)
            m_hi = 0.0 if hi in nv else m
            r = {'min': round(lo + m_lo, 6), 'max': round(hi - m_hi, 6), 'safe_lo': lo, 'safe_hi': hi, 'margin_lo': round(m_lo, 6), 'margin_hi': round(m_hi, 6), 'eq': span == 0,
                 'nominal_on_edge': [side for side, mm in (('lo', m_lo), ('hi', m_hi)) if mm == 0 and span > 0]}
            bounds[t][k] = r
    return env, bounds


def build_rulepack(bounds):
    rules = [{
        'rule_id': 'r000.command_allowlist', 'enabled': True, 'priority': 1000,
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
        'schema': 'wesmartai.rulepack.v2', 'rulepack_id': 'rp-gdo-robot', 'version': '1.0.0', 'policy_level': 3,
        'policy_description': 'GDO robot motion commands: rules distilled by Sim-to-Rule from MuJoCo-verified runs (allowlist + EQ + param range; missing param -> fail closed)',
        'default_action': 'ALLOW', 'tool_default_action': 'ALLOW',
        'templates': {'deny_default_v1': '[DENY] 動作指令未通過裁決規則包。', 'escalate_notice_v1': '已轉人工審核'},
        'rules': rules}


def check(cmd_args, tool, bounds):
    """Local rule evaluation (same semantics as the MVP's tool_allowlist / tool_param_range, used for coverage statistics;
    the authoritative verdict comes from the MVP). Returns the list of reasons."""
    if tool not in bounds: return ['not in allowlist']
    why = []
    rid = cmd_args.get('robot_id')
    if not isinstance(rid, (int, float)) or isinstance(rid, bool) or rid != ROBOT_ID: why.append('robot_id')
    for k, b in bounds[tool].items():
        v = cmd_args.get(k)
        if not isinstance(v, (int, float)) or isinstance(v, bool): why.append(f'{k} missing'); continue
        if v < b['min'] or v > b['max']: why.append(k)
    return why


def violations(bounds, base_cmds):
    """Out-of-bounds commands: every controlled param pushed past the safe envelope by 1 cm / 10%, plus unknown command, wrong robot id, missing param"""
    out = []
    for c in base_cmds:
        t = tool_name(c); a = to_args(c)
        for k, b in bounds.get(t, {}).items():
            step = max(0.01, abs(b['safe_hi']) * 0.1) if 'tcp' not in k else 0.01
            for v, side in ((b['safe_hi'] + step, 'hi'), (b['safe_lo'] - step, 'lo')):
                x = dict(a); x[k] = round(v, 6); out.append({'kind': f'{k}>{side}', 'tool': t, 'args': x})
    a = to_args(base_cmds[0])
    out.append({'kind': 'unknown_command', 'tool': 'move_j_direct__shaft_top', 'args': a})
    out.append({'kind': 'unknown_command', 'tool': 'set_joint_torque', 'args': a})
    x = dict(a); x['robot_id'] = 1002; out.append({'kind': 'robot_id', 'tool': tool_name(base_cmds[0]), 'args': x})
    x = dict(a); x.pop('speed_limit_mps'); out.append({'kind': 'missing_param', 'tool': tool_name(base_cmds[0]), 'args': x})
    return out


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--n', type=int, default=60); ap.add_argument('--val', type=int, default=20)
    ap.add_argument('--newton', help='Newton PASS-record JSON (optional, written by newton_check.py)')
    a = ap.parse_args()
    bts = {k: json.load(open(os.path.join(DEMO, f'{k}.json'), encoding='utf-8')) for k in ('bt_pass', 'bt_sequence')}
    print('training sweep (seed 13)...', flush=True)
    train = sweep(bts, a.n, 13, 's')
    print('validation sweep (seed 77, held out from the rules)...', flush=True)
    val = sweep(bts, a.val, 77, 'v')
    newton_runs = []
    if a.newton and os.path.exists(a.newton):
        newton_runs = [r for r in json.load(open(a.newton, encoding='utf-8'))['runs'] if r['verdict'] == 'PASS']
    safe = [c for r in train + newton_runs if r['verdict'] == 'PASS' for c in r['commands']]
    nominal_safe = [c for r in train + newton_runs if r['verdict'] == 'PASS' and r['name'].endswith('#nominal') for c in r['commands']]
    env, bounds = distil(safe, nominal_safe)
    rp = build_rulepack(bounds)

    # coverage: false-block rate (verified-safe commands outside the rules), false-allow rate (out-of-bounds commands allowed by the rules)
    def fb(runs):
        cs = [c for r in runs if r['verdict'] == 'PASS' for c in r['commands']]
        bad = [c for c in cs if check(to_args(c), tool_name(c), bounds)]
        return len(cs), len(bad), bad
    n_tr, b_tr, _ = fb(train)
    n_val, b_val, bad_val = fb(val)
    nominal = [r for r in train if r['name'].endswith('#nominal')]
    n_nom, b_nom, _ = fb(nominal)
    vio = violations(bounds, nominal[0]['commands'])
    fa = [v for v in vio if not check(v['args'], v['tool'], bounds)]
    unsafe_runs = [r for r in train + val if r['verdict'] != 'PASS']

    os.makedirs(os.path.join(HERE, 'rulepacks'), exist_ok=True); os.makedirs(os.path.join(HERE, 'rulepack_meta'), exist_ok=True)
    rp_path = os.path.join(HERE, 'rulepacks', 'rp-gdo-robot.v1.0.0.json')
    raw = json.dumps(rp, ensure_ascii=False, indent=1).encode('utf-8')
    open(rp_path, 'wb').write(raw)
    canon = hashlib.sha256(json.dumps(rp, ensure_ascii=False, sort_keys=True, separators=(',', ':')).encode()).hexdigest()
    prov = {
        'rulepack': 'rulepacks/rp-gdo-robot.v1.0.0.json', 'rulepack_file_sha256': hashlib.sha256(raw).hexdigest(),
        'rulepack_canonical_sha256_local': canon,
        'note': 'The authoritative rulepack hash is computed by the MVP canonical_json (recorded in its evidence units). This value uses sorted keys + compact separators and may differ from the MVP algorithm.',
        'generated_by': 'sim2real/sim_to_rule.py', 'generated_at': time.strftime('%Y-%m-%dT%H:%M:%S%z'),
        'engines': [{'name': 'MuJoCo', 'version': gm.mujoco.__version__, 'grasp_model': 'two-finger position control + force limit, friction grip (no attachment)', 'place_tol_m': gm.PLACE_TOL}]
                   + ([{'name': 'Newton', 'runs': len(newton_runs)}] if newton_runs else []),
        'source_bts': {k: hashlib.sha256(json.dumps(v, ensure_ascii=False, sort_keys=True).encode()).hexdigest() for k, v in bts.items()},
        'perturbation': {'grasp_offset_m': '+/-0.006 horizontal, -0.004~+0.005 vertical', 'drop_offset_m': '+/-0.03 horizontal, +/-0.02 vertical',
                         'speed_scale': '0.85~1.1', 'grip_open_half_m': '0.20~0.21', 'grip_force_n': '100~140', 'seed_train': 13, 'seed_val': 77,
                         'first_sweep_note': 'First sweep (grasp +/-1 cm, height +/-0.5 cm, opening 0.17~0.21) passed only 5/82 in MuJoCo; single-factor boundary probes: grasp -4 mm, drop -2 cm, speed x0.85, force 100~145 N all PASS; half opening 0.195 / 0.19 FAIL (the shaft is gripped lengthwise, so the finger faces land on the shaft ends)'},
        'field_classification': {'identity': {'command_name(tool)': 'allowlist (command x phase)', 'robot_id': f'EQ {ROBOT_ID} ({ROBOT_NAME})'},
                                 'controlled_range': CONTROLLED, 'uncontrolled': UNCONTROLLED},
        'safety_margin': MARGIN, 'margin_rule': 'margin = min(margin per param, span/4) on each side; span 0 -> EQ; exception: a bound equal to a nominal value verified directly in simulation gets no margin on that side',
        'nominal_on_edge_exceptions': [{'tool': t, 'param': k, 'sides': b['nominal_on_edge'], 'safe': [b['safe_lo'], b['safe_hi']]} for t in bounds for k, b in bounds[t].items() if b['nominal_on_edge']],
        'runs': {'train': [{k: r[k] for k in ('name', 'verdict', 'bt_sha256', 'params', 'wall_s')} for r in train],
                 'validation': [{k: r[k] for k in ('name', 'verdict', 'bt_sha256', 'params', 'wall_s')} for r in val]},
        'coverage': {
            'train_safe_commands': n_tr, 'train_false_block': b_tr,
            'nominal_commands': n_nom, 'nominal_false_block': b_nom,
            'validation_safe_commands': n_val, 'validation_false_block': b_val, 'validation_false_block_rate': round(b_val / n_val, 4) if n_val else None,
            'validation_false_block_examples': [{'tool': tool_name(c), 'why': check(to_args(c), tool_name(c), bounds)} for c in bad_val[:8]],
            'violation_commands': len(vio), 'false_allow': len(fa), 'false_allow_examples': fa[:5],
            'unsafe_runs_excluded': [{'name': r['name'], 'summary': r['summary'], 'fail_tasks': r.get('fail_tasks')} for r in unsafe_runs],
        },
        'bounds': bounds,
    }
    json.dump(prov, open(os.path.join(HERE, 'rulepack_meta', 'rp-gdo-robot.provenance.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    json.dump({'violations': vio}, open(os.path.join(HERE, 'rulepack_meta', 'violation_set.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    c = prov['coverage']
    print(json.dumps({k: c[k] for k in ('train_safe_commands', 'train_false_block', 'nominal_commands', 'nominal_false_block', 'validation_safe_commands', 'validation_false_block', 'validation_false_block_rate', 'violation_commands', 'false_allow')}, ensure_ascii=False))
    print('rules', len(rp['rules']), 'tools', len(bounds), 'excluded unsafe runs', len(unsafe_runs))


if __name__ == '__main__':
    main()
