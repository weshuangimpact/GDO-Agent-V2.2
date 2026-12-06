// GDO Agent — 地端安裝版主程序 (Electron main process)
// - 以自訂 app:// 協定載入本機 app/ 資料夾（完全離線，不依賴 CDN）
// - Gemini API Key 以作業系統金鑰保護 (safeStorage) 存在本機，不經瀏覽器 localStorage
// - 管線主程式 ↔ 3D 沙盒以 IPC 傳遞 Candidate BT
// - 沙盒驗證報告寫入「文件/GDO-Agent」並以 SHA-256 雜湊鏈串接 (evidence.jsonl)

const { app, BrowserWindow, ipcMain, protocol, net, safeStorage, shell, dialog, Menu } = require('electron');
const path = require('path');
const fs = require('fs');
const crypto = require('crypto');
const { pathToFileURL } = require('url');

const APP_DIR = path.join(__dirname, 'app');
const APP_ORIGIN = 'app://gdo';

protocol.registerSchemesAsPrivileged([
  { scheme: 'app', privileges: { standard: true, secure: true, supportFetchAPI: true } }
]);

// ---------- Headless 測試模式 ----------
// GDO_HEADLESS_TEST=1：所有視窗 show:false，自動跑展示模式 → 沙盒自動播放到結束 → capturePage 截圖
// → saveRun 寫入證據鏈並驗證 evidence.jsonl 多一行 → 自動結束（exit code 0 = 通過）
const TEST = process.env.GDO_HEADLESS_TEST === '1';
const TEST_SHOT_DIR = process.env.GDO_SHOT_DIR || path.join('C:', 'agent', 'gdo', 'screenshots');
const TEST_PREFIX = process.env.GDO_SHOT_PREFIX || 'E_electron';
// GDO_CAPTURE=1：Demo 影片擷取用（由外部 Playwright 驅動）。視窗 show:false、內容 1920×1080、縮放 1，不自動跑測試
const CAPTURE = process.env.GDO_CAPTURE === '1';
if (CAPTURE) app.commandLine.appendSwitch('force-device-scale-factor', '1');
const winOpts = (o) => (TEST || CAPTURE)
  ? { ...o, ...(CAPTURE ? { width: 1920, height: 1080, useContentSize: true, frame: false } : {}), show: false, webPreferences: { ...o.webPreferences, backgroundThrottling: false, ...(CAPTURE ? { offscreen: true } : {}) } }
  : o;

let mainWin = null;
let previewWin = null;
let currentBT = null;
let launchOpts = {};   // 例如 { autoplay: true }，沙盒開啟時讀取一次

// ---------- 本機資料 ----------
function dataDir() {
  const dir = path.join(app.getPath('documents'), 'GDO-Agent');
  fs.mkdirSync(path.join(dir, 'runs'), { recursive: true });
  fs.mkdirSync(path.join(dir, 'projects'), { recursive: true });
  return dir;
}
const settingsPath = () => path.join(app.getPath('userData'), 'settings.json');

function readSettings() {
  try { return JSON.parse(fs.readFileSync(settingsPath(), 'utf8')); } catch { return {}; }
}
function writeSettings(s) {
  fs.mkdirSync(path.dirname(settingsPath()), { recursive: true });
  fs.writeFileSync(settingsPath(), JSON.stringify(s, null, 2));
}
function getStoredKey() {
  const s = readSettings();
  if (!s.apiKey) return '';
  try {
    if (s.apiKeyEnc === 'safeStorage') return safeStorage.decryptString(Buffer.from(s.apiKey, 'base64'));
    return Buffer.from(s.apiKey, 'base64').toString('utf8');
  } catch { return ''; }
}

// ---------- 視窗 ----------
function createMainWindow() {
  mainWin = new BrowserWindow(winOpts({
    width: 1440, height: 920, minWidth: 1100, minHeight: 700,
    title: 'GDO Agent', backgroundColor: '#0b0e13',
    icon: path.join(__dirname, 'build', 'icon.png'),
    webPreferences: { preload: path.join(__dirname, 'preload.js'), contextIsolation: true, nodeIntegration: false, sandbox: true }
  }));
  if (CAPTURE) mainWin.setContentSize(1920, 1080);   // 建立時會被螢幕工作區限制，建立後再設定
  mainWin.loadURL(`${APP_ORIGIN}/index.html`);
  mainWin.on('closed', () => { mainWin = null; if (previewWin) previewWin.close(); });
}

function openPreviewWindow() {
  if (previewWin && !previewWin.isDestroyed()) {
    previewWin.webContents.send('bt:update', currentBT, launchOpts);
    launchOpts = {};
    if (previewWin.isMinimized()) previewWin.restore();
    previewWin.focus();
    return;
  }
  previewWin = new BrowserWindow(winOpts({
    width: 1600, height: 960, minWidth: 1100, minHeight: 680,
    title: 'GDO 3D 動態沙盒', backgroundColor: '#0d1016',
    icon: path.join(__dirname, 'build', 'icon.png'),
    webPreferences: { preload: path.join(__dirname, 'preload.js'), contextIsolation: true, nodeIntegration: false, sandbox: true }
  }));
  if (CAPTURE) previewWin.setContentSize(1920, 1080);
  previewWin.loadURL(`${APP_ORIGIN}/preview.html${CAPTURE ? '?capture=1&maxsub=48&speed=2' : TEST ? '?speed=4&maxsub=48&bg=1' : ''}`);
  previewWin.on('closed', () => { previewWin = null; });
}

