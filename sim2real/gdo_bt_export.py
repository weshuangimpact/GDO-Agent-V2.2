"""GDO BT JSON 匯出（里程碑 12 §3.2）

把 GDO 的候選 BT（Sequence ＋ FindGraspPoint）轉成：
 (a) BehaviorTree.CPP v4 XML：每個 FindGraspPoint 展開成 8 個原子動作（與沙盒的 8 個階段一致），
     並附 <TreeNodesModel> 宣告自訂節點的 port，可直接給 BT.CPP 的 Groot2 / factory 載入。
 (b) 依時間排序的指令 JSON：每一筆是一層 key-value（無巢狀），含 TCP 位姿（位置＋四元數）、夾爪開口、
     速度上限，方便 SVG（矽裁決閘）以固定 key 逐筆解析、比對限制後再放行。

座標約定（寫在輸出檔頭）：
 - GDO／沙盒為 three.js 的 Y-up 右手系（單位 m）；輸出轉成機器人常用的 Z-up：
   x_robot = x_gdo, y_robot = -z_gdo, z_robot = y_gdo（frame_id = "gdo_bin"，原點為料箱中心地面）。
 - rot_euler 依 three.js 'XYZ'（內旋）解讀，輸出四元數 [qx, qy, qz, qw]（ROS 慣例順序）。
 - 真機使用前需以手眼校正（hand-eye）取得 gdo_bin → robot base 的轉換，本工具不處理。
時間：依沙盒 moveTo 的時長模型估算（線速 0.6／0.25 m/s、角速 1.6 rad/s、開合 0.35 m/s、最短 0.15 s）。

用法：python gdo_bt_export.py <bt.json> <out_prefix>   → <out_prefix>.xml、<out_prefix>.commands.json
"""
import hashlib, json, math, sys
from xml.sax.saxutils import quoteattr

SAFE_Y, HOME = 0.7, (0.0, 1.2, 0.0)
SPEED_FAST, SPEED_FINE, ANG_SPEED, GRIP_SPEED = 0.6, 0.25, 1.6, 0.35
GRIP_OPEN = 0.2          # 半開口（單指到 TCP 的距離），全開口 = 2 × 0.2
FORCE_LIMIT_N = 120.0     # 夾持力上限（與 MuJoCo 可行性模型一致；真機依夾爪規格）
PHASES = ['approach', 'descend', 'grasp', 'lift', 'carry', 'place', 'release', 'retreat']
PHASES_ZH = ['接近', '下降', '夾取', '抬升', '搬運', '放置', '釋放', '退回']


def leaves(bt):
    out = []
    def walk(n):
        if isinstance(n, dict):
            if n.get('Node') == 'FindGraspPoint': out.append(n)
            for c in n.get('Nodes', []) or []: walk(c)
    walk(bt)
    return out


def to_robot(p):   # Y-up → Z-up
    x, y, z = p
    return [round(x, 5), round(-z, 5), round(y, 5)]


def quat_xyz(r):
    """three.js Euler 'XYZ' → 四元數（GDO 座標），再轉到 Z-up 座標"""
    a, b, c = [v / 2 for v in r]
    ca, sa, cb, sb, cc, sc = math.cos(a), math.sin(a), math.cos(b), math.sin(b), math.cos(c), math.sin(c)
    # three.js setFromEuler 'XYZ'
    x = sa * cb * cc + ca * sb * sc
    y = ca * sb * cc - sa * cb * sc
    z = ca * cb * sc + sa * sb * cc
    w = ca * cb * cc - sa * sb * sc
    # 座標軸對應 (x, y, z)_gdo → (x, -z, y)_robot：向量部分做同樣對應
    return [round(x, 6), round(-z, 6), round(y, 6), round(w, 6)]


def quat_angle(q0, q1):
    d = abs(sum(a * b for a, b in zip(q0, q1)))
    return 2 * math.acos(min(1.0, d))


