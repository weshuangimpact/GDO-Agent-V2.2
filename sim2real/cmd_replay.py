# Milestone 15 (GDO_TASK_RULEPACK_V3.md): replay an exported command list (gdo.commands/2) directly in the MuJoCo scene.
#
# Why: Sim-to-Rule v3 must (1) attribute each simulated failure to a single command ("fix every other command at its nominal
# value, replay only that command's parameters") and (2) verify the INSIDE of every rule box by replaying sampled commands.
# Both need the physics engine to execute commands, not BT parameters.
#
# Semantics (same scene, contact checks, grasp / lift / placement checks as gdo_mujoco.Sim.run_task):
#   - move_* commands: linear move to (tcp_x/y/z_m) with orientation R = Rz(rz)·Ry(ry)·Rx(rx) (gdo_bin Z-up == MuJoCo frame),
#     linear speed limit speed_limit_mps, angular speed limit ang_speed_limit_radps, gripper opening gripper_width_m / 2 per finger.
#   - gripper_set: only the executed fields are used (gripper_width_m, gripper_force_limit_n); the robot side (URSim adapter) executes
#     a gripper_set as DO0 only and does not move, so the pose fields of a gripper_set are not executed here either.
#     gripper_force_limit_n > 0 sets the finger actuator force limit (it stays until the next gripper_set that sets a force, like the
#     single per-run force of the BT runner).
#   - per task: TCP inside the target's bounding box (3 cm) after descend, object follows the lift >= 0.2 m, placement error < 3 cm
#     at the commanded place point, and no gripper contact with walls / other objects.  Verdict PASS = every task placed, 0 collisions.
import math
import numpy as np
import gdo_mujoco as gm

NOMINAL_FORCE_N = 120.0


def R_rpy(rx, ry, rz):
    a, b, c = (math.radians(v) for v in (rx, ry, rz))
    Rx = np.array([[1, 0, 0], [0, math.cos(a), -math.sin(a)], [0, math.sin(a), math.cos(a)]])
    Ry = np.array([[math.cos(b), 0, math.sin(b)], [0, 1, 0], [-math.sin(b), 0, math.cos(b)]])
    Rz = np.array([[math.cos(c), -math.sin(c), 0], [math.sin(c), math.cos(c), 0], [0, 0, 1]])
    return Rz @ Ry @ Rx


def three(c):   # gdo_bin Z-up (robot) -> GDO three.js Y-up (what Sim.move_to takes)
    return [c['tcp_x_m'], c['tcp_z_m'], -c['tcp_y_m']]


# ---- speed-up for long sweeps (milestone 15): identical results, less simulation ----
# use_cache: the simulator state at a task boundary depends only on the commands of the earlier tasks, so it is cached (LRU, per process)
#            and restored instead of simulating those tasks again (the nominal prefix of a substituted command list is shared by every job).
# early_exit: stop at the first failing task (only the verdict is needed).
import copy, hashlib, json
from collections import OrderedDict
_CACHE = OrderedDict(); _CACHE_MAX = 24
_FIELDS = ('cmd', 'phase', 'target', 'task', 'tcp_x_m', 'tcp_y_m', 'tcp_z_m', 'rx_deg', 'ry_deg', 'rz_deg', 'speed_limit_mps',
           'ang_speed_limit_radps', 'gripper_width_m', 'gripper_force_limit_n')


def _prefix_key(cmds, ti):
    return hashlib.sha1(json.dumps([[c.get(k) for k in _FIELDS] for c in cmds if c['task'] < ti]).encode()).hexdigest()


def _save(sim, cur, tasks):
    return (copy.deepcopy(sim.d), sim.t, list(sim.events), dict(sim.last_seen), set(sim.touching), sim.cur_target, getattr(sim, 'phase', None),
            sim.pos.copy(), sim.R.copy(), sim.grip, {'p': list(cur['p']), 'R': cur['R'].copy()}, sim.m.actuator_forcerange.copy(), copy.deepcopy(tasks))


def _restore(sim, st, cur):
    d, sim.t, ev, ls, tc, sim.cur_target, sim.phase, pos, R, sim.grip, c, fr, tasks = st
    sim.d = copy.deepcopy(d); sim.events = list(ev); sim.last_seen = dict(ls); sim.touching = set(tc)
    sim.pos, sim.R = pos.copy(), R.copy(); cur['p'], cur['R'] = list(c['p']), c['R'].copy()
    sim.m.actuator_forcerange[:] = fr
    return copy.deepcopy(tasks)


