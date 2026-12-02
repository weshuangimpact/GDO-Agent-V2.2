"""GDO BT → MuJoCo 可行性驗證（里程碑 12 §3.1）

把 GDO 3D 沙盒（three.js + cannon-es）的場景搬到 MuJoCo，以同一份 BT JSON 執行 headless 模擬，
輸出與沙盒報告相同欄位（grasp / placed / placement_error_m / collisions），方便逐任務對照。

與沙盒的主要差異（刻意的）：
- 沙盒夾取成功後用 LockConstraint 把物件「黏」在夾爪上；這裡改成兩指位置控制＋力上限，
  物件只靠摩擦被夾住（elliptic 摩擦錐、impratio=10），抬升時可能滑落 → 更接近真實夾爪。
- 夾爪本體是自由剛體，用 weld 等式約束跟隨 mocap 目標（軟約束），撞牆時會真的產生接觸力。
座標：沙盒為 Y-up（three.js），MuJoCo 為 Z-up；轉換 (x, y, z)_three → (x, -z, y)_mujoco。

用法：python gdo_mujoco.py <bt.json> [--render out_prefix] [--json out.json]
"""
import argparse, json, math, os, sys
import numpy as np
import mujoco

# ---------------- 沙盒常數（取自 desktop/app/preview.js） ----------------
BIN_FLOOR_TOP = 0.02
SAFE_Y = 0.7
HOME = (0, 1.2, 0)
SPEED_FAST, SPEED_FINE, ANG_SPEED, GRIP_SPEED = 0.6, 0.25, 1.6, 0.35
GRIP_OPEN, GRIP_MIN, GRIP_CLEAR = 0.25, 0.012, 0.02   # 里程碑 14：餘隙安全範圍 0～0.04 m（-0.005／0.045 失敗），標稱取中間 0.02；上限 0.25
FINGER_T, FINGER_H, FINGER_D = 0.018, 0.115, 0.06
FINGER_CY = (-0.025 + 0.09) / 2
PALM_Y = 0.11
OBJECT_DEFS = [
    ('gear_top_left', 'gear', (-0.4, BIN_FLOOR_TOP + 0.015, -0.28), 2, (0, 0, 0)),
    ('gear_bottom_left', 'gear', (-0.4, BIN_FLOOR_TOP + 0.015, 0.28), 2, (0, 0, 0)),
    ('gear_top_right', 'gear', (0.4, BIN_FLOOR_TOP + 0.015, -0.28), 2, (0, 0, 0)),
    ('shaft_top', 'shaft', (0.0, BIN_FLOOR_TOP + 0.025, -0.38), 1.5, (0, 0, math.pi / 2)),
    ('shaft_bottom', 'shaft', (0.0, BIN_FLOOR_TOP + 0.025, 0.38), 1.5, (0, 0, math.pi / 2)),
    ('shaft_right', 'shaft', (0.42, BIN_FLOOR_TOP + 0.025, 0.1), 1.5, (math.pi / 2, 0, 0)),
    ('spring_top_left', 'spring', (-0.18, BIN_FLOOR_TOP + 0.04, -0.15), 1, (math.pi / 2, math.pi / 4, 0)),
    ('spring_bottom_left', 'spring', (-0.18, BIN_FLOOR_TOP + 0.04, 0.15), 1, (math.pi / 2, -math.pi / 4, 0)),
    ('spring_top_right', 'spring', (0.22, BIN_FLOOR_TOP + 0.04, -0.15), 1, (math.pi / 2, -math.pi / 4, 0)),
    ('spring_bottom_center', 'spring', (0.1, BIN_FLOOR_TOP + 0.04, 0.22), 1, (0, 0, math.pi / 2)),
    ('central_t_assembly', 't', (0, BIN_FLOOR_TOP + 0.1, 0), 5, (0, 0, 0)),
]
BIN = [('bin_floor', (0, 0.01, 0), (1.2, 0.02, 0.9)), ('bin_wall_n', (0, 0.15, -0.45), (1.2, 0.3, 0.02)),
       ('bin_wall_s', (0, 0.15, 0.45), (1.2, 0.3, 0.02)), ('bin_wall_w', (-0.6, 0.15, 0), (0.02, 0.3, 0.9)),
       ('bin_wall_e', (0.6, 0.15, 0), (0.02, 0.3, 0.9))]