// 只允許在 app:// 內導覽；外部連結交給系統瀏覽器
app.on('web-contents-created', (_e, contents) => {
  contents.on('will-navigate', (ev, url) => { if (!url.startsWith(APP_ORIGIN)) { ev.preventDefault(); shell.openExternal(url); } });
  contents.setWindowOpenHandler(({ url }) => {
    if (url.includes('preview.html')) { openPreviewWindow(); return { action: 'deny' }; }
    if (/^https?:/.test(url)) shell.openExternal(url);
    return { action: 'deny' };
  });
});

// ---------- IPC ----------
ipcMain.handle('settings:get', () => {
  const s = readSettings();
  return { hasKey: !!getStoredKey(), model: s.model || 'gemini-2.5-flash', dataDir: dataDir(), version: app.getVersion(), secureStorage: safeStorage.isEncryptionAvailable() };
});

ipcMain.handle('settings:set', (_e, patch) => {
  const s = readSettings();
  if (typeof patch.model === 'string') s.model = patch.model;
  if (typeof patch.apiKey === 'string') {
    if (!patch.apiKey) { delete s.apiKey; delete s.apiKeyEnc; }
    else if (safeStorage.isEncryptionAvailable()) { s.apiKey = safeStorage.encryptString(patch.apiKey).toString('base64'); s.apiKeyEnc = 'safeStorage'; }
    else { s.apiKey = Buffer.from(patch.apiKey, 'utf8').toString('base64'); s.apiKeyEnc = 'base64'; }
  }
  writeSettings(s);
  return { ok: true, hasKey: !!getStoredKey() };
});

ipcMain.handle('gemini:generate', async (_e, { model, prompt, imageDataUrl, apiKey }) => {
  const key = apiKey || getStoredKey();
  if (!key) throw new Error('未設定 API Key，請先輸入或儲存至本機。');
  const parts = [{ text: prompt + '\n\n嚴格輸出合法 JSON。' }];
  if (imageDataUrl) {
    const [meta, data] = imageDataUrl.split(',');
    parts.push({ inlineData: { mimeType: meta.split(';')[0].split(':')[1], data } });
  }
  const url = `https://generativelanguage.googleapis.com/v1beta/models/${encodeURIComponent(model)}:generateContent`;
  const res = await net.fetch(url, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', 'x-goog-api-key': key },
    body: JSON.stringify({ contents: [{ parts }] })
  });
  const text = await res.text();
  if (!res.ok) throw new Error(`API 錯誤 (${res.status}): ${text.slice(0, 800)}`);
  const data = JSON.parse(text);
  const raw = data?.candidates?.[0]?.content?.parts?.map(p => p.text || '').join('') || '';
  const m = raw.match(/\{[\s\S]*\}/);
  if (!m) throw new Error('無法從模型回應提取合法 JSON。');
  return JSON.parse(m[0]);
});

ipcMain.handle('preview:open', (_e, bt, opts) => { currentBT = bt; launchOpts = (opts && typeof opts === 'object') ? opts : {}; openPreviewWindow(); return true; });
ipcMain.handle('preview:launchOptions', () => { const o = launchOpts; launchOpts = {}; return o; });
ipcMain.handle('preview:getBT', () => currentBT);
ipcMain.handle('preview:setBT', (_e, bt) => { currentBT = bt; return true; });

// 沙盒驗證報告 → runs/*.json + evidence.jsonl 雜湊鏈
function appendChain(entryBase) {
  const dir = dataDir();
  const chainPath = path.join(dir, 'evidence.jsonl');
  let prevHash = 'GENESIS';
  if (fs.existsSync(chainPath)) {
    const lines = fs.readFileSync(chainPath, 'utf8').trim().split('\n').filter(Boolean);
    if (lines.length) { try { prevHash = JSON.parse(lines[lines.length - 1]).entry_hash; } catch {} }
  }
  const entry = { ts: new Date().toISOString(), ...entryBase, prev_hash: prevHash };
  entry.entry_hash = crypto.createHash('sha256').update(JSON.stringify(entry)).digest('hex');
  fs.appendFileSync(chainPath, JSON.stringify(entry) + '\n');
  return entry;
}
const taskBrief = (tasks) => (tasks || []).map((t) => ({ target: t.target, grasp: t.grasp, placed: !!t.placed, placement_error_m: t.placement_error_m ?? null, collisions: Array.isArray(t.collisions) ? t.collisions.length : (t.collisions || 0) }));
let lastSandboxTasks = null, lastSandboxSummary = null;

