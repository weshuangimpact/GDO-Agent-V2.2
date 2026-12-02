"""GDO BT -> Newton physics engine (CPU mode) (milestone 13, task item 8)

Newton (Linux Foundation; developed jointly by NVIDIA / Google DeepMind / Disney Research) loads the **same MJCF scene** as gdo_mujoco.py
(build_xml()) via ModelBuilder.add_mjcf, then steps it with newton.solvers.SolverMuJoCo(use_mujoco_cpu=True).
  * Task flow, grasp logic, success criteria and report fields all reuse gdo_mujoco.Sim; only the "physics step and control I/O" is swapped for Newton:
      - hand pose: mocap root body -> Newton fixed joint joint_X_p + notify_model_changed(JOINT_PROPERTIES)
      - finger opening: the MJCF position actuators -> control.mujoco.ctrl (add_mjcf(ctrl_direct=True))
      - stepping: solver.step(state_in, state_out, control, None, dt); contacts/positions are read from the mj_data Newton has synced (solver.mj_data)
  * The CPU backend use_mujoco_cpu=True still uses MuJoCo's solver (MuJoCo C) for the physics, but model building, state and control all go through Newton;
    the mujoco_warp (CPU) backend overflowed its constraint capacity (nefc overflow) at default settings and ran at only ~0.01x real time, so it is not used (see SIM2REAL_RESEARCH.md).
  * Requires a separate venv: sim2real/.venv-newton (Newton 1.8.0 pins mujoco~=3.17; the MuJoCo verification uses mujoco 4.1.0 in .venv, so they are kept apart)
Usage: same as gdo_mujoco.py: python gdo_newton.py <bt.json> [--json out.json] [--render prefix]
"""
import argparse, json, os, sys, time
HERE = os.path.dirname(os.path.abspath(__file__))
os.environ.setdefault('WARP_CACHE_PATH', os.path.join(HERE, 'out', 'newton', 'warp_cache'))
sys.path.insert(0, HERE)
import numpy as np
import warp as wp
import newton
import mujoco
import gdo_mujoco as gm

wp.config.quiet = True
SUBSTEP = 0.002


import re


class ModelNames:
    """Newton names MuJoCo bodies/geoms as gdo_bin/worldbody/.../<name>[_N]; gdo_mujoco uses short names -> map back to the short names here, delegate everything else to the real MjModel"""
    def __init__(self, m):
        self._m = m
        def short(full, geom):
            n = re.sub(r'^gdo_bin[_/]worldbody[_/](hand[_/])?', '', full).split('/')[-1]
            return re.sub(r'_\d+$', '', n) if geom else n
        self._b = {short(m.body(i).name, False): i for i in range(m.nbody)}
        self._g = {short(m.geom(i).name, True): i for i in range(m.ngeom)}
        self._j = {short(m.joint(i).name, False): i for i in range(m.njnt)}
    def __getattr__(self, k): return getattr(self._m, k)
    def body(self, k): return self._m.body(self._b[k] if isinstance(k, str) else k)
    def geom(self, k): return self._m.geom(self._g[k] if isinstance(k, str) else k)
    def joint(self, k): return self._m.joint(self._j[k] if isinstance(k, str) else k)
    def short_body(self, i): return next(n for n, j in self._b.items() if j == i)