M = np.array([[1, 0, 0], [0, 0, -1], [0, 1, 0]], float)   # three(Y-up) → mujoco(Z-up)
def p3(v): return M @ np.asarray(v, float)
def euler_xyz(r):   # three.js Euler 'XYZ' → 旋轉矩陣
    a, b, c = r
    Rx = np.array([[1, 0, 0], [0, math.cos(a), -math.sin(a)], [0, math.sin(a), math.cos(a)]])
    Ry = np.array([[math.cos(b), 0, math.sin(b)], [0, 1, 0], [-math.sin(b), 0, math.cos(b)]])
    Rz = np.array([[math.cos(c), -math.sin(c), 0], [math.sin(c), math.cos(c), 0], [0, 0, 1]])
    return Rx @ Ry @ Rz
def R3(r): return M @ euler_xyz(r) @ M.T          # 同一個旋轉在 MuJoCo 座標下
def quat(R):
    q = np.zeros(4); mujoco.mju_mat2Quat(q, np.asarray(R, float).flatten()); return q
def f(v): return ' '.join(f'{x:.5f}' for x in v)


def build_xml():
    objs = []
    for oid, kind, pos, mass, rot in OBJECT_DEFS:
        R = R3(rot)
        if kind == 't':
            # 參考點＝沙盒 def.pos（BT 的座標基準）；box 中心在參考點 +0.1 m（沿 x），藍色圓柱在 -0.05 m
            geoms = (f'<geom name="{oid}_box" type="box" size="0.08 0.15 0.1" pos="0.1 0 0" rgba=".55 .58 .61 1" mass="{mass*0.8:.3f}"/>'
                     f'<geom name="{oid}_cyl" type="cylinder" size="0.06 0.075" pos="-0.05 0 0" zaxis="1 0 0" rgba=".12 .44 1 1" mass="{mass*0.2:.3f}"/>')
        else:
            r, hh = {'gear': (0.12, 0.015), 'shaft': (0.025, 0.2), 'spring': (0.04, 0.125)}[kind]
            # cannon Cylinder 軸為本體 Y → MuJoCo 本體 z（M 把 y 對到 z）
            geoms = f'<geom name="{oid}_g" type="cylinder" size="{r} {hh}" rgba=".62 .66 .7 1" mass="{mass}"/>'
        objs.append(f'<body name="{oid}" pos="{f(p3(pos))}" quat="{f(quat(R))}"><freejoint name="{oid}_j"/>{geoms}</body>')
    walls = ''.join(f'<geom name="{n}" type="box" pos="{f(p3(c))}" size="{f(np.abs(M @ np.array(s)) / 2)}" rgba=".6 .75 .9 {0.9 if n=="bin_floor" else 0.35}"/>' for n, c, s in BIN)
    # 夾爪：本地 x＝開合方向、本地 z＝向上（對應沙盒 y）；TCP 在本體原點
    fz, pz = FINGER_CY, PALM_Y
    return f"""<mujoco model="gdo_bin">
  <option timestep="0.002" integrator="implicitfast" cone="elliptic" impratio="10" gravity="0 0 -9.81"/>
  <visual><global offwidth="1280" offheight="720"/><quality shadowsize="4096"/></visual>
  <default><geom friction="0.6 0.01 0.001" condim="4" solref="0.004 1"/></default>
  <asset><texture name="grid" type="2d" builtin="checker" rgb1=".14 .16 .2" rgb2=".1 .12 .15" width="512" height="512"/>
    <material name="grid" texture="grid" texrepeat="12 12"/></asset>
  <worldbody>
    <light pos="0 0 3" dir="0 0 -1" diffuse=".9 .9 .9" castshadow="true"/>
    <light pos="1.5 -1.5 2.5" dir="-1 1 -1.4" diffuse=".4 .4 .45"/>
    <geom name="ground" type="plane" size="4 4 .1" material="grid"/>
    {walls}
    {''.join(objs)}
    <body name="target" mocap="true" pos="{f(p3(HOME))}"/>
    <body name="hand" pos="{f(p3(HOME))}" gravcomp="1">
      <freejoint name="hand_j"/>
      <geom name="palm" type="box" pos="0 0 {pz:.4f}" size="0.09 0.03 0.02" rgba=".17 .2 .25 1" mass="1"/>
      <geom name="rod" type="box" pos="0 0 0.5" size="0.0225 0.0225 0.35" rgba=".17 .2 .25 1" mass="0.5" contype="0" conaffinity="0"/>
      <body name="finger_l" gravcomp="1"><joint name="fl" type="slide" axis="1 0 0" range="-0.25 0" damping="40"/>
        <geom name="finger_l_g" type="box" pos="{-FINGER_T/2:.4f} 0 {fz:.4f}" size="{FINGER_T/2} {FINGER_D/2} {FINGER_H/2}" friction="1.0 0.02 0.002" rgba="1 .6 .24 1" mass="0.2"/></body>
      <body name="finger_r" gravcomp="1"><joint name="fr" type="slide" axis="1 0 0" range="0 0.25" damping="40"/>
        <geom name="finger_r_g" type="box" pos="{FINGER_T/2:.4f} 0 {fz:.4f}" size="{FINGER_T/2} {FINGER_D/2} {FINGER_H/2}" friction="1.0 0.02 0.002" rgba="1 .6 .24 1" mass="0.2"/></body>
    </body>
  </worldbody>
  <equality><weld body1="target" body2="hand" solref="0.01 1"/></equality>
  <contact><exclude body1="hand" body2="finger_l"/><exclude body1="hand" body2="finger_r"/></contact>
  <actuator>
    <position name="act_l" joint="fl" kp="3000" forcerange="-{FORCE_LIMIT_N:g} {FORCE_LIMIT_N:g}" ctrlrange="-0.25 0"/>
    <position name="act_r" joint="fr" kp="3000" forcerange="-{FORCE_LIMIT_N:g} {FORCE_LIMIT_N:g}" ctrlrange="0 0.25"/>
  </actuator>
</mujoco>"""


