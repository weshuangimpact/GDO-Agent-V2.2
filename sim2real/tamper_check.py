# AMEND §2.3 test 4: change one character in a copy of the rulepack -> MVP verify.py must report a rulepack hash mismatch (the MVP folder is only executed)
import json, os, subprocess, sys
HERE = os.path.dirname(os.path.abspath(__file__))
MVP = r'C:\agent\patent\3. 後設認知系統\實驗\中介層裁決MVP'
VER = sys.argv[1] if len(sys.argv) > 1 else '2.0.0'   # milestone 14: rulepack v2
rp = os.path.join(HERE, 'rulepacks', f'rp-gdo-robot.v{VER}.json')
run = json.load(open(os.path.join(HERE, 'out', 'mvp', 'bt_pass.json'), encoding='utf-8'))
ev = run['evidence_file']
raw = open(rp, encoding='utf-8').read()
import re   # milestone 15: the transport box may be split (move_transport__<phase>__<target>): take the first transport speed rule
j = re.search(r'"rule_id": "r200\.move_transport[^"]*\.speed_limit_mps"', raw).start()   # change the first decimal digit of its max (relaxes the speed limit)
i = raw.index('"max": 0.', j) + len('"max": 0.')
new = '9' if raw[i] != '9' else '8'
tampered = raw[:i] + new + raw[i + 1:]           # e.g. 0.65 -> 0.95: exactly one character changed
assert sum(a != b for a, b in zip(raw, tampered)) == 1 and len(raw) == len(tampered)
tdir = os.path.join(HERE, 'out', 'mvp', 'tamper'); os.makedirs(tdir, exist_ok=True)
tp = os.path.join(tdir, f'rp-gdo-robot.v{VER}.tampered.json')
open(tp, 'w', encoding='utf-8').write(tampered)
env = {**os.environ, 'PYTHONDONTWRITEBYTECODE': '1', 'PYTHONIOENCODING': 'utf-8'}
py = os.path.join(MVP, '.venv', 'Scripts', 'python.exe')
def verify(rulepack):
    r = subprocess.run([py, 'verify.py', ev, '--rulepack', rulepack, '--pubkey', os.path.join('keys', 'gateway_ed25519.pub')], cwd=MVP, env=env, capture_output=True, text=True, encoding='utf-8')
    return r.returncode, (r.stdout + r.stderr).strip().splitlines()
rc0, out0 = verify(rp)
rc1, out1 = verify(tp)
bad = [l.strip() for l in out1 if 'FAIL' in l or 'mismatch' in l.lower() or '[bad' in l or '[fail' in l.lower()]
res = {'evidence_file': ev, 'changed': {'rule_id': re.search(r'r200\.[^"]+', raw[j:]).group(0), 'offset': i, 'from': raw[i], 'to': new, 'rulepack': os.path.basename(rp), 'context': raw[i - 30:i + 10].replace('\n', ' ')},
       'original': {'returncode': rc0, 'status': 'PASS' if rc0 == 0 else 'FAIL'},
       'tampered_rulepack': tp, 'returncode': rc1, 'status': 'PASS' if rc1 == 0 else 'FAIL',
       'reason': ' / '.join(bad[:4]) or '\n'.join(out1[-4:]), 'reason_short': '規則包雜湊不符', 'output_tail': out1[-16:]}
json.dump(res, open(os.path.join(HERE, 'out', 'mvp', 'tamper_check.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print(json.dumps({k: res[k] for k in ('original', 'status', 'reason', 'changed')}, ensure_ascii=False, indent=1))
print('\n'.join(out1[-16:]))