ipcMain.handle('runs:save', (_e, report) => {
  const dir = dataDir();
  const stamp = new Date().toISOString().replace(/[:.]/g, '-');
  const fileName = `run-${stamp}.json`;
  const body = JSON.stringify(report, null, 2);
  fs.writeFileSync(path.join(dir, 'runs', fileName), body);
  const reportHash = crypto.createHash('sha256').update(body).digest('hex');
  const entry = appendChain({ file: `runs/${fileName}`, verdict: report?.summary?.verdict, report_sha256: reportHash });
  lastSandboxTasks = taskBrief(report.tasks);
  lastSandboxSummary = report.summary || null;
  if (mainWin && !mainWin.isDestroyed()) mainWin.webContents.send('sandbox:result', { ...report.summary, tasks: lastSandboxTasks, file: entry.file, entry_hash: entry.entry_hash });
  return { file: path.join(dir, 'runs', fileName), entry_hash: entry.entry_hash };
});

// ---------- Simulator interface layer (milestone 13): isaac-mock (original behaviour) / mujoco / newton ----------
// Python, MuJoCo and Newton are NOT bundled in the installer; by default C:\agent\gdo\sim2real\.venv is detected (Newton: .venv-newton), and python.exe can be set on the settings page.
// Not found -> that backend is disabled and shows "MuJoCo environment not installed"; nothing else is affected.
const SIM_DIR_DEFAULT = path.join('C:', 'agent', 'gdo', 'sim2real');
const SIM_BACKENDS = {
  mujoco: { script: 'gdo_mujoco.py', venv: '.venv', probe: 'import mujoco;print("MuJoCo", mujoco.__version__)', label: 'MuJoCo' },
  newton: { script: 'gdo_newton.py', venv: '.venv-newton', probe: 'import newton,warp,mujoco;print("Newton", newton.__version__, "/ Warp", warp.__version__, "/ MuJoCo", mujoco.__version__)', label: 'Newton（CPU）' },
};
function simCfg() {
  const s = readSettings();
  return { backend: s.simBackend || 'isaac-mock', simDir: s.simDir || SIM_DIR_DEFAULT, python: { mujoco: s.simPython || '', newton: s.simPythonNewton || '' } };
}
function simPython(cfg, b) { return cfg.python[b] || path.join(cfg.simDir, SIM_BACKENDS[b].venv, 'Scripts', 'python.exe'); }
function runPy(py, args, cwd, timeoutMs) {
  const { execFile } = require('child_process');
  return new Promise((resolve) => {
    execFile(py, args, { cwd, windowsHide: true, timeout: timeoutMs, maxBuffer: 32 * 1024 * 1024, env: { ...process.env, PYTHONIOENCODING: 'utf-8', PYTHONDONTWRITEBYTECODE: '1' } },
      (err, stdout, stderr) => resolve({ ok: !err, code: err ? (err.code ?? 1) : 0, stdout: String(stdout || ''), stderr: String(stderr || ''), err: err ? String(err.message || err) : null }));
  });
}
async function detectBackend(cfg, b) {
  const def = SIM_BACKENDS[b], py = simPython(cfg, b), script = path.join(cfg.simDir, def.script);
  const missing = b === 'mujoco' ? '未安裝 MuJoCo 環境' : '未安裝 Newton 環境';
  if (!fs.existsSync(py)) return { available: false, python: py, reason: `${missing}（找不到 ${py}）` };
  if (!fs.existsSync(script)) return { available: false, python: py, reason: `${missing}（找不到 ${script}）` };
  const r = await runPy(py, ['-c', def.probe], cfg.simDir, 90000);
  if (!r.ok) return { available: false, python: py, reason: `${missing}（無法載入：${(r.stderr || r.err || '').trim().split('\n').pop()}）` };
  return { available: true, python: py, script, version: r.stdout.trim().split('\n').pop() };
}
ipcMain.handle('sim:detect', async () => {
  const cfg = simCfg();
  const out = { backend: cfg.backend, simDir: cfg.simDir, python: { mujoco: simPython(cfg, 'mujoco'), newton: simPython(cfg, 'newton') }, backends: { 'isaac-mock': { available: true, version: 'Isaac Mock（原行為，不做物理）' } } };
  for (const b of Object.keys(SIM_BACKENDS)) out.backends[b] = await detectBackend(cfg, b);
  return out;
});
ipcMain.handle('sim:config', (_e, patch) => {
  const s = readSettings();
  if (typeof patch.backend === 'string' && ['isaac-mock', 'mujoco', 'newton'].includes(patch.backend)) s.simBackend = patch.backend;
  if (typeof patch.python === 'string') { if (patch.python.trim()) s.simPython = patch.python.trim(); else delete s.simPython; }
  if (typeof patch.pythonNewton === 'string') { if (patch.pythonNewton.trim()) s.simPythonNewton = patch.pythonNewton.trim(); else delete s.simPythonNewton; }
  writeSettings(s);
  return simCfg();
});
ipcMain.handle('sim:run', async (_e, { backend, bt }) => {
  const cfg = simCfg();
  if (!SIM_BACKENDS[backend]) return { backend, mock: true };
  const det = await detectBackend(cfg, backend);
  if (!det.available) return { backend, error: det.reason };
  const stamp = new Date().toISOString().replace(/[:.]/g, '-');
  const rel = `runs/${backend}-${stamp}`;
  const work = path.join(dataDir(), rel);
  fs.mkdirSync(work, { recursive: true });
  const btPath = path.join(work, 'bt.json'), outPath = path.join(work, 'report.json'), prefix = path.join(work, 'shot');
  fs.writeFileSync(btPath, JSON.stringify(bt, null, 2));
  const t0 = Date.now();
  const r = await runPy(det.python, [det.script, btPath, '--json', outPath, '--render', prefix], cfg.simDir, 900000);
  if (!r.ok || !fs.existsSync(outPath)) return { backend, error: `${SIM_BACKENDS[backend].label} 執行失敗：${(r.stderr || r.err || '').trim().split('\n').slice(-3).join(' / ')}` };
  const report = JSON.parse(fs.readFileSync(outPath, 'utf8'));
  // 3 offscreen screenshots: initial, first grasp close-up (or carry if missing), final
  const pngs = fs.readdirSync(work).filter((f) => f.startsWith('shot_') && f.endsWith('.png'));
  const pick = ['shot_initial.png', pngs.filter((f) => /^shot_grasp\d+\.png$/.test(f)).sort()[0] || 'shot_carry.png', 'shot_final.png'].filter((f) => pngs.includes(f));
  const images = pick.map((f) => { const b = fs.readFileSync(path.join(work, f)); return { file: `${rel}/${f}`, sha256: crypto.createHash('sha256').update(b).digest('hex'), dataUrl: 'data:image/png;base64,' + b.toString('base64') }; });
  const rec = { kind: `${backend}_recheck`, engine: report.engine, bt_sha256: crypto.createHash('sha256').update(JSON.stringify(bt)).digest('hex'), wall_s: (Date.now() - t0) / 1000, report, images: images.map(({ file, sha256 }) => ({ file, sha256 })) };
  const body = JSON.stringify(rec, null, 2);
  fs.writeFileSync(path.join(work, 'record.json'), body);
  // evidence chain: chained via prev_hash after the sandbox report (normally the line just before)
  const entry = appendChain({ file: `${rel}/record.json`, kind: rec.kind, verdict: report.summary?.verdict, report_sha256: crypto.createHash('sha256').update(body).digest('hex'), images_sha256: rec.images.map((x) => x.sha256) });
  return { backend, engine: report.engine, summary: report.summary, tasks: taskBrief(report.tasks), sandboxTasks: lastSandboxTasks, sandboxSummary: lastSandboxSummary, images, file: entry.file, entry_hash: entry.entry_hash, prev_hash: entry.prev_hash, wall_s: rec.wall_s };
});

