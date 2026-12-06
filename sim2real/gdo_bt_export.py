"""GDO BT JSON 匯出（里程碑 12 §3.2；里程碑 14 改為指令群組＋純量姿態 rx/ry/rz）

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
GRIP_OPEN = 0.25         # 半開口上限（單指到 TCP 的距離）；里程碑 14 起接近開口依物件計算（見 open_half）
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


# 里程碑 14（規則包 v2）：指令以「群組」命名，每個群組在規則包中有自己的盒子（tool_param_range）
GROUP = {'approach': 'move_approach', 'descend': 'move_grasp', 'grasp': 'gripper_set', 'lift': 'move_transport',
         'carry': 'move_transport', 'place': 'move_place', 'release': 'gripper_set', 'retreat': 'move_retreat'}
GROUPS = ['move_approach', 'move_grasp', 'move_transport', 'move_place', 'move_retreat', 'gripper_set']
# 退回（放置後升回安全高度）獨立成 move_retreat：它的姿態固定 rz = 0，與接近（rz = 物件姿態，例如 90°）是兩群分開的數值
GRIP_CLEAR = 0.02          # 接近開口 = min(GRIP_OPEN_MAX, 物件沿夾爪閉合方向半寬 + 餘隙)；MuJoCo 安全餘隙 0～0.04 m，標稱取中間
GRIP_OPEN_MAX = 0.25
GRIP_CLOSE_BELOW_M = 0.05  # gripper_set：gripper_width_m 小於此值＝閉合（DO0 = 1），否則張開
ATTITUDE_CONVENTION = ('rx_deg／ry_deg／rz_deg：夾爪姿態，gdo_bin Z-up 座標的固定軸 X→Y→Z 旋轉（R = Rz(rz)·Ry(ry)·Rx(rx)，'
                       '即 roll／pitch／yaw），單位度；(0, 0, 0) ＝ 夾爪朝下（工具 z 軸指向 −Z）。rz 範圍 (−180, 180]。')
_SIM = None


def open_half(target, rot):
    """接近／釋放開口（半開口）：與沙盒、MuJoCo 相同公式，物件幾何取自 gdo_mujoco 場景"""
    global _SIM
    import gdo_mujoco as gm
    if _SIM is None: _SIM = gm.Sim()
    hw, _, _ = _SIM.half_width(target, gm.R3(rot))
    return round(min(GRIP_OPEN_MAX, hw + GRIP_CLEAR), 4)


def quat_to_rpy_deg(q):
    x, y, z, w = q
    R = [[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
         [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
         [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]]
    ry = math.asin(max(-1.0, min(1.0, -R[2][0])))
    rx = math.atan2(R[2][1], R[2][2]); rz = math.atan2(R[1][0], R[0][0])
    return [round(math.degrees(v), 3) + 0.0 for v in (rx, ry, rz)]


def rpy_deg_to_quat(rx, ry, rz):
    a, b, c = [math.radians(v) / 2 for v in (rx, ry, rz)]
    ca, sa, cb, sb, cc, sc = math.cos(a), math.sin(a), math.cos(b), math.sin(b), math.cos(c), math.sin(c)
    return [sa * cb * cc - ca * sb * sc, ca * sb * cc + sa * cb * sc, ca * cb * sc - sa * sb * cc, ca * cb * cc + sa * sb * sc]


def tool_name(c, split=()):
    """MVP tool 名稱＝指令群組；SOP 拆分（覆蓋率不足時拆成多個 id）：
    gripper_set 一律依模式拆成 gripper_set__close／gripper_set__open（閉合：寬度 0＋夾持力；張開：開口＋力 0，兩群數值不重疊）。
    split：
      - list／tuple（里程碑 14 v2 格式）：列出的群組加 __<target>
      - dict（里程碑 15 v3 格式）：{基本名稱: [鍵, ...]}，鍵為 'phase'、'target' 或 'yaw'，依序加 __<值>（yaw：rz_deg 四捨五入到 15° 的倍數，例 yaw30）；
        基本名稱為群組名稱或 gripper_set__close／gripper_set__open。例：move_transport → ['phase', 'target'] → move_transport__lift__shaft_top"""
    base = c['cmd']
    if base == 'gripper_set':
        base = 'gripper_set__close' if c['gripper_width_m'] < GRIP_CLOSE_BELOW_M else 'gripper_set__open'
    if isinstance(split, dict):
        keys = split.get(base) or split.get(c['cmd']) or []
    else:
        keys = ['target'] if (base in split or c['cmd'] in split) else []
    def val(k):
        if k == 'yaw': return f"yaw{int(round(c['rz_deg'] / 15.0) * 15)}"   # same object, different nominal yaw (e.g. gear_top_left 0 deg in bt_pass, 30 deg in bt_sequence)
        return str(c[k])
    return '__'.join([base] + [val(k) for k in keys])


def export_commands(bt, name):
    """依時間排序的指令清單：每筆為一層 key-value，SVG 可逐 key 解析"""
    sha = hashlib.sha256(json.dumps(bt, ensure_ascii=False, sort_keys=True).encode()).hexdigest()
    cmds = []
    t = 0.0
    pos, q, grip = list(HOME), quat_xyz([0, 0, 0]), GRIP_OPEN
    prev_hash = '0' * 64

    def push(task_i, target, phase_i, new_pos=None, new_q=None, new_grip=None, speed=None, force=None):
        nonlocal t, pos, q, grip, prev_hash
        p1 = pos if new_pos is None else new_pos
        q1 = q if new_q is None else new_q
        g1 = grip if new_grip is None else new_grip
        dist = math.dist(pos, p1)
        dur = max(dist / speed if speed else 0, quat_angle(q, q1) / ANG_SPEED, abs(g1 - grip) / GRIP_SPEED, 0.15)
        rp, rq = to_robot(p1), q1
        rx, ry, rz = quat_to_rpy_deg(rq)
        c = {
            'seq': len(cmds) + 1, 't_start_s': round(t, 3), 't_end_s': round(t + dur, 3),
            'task': task_i, 'target': target, 'phase': PHASES[phase_i], 'phase_zh': PHASES_ZH[phase_i],
            'cmd': GROUP[PHASES[phase_i]], 'frame_id': 'gdo_bin',
            'tcp_x_m': rp[0], 'tcp_y_m': rp[1], 'tcp_z_m': rp[2],
            'rx_deg': rx, 'ry_deg': ry, 'rz_deg': rz,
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
        rot = n.get('rot_euler', [0, 0, 0])
        qg, q0 = quat_xyz(rot), quat_xyz([0, 0, 0])
        ow = open_half(tg, rot)   # 里程碑 14：標稱接近開口＝物件半寬＋2 cm 餘隙（與沙盒、MuJoCo 同一公式）
        push(i, tg, 0, [ox, SAFE_Y, oz], qg, ow, SPEED_FAST)
        push(i, tg, 1, [ox, oy, oz], None, None, SPEED_FINE)
        push(i, tg, 2, None, None, 0.0, None, FORCE_LIMIT_N)
        push(i, tg, 3, [ox, SAFE_Y, oz], None, None, SPEED_FINE)
        push(i, tg, 4, [dx, SAFE_Y, dz], q0, None, SPEED_FAST)
        push(i, tg, 5, [dx, dy, dz], None, None, SPEED_FINE)
        push(i, tg, 6, None, None, ow, None)
        push(i, tg, 7, [dx, SAFE_Y, dz], None, None, SPEED_FAST)
    return {
        'format': 'gdo.commands/2', 'source': name, 'bt_sha256': sha,
        'frame_id': 'gdo_bin', 'axes': 'Z-up；x_robot=x_gdo, y_robot=-z_gdo, z_robot=y_gdo；單位 m',
        'groups': GROUPS, 'phase_to_group': GROUP,
        'attitude_convention': ATTITUDE_CONVENTION,
        'quaternion_order': '[qx, qy, qz, qw]；rot_euler 依 three.js XYZ 解讀。四元數僅供 ROS／BT.CPP 參考：送交裁決的指令不含四元數，URSim 轉譯由已裁決的 rx/ry/rz 計算',
        'gripper_rule': f'gripper_set：gripper_width_m < {GRIP_CLOSE_BELOW_M} 為閉合，其餘為張開',
        'note': '每筆指令為單層 key-value，hash = SHA-256(該筆內容含 prev_hash)；SVG 可逐筆驗證限制（速度、力、工作範圍、姿態）與雜湊鏈後放行。',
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