def replay(cmds, use_cache=False, early_exit=False):
    gm.FORCE_LIMIT_N = NOMINAL_FORCE_N
    sim = gm.Sim()
    acts = [sim.m.actuator(n).id for n in ('act_l', 'act_r')]

    def set_force(f):
        for a in acts: sim.m.actuator_forcerange[a] = [-f, f]

    cur = {'p': list(gm.HOME), 'R': np.eye(3)}

    def exe(c):
        sim.phase = c['phase']
        gm.ANG_SPEED = c['ang_speed_limit_radps'] if c['ang_speed_limit_radps'] > 0 else 1e-6
        if c['cmd'] == 'gripper_set':
            if c['gripper_force_limit_n'] > 0: set_force(c['gripper_force_limit_n'])
            sim.move_to(cur['p'], cur['R'], gm.SPEED_FINE, c['gripper_width_m'] / 2)
        else:
            p, R = three(c), R_rpy(c['rx_deg'], c['ry_deg'], c['rz_deg'])
            sim.move_to(p, R, max(c['speed_limit_mps'], 1e-6), c['gripper_width_m'] / 2)
            cur['p'], cur['R'] = p, R

    by_task = {}
    for c in cmds: by_task.setdefault(c['task'], {})[c['phase']] = c
    tasks = []
    order = sorted(by_task)
    start = 0
    if use_cache:
        for j in range(len(order) - 1, 0, -1):
            st = _CACHE.get(_prefix_key(cmds, order[j]))
            if st is not None:
                tasks = _restore(sim, st, cur); _CACHE.move_to_end(_prefix_key(cmds, order[j])); start = j; break
    try:
        for j, ti in enumerate(order):
            if j < start: continue
            if use_cache and j > 0:
                k = _prefix_key(cmds, ti)
                if k not in _CACHE:
                    _CACHE[k] = _save(sim, cur, tasks)
                    if len(_CACHE) > _CACHE_MAX: _CACHE.popitem(last=False)
            c = by_task[ti]
            tg = c['approach']['target']
            sim.cur_target = tg
            t0, ev0 = sim.t, len(sim.events)
            _, lo, hi = sim.half_width(tg, np.eye(3))
            res = {'index': ti - 1, 'target': tg}
            exe(c['approach']); exe(c['descend'])
            tcp = sim.d.xpos[sim.m.body('hand').id]
            if not (np.all(tcp >= lo - 0.03) and np.all(tcp <= hi + 0.03)):
                res.update(grasp='MISS', placed=False, reason='TCP 不在目標包圍盒內')
            else:
                exe(c['grasp']); sim.step_for(0.15)
                y0 = sim.body_ref(tg)[2]
                exe(c['lift'])
                lift = sim.body_ref(tg)[2] - y0
                res['lift_m'] = round(float(lift), 4)
                if lift < 0.2:
                    res.update(grasp='MISS', placed=False, reason=f'物件未跟隨上升（Δz={lift:.3f} m）')
                    sim.phase = 'lift'
                    sim.move_to(cur['p'], cur['R'], gm.SPEED_FAST, c['approach']['gripper_width_m'] / 2)
                else:
                    res['grasp'] = 'OK'
                    for ph in ('carry', 'place', 'release', 'retreat'): exe(c[ph])
                    sim.step_for(0.6)
                    rp = sim.body_ref(tg)
                    pl = c['place']
                    err = math.hypot(rp[0] - pl['tcp_x_m'], rp[1] - pl['tcp_y_m'])
                    res.update(placement_error_m=round(err, 4), placed=err < gm.PLACE_TOL)
            res['cycle_time_s'] = round(sim.t - t0, 2)
            res['collisions'] = sim.events[ev0:]
            tasks.append(res)
            if early_exit and (not res.get('placed') or res['collisions']): break
    finally:
        gm.ANG_SPEED = 1.6
    ok = sum(1 for t in tasks if t.get('placed'))
    col = sum(len(t['collisions']) for t in tasks)
    n_all = len(order)
    return {'tasks': tasks, 'summary': {'total': n_all, 'success': ok, 'collisions': col,
                                        'verdict': 'PASS' if ok == n_all and col == 0 else 'FAIL'}}


if __name__ == '__main__':
    # self-check: replaying the exported nominal commands must reproduce the BT runner's result
    import json, os, sys
    import gdo_bt_export as ge
    DEMO = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'GDO-Agent-V2.2', 'desktop', 'app', 'demo')
    for k in sys.argv[1:] or ('bt_pass', 'bt_sequence', 'bt_collision', 'bt_grasp_miss'):
        bt = json.load(open(os.path.join(DEMO, f'{k}.json'), encoding='utf-8'))
        bt = {a: b for a, b in bt.items() if not a.startswith('_')}
        r1, _ = gm.run(bt)
        r2 = replay(ge.export_commands(bt, k)['commands'])
        print(k, 'BT', r1['summary']['verdict'], [(t['target'], t.get('placed'), len(t['collisions'])) for t in r1['tasks']],
              '| replay', r2['summary']['verdict'], [(t['target'], t.get('placed'), len(t['collisions'])) for t in r2['tasks']])
