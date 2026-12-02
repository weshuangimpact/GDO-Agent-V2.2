# Milestone 14: per-task consistency of precheck / sandbox / MuJoCo / Newton (after the v2 nominal opening change) -> out/v2/consistency_4way.{md,json}
# Task success = placed and no collision (precheck: no error for that task)
import json, os
B = os.path.dirname(os.path.abspath(__file__))
pre = json.load(open(f'{B}/out/precheck.json', encoding='utf-8'))
CASES = [('bt_pass', 'bt_pass'), ('bt_grasp_miss', 'bt_grasp_miss'), ('bt_collision', 'bt_collision'), ('bt_sequence', 'bt_sequence'), ('bt_sequence_orig', 'bt_sequence_舊抓取點')]
def cell(t):
    n = len(t['collisions']) if isinstance(t['collisions'], list) else t['collisions']
    s = ('OK' if t.get('placed') else 'MISS' if t.get('grasp') == 'MISS' else 'FAIL')
    return s + (f' 碰撞{n}' if n else ''), bool(t.get('placed')) and n == 0
rows, out, allok = [], [], True
for case, pk in CASES:
    E = {e: json.load(open(f'{B}/out/{e}/{case}.json', encoding='utf-8')) for e in ('sandbox', 'mujoco', 'newton')}
    perr = {}
    for it in pre[pk]['items']:
        lv, rest = it.split(' ', 1)
        if lv == 'err': perr.setdefault(int(rest.split(' ')[0][1:]), []).append(rest.split(' ')[1].split('：')[0])
    for i, ts in enumerate(zip(*(E[e]['tasks'] for e in ('sandbox', 'mujoco', 'newton'))), 1):
        cs = [cell(t) for t in ts]
        p_ok = not perr.get(i)
        oks = [p_ok and cs[0][1], cs[1][1], cs[2][1]]
        agree = len(set(oks)) == 1; allok &= agree
        rows.append(f"| {case} | {i} | {ts[0]['target']} | {'通過' if p_ok else '退回（' + '、'.join(perr[i]) + '）'} | {cs[0][0]} | {cs[1][0]} | {cs[2][0]} | {'✔' if agree else '✘'} |")
        out.append({'bt': case, 'task': i, 'target': ts[0]['target'], 'precheck_ok': p_ok, 'sandbox': cs[0][0], 'mujoco': cs[1][0], 'newton': cs[2][0], 'agree': agree})
    v = [E[e]['summary']['verdict'] for e in ('sandbox', 'mujoco', 'newton')]
    p_bt = pre[pk]['errors'] == 0
    agree = len(set(v)) == 1 and ((v[0] == 'PASS') == p_bt); allok &= agree
    rows.append(f"| **{case}** | 整體 |  | {'預檢通過' if p_bt else '預檢退回'} | {v[0]} | {v[1]} | {v[2]} | {'✔' if agree else '✘'} |")
md = '| BT | 任務 | 物件 | 預檢 | 3D 沙盒 | MuJoCo 4.1 | Newton 1.8（CPU） | 一致 |\n|---|---|---|---|---|---|---|---|\n' + '\n'.join(rows) + \
     f"\n\n里程碑 14：標稱接近開口改為「物件半寬 + 2 cm」（上限 0.25）後重跑。任務成功＝放置成功且無碰撞；預檢欄為該任務沒有錯誤。全部一致：{'是' if allok else '否'}。"
os.makedirs(f'{B}/out/v2', exist_ok=True)
open(f'{B}/out/v2/consistency_4way.md', 'w', encoding='utf-8').write(md)
json.dump({'all_consistent': allok, 'rows': out}, open(f'{B}/out/v2/consistency_4way.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print(md)