def export_xml(bt, name):
    L = leaves(bt)
    body = []
    for i, n in enumerate(L, 1):
        tg = n['Target']
        o = ';'.join(f'{v:g}' for v in n.get('offset_xyz', [0, 0, 0]))
        r = ';'.join(f'{v:g}' for v in n.get('rot_euler', [0, 0, 0]))
        d = ';'.join(f'{v:g}' for v in n.get('drop_xyz', [0, 0, 0]))
        body.append(f'''      <Sequence name="task_{i}_{tg}">
        <FindGraspPoint target="{tg}" offset_xyz="{o}" rot_euler="{r}" drop_xyz="{d}" frame_id="gdo_bin"
                        grasp_pose="{{grasp_pose_{i}}}" pre_grasp_pose="{{pre_grasp_{i}}}" place_pose="{{place_pose_{i}}}" pre_place_pose="{{pre_place_{i}}}" open_width="{{open_w_{i}}}" grasp_width="{{grasp_w_{i}}}"/>
        <MoveLinear name="approach" pose="{{pre_grasp_{i}}}" max_speed="{SPEED_FAST}" gripper_width="{{open_w_{i}}}"/>
        <MoveLinear name="descend" pose="{{grasp_pose_{i}}}" max_speed="{SPEED_FINE}"/>
        <GripperClose name="grasp" width="{{grasp_w_{i}}}" max_force="{FORCE_LIMIT_N:g}"/>
        <MoveLinear name="lift" pose="{{pre_grasp_{i}}}" max_speed="{SPEED_FINE}"/>
        <CheckObjectAttached name="verify_lift" target="{tg}" min_lift="0.2"/>
        <MoveLinear name="carry" pose="{{pre_place_{i}}}" max_speed="{SPEED_FAST}"/>
        <MoveLinear name="place" pose="{{place_pose_{i}}}" max_speed="{SPEED_FINE}"/>
        <GripperOpen name="release" width="{{open_w_{i}}}"/>
        <MoveLinear name="retreat" pose="{{pre_place_{i}}}" max_speed="{SPEED_FAST}"/>
      </Sequence>''')
    sha = hashlib.sha256(json.dumps(bt, ensure_ascii=False, sort_keys=True).encode()).hexdigest()
    return f'''<?xml version="1.0" encoding="UTF-8"?>
<!-- 由 gdo_bt_export.py 從 GDO BT JSON 產生；來源：{name}；bt_sha256={sha} -->
<!-- 每個 FindGraspPoint 展開為 8 個階段（approach／descend／grasp／lift／carry／place／release／retreat），對應 GDO 沙盒與指令 JSON 的 phase -->
<root BTCPP_format="4" main_tree_to_execute="GDO_Main">
  <BehaviorTree ID="GDO_Main">
    <Sequence name="gdo_root">
{chr(10).join(body)}
    </Sequence>
  </BehaviorTree>
  <TreeNodesModel>
    <Action ID="FindGraspPoint">
      <input_port name="target" type="std::string">場景物件 ID（GDO Target）</input_port>
      <input_port name="offset_xyz" type="std::string">抓取點 x;y;z（GDO Y-up，m）</input_port>
      <input_port name="rot_euler" type="std::string">夾爪姿態 Euler XYZ（rad）</input_port>
      <input_port name="drop_xyz" type="std::string">放置點 x;y;z（GDO Y-up，m）</input_port>
      <input_port name="frame_id" type="std::string" default="gdo_bin"/>
      <output_port name="grasp_pose" type="geometry_msgs::msg::PoseStamped"/>
      <output_port name="pre_grasp_pose" type="geometry_msgs::msg::PoseStamped"/>
      <output_port name="place_pose" type="geometry_msgs::msg::PoseStamped"/>
      <output_port name="pre_place_pose" type="geometry_msgs::msg::PoseStamped"/>
      <output_port name="open_width" type="double"/>
      <output_port name="grasp_width" type="double"/>
    </Action>
    <Action ID="MoveLinear">
      <input_port name="pose" type="geometry_msgs::msg::PoseStamped"/>
      <input_port name="max_speed" type="double">TCP 線速上限 m/s</input_port>
      <input_port name="gripper_width" type="double">移動時同步設定的夾爪開口（選填）</input_port>
    </Action>
    <Action ID="GripperClose">
      <input_port name="width" type="double"/>
      <input_port name="max_force" type="double">N</input_port>
    </Action>
    <Action ID="GripperOpen"><input_port name="width" type="double"/></Action>
    <Condition ID="CheckObjectAttached">
      <input_port name="target" type="std::string"/>
      <input_port name="min_lift" type="double">抬升後物件需跟隨的最小高度 m</input_port>
    </Condition>
  </TreeNodesModel>
</root>
'''