FORCE_LIMIT_N = 120.0   # 夾持力上限（N）；sim_to_rule.py 擾動掃描時改寫
PLACE_TOL = 0.03   # 里程碑 13：與沙盒一致，由 12 cm 收緊為 3 cm
GRIP_MODE = os.environ.get('GDO_GRIP_MODE', 'close')
def grip_target(hw):
    """close：一路合到 0、碰到物件後由力上限（120 N）停住（真實平行夾爪的行為，預設）
    squeeze：合到「物件包圍盒沿夾爪軸半寬 − 2 cm」（里程碑 12 第一版的簡化模型）"""
    return 0.0 if GRIP_MODE == 'close' else max(0.0, hw - 0.02)


class Sim:
    def __init__(self, render=None):
        self.m = mujoco.MjModel.from_xml_string(build_xml())
        self.d = mujoco.MjData(self.m)
        self.grip = GRIP_OPEN
        self.set_grip(GRIP_OPEN)
        self.d.qpos[self.m.jnt_qposadr[self.m.joint('fl').id]] = -GRIP_OPEN
        self.d.qpos[self.m.jnt_qposadr[self.m.joint('fr').id]] = GRIP_OPEN
        mujoco.mj_forward(self.m, self.d)
        self.pos = np.array(p3(HOME)); self.R = np.eye(3)
        self.gripper_geoms = {self.m.geom(n).id for n in ('palm', 'finger_l_g', 'finger_r_g')}
        self.wall_geoms = {self.m.geom(n).id: n for n, _, _ in BIN}
        self.obj_of_geom = {g: self.m.body(self.m.geom_bodyid[g]).name for g in range(self.m.ngeom)
                            if self.m.body(self.m.geom_bodyid[g]).name in {o[0] for o in OBJECT_DEFS}}
        self.touching = set(); self.last_seen = {}; self.events = []; self.cur_target = None; self.t = 0.0
        self.render = render; self.frames = {}
        # 等待物件落定
        self.step_for(0.5, settle=True)

    def set_grip(self, half):
        self.grip = half
        self.d.ctrl[0], self.d.ctrl[1] = -half, half

    def body_ref(self, name):   # 參考點（沙盒 refPos）＝MuJoCo body 原點
        return self.d.xpos[self.m.body(name).id].copy()

    def half_width(self, name, R):
        """沙盒 halfWidthAlongGripX：物件 AABB 投影到夾爪 x 軸的半寬"""
        bid = self.m.body(name).id
        lo, hi = np.full(3, 1e9), np.full(3, -1e9)
        for g in range(self.m.ngeom):
            if self.m.geom_bodyid[g] != bid: continue
            c, h = self.m.geom_aabb[g][:3], self.m.geom_aabb[g][3:]
            Rg = self.d.geom_xmat[g].reshape(3, 3)
            for sx in (-1, 1):
                for sy in (-1, 1):
                    for sz in (-1, 1):
                        w = self.d.geom_xpos[g] + Rg @ (c + h * np.array([sx, sy, sz]))
                        lo, hi = np.minimum(lo, w), np.maximum(hi, w)
        hx, hy, hz = (hi - lo) / 2
        ax = R @ np.array([1, 0, 0])
        return max(GRIP_MIN, abs(ax[0]) * hx + abs(ax[1]) * hy + abs(ax[2]) * hz), lo, hi

    def contacts(self):
        now = set()
        for i in range(self.d.ncon):
            c = self.d.contact[i]
            a, b = c.geom1, c.geom2
            for g, o in ((a, b), (b, a)):
                if g in self.gripper_geoms:
                    if o in self.wall_geoms: now.add(self.wall_geoms[o])
                    elif o in self.obj_of_geom and self.obj_of_geom[o] != self.cur_target: now.add(self.obj_of_geom[o])
        # 去抖動：同一對接觸在 0.2 s 內斷續出現只算一次碰撞事件（接觸點在穿透邊界會閃爍）
        for other in now:
            if self.t - self.last_seen.get(other, -1e9) > 0.2:
                self.events.append({'t': round(self.t, 3), 'task_target': self.cur_target, 'with': other, 'phase': getattr(self, 'phase', None)})
            self.last_seen[other] = self.t
        self.touching = now

    def step_for(self, dur, settle=False):
        n = max(1, int(round(dur / self.m.opt.timestep)))
        for _ in range(n):
            mujoco.mj_step(self.m, self.d)
            self.t += self.m.opt.timestep
            if not settle: self.contacts()

    def move_to(self, pos3, R, speed, grip=None):
        """沙盒 moveTo：直線＋旋轉插值，時長＝max(距離/線速, 角度/角速, 開合/開合速, 0.15)"""
        p1 = p3(pos3)
        p0, R0, g0 = self.pos.copy(), self.R.copy(), self.grip
        g1 = g0 if grip is None else grip
        q0, q1 = quat(R0), quat(R)
        dq = np.zeros(4); qi = q0.copy(); qi[1:] *= -1; mujoco.mju_mulQuat(dq, q1, qi)
        ang = 2 * math.acos(min(1, abs(dq[0])))
        dur = max(np.linalg.norm(p1 - p0) / speed, ang / ANG_SPEED, abs(g1 - g0) / GRIP_SPEED, 0.15)
        steps = int(round(dur / 0.01))
        for k in range(1, steps + 1):
            s = k / steps
            self.d.mocap_pos[0] = p0 + (p1 - p0) * s
            qs = q0 * (1 - s) + (q1 if np.dot(q0, q1) >= 0 else -q1) * s
            self.d.mocap_quat[0] = qs / np.linalg.norm(qs)
            self.set_grip(g0 + (g1 - g0) * s)
            self.step_for(0.01)
        self.pos, self.R = p1, R

    def snap(self, key, cam):
        if not self.render: return
        self.render.update_scene(self.d, camera=cam)
        self.frames[key] = self.render.render().copy()

    def run_task(self, i, node, cam=None):
        tg = node['Target']
        self.cur_target = tg
        ox, oy, oz = node.get('offset_xyz', [0, 0, 0]); dx, dy, dz = node.get('drop_xyz', [0, 0, 0])
        R = R3(node.get('rot_euler', [0, 0, 0])); R0 = np.eye(3)
        t0 = self.t; ev0 = len(self.events)
        hw0, lo, hi = self.half_width(tg, R)
        open_w = min(GRIP_OPEN, hw0 + GRIP_CLEAR)
        res = {'index': i, 'target': tg}
        self.phase = 'approach'   # 里程碑 14：碰撞事件記錄所在階段（Sim-to-Rule 用來歸因失敗指令）
        self.move_to([ox, SAFE_Y, oz], R, SPEED_FAST, open_w)
        self.phase = 'descend'
        self.move_to([ox, oy, oz], R, SPEED_FINE)
        # 夾取前檢查：TCP 在物件包圍盒內（容許 3 cm，同沙盒）
        tcp = self.d.xpos[self.m.body('hand').id]
        inside = bool(np.all(tcp >= lo - 0.03) and np.all(tcp <= hi + 0.03))
        if cam:   # 近拍夾取瞬間（鏡頭對準 TCP）
            hw_, _, _ = self.half_width(tg, R)
            self.move_to([ox, oy, oz], R, SPEED_FINE, grip_target(hw_)); self.step_for(0.15)
            c2 = mujoco.MjvCamera(); c2.lookat[:] = tcp; c2.distance = 0.85; c2.azimuth = float(os.environ.get('GDO_CLOSE_AZ', cam.azimuth)); c2.elevation = float(os.environ.get('GDO_CLOSE_EL', -28))
            self.snap(f'grasp{i + 1}', c2)
        if not inside:
            res.update(grasp='MISS', placed=False, reason='TCP 不在目標包圍盒內')
        else:
            hw, _, _ = self.half_width(tg, R)
            self.phase = 'grasp'
            self.move_to([ox, oy, oz], R, SPEED_FINE, grip_target(hw))   # 依夾爪模式決定目標開口，由力上限決定夾持力
            self.step_for(0.15)
            y0 = self.body_ref(tg)[2]
            self.phase = 'lift'
            self.move_to([ox, SAFE_Y, oz], R, SPEED_FINE)
            lift = self.body_ref(tg)[2] - y0
            res['lift_m'] = round(float(lift), 4)
            if lift < 0.2:
                res.update(grasp='MISS', placed=False, reason=f'物件未跟隨上升（Δz={lift:.3f} m）')
                self.move_to([ox, SAFE_Y, oz], R, SPEED_FAST, open_w)
            else:
                res['grasp'] = 'OK'
                self.phase = 'carry'
                self.move_to([dx, SAFE_Y, dz], R0, SPEED_FAST)
                if cam and i == 1: self.snap('carry', cam)
                slip = float(np.linalg.norm(self.body_ref(tg) - (self.pos + np.array([0, 0, 0]))))
                self.phase = 'place'
                self.move_to([dx, dy, dz], R0, SPEED_FINE)
                self.phase = 'release'
                self.move_to([dx, dy, dz], R0, SPEED_FINE, open_w)
                self.phase = 'retreat'
                self.move_to([dx, SAFE_Y, dz], R0, SPEED_FAST)
                self.step_for(0.6)
                rp = self.body_ref(tg)   # mujoco: x, y=-z3, z=y3
                err = math.hypot(rp[0] - dx, -rp[1] - dz)
                res.update(placement_error_m=round(err, 4), placed=err < PLACE_TOL, carry_offset_m=round(slip, 4))
        res['cycle_time_s'] = round(self.t - t0, 2)
        res['collisions'] = self.events[ev0:]
        return res


