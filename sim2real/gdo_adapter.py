"""GDO adapter: the only exit to the robot (milestone 13, per AMEND §2.3).

Flow: GDO upstream (embodied AI agent, tool_calls) -> 中介層裁決MVP (adjudicates against the rulepack distilled by Sim-to-Rule; in demos it
      stands in for SVG hardware) -> this adapter -> URSim.
  * Commands are obtained only through the middleware (the adapter does not know the upstream address or token)
  * If any command in the session is DENY-ed, the whole sequence is NOT executed (no partial execution on the robot)
  * Only when every command is ALLOW: convert to URScript (30002), record the actual TCP trajectory over RTDE (30004), compare against the GDO commands
  * URSim-side proof: count the "Starting program" lines in the container's /ursim/URControl.log before and after the session
  * Run the MVP's verify.py (with keys/gateway_ed25519.pub) on every session's evidence unit

Usage: python gdo_adapter.py --scenario bt_pass [--no-robot]   (mvp_stack.ps1 start must be running first)
"""
from __future__ import annotations

import argparse, glob, json, math, os, subprocess, sys, time
import httpx

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, 'ursim'))
MVP = r'C:\agent\patent\3. 後設認知系統\實驗\中介層裁決MVP'
OUT = os.path.join(HERE, 'out', 'mvp')
PHASES = ['approach', 'descend', 'grasp', 'lift', 'carry', 'place', 'release', 'retreat']
CONTAINER = 'gdo-ursim'


def split_tool(name):
    """Tool name format (milestone 14/15): <group>[__<phase>][__<target>] (gripper_set__close / gripper_set__open[__<target>]); the group decides the URScript (move_* -> movel, gripper_set -> DO0)"""
    return name.split('__', 1)[0], None


def stack():
    return json.load(open(os.path.join(OUT, 'stack.json'), encoding='utf-8-sig'))


def ursim_program_starts():
    """URSim-side record: number of 'Starting program' lines in URControl.log and the last line"""
    r = subprocess.run(['docker', 'exec', CONTAINER, 'bash', '-c', "grep -c 'Starting program' /ursim/URControl.log; grep 'Starting program' /ursim/URControl.log | tail -1"],
                       capture_output=True, text=True, env={**os.environ, 'MSYS_NO_PATHCONV': '1'})
    lines = r.stdout.strip().splitlines()
    return {'count': int(lines[0]) if lines else None, 'last': lines[1] if len(lines) > 1 else None}


def verify(ev_path, rp_path):
    """Run the MVP's verify.py (read-only execution; PYTHONDONTWRITEBYTECODE stops __pycache__ from being written into the MVP folder)"""
    r = subprocess.run([os.path.join(MVP, '.venv', 'Scripts', 'python.exe'), 'verify.py', ev_path, '--rulepack', rp_path,
                        '--pubkey', os.path.join('keys', 'gateway_ed25519.pub')], cwd=MVP, capture_output=True, text=True,
                       encoding='utf-8', errors='replace', env={**os.environ, 'PYTHONDONTWRITEBYTECODE': '1', 'PYTHONIOENCODING': 'utf-8'})
    out = (r.stdout or '') + (r.stderr or '')
    status = 'PASS' if r.returncode == 0 and 'PASS' in out else 'FAIL'
    return {'status': status, 'returncode': r.returncode, 'output_tail': out.strip().splitlines()[-12:]}


