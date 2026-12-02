// 以 headless Chromium 執行 GDO 3D 沙盒（three.js + cannon-es），取得 bt_pass／bt_collision／bt_sequence 的報告 JSON，
// 作為 MuJoCo 對照組。需先在 desktop/app 啟動靜態伺服器：python -m http.server 5178 --bind 127.0.0.1
// 用法：node sandbox_runs.mjs   （playwright 取自 C:\agent\gdo\tools\node_modules）
import { createRequire } from 'module';
import fs from 'fs';
const require = createRequire('C:/agent/gdo/tools/package.json');
const { chromium } = require('playwright');
const OUT = 'C:/agent/gdo/sim2real/out/sandbox';
fs.mkdirSync(OUT, { recursive: true });
const b = await chromium.launch({ headless: true, args: ['--use-angle=swiftshader', '--enable-unsafe-swiftshader'] });
const p = await b.newPage({ viewport: { width: 1280, height: 800 } });
await p.goto('http://127.0.0.1:5178/preview.html?speed=4&maxsub=48&bg=1');
await p.waitForFunction(() => window.__gdo && window.__gdo.ready, null, { timeout: 60000 });
// 里程碑 13：四個展示 BT ＋ 修正前的 bt_sequence（bt_seq_orig.json）
const extra = { bt_sequence_orig: JSON.parse(fs.readFileSync('C:/agent/gdo/sim2real/bt_seq_orig.json', 'utf8')) };
const names = process.argv.slice(2).length ? process.argv.slice(2) : ['bt_pass', 'bt_grasp_miss', 'bt_collision', 'bt_sequence', 'bt_sequence_orig'];
for (const name of names) {
  if (extra[name]) await p.evaluate((bt) => window.__gdo.loadBT(bt), extra[name]);
  else await p.evaluate((n) => window.__gdo.loadDemo(n), name);
  await p.waitForTimeout(800);
  await p.evaluate(() => { window.__gdo.setSpeed(4); window.__gdo.play(); });
  await p.waitForFunction(() => window.__gdo.mode === 'done', null, { timeout: 300000 });
  const r = await p.evaluate(() => window.__gdo.report);
  fs.writeFileSync(`${OUT}/${name}.json`, JSON.stringify(r, null, 1));
  console.log(name, JSON.stringify(r.summary), r.tasks.map((t) => `${t.target}:${t.grasp}:${t.placement_error_m}:${t.collisions.length ?? t.collisions}`).join(' '));
}
await b.close();