def leaves(bt):
    out = []
    def walk(n):
        if isinstance(n, dict):
            if n.get('Node') == 'FindGraspPoint': out.append(n)
            for c in n.get('Nodes', []) or []: walk(c)
    walk(bt); return out


def run(bt, render_prefix=None):
    renderer = None
    if render_prefix:
        m0 = mujoco.MjModel.from_xml_string(build_xml())
        renderer = mujoco.Renderer(m0, 720, 1280)
    sim = Sim(render=renderer)
    if renderer: renderer = mujoco.Renderer(sim.m, 720, 1280); sim.render = renderer
    cam = None
    if renderer:
        cam = mujoco.MjvCamera(); cam.lookat[:] = [0, 0, 0.15]; cam.distance = 2.6; cam.azimuth = 120; cam.elevation = -32
        sim.snap('initial', cam)
    tasks = [sim.run_task(i, n, cam) for i, n in enumerate(leaves(bt))]
    if renderer: sim.snap('final', cam)
    ok = sum(1 for t in tasks if t.get('placed'))
    col = sum(len(t['collisions']) for t in tasks)
    rep = {'engine': f'MuJoCo {mujoco.__version__}', 'timestep_s': sim.m.opt.timestep, 'grasp_model': '兩指位置控制＋力上限 120 N，摩擦夾持（不黏附）',
           'tasks': tasks, 'summary': {'total': len(tasks), 'success': ok, 'collisions': col, 'total_time_s': round(sim.t - 0.5, 2),
                                        'verdict': 'PASS' if ok == len(tasks) and col == 0 else 'FAIL'}}
    return rep, sim.frames


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('bt'); ap.add_argument('--render'); ap.add_argument('--json')
    a = ap.parse_args()
    bt = json.load(open(a.bt, encoding='utf-8'))
    rep, frames = run(bt, a.render)
    if a.json: json.dump(rep, open(a.json, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    if a.render and frames:
        from PIL import Image
        for k, img in frames.items(): Image.fromarray(img).save(f'{a.render}_{k}.png')
    print(json.dumps(rep['summary'], ensure_ascii=False))
    for t in rep['tasks']:
        print(' ', t['index'] + 1, t['target'], t.get('grasp'), t.get('placement_error_m'), 'lift', t.get('lift_m'), 'col', [c['with'] for c in t['collisions']])