// ---------- Landing adjudication (demo: 中介層裁決MVP stands in for SVG hardware; production landing is SVG hardware): read results from sim2real/out/mvp ----------
ipcMain.handle('mvp:status', () => {
  const cfg = simCfg();
  const dir = path.join(cfg.simDir, 'out', 'mvp');
  if (!fs.existsSync(dir)) return { available: false, reason: `尚無裁決結果（${dir}）` };
  const runs = fs.readdirSync(dir).filter((f) => f.endsWith('.json')).map((f) => { try { return JSON.parse(fs.readFileSync(path.join(dir, f), 'utf8')); } catch { return null; } })
    .filter((x) => x && x.format === 'gdo.mvp_adjudicated_run/1');
  if (!runs.length) return { available: false, reason: '尚無裁決結果' };
  const order = ['bt_pass', 'bt_sequence', 'deny_z_low', 'deny_speed', 'deny_unknown', 'deny_attitude', 'deny_combo'];
  runs.sort((a, b) => (order.indexOf(a.scenario) + 99) % 99 - (order.indexOf(b.scenario) + 99) % 99);
  let tamper = null;
  const tp = path.join(dir, 'tamper_check.json');
  if (fs.existsSync(tp)) { try { tamper = JSON.parse(fs.readFileSync(tp, 'utf8')); } catch {} }
  // 里程碑 14：規則包 v2 摘要（群組數、拆分、覆蓋率），讀 sim2real/rulepack_meta 的 provenance
  let rpInfo = null;
  const pp = path.join(cfg.simDir, 'rulepack_meta', 'rp-gdo-robot.provenance.json');
  if (fs.existsSync(pp)) {
    try {
      const p = JSON.parse(fs.readFileSync(pp, 'utf8')), c = p.coverage || {}, g = p.groups || {};
      if (p.v1_v2_v3) {   // 里程碑 15：規則包 v3（盒內失敗指令 0、盒內抽樣驗證、失敗歸因）
        const v3 = p.v1_v2_v3.v3, v2 = p.v1_v2_v3.v2, L = v3.leak, L2 = v2.leak, cls = (p.attribution && p.attribution.summary && p.attribution.summary.by_set) || {};
        const sum = (o, k) => ['train', 'validation', 'test'].reduce((n, x) => n + ((o[x] || {})[k] || 0), 0);
        const cnt = (k) => ['train', 'validation', 'test'].reduce((n, x) => n + ((cls[x] || {})[k] || 0), 0);
        rpInfo = { ver: 3, tools: v3.boxes, rules: v3.rules, falseAllow: v3.single_param_false_allow,
          split: Object.entries((p.boxes && p.boxes.split) || {}).map(([k, v]) => `${k}（${v.map((x) => ({ phase: '階段', target: '物件', yaw: '偏航' })[x] || x).join('＋')}）`),
          aInside: `${sum(L, 'a_inside')}/${sum(L, 'a_commands')}`, aInsideV2: `${sum(L2, 'a_inside')}/${sum(L2, 'a_commands')}`,
          aParts: ['train', 'validation', 'test'].map((x) => `${(L[x] || {}).a_inside || 0}/${(L[x] || {}).a_commands || 0}`),
          sampling: `${v3.interior_sampling.failed}/${v3.interior_sampling.points}`, samplingV2: v2.interior_sampling ? `${v2.interior_sampling.failed}/${v2.interior_sampling.points}` : null,
          valFB: v3.false_block_wide.rate, valFB_b: v3.false_block_narrow.rate, testFB: v3.false_block_test.rate, v2FB: v2.false_block_wide.rate, v2FB_b: v2.false_block_narrow.rate,
          nominalFB: v3.nominal_false_block, clsA: cnt('a'), clsB: cnt('b1') + cnt('b2') };
      } else
      rpInfo = { groups: (g.phase_to_group ? new Set(Object.values(g.phase_to_group)).size : null), split: g.split_groups || [], tools: Object.keys(p.bounds || {}).length,
        rules: p.v1_vs_v2 && p.v1_vs_v2.v2 ? p.v1_vs_v2.v2.rules : null, falseAllow: `${c.false_allow}/${c.violation_commands}`,
        simFailAllowed: `${(c.sim_failure_allowed_train || 0) + (c.sim_failure_allowed_validation || 0)}/${(c.sim_failure_commands_train || 0) + (c.sim_failure_commands_validation || 0)}`,
        valFB: c.validation_false_block_rate, valFB_b: c.validation_b_false_block_rate, nominalFB: `${c.nominal_false_block}/${c.nominal_commands}`, trainRuns: c.train_runs, v1: p.v1_vs_v2 ? p.v1_vs_v2.v1 : null };
    } catch {}
  }
  return { available: true, dir, tamper, rpInfo, runs: runs.map((r) => ({ scenario: r.scenario, decision: r.decision, proposed: r.tool_calls_proposed, allow: r.allow, deny: r.deny, executed: r.executed,
    ursim_programs_received: r.ursim_programs_received, verify: r.verify && r.verify.status, evidence_file: r.evidence_file, rulepack: r.rulepack, first_deny: (r.denied || [])[0] || null,
    pos_err_mm_max: r.run ? r.run.pos_err_mm_max : null })) };
});