class NewtonSim(gm.Sim):
    def __init__(self, render=None):
        b = newton.ModelBuilder()
        b.add_mjcf(gm.build_xml(), ctrl_direct=True)
        self.nm = b.finalize(device='cpu')
        # Newton gives every shape a default contact distance gap=0.1 m (it becomes MuJoCo geom_gap); the original MJCF has margin=gap=0 -> zero it to match the MJCF
        self.nm.shape_gap.zero_()
        self.solver = newton.solvers.SolverMuJoCo(self.nm, use_mujoco_cpu=True, enable_multiccd=True)   # same as the MJCF default (Newton disables it by default)
        self.s0, self.s1, self.ctl = self.nm.state(), self.nm.state(), self.nm.control()
        self.mj = self.solver.mj_model
        self.m, self.d = ModelNames(self.mj), self.solver.mj_data
        labels = list(self.nm.body_label)
        tb = next(i for i, k in enumerate(labels) if k.endswith('/target'))
        jc = self.nm.joint_child.numpy()
        self.j_target = int(next(j for j in range(len(jc)) if jc[j] == tb))
        self.Xp = self.nm.joint_X_p.numpy()
        jl = list(self.nm.joint_label)
        qs = self.nm.joint_q_start.numpy()
        self.q_fl = int(qs[next(i for i, k in enumerate(jl) if k.endswith('/fl'))])
        self.q_fr = int(qs[next(i for i, k in enumerate(jl) if k.endswith('/fr'))])
        self.ctrl_np = np.zeros(self.m.nu, dtype=np.float32)
        self.grip = gm.GRIP_OPEN
        self.set_grip(gm.GRIP_OPEN)
        for st in (self.s0, self.s1):   # initial finger opening (Newton state is authoritative)
            q = st.joint_q.numpy(); q[self.q_fl] = -gm.GRIP_OPEN; q[self.q_fr] = gm.GRIP_OPEN; st.joint_q.assign(q)
        self.t = 0.0
        self.pos = np.array(gm.p3(gm.HOME)); self.R = np.eye(3)
        self._set_mocap(self.pos, np.array([1.0, 0, 0, 0]))
        self.step_n(1)
        self.gripper_geoms = {self.m.geom(n).id for n in ('palm', 'finger_l_g', 'finger_r_g')}
        self.wall_geoms = {self.m.geom(n).id: n for n, _, _ in gm.BIN}
        names = {o[0] for o in gm.OBJECT_DEFS}
        self.obj_of_geom = {g: self.m.short_body(self.m.geom_bodyid[g]) for g in range(self.m.ngeom) if self.m.short_body(self.m.geom_bodyid[g]) in names}
        self.touching = set(); self.last_seen = {}; self.events = []; self.cur_target = None; self.t = 0.0
        self.render = render; self.frames = {}
        self.step_for(0.5, settle=True)

    # ---- control I/O swapped for Newton
    def set_grip(self, half):
        self.grip = half
        self.ctrl_np[0], self.ctrl_np[1] = -half, half
        if hasattr(self, 'ctl'): self.ctl.mujoco.ctrl.assign(self.ctrl_np)

    def _set_mocap(self, pos, quat_wxyz):
        X = self.Xp
        X[self.j_target][:3] = pos
        w, x, y, z = quat_wxyz
        X[self.j_target][3:] = [x, y, z, w]          # Newton transform quaternion order xyzw
        self.nm.joint_X_p.assign(X)
        self.solver.notify_model_changed(newton.ModelFlags.JOINT_PROPERTIES)

    def step_n(self, n, settle=True):
        for _ in range(n):
            self.s0.clear_forces()
            self.solver.step(self.s0, self.s1, self.ctl, None, SUBSTEP)
            self.s0, self.s1 = self.s1, self.s0
            self.t += SUBSTEP
            if not settle: self.contacts()

    def step_for(self, dur, settle=False):
        if not hasattr(self, 'gripper_geoms'):
            self.step_n(max(1, int(round(dur / SUBSTEP)))); return
        self.step_n(max(1, int(round(dur / SUBSTEP))), settle)

    def move_to(self, pos3, R, speed, grip=None):
        p1 = gm.p3(pos3)
        p0, R0, g0 = self.pos.copy(), self.R.copy(), self.grip
        g1 = g0 if grip is None else grip
        q0, q1 = gm.quat(R0), gm.quat(R)
        dq = np.zeros(4); qi = q0.copy(); qi[1:] *= -1; mujoco.mju_mulQuat(dq, q1, qi)
        ang = 2 * gm.math.acos(min(1, abs(dq[0])))
        dur = max(np.linalg.norm(p1 - p0) / speed, ang / gm.ANG_SPEED, abs(g1 - g0) / gm.GRIP_SPEED, 0.15)
        steps = int(round(dur / 0.01))
        for k in range(1, steps + 1):
            s = k / steps
            qs = q0 * (1 - s) + (q1 if np.dot(q0, q1) >= 0 else -q1) * s
            self._set_mocap(p0 + (p1 - p0) * s, qs / np.linalg.norm(qs))
            self.set_grip(g0 + (g1 - g0) * s)
            self.step_for(0.01)
        self.pos, self.R = p1, R


def run(bt, render_prefix=None):
    """Same flow, success criteria and report fields as gdo_mujoco.run (the renderer uses the real MjModel that Newton converted)"""
    t0 = time.perf_counter()
    sim = NewtonSim()
    cam = None
    if render_prefix:
        sim.mj.vis.global_.offwidth, sim.mj.vis.global_.offheight = 1280, 720   # the Newton conversion does not carry over <visual><global offwidth>
        sim.render = mujoco.Renderer(sim.mj, 720, 1280)
        cam = mujoco.MjvCamera(); cam.lookat[:] = [0, 0, 0.15]; cam.distance = 2.6; cam.azimuth = 120; cam.elevation = -32
        sim.snap('initial', cam)
    tasks = [sim.run_task(i, n, cam) for i, n in enumerate(gm.leaves(bt))]
    if sim.render: sim.snap('final', cam)
    ok = sum(1 for t in tasks if t.get('placed'))
    col = sum(len(t['collisions']) for t in tasks)
    rep = {'engine': f'Newton {newton.__version__} (SolverMuJoCo, use_mujoco_cpu=True; MuJoCo {mujoco.__version__}; Warp {wp.__version__}, CPU)',
           'timestep_s': SUBSTEP, 'grasp_model': 'two-finger position control + force limit 120 N, friction grip (no attachment); same MJCF as gdo_mujoco.py',
           'tasks': tasks, 'summary': {'total': len(tasks), 'success': ok, 'collisions': col, 'total_time_s': round(sim.t - 0.5, 2),
                                        'verdict': 'PASS' if ok == len(tasks) and col == 0 else 'FAIL'},
           'wall_s': round(time.perf_counter() - t0, 2)}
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
    print(json.dumps(rep['summary'], ensure_ascii=False), 'wall', rep['wall_s'], 's')
    for t in rep['tasks']:
        print(' ', t['index'] + 1, t['target'], t.get('grasp'), t.get('placement_error_m'), 'col', [c['with'] for c in t['collisions']])
