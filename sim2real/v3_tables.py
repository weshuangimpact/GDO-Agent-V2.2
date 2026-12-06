# Milestone 15: rulepack v3 tables (from rulepack_meta provenance) -> out/v3/v1_v2_v3.md, attribution.md, sampling.md, boxes.md
import json, os
from collections import Counter
B = os.path.dirname(os.path.abspath(__file__))
p = json.load(open(f'{B}/rulepack_meta/rp-gdo-robot.provenance.json', encoding='utf-8'))
assert p['rulepack'].endswith('v3.0.0.json'), p['rulepack']
V, A = p['v1_v2_v3'], p['attribution']['summary']
O = f'{B}/out/v3'
os.makedirs(O, exist_ok=True)
pc = lambda d: f"{d['blocked']:,}/{d['commands']:,}（{d['rate']:.1%}）"
lk = lambda v, g, k: f"{v['leak'][g][k + '_inside']}/{v['leak'][g][k + '_commands']}"
v1, v2, v3 = V['v1'], V['v2'], V['v3']
s3 = v3['interior_sampling']
rows = [
    ('規則數', v1['rules'], v2['rules'], v3['rules']),
    ('規則盒（MVP tool 名稱）數', f"{v1['boxes']}（指令×階段×物件）", f"{v2['boxes']}（群組；部分依物件拆分）", f"{v3['boxes']}（群組；依物件／階段／偏航拆分）"),
    ('單參數越界誤放', v1['single_param_false_allow'], v2['single_param_false_allow'], v3['single_param_false_allow']),
    ('**盒內失敗指令（a 類，單獨重放即失敗）：訓練**', 'n/a', lk(v2, 'train', 'a'), f"**{lk(v3, 'train', 'a')}**"),
    ('**盒內失敗指令（a 類）：驗證**', 'n/a', lk(v2, 'validation', 'a'), f"**{lk(v3, 'validation', 'a')}**"),
    ('**盒內失敗指令（a 類）：保留測試集（未參與建盒）**', 'n/a', lk(v2, 'test', 'a'), f"**{lk(v3, 'test', 'a')}**"),
    ('**盒內抽樣重放失敗點（角點＋拉丁超立方）**', 'n/a', f"{v2['interior_sampling']['failed']:,}/{v2['interior_sampling']['points']:,}",
     f"**{s3['failed']}/{s3['points']:,}**（建盒過程共 {s3['all_rounds_points']:,} 點，發現失敗 {s3['all_rounds_failed']:,} 點後收窄）"),
    ('第一次碰撞階段的指令落在盒內（舊指標，含 b 類）：訓練／驗證／測試', 'n/a',
     f"{lk(v2, 'train', 'attributed')}／{lk(v2, 'validation', 'attributed')}／{lk(v2, 'test', 'attributed')}",
     f"{lk(v3, 'train', 'attributed')}／{lk(v3, 'validation', 'attributed')}／{lk(v3, 'test', 'attributed')}"),
    ('驗證集安全指令誤擋（寬範圍）', '—', pc(v2['false_block_wide']), pc(v3['false_block_wide'])),
    ('驗證集安全指令誤擋（窄範圍）', v1['false_block_narrow'], pc(v2['false_block_narrow']), pc(v3['false_block_narrow'])),
    ('保留測試集安全指令誤擋（寬範圍）', '—', pc(v2['false_block_test']), pc(v3['false_block_test'])),
    ('標稱指令誤擋', v1['nominal_false_block'], v2['nominal_false_block'], v3['nominal_false_block']),
    ('安全餘裕', '位置 2～3 mm、速度 0.01 m/s、開口 3 mm、力 3 N', '相同＋姿態 0.5°', '相同（未縮小）；收窄時再多留 1 個餘裕'),
]
md = '| 項目 | v1.0.0（里程碑 13） | v2.0.0（里程碑 14） | v3.0.0（里程碑 15） |\n|---|---|---|---|\n' + '\n'.join(f'| {a} | {b} | {c} | {d} |' for a, b, c, d in rows)
md += ('\n\n優先順序：盒內失敗指令必須為 0，誤擋為次要指標（v3 誤擋上升如實列出，沒有為了降低誤擋而放寬盒子）。'
       'v1 的標稱夾爪開口與 v2／v3 不同，v2／v3 的掃描指令無法用 v1 盒子判定，新指標標 n/a。'
       '保留測試集：另一組亂數種子（99）的寬範圍掃描 202 次，完全沒有用於建盒或收窄。')
open(f'{O}/v1_v2_v3.md', 'w', encoding='utf-8').write(md)

# failure attribution
lab = {'a': 'a：單一指令單獨重放即失敗（參數組合在單一指令內）', 'b1': 'b1：每筆單獨都通過，同一任務的指令一起才失敗', 'b2': 'b2：同一任務的指令一起也通過，需前面任務的狀態（序列層級）'}
gs = ['train', 'validation', 'test']
at = '| 類別 | 訓練 | 驗證 | 保留測試 | 合計 | v3 處理 |\n|---|---|---|---|---|---|\n'
for k in ('a', 'b1', 'b2'):
    n = [A['by_set'][g].get(k, 0) for g in gs]
    at += f"| {lab[k]} | {n[0]} | {n[1]} | {n[2]} | {sum(n)} | {'拆分／收窄規則盒，盒內 0 筆' if k == 'a' else '不硬塞進盒子；由模擬前預檢＋物理模擬攔下（能力邊界）'} |\n"