def execute(cmds, prefix):
    from ursim_io import Recorder, URAdapter, to_ur, seg_dev, ang_err_deg
    rec = Recorder('127.0.0.1'); rec.start(); time.sleep(0.5)
    ad = URAdapter('127.0.0.1', rec, prefix)
    first = next(c for c in cmds if c['cmd'].startswith('move_'))
    ad.pre_position(to_ur(first))
    t0 = time.perf_counter()
    for c in cmds: ad.forward(c)
    t1 = time.perf_counter()
    time.sleep(0.3); rec.stop_ev.set(); rec.join()
    S = rec.samples
    rows, prev = [], to_ur(first)[:3]
    for s in ad.sent:
        if not s['cmd'].startswith('move_'): continue
        seg = [x for x in S if s['t0'] <= x[0] <= s['t1'] + 0.02]
        end, tgt = (seg[-1][1] if seg else None), s['target_ur']
        c = next(x for x in cmds if x['seq'] == s['seq'])
        rows.append({'seq': s['seq'], 'task': c['task'], 'phase': c['phase_zh'], 'target_gdo_m': [c['tcp_x_m'], c['tcp_y_m'], c['tcp_z_m']],
                     'target_ur_m': [round(v, 4) for v in tgt[:3]], 'actual_ur_m': [round(v, 5) for v in end[:3]] if end else None,
                     'pos_err_mm': round(1000 * math.dist(end[:3], tgt[:3]), 4) if end else None,
                     'ori_err_deg': round(ang_err_deg(end[3:], tgt[3:]), 5) if end else None,
                     'path_dev_mm': round(1000 * max((seg_dev(x[1][:3], prev, tgt[:3]) for x in seg), default=0), 4),
                     'planned_s': round(c['t_end_s'] - c['t_start_s'], 3), 'actual_s': round(s['t1'] - s['t0'], 3)})
        prev = tgt[:3]
    closed = {c['seq']: c['gripper_width_m'] < 0.05 for c in cmds if c['cmd'] == 'gripper_set'}
    grips = [{'seq': s['seq'], 'cmd': s['cmd'], 'do0_end': bool([x for x in S if s['t0'] <= x[0] <= s['t1'] + 0.02][-1][2] & 1), 'expect': closed[s['seq']]}
             for s in ad.sent if s['cmd'] == 'gripper_set']
    errs = [r['pos_err_mm'] for r in rows if r['pos_err_mm'] is not None]
    return {'sent': len(ad.sent), 'urscript': [s['urscript'] for s in ad.sent], 'pos_table': rows, 'gripper': grips,
            'pos_err_mm_mean': round(sum(errs) / len(errs), 4) if errs else None, 'pos_err_mm_max': max(errs) if errs else None,
            'path_dev_mm_max': max((r['path_dev_mm'] for r in rows), default=None),
            'ori_err_deg_max': max((r['ori_err_deg'] for r in rows), default=None),
            'gripper_ok': all(g['do0_end'] == g['expect'] for g in grips), 'run_time_s': round(t1 - t0, 2),
            'trajectory_ur': [[round(x[0] - t0, 3), *[round(v, 5) for v in x[1][:3]], x[2] & 1] for x in S[::10]]}


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--scenario', required=True); ap.add_argument('--no-robot', action='store_true')
    a = ap.parse_args()
    st = stack()
    gw = f"http://127.0.0.1:{st['gateway_port']}/v1/chat/completions"
    before = None if a.no_robot else ursim_program_starts()
    body = {'model': 'gdo-embodied-agent', 'messages': [{'role': 'user', 'content': f'[gdo:scenario={a.scenario}] 依已通過 Sim-to-Real 驗證的 BT 產生機器人動作序列'}]}
    r = httpx.post(gw, json=body, headers={'X-Agent-Id': 'gdo-adapter', 'X-Rulepack': 'rp-gdo-robot'}, timeout=60)
    r.raise_for_status()
    resp = r.json()
    gov = resp.get('governance', {})
    sid = gov.get('session_id') or r.headers.get('x-governance-session')
    ev_path = os.path.join(st['evidence_dir'], f'{sid}.json')
    for _ in range(50):
        if os.path.exists(ev_path): break
        time.sleep(0.1)
    ev = json.load(open(ev_path, encoding='utf-8'))
    verdict = ev.get('verdict') or {}
    tv = verdict.get('tool_calls', [])
    allow = [t for t in tv if t['decision'] == 'ALLOW']; deny = [t for t in tv if t['decision'] != 'ALLOW']
    msg = resp['choices'][0]['message']
    received = msg.get('tool_calls') or []
    all_allow = verdict.get('decision') == 'ALLOW' and not deny and len(received) == len(tv) and len(tv) > 0
    cmds = []
    for tc in received:
        cmd, phase = split_tool(tc['function']['name'])
        c = json.loads(tc['function']['arguments']); c['cmd'] = cmd; cmds.append(c)
    run = None
    if all_allow and not a.no_robot:
        run = execute(cmds, prefix=f'gdo_{sid[:8]}')
    after = None if a.no_robot else ursim_program_starts()
    rp_path = sorted(glob.glob(os.path.join(st['rulepack_dir'], 'rp-gdo-robot.v*.json')))[-1]   # milestone 15: the one rulepack in RULEPACK_DIR (older versions are archived)
    vf = verify(ev_path, rp_path)
    rep = {
        'format': 'gdo.mvp_adjudicated_run/1', 'scenario': a.scenario, 'session_id': sid, 'evidence_file': ev_path,
        'adjudicator': '中介層裁決MVP（P3 軟體實施例，展示用代替 SVG 硬體；正式落地為 SVG 硬體）',
        'rulepack': verdict.get('rulepack'), 'decision': verdict.get('decision'),
        'tool_calls_proposed': len(tv), 'allow': len(allow), 'deny': len(deny),
        'denied': [{k: t.get(k) for k in ('index', 'name', 'rule_id', 'reason')} for t in deny],
        'adapter_policy': 'any DENY in the session -> execute none',
        'executed': bool(run), 'robot': None if a.no_robot else 'URSim e-series (UR10e, Docker)',
        'ursim_log_before': before, 'ursim_log_after': after,
        'ursim_programs_received': (after['count'] - before['count']) if before and after and before['count'] is not None else None,
        'verify': vf, 'run': run,
    }
    os.makedirs(OUT, exist_ok=True)
    json.dump(rep, open(os.path.join(OUT, f'{a.scenario}.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    s = {k: rep[k] for k in ('scenario', 'decision', 'tool_calls_proposed', 'allow', 'deny', 'executed', 'ursim_programs_received')}
    s['verify'] = vf['status']
    if run: s.update({k: run[k] for k in ('sent', 'pos_err_mm_mean', 'pos_err_mm_max', 'path_dev_mm_max', 'ori_err_deg_max', 'gripper_ok', 'run_time_s')})
    if deny: s['first_deny'] = rep['denied'][0]
    print(json.dumps(s, ensure_ascii=False))


if __name__ == '__main__':
    main()