ipcMain.handle('sandbox:notify', (_e, summary) => {
  if (mainWin && !mainWin.isDestroyed()) mainWin.webContents.send('sandbox:result', summary);
  return true;
});

ipcMain.handle('project:save', async (e, project) => {
  const win = BrowserWindow.fromWebContents(e.sender);
  const r = await dialog.showSaveDialog(win, {
    defaultPath: path.join(dataDir(), 'projects', `gdo-project-${Date.now()}.json`),
    filters: [{ name: 'GDO 專案', extensions: ['json'] }]
  });
  if (r.canceled || !r.filePath) return null;
  fs.writeFileSync(r.filePath, JSON.stringify(project, null, 2));
  return r.filePath;
});

ipcMain.handle('project:load', async (e) => {
  const win = BrowserWindow.fromWebContents(e.sender);
  const r = await dialog.showOpenDialog(win, { defaultPath: path.join(dataDir(), 'projects'), filters: [{ name: 'GDO 專案', extensions: ['json'] }], properties: ['openFile'] });
  if (r.canceled || !r.filePaths[0]) return null;
  return JSON.parse(fs.readFileSync(r.filePaths[0], 'utf8'));
});

ipcMain.handle('data:open', () => shell.openPath(dataDir()));

async function runHeadlessTest() {
  const log = (...a) => console.log('[GDO_TEST]', ...a);
  const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
  const fail = (msg) => { log('FAIL', msg); app.exit(1); };
  setTimeout(() => fail('timeout (10 min)'), 10 * 60 * 1000).unref();
  const shot = async (win, name) => {
    // 隱藏視窗的合成畫面可能停在舊幀 → 先強制重繪再擷取
    for (let i = 0; i < 4; i++) { win.webContents.invalidate(); await sleep(400); }
    const img = await win.webContents.capturePage();
    fs.mkdirSync(TEST_SHOT_DIR, { recursive: true });
    const f = path.join(TEST_SHOT_DIR, `${TEST_PREFIX}_${name}.png`);
    fs.writeFileSync(f, img.toPNG());
    log('screenshot', f);
  };
  const waitFor = async (win, expr, timeoutMs) => {
    const t0 = Date.now();
    while (Date.now() - t0 < timeoutMs) {
      try { if (await win.webContents.executeJavaScript(expr)) return true; } catch {}
      await sleep(400);
    }
    return false;
  };
  try {
    const errors = [];
    const watch = (win, tag) => win.webContents.on('console-message', (_e, level, message) => { if (level >= 3) errors.push(`${tag}: ${message}`); });
    watch(mainWin, 'main');
    await new Promise((r) => mainWin.webContents.once('did-finish-load', r));
    await sleep(800);
    await shot(mainWin, '01_主程式啟動');

    const chainPath = path.join(dataDir(), 'evidence.jsonl');
    const countLines = () => fs.existsSync(chainPath) ? fs.readFileSync(chainPath, 'utf8').split(/\r?\n/).filter(Boolean) : [];
    const linesBefore = countLines().length;

    // 主程式：展示模式（填入 Step 1→4、裁決、開啟沙盒並自動播放）
    await mainWin.webContents.executeJavaScript('runDemoMode()');
    const t0 = Date.now();
    while (!previewWin && Date.now() - t0 < 30000) await sleep(200);
    if (!previewWin) return fail('沙盒視窗沒有開啟');
    watch(previewWin, 'preview');
    await shot(mainWin, '02_展示模式裁決通過');
    if (!(await waitFor(previewWin, 'window.__gdo && window.__gdo.ready === true', 30000))) return fail('沙盒沒有就緒');
    if (!(await waitFor(previewWin, "window.__gdo.mode === 'run'", 30000))) return fail('沙盒沒有自動播放');
    await sleep(2500);
    await shot(previewWin, '03_沙盒自動播放中');
    if (!(await waitFor(previewWin, "window.__gdo.mode === 'done'", 8 * 60 * 1000))) return fail('排程沒有在時限內結束');
    await sleep(600);
    const summary = await previewWin.webContents.executeJavaScript('window.__gdo.report.summary');
    log('summary', JSON.stringify(summary));
    await shot(previewWin, '04_沙盒執行完成');
    // 第 10 節採用功能：靜態預檢寫入報告、執行回放可拖曳
    const extra = await previewWin.webContents.executeJavaScript('(() => { const sc = window.__gdo.report.static_check; window.__gdo.replay.seek(5); const st = window.__gdo.replay.state; window.__gdo.replay.exit(); return { sc: sc && { errors: sc.errors, warnings: sc.warnings }, replay: st && { t: st.t, end: st.end } }; })()');
    log('static_check / replay', JSON.stringify(extra));
    const okExtra = !!(extra.sc && extra.sc.errors === 0 && extra.replay && extra.replay.end > 5 && Math.abs(extra.replay.t - 5) < 1e-6);

    // 存入證據鏈
    await previewWin.webContents.executeJavaScript("window.__gdo.switchTab('report'); window.__gdo.saveRun();");
    if (!(await waitFor(previewWin, 'window.__gdo.lastSave && window.__gdo.lastSave.entry_hash', 15000))) return fail('saveRun 沒有回傳');
    const saved = await previewWin.webContents.executeJavaScript('window.__gdo.lastSave');
    log('saved', JSON.stringify(saved));
    await sleep(500);
    await shot(previewWin, '05_沙盒報告已存證');
    const lines = countLines();
    const last = JSON.parse(lines[lines.length - 1]);
    const okChain = lines.length === linesBefore + 1 && last.entry_hash === saved.entry_hash;
    log('evidence.jsonl', `${linesBefore} → ${lines.length} 行`, okChain ? 'OK' : 'MISMATCH');
    await sleep(500);
    await mainWin.webContents.executeJavaScript("document.getElementById('sandboxResult').scrollIntoView()");
    await sleep(400);
    await shot(mainWin, '06_主程式收到沙盒結果');
    // 里程碑 8／9：Step 5 治理裁決接上靜態預檢 → bt_pass ALLOW、bt_grasp_miss / bt_collision REJECT、bt_sequence（依順序推演）ALLOW
    const gov = {};
    for (const name of ['bt_pass', 'bt_grasp_miss', 'bt_collision', 'bt_sequence']) {
      gov[name] = await mainWin.webContents.executeJavaScript(`(async () => { const bt = await fetchDemo('${name}'); delete bt._demo; document.getElementById('outCandidate').value = JSON.stringify(bt, null, 2); proceedToStep(5); return { gov: govResult, errors: lastGovCheck ? lastGovCheck.errors : null, simBtn: document.getElementById('btnCont5').style.display !== 'none' }; })()`);
    }
    log('Step 5 裁決', JSON.stringify(gov));
    const okGov = gov.bt_pass.gov === 'ALLOW' && gov.bt_pass.simBtn && gov.bt_grasp_miss.gov === 'REJECT' && !gov.bt_grasp_miss.simBtn && gov.bt_collision.gov === 'REJECT' && !gov.bt_collision.simBtn && gov.bt_sequence.gov === 'ALLOW' && gov.bt_sequence.errors === 0;
    // 里程碑 11：bt_sequence 進入兩個選單；從主程式「載入展示檔」選單實際跑一次 → ALLOW、沙盒 PASS
    const menus = {
      main: await mainWin.webContents.executeJavaScript("[...document.querySelectorAll('#demoCaseSel option')].map(o => o.value).filter(Boolean)"),
      sandbox: await previewWin.webContents.executeJavaScript("[...document.querySelectorAll('#demoSel option')].map(o => o.value).filter(Boolean)"),
    };
    await mainWin.webContents.executeJavaScript("(() => { const s = document.getElementById('demoCaseSel'); s.value = 'bt_sequence'; s.dispatchEvent(new Event('change')); })()");
    await sleep(800);
    const seqGov = await mainWin.webContents.executeJavaScript('govResult');
    if (!(await waitFor(previewWin, "window.__gdo.tasks().length === 2 && window.__gdo.tasks()[1].target === 'gear_top_left' && window.__gdo.mode === 'run'", 30000))) return fail('bt_sequence 沒有在沙盒自動播放');
    if (!(await waitFor(previewWin, "window.__gdo.mode === 'done'", 8 * 60 * 1000))) return fail('bt_sequence 沒有在時限內結束');
    const seqRun = await previewWin.webContents.executeJavaScript('({ summary: window.__gdo.report.summary, tasks: window.__gdo.report.tasks.map(t => [t.target, t.grasp, t.placed, t.collisions.length]) })');
    log('bt_sequence 選單', JSON.stringify(menus), 'Step 5', seqGov, '沙盒', JSON.stringify(seqRun.summary));
    // 里程碑 11.5：語意目標 → 目標達成對照（劇本 A＝展示模式預設的那次、劇本 B 另跑一次）
    const goalA = { summary_goal: summary.goal || null };
    await mainWin.webContents.executeJavaScript("runDemoMode('B')");
    if (!(await waitFor(previewWin, "window.__gdo.tasks().length === 2 && window.__gdo.mode === 'run' && window.__gdo.goal && window.__gdo.goal.clauses && window.__gdo.goal.clauses[0].check.type === 'order_before'", 30000))) return fail('劇本 B 沒有在沙盒自動播放');
    if (!(await waitFor(previewWin, "window.__gdo.mode === 'done'", 8 * 60 * 1000))) return fail('劇本 B 沒有在時限內結束');
    const goalB = await previewWin.webContents.executeJavaScript('({ summary: window.__gdo.report.summary, items: window.__gdo.report.goal_result && window.__gdo.report.goal_result.items.map(x => x.id + ":" + x.status) })');
    const demoTag = await mainWin.webContents.executeJavaScript("!document.getElementById('demoTag').hidden");
    log('語意目標', 'A', JSON.stringify(goalA.summary_goal), 'B', JSON.stringify(goalB), 'demoTag', demoTag);
    const okGoal = !!(goalA.summary_goal && goalA.summary_goal.met === 3 && goalA.summary_goal.total === 3 && goalB.summary.goal && goalB.summary.goal.met === 3 && goalB.summary.verdict === 'PASS' && demoTag);
    const okSeq = menus.main.includes('bt_sequence') && menus.sandbox.includes('bt_sequence') && seqGov === 'ALLOW' && seqRun.summary.verdict === 'PASS' && seqRun.summary.total === 2;
    // Milestone 13 (per AMEND §2.1): Step 5 renamed to "Pre-Simulation Check", results shown as pass / returned
    const rename = await mainWin.webContents.executeJavaScript("(async () => { const bt = await fetchDemo('bt_pass'); delete bt._demo; document.getElementById('outCandidate').value = JSON.stringify(bt, null, 2); proceedToStep(5); return { title: document.querySelector('#step5 .step-header .t, [onclick=\"toggleStep(5)\"] .t').textContent, side: document.getElementById('sideGov').textContent, sys: document.getElementById('sysState').innerText }; })()");
    log('Step 5 改名', JSON.stringify(rename));
    const okRename = rename.title.includes('模擬前預檢') && !rename.title.includes('治理裁決') && rename.side.startsWith('預檢通過');
    // Milestone 13 (NEXT item 7): simulator interface layer -> MuJoCo recheck; result + 3 screenshots go into the evidence chain (chained to the sandbox report via prev_hash)
    const sim = await mainWin.webContents.executeJavaScript('window.gdo.simDetect()');
    log('模擬器後端', JSON.stringify(Object.fromEntries(Object.entries(sim.backends).map(([k, v]) => [k, v.available ? v.version : v.reason]))));
    let okSim = true, simRes = null;
    if (sim.backends.mujoco.available) {
      const before = countLines();
      await mainWin.webContents.executeJavaScript("(async () => { const s = document.getElementById('simBackend'); s.value = 'mujoco'; await setSimBackend('mujoco'); await sendToIsaac(); })()");
      if (!(await waitFor(mainWin, "document.getElementById('simCompare').style.display !== 'none' && document.querySelectorAll('#simCompare img').length === 3", 10 * 60 * 1000))) return fail('MuJoCo 複驗沒有回傳');
      const after = countLines();
      const lastSim = JSON.parse(after[after.length - 1]);
      simRes = await mainWin.webContents.executeJavaScript("({ out: document.getElementById('outIsaac').innerText, head: document.querySelector('#simCompare h4').innerText, rows: [...document.querySelectorAll('#simCompare tr')].slice(1).map(r => r.innerText.replace(/\\s+/g, ' ')) })");
      simRes.chain = { lines: [before.length, after.length], kind: lastSim.kind, prev_hash_ok: lastSim.prev_hash === JSON.parse(before[before.length - 1]).entry_hash, images: (lastSim.images_sha256 || []).length };
      log('MuJoCo 複驗', JSON.stringify(simRes));
      okSim = after.length === before.length + 1 && lastSim.kind === 'mujoco_recheck' && simRes.chain.prev_hash_ok && simRes.chain.images === 3 && /PASS/.test(simRes.out) && simRes.head.includes('3/3');
      await mainWin.webContents.executeJavaScript("document.getElementById('simCompare').scrollIntoView({ block: 'center' })");
      await sleep(500);
      await shot(mainWin, '07_沙盒vsMuJoCo對照');
      await mainWin.webContents.executeJavaScript("(async () => { const s = document.getElementById('simBackend'); s.value = 'isaac-mock'; await setSimBackend('isaac-mock'); })()");
    } else log('MuJoCo 環境不存在：略過複驗（介面應顯示「未安裝 MuJoCo 環境」）');
    // Landing adjudication panel (demo: 中介層裁決MVP)
    await mainWin.webContents.executeJavaScript("refreshMvp().then(() => document.getElementById('mvpPanel').scrollIntoView({ block: 'center' }))");
    await sleep(800);
    const mvp = await mainWin.webContents.executeJavaScript("document.getElementById('mvpBody').innerText.slice(0, 900)");
    log('落地裁決面板', JSON.stringify(mvp));
    // 里程碑 15：面板須顯示規則包 v3、「盒內失敗指令 0」與單一指令參數組合越界序列（若裁決結果存在）
    const okMvp = !fs.existsSync(path.join(simCfg().simDir, 'rulepack_meta', 'rp-gdo-robot.provenance.json')) || (mvp.includes('v3.0.0') && mvp.includes('盒內失敗指令 0') && mvp.includes('deny_combo'));
    log('規則包 v3 面板', okMvp);
    await shot(mainWin, '08_落地裁決面板');
    log('console errors', errors.length, JSON.stringify(errors.slice(0, 5)));
    const result = { ok: okGoal && okSeq && okChain && okExtra && okGov && okRename && okSim && okMvp && errors.length === 0 && summary.verdict === 'PASS', summary, saved, evidence_lines: [linesBefore, lines.length], static_check: extra.sc, replay: extra.replay, governance: gov, bt_sequence: { menus, gov: seqGov, ...seqRun }, goal: { A: goalA.summary_goal, B: goalB, demoTag }, step5_rename: rename, sim_backends: Object.fromEntries(Object.entries(sim.backends).map(([k, v]) => [k, v.available ? v.version : v.reason])), mujoco_recheck: simRes, mvp_panel: mvp, console_errors: errors };
    fs.writeFileSync(path.join(TEST_SHOT_DIR, `${TEST_PREFIX}_result.json`), JSON.stringify(result, null, 2));
    log(result.ok ? 'PASS' : 'FAIL');
    app.exit(result.ok ? 0 : 1);
  } catch (e) {
    fail(e && e.stack || String(e));
  }
}