tot = [sum(A['by_set'][g].values()) for g in gs]
at += f"| 失敗任務合計 | {tot[0]} | {tot[1]} | {tot[2]} | {sum(tot)} | |\n"
tg = Counter()
for g in gs:
    for kk, v in A['by_target_class'][g].items(): tg[kk] += v
objs = sorted({k.split('|')[0] for k in tg})
at += '\n| 物件 | a | b1 | b2 |\n|---|---|---|---|\n' + ''.join(f"| {o} | {tg[o + '|a']} | {tg[o + '|b1']} | {tg[o + '|b2']} |\n" for o in objs)
ph = Counter()
for g in gs:
    for kk, v in A['commands_failing_alone_by_phase'][g].items(): ph[kk] += v
at += ('\n歸因方法：失敗任務的 8 筆指令逐一代入同一 BT 的標稱指令序列（其他指令全部標稱），在 MuJoCo 重放；任一筆單獨即失敗 → a；'
       '都通過時，把該任務的指令一起代入 → 失敗為 b1、通過為 b2。重放器與 BT 執行器一致性：' +
       f"{p['replay']['fidelity']['verdict_agree']}/{p['replay']['fidelity']['runs']} 次判定相同、{p['replay']['fidelity']['task_outcome_agree']} 個任務結果相同。"
       f"單獨即失敗的指令階段：{dict(ph)}。")
open(f'{O}/attribution.md', 'w', encoding='utf-8').write(at)

# per-box sampling
fin = p['boxes']['final_check']
rounds = p['boxes']['sampling_rounds']
per_round = {}
for r in rounds:
    for t, v in r['per_box'].items(): per_round.setdefault(t, []).append(v['failed'])
sm = '| 規則盒 | 最終抽樣點 | 失敗 | 建盒過程發現的失敗點（各輪） |\n|---|---|---|---|\n'
for t in sorted(fin):
    sm += f"| {t} | {fin[t]['points']} | {fin[t]['failed']} | {sum(per_round.get(t, []))} |\n"
old = {t: sum(v) for t, v in per_round.items() if t not in fin}
sm += f"| （拆分前的盒子：{'、'.join(sorted(old))}） | — | — | {sum(old.values())} |\n"
sm += (f"| **合計** | **{sum(v['points'] for v in fin.values()):,}** | **{sum(v['failed'] for v in fin.values())}** | {sum(r['failed_points'] for r in rounds):,} |\n"
       f"\n抽樣：每個盒子取其非常數管制參數的全部 2^d 角點（gripper_set 只取實際執行的開口／力）＋每個標稱情境 {p['boxes']['n_lhs_per_context']} 點拉丁超立方，"
       '在該盒涵蓋的每個標稱情境（兩個展示 BT、每個物件／任務）中替換那一筆指令、其他指令全部標稱，用 MuJoCo 重放。'
       f"建盒共 {len(rounds)} 輪：有失敗點就拆分（共用盒依物件；跨階段依階段；同物件不同標稱偏航依偏航）或收窄（邊界移到失敗值內 1 個餘裕），"
       '直到所有點都 PASS；最後再用新亂數種子（4242）對全部盒子重新抽樣一次，0 失敗才收斂。'
       '「建盒過程發現的失敗點」以盒子最後的名稱統計，拆分前的失敗點記在拆分前的名稱下。')
open(f'{O}/sampling.md', 'w', encoding='utf-8').write(sm)

K = [('tcp_x_m', 'x m'), ('tcp_y_m', 'y m'), ('tcp_z_m', 'z m'), ('rx_deg', 'rx°'), ('ry_deg', 'ry°'), ('rz_deg', 'rz°'), ('speed_limit_mps', '速度 m/s'), ('gripper_width_m', '開口 m'), ('gripper_force_limit_n', '力 N')]
def f(b):
    if b is None: return '—'
    return f"= {b['min']:g}" if b['eq'] else f"{b['min']:g} ～ {b['max']:g}"
vb = p['validation_false_block_by_tool']
g = '| 規則盒（tool） | ' + ' | '.join(h for _, h in K) + ' | 驗證誤擋 |\n|' + '---|' * (len(K) + 2) + '\n'
for t, bd in sorted(p['bounds'].items()):
    g += f'| {t} | ' + ' | '.join(f(bd.get(k)) for k, _ in K) + f" | {vb.get(t, {}).get('rate', 0):.0%} |\n"
g += ('\n命名：<群組或 gripper_set__close／__open>[__<階段>][__<物件>][__yaw<偏航，取 15° 倍數>]，依 split：' +
      '；'.join(f'{k}: {"+".join(v)}' for k, v in sorted(p['boxes']['split'].items())) +
      '。每個盒子另有 robot_id = 1001（EQ）與角速度上限（EQ 1.6 rad/s）；缺任何管制參數一律 DENY。驗證誤擋為寬範圍驗證集。')
open(f'{O}/boxes.md', 'w', encoding='utf-8').write(g)
print(md); print(at); print(sm[-600:])
