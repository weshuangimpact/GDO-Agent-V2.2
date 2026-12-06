# Sim-to-Rule v3, last stage (milestone 15): write rulepacks/rp-gdo-robot.v3.0.0.json + provenance + failure attribution table +
# tool naming + violation set + the "single-command combination" example for the MVP test; archive v2; v1 / v2 / v3 comparison.
# Usage: python s2r_v3_finalize.py   (after: sim_to_rule_v3.py fidelity, attribute, boxes, test, v2sample)
import hashlib, json, os, sys, time
from collections import Counter

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import gdo_bt_export as ge
import sim_to_rule as s2
import sim_to_rule_v3 as v3

OUT, VERSION = v3.OUT, v3.VERSION


def _rows(name):
    f = os.path.join(OUT, name)
    return json.load(open(f, encoding='utf-8'))['rows'] if os.path.exists(f) else []


def main():
    sets = v3.load_runs()
    B = json.load(open(os.path.join(OUT, 'boxes.json'), encoding='utf-8'))
    bounds, split = B['bounds'], B['split']
    assert B['converged'], 'interior sampling has not converged'
    A, AT = _rows('attribution.json'), _rows('attribution_test.json')
    meta_dir = os.path.join(HERE, 'rulepack_meta'); arch = os.path.join(HERE, 'rulepacks_archive')
    # archive v2 (the MVP rejects a duplicate rulepack_id in RULEPACK_DIR)
    v2rp = os.path.join(HERE, 'rulepacks', 'rp-gdo-robot.v2.0.0.json')
    if os.path.exists(v2rp): os.replace(v2rp, os.path.join(arch, 'rp-gdo-robot.v2.0.0.json'))
    cur = os.path.join(meta_dir, 'rp-gdo-robot.provenance.json')
    if os.path.exists(cur) and json.load(open(cur, encoding='utf-8')).get('rulepack', '').endswith('v2.0.0.json'):
        os.replace(cur, os.path.join(arch, 'rp-gdo-robot.v2.0.0.provenance.json'))
        for f in ('violation_set.json', 'rp-gdo-robot.tool_naming.json'):
            if os.path.exists(os.path.join(meta_dir, f)):
                os.replace(os.path.join(meta_dir, f), os.path.join(arch, 'rp-gdo-robot.v2.0.0.' + f.replace('rp-gdo-robot.', '')))
    P2 = json.load(open(os.path.join(arch, 'rp-gdo-robot.v2.0.0.provenance.json'), encoding='utf-8'))
    b2, sp2 = P2['bounds'], P2['groups']['split_groups']

    def ins(c, b, sp): return v3.inside(c, ge.tool_name(c, sp), b)
    def a_list(rows): return [v3.as_cmd(r['cmds'][ph], ph, r['target'], r['task']) for r in rows for ph in r['fails_alone']]
    def attr_list(rows): return [v3.as_cmd(r['cmds'][r['attributed_phase']], r['attributed_phase'], r['target'], r['task']) for r in rows if r['attributed_phase'] in r['cmds']]
    grp = {'train': [r for r in A if r['set'].endswith('train')], 'validation': [r for r in A if r['set'].endswith('val')], 'test': AT}

    def leak(b, sp):
        out = {}
        for g, rows in grp.items():
            al, at = a_list(rows), attr_list(rows)
            out[g] = {'a_commands': len(al), 'a_inside': sum(ins(c, b, sp) for c in al),
                      'attributed_commands': len(at), 'attributed_inside': sum(ins(c, b, sp) for c in at)}
        return out

    def fb(runs, b, sp):
        cs = [c for r in runs if r['verdict'] == 'PASS' for c in r['commands']]
        bad = [c for c in cs if not ins(c, b, sp)]
        return {'commands': len(cs), 'blocked': len(bad), 'rate': round(len(bad) / len(cs), 4) if cs else None}

    tf = os.path.join(HERE, 'out', 's2r_v3_runs_test.json')
    T = json.load(open(tf, encoding='utf-8'))['test'] if os.path.exists(tf) else []
    for r in T:
        for c in r['commands']: c['cmd'] = ge.GROUP[c['phase']]
    nom = [c for b in v3.BT_NAMES for c in v3.nominal(b)]
    s2.VERSION = VERSION
    rp = s2.build_rulepack(bounds, split)
    rp['policy_description'] = ('GDO robot motion commands v3: one box per command id; ids = command group, split by phase / target where a shared box '
                                'held a failing command (' + '; '.join(f'{k}: {"+".join(v)}' for k, v in sorted(split.items())) + '); '
                                'every box interior verified by MuJoCo replay (corners + Latin hypercube); no single-command simulation failure inside any box; '
                                'attitude via scalar rx/ry/rz_deg; missing param -> fail closed')
    for t, bx in bounds.items():
        for k, v in bx.items(): assert v['min'] <= v['max'], (t, k)
    vio = s2.violations(bounds, split, v3.nominal('bt_pass') + v3.nominal('bt_sequence'))
    fa = [v for v in vio if s2.check(v['args'], v['tool'], bounds) == []]
    v2s_f = os.path.join(OUT, 'v2_interior_sampling.json')
    V2S = json.load(open(v2s_f, encoding='utf-8')) if os.path.exists(v2s_f) else None
    fin = B['final_check']
    cmp = {
        'v1': {'rules': P2['v1_vs_v2']['v1']['rules'], 'boxes': P2['v1_vs_v2']['v1']['tools'], 'single_param_false_allow': P2['v1_vs_v2']['v1']['false_allow'],
               'false_block_narrow': P2['v1_vs_v2']['v1']['validation_false_block'], 'nominal_false_block': P2['v1_vs_v2']['v1']['nominal_false_block'],
               'note': ('v1 used a different nominal gripper opening (fixed 0.20 m half opening), so the v2 / v3 sweep commands cannot be judged against '
                        'the v1 boxes; only the original v1 figures are listed, the new metrics are n/a')},
        'v2': {'rules': P2['v1_vs_v2']['v2']['rules'], 'boxes': P2['v1_vs_v2']['v2']['tools'], 'single_param_false_allow': P2['v1_vs_v2']['v2']['false_allow'],
               'leak': leak(b2, sp2), 'interior_sampling': {'points': V2S['points'], 'failed': V2S['failed']} if V2S else None,
               'false_block_wide': fb(sets['W_val'], b2, sp2), 'false_block_narrow': fb(sets['N_val'], b2, sp2), 'false_block_test': fb(T, b2, sp2),
               'nominal_false_block': f'{sum(not ins(c, b2, sp2) for c in nom)}/{len(nom)}'},
        'v3': {'rules': len(rp['rules']), 'boxes': len(bounds), 'single_param_false_allow': f'{len(fa)}/{len(vio)}', 'leak': leak(bounds, split),
               'interior_sampling': {'points': sum(v['points'] for v in fin.values()), 'failed': sum(v['failed'] for v in fin.values()),
                                     'all_rounds_points': sum(r['replays'] for r in B['rounds']), 'all_rounds_failed': sum(r['failed_points'] for r in B['rounds'])},
               'false_block_wide': fb(sets['W_val'], bounds, split), 'false_block_narrow': fb(sets['N_val'], bounds, split), 'false_block_test': fb(T, bounds, split),
               'nominal_false_block': f'{sum(not ins(c, bounds, split) for c in nom)}/{len(nom)}'},
    }
    per_tool = {}
    for r in sets['W_val']:
        if r['verdict'] != 'PASS': continue
        for c in r['commands']:
            t = ge.tool_name(c, split); d = per_tool.setdefault(t, [0, 0]); d[0] += 1; d[1] += not v3.inside(c, t, bounds)
    att = {'by_set': {g: dict(Counter(r['class'] for r in rows)) for g, rows in grp.items()},
           'sources': {g: dict(Counter(r['set'] for r in rows)) for g, rows in grp.items()},
           'attributed_phase_fails_alone': {g: sum(r['attributed_fails_alone'] for r in rows) for g, rows in grp.items()},
           'by_target_class': {g: {f'{k[0]}|{k[1]}': v for k, v in sorted(Counter((r['target'], r['class']) for r in rows).items())} for g, rows in grp.items()},
           'commands_failing_alone_by_phase': {g: dict(Counter(ph for r in rows for ph in r['fails_alone'])) for g, rows in grp.items()}}
    raw = json.dumps(rp, ensure_ascii=False, indent=1).encode('utf-8')
    open(os.path.join(HERE, 'rulepacks', f'rp-gdo-robot.v{VERSION}.json'), 'wb').write(raw)
    fid = json.load(open(os.path.join(OUT, 'replay_fidelity.json'), encoding='utf-8'))
    method = json.load(open(os.path.join(OUT, 'attribution.json'), encoding='utf-8'))['method']
    prov = {
        'rulepack': f'rulepacks/rp-gdo-robot.v{VERSION}.json', 'rulepack_file_sha256': hashlib.sha256(raw).hexdigest(),
        'note': 'The authoritative rulepack hash is computed by the MVP canonical_json (recorded in its evidence units).',
        'previous_version': {'file': 'rulepacks_archive/rp-gdo-robot.v2.0.0.json', 'provenance': 'rulepacks_archive/rp-gdo-robot.v2.0.0.provenance.json',
                             'why_archived': 'the MVP loads every *.json in RULEPACK_DIR and rejects a duplicate rulepack_id'},
        'generated_by': 'sim2real/sim_to_rule_v3.py (stages fidelity / attribute / boxes / test / v2sample) + s2r_v3_finalize.py + cmd_replay.py',
        'generated_at': time.strftime('%Y-%m-%dT%H:%M:%S%z'),
        'priority': 'no single-command simulation failure inside any box (must be 0); false-block is a secondary metric and was not lowered by widening boxes',
        'replay': {'module': 'cmd_replay.py',
                   'semantics': 'executes the exported command list in the same MuJoCo scene with the same grasp / lift / placement / contact checks as the BT runner',
                   'fidelity': {k: fid[k] for k in ('runs', 'pass_runs', 'verdict_agree', 'task_outcome_agree')},
                   'fidelity_note': 'disagreements are placements at the 3 cm threshold'},
        'attribution': {'method': method, 'summary': att, 'table_file': 'rulepack_meta/rp-gdo-robot.failure_attribution.json',
                        'capability_boundary': ('class (b) failures (every command passes alone; the failure needs the combination with other commands of the '
                                                'same task (b1) or of other tasks (b2)) are outside what per-command lower / upper bounds can express. They are '
                                                'NOT forced into the boxes; they are caught upstream by the pre-simulation check and the physics simulation. '
                                                'The SVG / middleware adjudication only enforces per-command bounds.')},
        'boxes': {'split': split,
                  'split_rule': ('start from the v2 naming; a box shared by several objects that holds a failing command (known (a) command or failing '
                                 'interior sample) is split by target; a per-target box shared by several phases whose interior fails is split by phase; '
                                 'otherwise the box is cut'),
                  'cut_rule': ('one bound moves to one safety margin inside the failing value (the cut keeping the most verified-safe training commands, '
                               'keeping nominal commands inside when possible); margins are never reduced'),
                  'cuts': B['cuts'], 'split_log': B['split_log'], 'sampling_rounds': [{k: r[k] for k in r if k != 'split'} for r in B['rounds']],
                  'final_check': fin, 'final_check_failures': len(B['final_check_failures']), 'n_lhs_per_context': B['n_lhs'],
                  'sampling_rule': ('every box: all 2^d corners of its non-constant controlled parameters (gripper_set: executed fields width / force only) '
                                    '+ Latin hypercube points, each replayed in every nominal context the box covers (both demo BTs, every object / task) '
                                    'with all other commands nominal')},
        'v1_v2_v3': cmp,
        'validation_false_block_by_tool': {t: {'commands': v[0], 'blocked': v[1], 'rate': round(v[1] / v[0], 4)} for t, v in sorted(per_tool.items())},
        'held_out_test_sweep': {'file': 'out/s2r_v3_runs_test.json (local cache)', 'runs': len(T), 'pass': sum(r['verdict'] == 'PASS' for r in T),
                                'seed': 99, 'ranges': 'wide (same as the wide training sweep)', 'note': 'never used to build or cut the boxes'},
        'safety_margin': s2.MARGIN, 'margin_rule': 'v2 margins unchanged (min(margin, span/4) each side; span 0 -> EQ); a cut adds one margin inside a failure value',
        'attitude': P2['attitude'], 'nominal_opening': P2['nominal_opening'], 'field_classification': P2['field_classification'],
        'training': {'safe_command_source': 'PASS runs of the narrow + wide training sweeps (same as v2)', 'train_runs': P2['coverage']['train_runs']},
        'bounds': bounds,
    }
    json.dump(prov, open(os.path.join(meta_dir, 'rp-gdo-robot.provenance.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1, default=s2._np)
    json.dump({'method': method, 'rows': [{k: v for k, v in r.items() if k != 'single_detail'} for r in A + AT]},
              open(os.path.join(meta_dir, 'rp-gdo-robot.failure_attribution.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1, default=s2._np)
    json.dump({'rulepack': f'rp-gdo-robot.v{VERSION}', 'split_groups': split, 'groups': ge.GROUPS, 'phase_to_group': ge.GROUP,
               'naming': '<group or gripper_set__close/open>[__<phase>][__<target>] per split_groups'},
              open(os.path.join(meta_dir, 'rp-gdo-robot.tool_naming.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    # MVP test "single-command parameter combination": an (a) command of bt_pass whose every parameter is inside the v2 box but outside the v3 box
    bp = {(c['task'], c['phase']) for c in v3.nominal('bt_pass')}
    cand = []
    for r in A + AT:
        if r['bt'] != 'bt_pass': continue
        for ph in r['fails_alone']:
            c = v3.as_cmd(r['cmds'][ph], ph, r['target'], r['task'])
            if ins(c, b2, sp2) and not ins(c, bounds, split) and (r['task'], ph) in bp:
                cand.append((ph != 'descend', r['run'], r, ph, c))
    cand.sort(key=lambda x: (x[0], x[1]))
    combo = None
    if cand:
        _, run, r, ph, c = cand[0]
        t3 = ge.tool_name(c, split)
        combo = {'source': f"{run} task {r['task']} {ph} ({r['set']})", 'task': r['task'], 'phase': ph, 'target': r['target'], 'cause_in_sweep': r['cause'],
                 'fails_alone_in_mujoco_replay': True, 'values': {k: c[k] for k in s2.CONTROLLED},
                 'v2_tool': ge.tool_name(c, sp2), 'v2': 'inside the v2 box (every parameter within the v2 ranges)',
                 'v3_tool': t3, 'v3_outside_params': s2.check(s2.to_args(c), t3, bounds), 'candidates': len(cand)}
    json.dump(combo, open(os.path.join(meta_dir, 'deny_combo.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1, default=s2._np)
    json.dump({'violations': vio}, open(os.path.join(meta_dir, 'violation_set.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1, default=s2._np)
    print(json.dumps(cmp, ensure_ascii=False, indent=1, default=s2._np)); print(json.dumps(att['by_set']))
    print('combo', json.dumps(combo, ensure_ascii=False, default=s2._np)[:700])


if __name__ == '__main__':
    main()