def export_commands(bt, name):
    """依時間排序的指令清單：每筆為一層 key-value，SVG 可逐 key 解析"""
    sha = hashlib.sha256(json.dumps(bt, ensure_ascii=False, sort_keys=True).encode()).hexdigest()
    cmds = []
    t = 0.0
    pos, q, grip = list(HOME), quat_xyz([0, 0, 0]), GRIP_OPEN
    prev_hash = '0' * 64

    def push(task_i, target, phase_i, kind, new_pos=None, new_q=None, new_grip=None, speed=None, force=None):
        nonlocal t, pos, q, grip, prev_hash
        p1 = pos if new_pos is None else new_pos
        q1 = q if new_q is None else new_q
        g1 = grip if new_grip is None else new_grip
        dist = math.dist(pos, p1)
        dur = max(dist / speed if speed else 0, quat_angle(q, q1) / ANG_SPEED, abs(g1 - grip) / GRIP_SPEED, 0.15)
        rp, rq = to_robot(p1), q1
        c = {
            'seq': len(cmds) + 1, 't_start_s': round(t, 3), 't_end_s': round(t + dur, 3),
            'task': task_i, 'target': target, 'phase': PHASES[phase_i], 'phase_zh': PHASES_ZH[phase_i],
            'cmd': kind, 'frame_id': 'gdo_bin',
            'tcp_x_m': rp[0], 'tcp_y_m': rp[1], 'tcp_z_m': rp[2],
            'tcp_qx': rq[0], 'tcp_qy': rq[1], 'tcp_qz': rq[2], 'tcp_qw': rq[3],
            'gripper_width_m': round(2 * g1, 4),
            'speed_limit_mps': speed if speed else 0.0,
            'ang_speed_limit_radps': ANG_SPEED,
            'gripper_force_limit_n': force if force else 0.0,
            'prev_hash': prev_hash,
        }
        c['hash'] = hashlib.sha256(json.dumps(c, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
        prev_hash = c['hash']
        cmds.append(c)
        t += dur
        pos, q, grip = list(p1), q1, g1

    for i, n in enumerate(leaves(bt), 1):
        tg = n['Target']
        ox, oy, oz = n.get('offset_xyz', [0, 0, 0])
        dx, dy, dz = n.get('drop_xyz', [0, 0, 0])
        qg, q0 = quat_xyz(n.get('rot_euler', [0, 0, 0])), quat_xyz([0, 0, 0])
        # 開口：沙盒依物件寬度＋餘隙自動計算（需要場景幾何）；匯出時以全開 0.2 為上限，真機由 FindGraspPoint 實作決定
        push(i, tg, 0, 'move_l', [ox, SAFE_Y, oz], qg, GRIP_OPEN, SPEED_FAST)
        push(i, tg, 1, 'move_l', [ox, oy, oz], None, None, SPEED_FINE)
        push(i, tg, 2, 'gripper_close', None, None, 0.0, None, FORCE_LIMIT_N)
        push(i, tg, 3, 'move_l', [ox, SAFE_Y, oz], None, None, SPEED_FINE)
        push(i, tg, 4, 'move_l', [dx, SAFE_Y, dz], q0, None, SPEED_FAST)
        push(i, tg, 5, 'move_l', [dx, dy, dz], None, None, SPEED_FINE)
        push(i, tg, 6, 'gripper_open', None, None, GRIP_OPEN, None)
        push(i, tg, 7, 'move_l', [dx, SAFE_Y, dz], None, None, SPEED_FAST)
    return {
        'format': 'gdo.commands/1', 'source': name, 'bt_sha256': sha,
        'frame_id': 'gdo_bin', 'axes': 'Z-up；x_robot=x_gdo, y_robot=-z_gdo, z_robot=y_gdo；單位 m',
        'quaternion_order': '[qx, qy, qz, qw]；rot_euler 依 three.js XYZ 解讀',
        'note': '每筆指令為單層 key-value，hash = SHA-256(該筆內容含 prev_hash)；SVG 可逐筆驗證限制（速度、力、工作範圍）與雜湊鏈後放行。',
        'total_time_s': round(t, 3), 'count': len(cmds), 'commands': cmds,
    }


if __name__ == '__main__':
    src, prefix = sys.argv[1], sys.argv[2]
    bt = json.load(open(src, encoding='utf-8'))
    bt = {k: v for k, v in bt.items() if not k.startswith('_')}
    name = src.replace('\\', '/').split('/')[-1]
    open(prefix + '.xml', 'w', encoding='utf-8').write(export_xml(bt, name))
    cj = export_commands(bt, name)
    json.dump(cj, open(prefix + '.commands.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print(f'{name}: {len(leaves(bt))} 任務 → {prefix}.xml、{cj["count"]} 筆指令，估計 {cj["total_time_s"]} s')
