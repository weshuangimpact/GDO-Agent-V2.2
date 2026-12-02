# Milestone 14: v1 vs v2 coverage table and per-group rule boxes (from rulepack_meta provenance) -> out/v2/v1_vs_v2.md, out/v2/groups.md
import json, os
B = os.path.dirname(os.path.abspath(__file__))
p = json.load(open(f'{B}/rulepack_meta/rp-gdo-robot.provenance.json', encoding='utf-8'))
v1p = json.load(open(f'{B}/rulepacks_archive/rp-gdo-robot.v1.0.0.provenance.json', encoding='utf-8'))
c, c1, cmp = p['coverage'], v1p['coverage'], p['v1_vs_v2']
rows = [
    ('規則數', cmp['v1']['rules'], cmp['v2']['rules']),
    ('規則盒（MVP tool 名稱）數', f"{cmp['v1']['tools']}（指令×階段×物件）", f"{cmp['v2']['tools']}"),
    ('指令群組數', '—（未分組）', '6（move_approach、move_grasp、move_transport、move_place、move_retreat、gripper_set）'),
    ('SOP 拆分', '—', 'gripper_set 依開／合拆 2 個；move_grasp、move_place、move_retreat 依物件拆分'),
    ('訓練模擬次數（MuJoCo）', f"{cmp['v1']['train_runs']}", f"{c['train_runs']}（窄範圍 642＋寬範圍 642，PASS {c['train_pass_runs']}）"),
    ('越界指令誤放', f"{c1['false_allow']}/{c1['violation_commands']}", f"{c['false_allow']}/{c['violation_commands']}"),
    ('標稱指令誤擋', f"{c1['nominal_false_block']}/{c1['nominal_commands']}", f"{c['nominal_false_block']}/{c['nominal_commands']}"),
    ('驗證集安全指令誤擋（寬範圍，與寬範圍訓練同分布）', '—', f"{c['validation_false_block']}/{c['validation_safe_commands']}（{c['validation_false_block_rate']:.1%}）"),
    ('驗證集安全指令誤擋（窄範圍）', f"{c1['validation_false_block']}/{c1['validation_safe_commands']}（{c1['validation_false_block_rate']:.1%}，v1 驗證集）", f"{c['validation_b_false_block']}/{c['validation_b_safe_commands']}（{c['validation_b_false_block_rate']:.1%}）"),
    ('標稱值落在邊界的例外', '12 處（不內縮）', '0（全部內縮；夾爪標稱開口移到安全區中間）'),
    ('姿態管制', '無', 'rx_deg／ry_deg／rz_deg（tool_param_range；傾斜 rx、ry 為 EQ 0）'),
    ('安全餘裕', '位置 2～3 mm、速度 0.01 m/s、開口 3 mm、力 3 N', '相同（未縮小）；新增姿態 0.5°'),
    ('模擬失敗指令落在盒內（新增指標）', '未量測', f"訓練 {c['sim_failure_allowed_train']}/{c['sim_failure_commands_train']}、驗證 {c['sim_failure_allowed_validation']}/{c['sim_failure_commands_validation']}"),
]
md = '| 項目 | v1.0.0（里程碑 13） | v2.0.0（里程碑 14） |\n|---|---|---|\n' + '\n'.join(f'| {a} | {b} | {d} |' for a, b, d in rows)
md += ('\n\n越界指令：每個管制參數推出模擬安全範圍 1 cm／10%／2°，加上傾斜、非白名單指令、錯誤機器人編號、缺參數。'
       '模擬失敗指令：模擬失敗的任務中，第一次碰撞所在階段的指令（抓空歸到下降、放置誤差歸到放置）；多為參數組合造成，單一參數的上下限盒子無法排除。')
os.makedirs(f'{B}/out/v2', exist_ok=True)
open(f'{B}/out/v2/v1_vs_v2.md', 'w', encoding='utf-8').write(md)
K = [('tcp_x_m', 'x m'), ('tcp_y_m', 'y m'), ('tcp_z_m', 'z m'), ('rx_deg', 'rx°'), ('ry_deg', 'ry°'), ('rz_deg', 'rz°'), ('speed_limit_mps', '速度 m/s'), ('gripper_width_m', '開口 m'), ('gripper_force_limit_n', '力 N')]
def f(b):
    if b is None: return '—'
    if b['eq']: return f"= {b['min']:g}"
    return f"{b['min']:g} ～ {b['max']:g}"
vb = c['validation_false_block_by_tool']
g = '| 規則盒（tool） | ' + ' | '.join(h for _, h in K) + ' | 驗證誤擋 |\n|' + '---|' * (len(K) + 2) + '\n'
for t, bd in p['bounds'].items():
    g += f'| {t} | ' + ' | '.join(f(bd.get(k)) for k, _ in K) + f" | {vb.get(t, {}).get('rate', 0):.0%} |\n"
g += '\n每個盒子另有 robot_id = 1001（EQ）與角速度上限（EQ 1.6 rad/s）；缺任何管制參數一律 DENY。姿態慣例：gdo_bin Z-up 固定軸 X→Y→Z（R = Rz·Ry·Rx），度；(0,0,0) 為夾爪朝下。驗證誤擋為寬範圍驗證集。'
open(f'{B}/out/v2/groups.md', 'w', encoding='utf-8').write(g)
print(md); print(g)
