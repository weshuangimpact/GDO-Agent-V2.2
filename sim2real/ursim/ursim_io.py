# URSim I/O (milestone 13): gdo_bin -> UR base coordinate transform, URScript adapter (30002), RTDE trajectory recording (30004)
# Called only by gdo_adapter.py (the only exit to the robot); this module does no adjudication.
import math, socket, threading, time

# gdo_bin -> UR base: the UR10e base sits at gdo_bin (0, -0.35, 0), no rotation -> p_ur = p_gdo + (0, 0.35, 0)
BASE_IN_GDO = (0.0, -0.35, 0.0)


def to_ur(c):
    x, y, z = c['tcp_x_m'] - BASE_IN_GDO[0], c['tcp_y_m'] - BASE_IN_GDO[1], c['tcp_z_m'] - BASE_IN_GDO[2]
    # 里程碑 14：姿態一律由「已裁決」的純量 rx/ry/rz（度，Z-up 固定軸 X→Y→Z，R = Rz·Ry·Rx）計算；指令中的四元數不參與執行
    q = rpy_quat(c['rx_deg'], c['ry_deg'], c['rz_deg'])
    R = mat_mul(quat_mat(q), [[1, 0, 0], [0, -1, 0], [0, 0, -1]])   # GDO 夾爪朝下 ＝ UR 工具 z 軸朝下（Rx(π)）
    return [x, y, z, *rotvec(R)]


def rpy_quat(rx, ry, rz):
    a, b, c = [math.radians(v) / 2 for v in (rx, ry, rz)]
    ca, sa, cb, sb, cc, sc = math.cos(a), math.sin(a), math.cos(b), math.sin(b), math.cos(c), math.sin(c)
    return (sa * cb * cc - ca * sb * sc, ca * sb * cc + sa * cb * sc, ca * cb * sc - sa * sb * cc, ca * cb * cc + sa * sb * sc)


