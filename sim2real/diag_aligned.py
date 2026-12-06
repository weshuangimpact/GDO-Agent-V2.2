# Milestone 15 diagnostic: do the (a) descend failures still fail when the approach command is aligned with the descend command
# (same x / y / rz / opening, i.e. a vertical descent)?  Separates "descend parameters themselves" from "diagonal descent from a nominal approach".
import json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import sim_to_rule_v3 as v, sim_to_rule as s2
if __name__ == '__main__':
    A = json.load(open(os.path.join(v.OUT, 'attribution.json'), encoding='utf-8'))['rows']
    jobs = []
    for i, r in enumerate(A):
        if 'descend' not in r['fails_alone']: continue
        nom = v.nominal(r['bt']); d = r['cmds']['descend']
        ap0 = next(c for c in nom if c['task'] == r['task'] and c['phase'] == 'approach')
        ap = {k: ap0[k] for k in s2.CONTROLLED}; ap.update({k: d[k] for k in ('tcp_x_m', 'tcp_y_m', 'rx_deg', 'ry_deg', 'rz_deg', 'gripper_width_m')})
        jobs.append(((i, 'aligned'), v.substitute(nom, {(r['task'], 'descend'): d, (r['task'], 'approach'): ap})))
    res = v.pool_map(jobs, 'aligned')
    still = sum(x[0] == 'FAIL' for x in res.values())
    out = {'a_descend_cases': len(jobs), 'still_fail_with_aligned_approach': still, 'pass_with_aligned_approach': len(jobs) - still,
           'by_target': {}}
    for (i, _), (vv, _) in res.items():
        t = A[i]['target']; d = out['by_target'].setdefault(t, [0, 0]); d[0] += 1; d[1] += vv == 'FAIL'
    json.dump(out, open(os.path.join(v.OUT, 'diag_aligned_approach.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print(out)