// ---------- 啟動 ----------
if (!app.requestSingleInstanceLock()) {
  app.quit();
} else {
  app.on('second-instance', () => { if (mainWin) { if (mainWin.isMinimized()) mainWin.restore(); mainWin.focus(); } });

  app.whenReady().then(() => {
    protocol.handle('app', (req) => {
      const { pathname } = new URL(req.url);
      const rel = decodeURIComponent(pathname).replace(/^\/+/, '') || 'index.html';
      const full = path.normalize(path.join(APP_DIR, rel));
      if (!full.startsWith(APP_DIR)) return new Response('Forbidden', { status: 403 });
      return net.fetch(pathToFileURL(full).toString());
    });

    Menu.setApplicationMenu(Menu.buildFromTemplate([
      { label: '檔案', submenu: [
        { label: '開啟資料夾 (報告 / 專案)', click: () => shell.openPath(dataDir()) },
        { label: '開啟 3D 沙盒', accelerator: 'CmdOrCtrl+P', click: () => openPreviewWindow() },
        { type: 'separator' }, { role: 'quit', label: '結束' }
      ]},
      { label: '檢視', submenu: [
        { role: 'reload', label: '重新載入' }, { role: 'toggleDevTools', label: '開發者工具' },
        { type: 'separator' }, { role: 'resetZoom', label: '實際大小' }, { role: 'zoomIn', label: '放大' }, { role: 'zoomOut', label: '縮小' },
        { type: 'separator' }, { role: 'togglefullscreen', label: '全螢幕' }
      ]}
    ]));

    createMainWindow();
    if (TEST) runHeadlessTest();
    app.on('activate', () => { if (BrowserWindow.getAllWindows().length === 0) createMainWindow(); });
  });

  app.on('window-all-closed', () => { if (process.platform !== 'darwin') app.quit(); });
}
