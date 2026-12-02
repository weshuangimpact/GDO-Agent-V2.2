# Milestone 13 item 8: sandbox / MuJoCo 4.1 / Newton 1.8 (CPU) three-way comparison (results + run time)
import json, os
O = 'out'
MJ_WALL = {'bt_pass': 3.05, 'bt_sequence': 2.19}   # milestone 13 measurement (no rendering); MuJoCo verdicts rerun in milestone 14   # this machine, measured with gdo_mujoco.py (no rendering)
rows = []
for b in ['bt_pass', 'bt_sequence', 'bt_grasp_miss', 'bt_collision', 'bt_sequence_orig']:
    r = {}
    for e in ['sandbox', 'mujoco', 'newton']:
        j = json.load(open(f'{O}/{e}/{b}.json', encoding='utf-8'))
        s = j['summary']
        errs = [t.get('placement_error_m') for t in j['tasks']]
        r[e] = dict(verdict=s['verdict'], success=f"{s['success']}/{s['total']}", collisions=s['collisions'], sim_s=s['total_time_s'],
                    err_cm=[None if x is None else round(x * 100, 2) for x in errs], wall_s=j.get('wall_s'))
    r['mujoco']['wall_s'] = MJ_WALL.get(b)
    r['agree'] = len({r[e]['verdict'] for e in ['sandbox', 'mujoco', 'newton']}) == 1
    rows.append((b, r))
json.dump(dict(rows), open(f'{O}/threeway.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
L = ['| BT | 3D 沙盒 | MuJoCo 4.1 | Newton 1.8（CPU） | 三方判定一致 |', '|---|---|---|---|---|']
f = lambda d: f"{d['verdict']} {d['success']}・碰撞 {d['collisions']}・誤差 {', '.join('—' if x is None else str(x) for x in d['err_cm'])} cm" + (f"・實耗 {d['wall_s']} s" if d['wall_s'] else '')
for b, r in rows: L.append(f"| {b} | {f(r['sandbox'])} | {f(r['mujoco'])} | {f(r['newton'])} | {'✔' if r['agree'] else '✘'} |")
open(f'{O}/threeway.md', 'w', encoding='utf-8').write('\n'.join(L) + '\n')
print('\n'.join(L))
