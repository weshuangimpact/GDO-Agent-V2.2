# 指令流程圖（SIM2REAL_RESEARCH.md 用）：GDO → 驗證 → 匯出 → SVG 矽裁決閘 → Adapter → 模擬器／真機
from PIL import Image, ImageDraw, ImageFont
W, H = 1800, 980
img = Image.new('RGB', (W, H), (250, 251, 253))
d = ImageDraw.Draw(img)
F = 'C:/Windows/Fonts/msjh.ttc'
ft = ImageFont.truetype(F, 30, index=1); fb = ImageFont.truetype(F, 22, index=1); fs = ImageFont.truetype(F, 18)

def box(x, y, w, h, title, lines, fill, edge):
    d.rounded_rectangle([x, y, x + w, y + h], 16, fill=fill, outline=edge, width=3)
    d.text((x + w / 2, y + 26), title, font=fb, fill=(20, 28, 40), anchor='mm')
    for i, s in enumerate(lines):
        d.text((x + w / 2, y + 60 + i * 26), s, font=fs, fill=(60, 70, 85), anchor='mm')
    return (x, y, w, h)

def arrow(p0, p1, color=(70, 90, 120), label=None, dash=False, lo=(0, -16)):
    import math
    if dash:
        n = int(math.dist(p0, p1) // 14)
        for i in range(0, n, 2):
            a = (p0[0] + (p1[0] - p0[0]) * i / n, p0[1] + (p1[1] - p0[1]) * i / n)
            b = (p0[0] + (p1[0] - p0[0]) * (i + 1) / n, p0[1] + (p1[1] - p0[1]) * (i + 1) / n)
            d.line([a, b], fill=color, width=3)
    else:
        d.line([p0, p1], fill=color, width=4)
    ang = math.atan2(p1[1] - p0[1], p1[0] - p0[0])
    s = 16
    d.polygon([p1, (p1[0] - s * math.cos(ang - 0.4), p1[1] - s * math.sin(ang - 0.4)), (p1[0] - s * math.cos(ang + 0.4), p1[1] - s * math.sin(ang + 0.4))], fill=color)
    if label:
        d.text(((p0[0] + p1[0]) / 2 + lo[0], (p0[1] + p1[1]) / 2 + lo[1]), label, font=fs, fill=color, anchor='mm')

d.text((W / 2, 40), 'GDO Sim-to-Real 指令流程（里程碑 12 建議架構）', font=ft, fill=(15, 25, 40), anchor='mm')
d.text((W / 2, 78), '實線＝本次已實作／驗證；虛線＝待決定或需外部平台', font=fs, fill=(90, 100, 115), anchor='mm')
BL, BLE = (232, 241, 255), (59, 130, 255)
GR, GRE = (230, 248, 238), (46, 160, 90)
OR, ORE = (255, 243, 228), (230, 140, 40)
GY, GYE = (240, 242, 246), (140, 150, 165)
RD, RDE = (255, 236, 238), (220, 70, 90)
# 第一列：GDO 既有
box(40, 120, 300, 150, '① 語意目標', ['Goal 一句話', 'Step 2 goal_clauses'], BL, BLE)
box(400, 120, 300, 150, '② 候選 BT（JSON）', ['Step 1～4 產生', 'FindGraspPoint 序列'], BL, BLE)
box(760, 120, 300, 150, '③ 治理裁決 Step 5', ['靜態預檢', 'ALLOW／REJECT'], BL, BLE)
box(1120, 120, 300, 150, '④ 3D 沙盒（cannon-es）', ['目標達成對照', '快速、黏附式夾取'], BL, BLE)
box(1480, 120, 280, 150, '⑤ 證據鏈', ['report SHA-256', 'evidence.jsonl'], BL, BLE)
arrow((340, 195), (400, 195)); arrow((700, 195), (760, 195)); arrow((1060, 195), (1120, 195), label='ALLOW', lo=(0, -22)); arrow((1420, 195), (1480, 195))
# 第二列：本次新增
box(1120, 360, 300, 170, '⑥ MuJoCo 物理複驗', ['摩擦夾持（不黏附）', '軟接觸、碰撞力', 'Windows CPU headless'], GR, GRE)
box(640, 360, 380, 170, '⑦ gdo_bt_export.py', ['(a) BehaviorTree.CPP v4 XML', '(b) 時間排序指令 JSON', 'TCP 位姿＋夾爪＋速度上限'], GR, GRE)
arrow((1270, 270), (1270, 360), color=(46, 160, 90), label='同一份 BT', lo=(-62, 0))
arrow((1420, 445), (1620, 445), color=(46, 160, 90)); arrow((1620, 445), (1620, 270), color=(46, 160, 90), label='報告', lo=(-32, 0))
arrow((850, 270), (830, 360), color=(46, 160, 90), label='ALLOW 才匯出', lo=(-80, 0))
# 第三列：SVG 與 adapter
box(560, 610, 540, 170, '⑧ SVG 矽裁決閘（硬體）', ['逐筆以 key 解析單層 JSON 指令', '檢查速度／力／工作範圍＋hash 鏈', '放行或阻擋（E-Stop）'], OR, ORE)
arrow((830, 530), (830, 610), color=(230, 140, 40), label='指令 JSON（key-value）', lo=(-125, 0))
box(40, 610, 440, 170, '⑨ Adapter（唯一出口）', ['JSON → 廠商格式', 'TMscript／URScript／RTDE', '或 ROS 2 MoveIt（CDR）'], GY, GYE)
arrow((560, 695), (480, 695), color=(140, 150, 165), label='放行', dash=True, lo=(0, -20))
box(40, 840, 440, 120, '⑩ 廠商模擬器', ['TMflow Simulator／URSim（Docker）', 'HIWIN HRSS（未確認）'], GY, GYE)
box(560, 840, 540, 120, '⑪ 真機'.replace('⑪', '(11)'), ['達明 TM／上銀 HIWIN／UR', '需手眼校正 gdo_bin → base'], RD, RDE)
arrow((260, 780), (260, 840), color=(140, 150, 165), dash=True)
arrow((420, 780), (700, 840), color=(140, 150, 165), dash=True)
box(1180, 610, 580, 350, '待 Wes 決定', ['• 第一個對接廠商：達明 TM 或 上銀 HIWIN', '• SVG 擺在 Adapter 前（建議）', '  或改為解析 ROS 2 CDR', '• 是否啟用 WSL2 Ubuntu＋Docker', '  跑 URSim／ROS 2 Humble／MoveIt 2', '• 高擬真（Isaac Sim）需 RTX GPU：', '  租用 Taipei-1／TWCC 或採購', '• 真機前的安全評估（ISO 10218）', '• 真機執行紀錄回寫證據鏈的格式'], (255, 255, 255), (120, 130, 150))
img.save('C:/agent/gdo/sim2real/fig_command_flow.png')
print('ok')
