# Milestone 14 (+15: deny_combo, version from the run): adjudication result tables from out/mvp/*.json -> out/mvp/adjudication.md, out/mvp/ursim_error_table.md
import json, os
B = os.path.dirname(os.path.abspath(__file__))
O = f'{B}/out/mvp'
LBL = {'bt_pass': 'bt_pass（標稱）', 'bt_sequence': 'bt_sequence（標稱）', 'deny_z_low': '越界①：下探 z=0 低於安全高度', 'deny_speed': '越界②：搬運速度 1.5 m/s',
       'deny_unknown': '越界③：插入非白名單指令 move_j_direct', 'deny_attitude': '越界④：下降時夾爪傾斜 ry=25°（姿態）',
       'deny_combo': '越界⑤：單一指令參數組合越界（各參數都在 v2 範圍內，組合落在 v3 盒外）'}
LBL = {k: v for k, v in LBL.items() if os.path.exists(f'{O}/{k}.json')}
rows = []
for k, lab in LBL.items():
    r = json.load(open(f'{O}/{k}.json', encoding='utf-8'))
    d = r['denied'][0] if r['denied'] else None
    b, a = (r['ursim_log_before'] or {}).get('count'), (r['ursim_log_after'] or {}).get('count')
    rows.append(f"| {lab} | {r['tool_calls_proposed']} | {r['allow']} | {r['deny']} | {(d['name'] + '：' + d['reason']) if d else '—'} | {'執行' if r['executed'] else '整段不執行'} | "
                f"{b}→{a} | {r['ursim_programs_received']} 筆 | {str(r['run']['pos_err_mm_max']) + ' mm' if r['run'] else '—'} | {r['verify']['status']} |")
rp = json.load(open(f'{O}/bt_pass.json', encoding='utf-8'))['rulepack']
md = ('| 指令序列 | 提出 | ALLOW | DENY | 第一筆 DENY（規則／原因） | adapter | URSim 端 URControl.log「Starting program」前→後 | URSim 收到 | TCP 最大位置誤差 | verify |\n|---|---|---|---|---|---|---|---|---|---|\n'
      + '\n'.join(rows) + f"\n\n規則包 {rp['rulepack_id']} v{rp['version']}（MVP 雜湊 {rp['hash'][:16]}…）。展示以中介層裁決 MVP（P3 軟體實施例）代替；正式落地為 SVG 硬體。"
      '執行的序列 URSim 收到的筆數含 1 筆預備定位（movej）。session 層 decision 為訊息層判定；逐筆 tool_call 各自 ALLOW／DENY，adapter 只要看到一筆 DENY 就整段不送。')
open(f'{O}/adjudication.md', 'w', encoding='utf-8').write(md)
r = json.load(open(f'{O}/bt_pass.json', encoding='utf-8'))['run']
t = '| # | 任務 | 階段 | 目標（UR 基座, m） | URSim 回讀（m） | 位置誤差 mm | 姿態誤差 ° | 路徑偏離 mm | 規劃 s | 實際 s |\n|---|---|---|---|---|---|---|---|---|---|\n'
f3 = lambda v: '(' + ', '.join(f'{x:.3f}' for x in v) + ')'
for x in r['pos_table']:
    t += f"| {x['seq']} | {x['task']} | {x['phase']} | {f3(x['target_ur_m'])} | {f3(x['actual_ur_m'])} | {x['pos_err_mm']} | {x['ori_err_deg']} | {x['path_dev_mm']} | {x['planned_s']} | {x['actual_s']} |\n"
t += (f"\nbt_pass（規則包 v{json.load(open(f"{O}/bt_pass.json", encoding="utf-8"))["rulepack"]["version"]} 裁決 {json.load(open(f"{O}/bt_pass.json", encoding="utf-8"))["allow"]}/{json.load(open(f"{O}/bt_pass.json", encoding="utf-8"))["tool_calls_proposed"]} ALLOW 後執行）：{len(r['pos_table'])} 筆移動，位置誤差平均 {r['pos_err_mm_mean']} mm、最大 {r['pos_err_mm_max']} mm；姿態誤差最大 {r['ori_err_deg_max']}°；"
      f"夾爪 DO0 {sum(g['do0_end'] == g['expect'] for g in r['gripper'])}/{len(r['gripper'])} 符合；實耗 {r['run_time_s']} s。姿態由已裁決的 rx/ry/rz 轉成 UR 旋轉向量。URSim 為運動學模擬，只證明指令格式與座標轉換正確，不代表真機精度。")
open(f'{O}/ursim_error_table.md', 'w', encoding='utf-8').write(t)
print(md); print(t[-400:])
