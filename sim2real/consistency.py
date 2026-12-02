# 里程碑 13 驗收：GDO（預檢＋沙盒）與 MuJoCo 逐任務判定一致性
# 任務判定 = 成功：GDO 為「預檢該任務無錯誤 且 沙盒放置成功 且 該任務無碰撞」；MuJoCo 為「放置成功 且 無碰撞」
import json, os, sys
from PIL import Image, ImageDraw, ImageFont
B = os.path.dirname(os.path.abspath(__file__))
pre = json.load(open(f'{B}/out/precheck.json', encoding='utf-8'))
CASES = [('bt_pass', 'bt_pass'), ('bt_grasp_miss', 'bt_grasp_miss'), ('bt_collision', 'bt_collision'), ('bt_sequence', 'bt_sequence'), ('bt_sequence_orig', 'bt_sequence_舊抓取點')]
rows, allok = [], True
for case, pk in CASES:
    sb = json.load(open(f'{B}/out/sandbox/{case}.json', encoding='utf-8'))
    mj = json.load(open(f'{B}/out/mujoco/{case}.json', encoding='utf-8'))
    perr = {}
    for it in pre[pk]['items']:
        lv, rest = it.split(' ', 1)
        if lv == 'err': perr.setdefault(int(rest.split(' ')[0][1:]), []).append(rest.split(' ')[1].split('：')[0])
    for i, (s, m) in enumerate(zip(sb['tasks'], mj['tasks']), 1):
        sc = len(s['collisions']) if isinstance(s['collisions'], list) else s['collisions']
        mc = len(m['collisions'])
        g_ok = not perr.get(i) and s.get('placed') and sc == 0
        m_ok = bool(m.get('placed')) and mc == 0
        same = bool(g_ok) == m_ok
        allok &= same
        pe = s.get('placement_error_m'); me = m.get('placement_error_m')
        rows.append(dict(case=case, i=i, target=s['target'],
                         pre='、'.join(perr.get(i, [])) or '通過',
                         sb=f"{s['grasp']}" + (f" {pe*100:.1f}cm" if pe is not None else '') + (f" 碰撞{sc}" if sc else ''),
                         mj=f"{m['grasp']}" + (f" {me*100:.1f}cm" if me is not None else '') + (f" 碰撞{mc}" if mc else ''),
                         g='成功' if g_ok else '失敗', m='成功' if m_ok else '失敗', same=same))
    rows.append(dict(case=case, i='整體', target='', pre=f"錯誤 {pre[pk]['errors']}", sb=sb['summary']['verdict'] + f" {sb['summary']['success']}/{sb['summary']['total']}",
                     mj=mj['summary']['verdict'] + f" {mj['summary']['success']}/{mj['summary']['total']}",
                     g='預檢通過→' + sb['summary']['verdict'] if pre[pk]['errors'] == 0 else '預檢退回', m=mj['summary']['verdict'],
                     same=(pre[pk]['errors'] == 0 and sb['summary']['verdict'] == 'PASS') == (mj['summary']['verdict'] == 'PASS')))
    allok &= rows[-1]['same']
json.dump({'rows': rows, 'all_consistent': allok}, open(f'{B}/out/consistency.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
md = ['| BT | 任務 | 物件 | 預檢 | 沙盒 | MuJoCo | GDO 判定 | MuJoCo 判定 | 一致 |', '|---|---|---|---|---|---|---|---|---|']
for r in rows: md.append(f"| {r['case']} | {r['i']} | {r['target']} | {r['pre']} | {r['sb']} | {r['mj']} | {r['g']} | {r['m']} | {'✔' if r['same'] else '✘'} |")
open(f'{B}/out/consistency.md', 'w', encoding='utf-8').write('\n'.join(md) + f"\n\n全部一致：{'是' if allok else '否'}\n")
print('\n'.join(md)); print('ALL CONSISTENT', allok)
# 表格圖（G_ 截圖）
if len(sys.argv) > 1:
    F = 'C:/Windows/Fonts/msjh.ttc'
    ft, fb, fs = ImageFont.truetype(F, 34, index=1), ImageFont.truetype(F, 22, index=1), ImageFont.truetype(F, 21)
    fsym = ImageFont.truetype('C:/Windows/Fonts/seguisym.ttf', 24)
    cols = [('BT', 220), ('任務', 70), ('物件', 230), ('預檢', 170), ('沙盒（cannon-es）', 260), ('MuJoCo', 300), ('GDO 判定', 190), ('MuJoCo 判定', 150), ('一致', 80)]
    W = sum(c[1] for c in cols) + 60; RH = 40; H = 170 + RH * (len(rows) + 1) + 60
    img = Image.new('RGB', (W, H), (250, 251, 253)); d = ImageDraw.Draw(img)
    d.text((W / 2, 45), '四個 BT（＋修正前 bt_sequence）：GDO 預檢＋沙盒 vs MuJoCo 逐任務一致性', font=ft, fill=(15, 25, 40), anchor='mm')
    d.text((W / 2, 95), '放置門檻 3 cm；沙盒夾取需兩指跨在物件兩側；MuJoCo 為摩擦夾持（力上限 120 N）。GDO 判定＝預檢無錯誤且沙盒放置成功且無碰撞', font=fs, fill=(90, 100, 115), anchor='mm')
    y = 140; x = 30
    d.rectangle([30, y, W - 30, y + RH], fill=(40, 60, 95))
    for name, w in cols: d.text((x + 10, y + RH / 2), name, font=fb, fill=(255, 255, 255), anchor='lm'); x += w
    for k, r in enumerate(rows):
        y += RH; x = 30
        bg = (236, 242, 252) if r['i'] == '整體' else ((255, 255, 255) if k % 2 else (246, 248, 251))
        d.rectangle([30, y, W - 30, y + RH], fill=bg)
        vals = [r['case'] if r['i'] in (1, '整體') and (r['i'] == 1) else ('' if r['i'] != '整體' else ''), str(r['i']), r['target'], r['pre'], r['sb'], r['mj'], r['g'], r['m'], '✔' if r['same'] else '✘']
        for (name, w), v in zip(cols, vals):
            col = (20, 28, 40)
            if name in ('GDO 判定', 'MuJoCo 判定'): col = (30, 140, 80) if ('成功' in v or 'PASS' in v) else (210, 60, 70)
            if name == '一致': col = (30, 140, 80) if v == '✔' else (210, 60, 70)
            d.text((x + 10, y + RH / 2), v, font=fsym if name == '一致' else fb if r['i'] == '整體' or name in ('BT', '一致') else fs, fill=col, anchor='lm'); x += w
    d.text((W / 2, H - 30), f"結果：{'全部一致' if allok else '有不一致'}", font=fb, fill=(30, 140, 80) if allok else (210, 60, 70), anchor='mm')
    img.save(sys.argv[1]); print('saved', sys.argv[1])