def quat_mat(q):
    x, y, z, w = q
    return [[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
            [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
            [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]]


def mat_mul(A, B): return [[sum(A[i][k] * B[k][j] for k in range(3)) for j in range(3)] for i in range(3)]


def rotvec(R):
    c = max(-1.0, min(1.0, (R[0][0] + R[1][1] + R[2][2] - 1) / 2)); th = math.acos(c)
    if th < 1e-6: return [0.0, 0.0, 0.0]
    if math.pi - th < 1e-4:   # 180°：由對角線求軸
        ax = [math.sqrt(max(0.0, (R[i][i] + 1) / 2)) for i in range(3)]
        i = max(range(3), key=lambda k: ax[k])
        for j in range(3):
            if j != i: ax[j] = math.copysign(ax[j], R[i][j] + R[j][i])
        return [a * th for a in ax]
    s = 2 * math.sin(th)
    return [(R[2][1] - R[1][2]) / s * th, (R[0][2] - R[2][0]) / s * th, (R[1][0] - R[0][1]) / s * th]


def rv_mat(r):
    th = math.sqrt(sum(v * v for v in r))
    if th < 1e-9: return [[1, 0, 0], [0, 1, 0], [0, 0, 1]]
    k = [v / th for v in r]; c, s, C = math.cos(th), math.sin(th), 1 - math.cos(th)
    x, y, z = k
    return [[c + x * x * C, x * y * C - z * s, x * z * C + y * s], [y * x * C + z * s, c + y * y * C, y * z * C - x * s], [z * x * C - y * s, z * y * C + x * s, c + z * z * C]]


def ang_err_deg(r1, r2):
    A, B = rv_mat(r1), rv_mat(r2)
    tr = sum(A[k][i] * B[k][i] for i in range(3) for k in range(3))
    return math.degrees(math.acos(max(-1.0, min(1.0, (tr - 1) / 2))))


class Recorder(threading.Thread):
    """RTDE 背景取樣（約 250 Hz 輪詢，RTDE 500 Hz 更新）：時間、實際 TCP 位姿、數位輸出、機器人狀態位元"""
    def __init__(self, host):
        super().__init__(daemon=True)
        import rtde_receive
        self.r = rtde_receive.RTDEReceiveInterface(host, 500.0)
        self.samples, self.stop_ev, self.lock = [], threading.Event(), threading.Lock()

    def run(self):
        while not self.stop_ev.is_set():
            s = (time.perf_counter(), self.r.getActualTCPPose(), self.r.getActualDigitalOutputBits(), self.r.getRobotStatus(), self.r.getOutputIntRegister(12))
            with self.lock: self.samples.append(s)
            time.sleep(0.004)

    def latest(self):
        with self.lock: return self.samples[-1] if self.samples else None

    def done_id(self):
        s = self.latest(); return s[4] if s else None


class URAdapter:
    """URScript sent to URSim over 30002; one small program per command, the next is sent only after it finishes. prefix makes program names unique per session (appears in URControl.log)"""
    def __init__(self, host, rec, prefix='gdo'):
        self.host, self.rec, self.sent, self.prefix = host, rec, [], prefix

    def _send(self, script):
        with socket.create_connection((self.host, 30002), timeout=5) as s: s.sendall(script.encode())

    def _run(self, body, timeout=30):
        """每個小程式開頭寫 output_int_register_12 = -n（執行中），結尾寫 +n（完成），以 RTDE 讀回判斷完成"""
        self._k = getattr(self, '_k', 0) + 1; n = self._k
        self._send(f"def {self.prefix}_{n}():\n  write_output_integer_register(12, {-n})\n{body}\n  write_output_integer_register(12, {n})\nend\n")
        t0 = time.perf_counter(); t_run = None
        while True:
            d = self.rec.done_id()
            if d == -n and t_run is None: t_run = time.perf_counter()
            if d == n: break
            if time.perf_counter() - t0 > timeout: raise TimeoutError(body)
            time.sleep(0.002)
        return (t_run or t0), time.perf_counter()

    def pre_position(self, pose):
        """非 GDO 指令：把機器人以 movej 移到第一筆指令的位姿（避免從 home 直線移動經過奇異點）"""
        return self._run(f"  movej(get_inverse_kin(p{fmt(pose)}), a=1.0, v=0.8)")

    def forward(self, c):
        if c['cmd'].startswith('move_'):   # 里程碑 14：move_approach／move_grasp／move_transport／move_place → movel
            pose = to_ur(c)
            dist = None
            dt = max(0.05, c['t_end_s'] - c['t_start_s'])
            v = c['speed_limit_mps']
            body = f"  movel(p{fmt(pose)}, a=1.2, v={v:.3f})"
        elif c['cmd'] == 'gripper_set':     # gripper_width_m < 0.05 → 閉合（DO0 = 1）
            on = c['gripper_width_m'] < 0.05
            body = f"  set_standard_digital_out(0, {'True' if on else 'False'})\n  sleep({max(0.05, c['t_end_s'] - c['t_start_s']):.3f})"
            pose = None
        else:
            raise ValueError(c['cmd'])
        t0, t1 = self._run(body)
        rec = {'seq': c['seq'], 'cmd': c['cmd'], 'urscript': body.strip(), 't0': t0, 't1': t1, 'target_ur': pose}
        self.sent.append(rec)
        return rec


def fmt(p): return '[' + ', '.join(f'{v:.5f}' for v in p) + ']'


def seg_dev(p, a, b):
    ab = [b[i] - a[i] for i in range(3)]; L2 = sum(v * v for v in ab)
    if L2 < 1e-12: return math.dist(p, a)
    t = max(0.0, min(1.0, sum((p[i] - a[i]) * ab[i] for i in range(3)) / L2))
    return math.dist(p, [a[i] + t * ab[i] for i in range(3)])


