// GDO BT 靜態預檢（不跑物理，只看 BT 與初始場景幾何）
// 概念參考：AIRLab-POLIMI/BTGenBot 的 bt_validator（先做靜態檢查，再進模擬）。程式為 GDO 自行實作。
// 主程式（index.html）與 3D 沙盒（preview.js）共用同一份規則。

// 初始場景：物件參考點與包圍盒（與 preview.js 的 OBJECT_DEFS 一致，於沙盒實測取得）
export const SCENE = {
  gear_top_left:        { lo: [-0.52, 0.02, -0.40], hi: [-0.28, 0.05, -0.16] },
  gear_bottom_left:     { lo: [-0.52, 0.02, 0.16], hi: [-0.28, 0.05, 0.40] },
  gear_top_right:       { lo: [0.28, 0.02, -0.40], hi: [0.52, 0.05, -0.16] },
  shaft_top:            { lo: [-0.20, 0.02, -0.405], hi: [0.20, 0.07, -0.355] },
  shaft_bottom:         { lo: [-0.20, 0.02, 0.355], hi: [0.20, 0.07, 0.405] },
  shaft_right:          { lo: [0.395, 0.02, -0.10], hi: [0.445, 0.07, 0.30] },
  spring_top_left:      { lo: [-0.22, 0.02, -0.275], hi: [-0.14, 0.097, -0.025] },
  spring_bottom_left:   { lo: [-0.22, 0.02, 0.025], hi: [-0.14, 0.097, 0.275] },
  spring_top_right:     { lo: [0.18, 0.02, -0.275], hi: [0.26, 0.097, -0.025] },
  spring_bottom_center: { lo: [-0.025, 0.02, 0.18], hi: [0.225, 0.10, 0.26] },
  central_t_assembly:   { lo: [-0.125, 0.02, -0.15], hi: [0.18, 0.22, 0.15] },
};

// 料箱四面牆（AABB）
const WALLS = {
  bin_wall_n: { lo: [-0.6, 0, -0.46], hi: [0.6, 0.3, -0.44] },
  bin_wall_s: { lo: [-0.6, 0, 0.44], hi: [0.6, 0.3, 0.46] },
  bin_wall_w: { lo: [-0.61, 0, -0.45], hi: [-0.59, 0.3, 0.45] },
  bin_wall_e: { lo: [0.59, 0, -0.45], hi: [0.61, 0.3, 0.45] },
};
const BIN = { lo: [-0.6, 0, -0.45], hi: [0.6, 0.3, 0.45] };
// 夾爪幾何（相對 TCP，與 preview.js 相同）：掌半寬 0.08 × 0.02 × 0.04，中心在 TCP 上方 0.11 m；
// 手指半寬 0.009 × 0.0575 × 0.03，接近時張開 = min(0.2, 目標沿夾爪 X 半寬 + 0.035)
const PALM = { c: [0, 0.11, 0], h: [0.08, 0.02, 0.04] };
const FINGER_H = [0.009, 0.0575, 0.03], FINGER_CY = 0.0325;
const TCP_MARGIN = 0.03;   // 與沙盒判定 MISS 的包圍盒餘量相同

function num3(v) {
  if (!Array.isArray(v) || v.length < 3) return null;
  const r = v.slice(0, 3).map(Number);
  return r.every(Number.isFinite) ? r : null;
}

function collect(bt) {
  const out = [];
  const visit = (n, depth) => {
    if (!n || typeof n !== 'object') return;
    if (Array.isArray(n)) { n.forEach((c) => visit(c, depth)); return; }
    if (n.Node === 'FindGraspPoint') { out.push(n); return; }
    if (Array.isArray(n.Nodes)) n.Nodes.forEach((c) => visit(c, depth + 1));
    if (Array.isArray(n.children)) n.children.forEach((c) => visit(c, depth + 1));
  };
  visit(bt, 0);
  return out;
}

// Euler XYZ（與 three.js 相同順序）→ 旋轉矩陣
function rotMat([a, b, c]) {
  const ca = Math.cos(a), sa = Math.sin(a), cb = Math.cos(b), sb = Math.sin(b), cc = Math.cos(c), sc = Math.sin(c);
  return [
    [cb * cc, -cb * sc, sb],
    [ca * sc + sa * sb * cc, ca * cc - sa * sb * sc, -sa * cb],
    [sa * sc - ca * sb * cc, sa * cc + ca * sb * sc, ca * cb],
  ];
}

function boxAABB(tcp, m, part) {
  const lo = [Infinity, Infinity, Infinity], hi = [-Infinity, -Infinity, -Infinity];
  for (const sx of [-1, 1]) for (const sy of [-1, 1]) for (const sz of [-1, 1]) {
    const l = [part.c[0] + sx * part.h[0], part.c[1] + sy * part.h[1], part.c[2] + sz * part.h[2]];
    for (let i = 0; i < 3; i++) {
      const v = tcp[i] + m[i][0] * l[0] + m[i][1] * l[1] + m[i][2] * l[2];
      lo[i] = Math.min(lo[i], v); hi[i] = Math.max(hi[i], v);
    }
  }
  return { lo, hi };
}

const overlap = (a, b) => [0, 1, 2].every((i) => a.lo[i] < b.hi[i] && a.hi[i] > b.lo[i]);
const cm = (v) => (v * 100).toFixed(1) + ' cm';

/**
 * 回傳 { items: [{ level: 'ok'|'warn'|'err', task: number|null, rule, text }], errors, warnings, tasks }
 * err  = 治理裁決 REJECT：Target 不存在、格式錯誤、抓取點不在物件內、夾爪在抓取姿態下碰到料箱牆、放置點超出範圍
 * warn = 仍 ALLOW，但列出提醒：重複 Target、缺少 drop_xyz（用預設值）、放置點在料箱內或互相太近
 */
export function staticCheck(bt) {
  const items = [];
  const add = (level, task, rule, text) => items.push({ level, task, rule, text });
  if (!bt || typeof bt !== 'object' || Array.isArray(bt)) {
    add('err', null, '結構', 'BT 必須是 JSON 物件');
    return finish(items, 0);
  }
  if (!Array.isArray(bt.Nodes)) add('err', null, '結構', '缺少根層 Nodes 陣列');
  const nodes = collect(bt);
  if (!nodes.length) add('err', null, '結構', '找不到任何 FindGraspPoint 節點');
  else add('ok', null, '結構', `找到 ${nodes.length} 個 FindGraspPoint 節點`);

  const seen = new Map();
  const drops = [];
  nodes.forEach((n, i) => {
    const k = i + 1;
    const id = String(n.Target ?? '');
    const box = SCENE[id];
    const tcp = num3(n.offset_xyz), rot = num3(n.rot_euler) || [0, 0, 0], drop = num3(n.drop_xyz);
    if (!box) { add('err', k, 'Target', `任務 #${k}：場景中沒有 Target「${id || '(空白)'}」→ 沙盒會略過`); return; }
    if (seen.has(id)) add('warn', k, 'Target', `任務 #${k}：「${id}」與任務 #${seen.get(id)} 重複，第二次抓取時物件已被移走`);
    else seen.set(id, k);
    if (!tcp) { add('err', k, '參數', `任務 #${k}：offset_xyz 需為 3 個數值`); return; }
    if (n.rot_euler !== undefined && !num3(n.rot_euler)) add('err', k, '參數', `任務 #${k}：rot_euler 格式錯誤（需為 3 個數值）`);
    if (n.drop_xyz !== undefined && !drop) add('err', k, '參數', `任務 #${k}：drop_xyz 格式錯誤（需為 3 個數值）`);
    else if (!drop) add('warn', k, '參數', `任務 #${k}：缺少 drop_xyz，將以預設 [0.9, 0.15, 0] 代替`);

    // 抓取點是否落在物件包圍盒內（與沙盒 MISS 判定同一規則；以初始場景估算）
    const out = [0, 1, 2].map((a) => Math.max(box.lo[a] - TCP_MARGIN - tcp[a], 0, tcp[a] - box.hi[a] - TCP_MARGIN));
    if (out.some((d) => d > 0)) {
      const why = out[1] > 0 && tcp[1] > box.hi[1] ? `抓取高度 y=${tcp[1]} 高於物件頂端 ${box.hi[1]} m（差 ${cm(tcp[1] - box.hi[1])}）` : `抓取點偏離物件包圍盒 ${cm(Math.hypot(...out))}`;
      add('err', k, '抓取點', `任務 #${k} ${id}：${why} → 抓取點不在物件內，會抓空 (MISS)`);
    } else add('ok', k, '抓取點', `任務 #${k} ${id}：抓取點在物件範圍內`);

    // 夾爪（掌 + 兩指，接近時的張開寬度）在抓取姿態下是否與料箱牆重疊
    const m = rotMat(rot);
    const hx = [0, 1, 2].reduce((s, a) => s + Math.abs(m[a][0]) * (box.hi[a] - box.lo[a]) / 2, 0);
    const open = Math.min(0.2, Math.max(0.012, hx) + 0.035), fx = open + FINGER_H[0];
    const parts = [['夾爪掌', PALM], ['手指', { c: [-fx, FINGER_CY, 0], h: FINGER_H }], ['手指', { c: [fx, FINGER_CY, 0], h: FINGER_H }]];
    const hits = [];
    for (const [pname, part] of parts) {
      const bb = boxAABB(tcp, m, part);
      for (const [wname, w] of Object.entries(WALLS)) if (overlap(bb, w)) hits.push(`${pname}↔${wname}`);
    }
    if (hits.length) add('err', k, '碰撞', `任務 #${k} ${id}：抓取姿態下 ${[...new Set(hits)].join('、')} 會重疊 → 建議調整 rot_euler 或抓取點`);
    else add('ok', k, '碰撞', `任務 #${k} ${id}：抓取姿態下夾爪不碰牆`);

    if (drop) {
      const inBin = drop[0] > BIN.lo[0] && drop[0] < BIN.hi[0] && drop[2] > BIN.lo[2] && drop[2] < BIN.hi[2];
      if (Math.abs(drop[0]) > 2 || Math.abs(drop[2]) > 2) add('err', k, '放置點', `任務 #${k}：drop_xyz 超出工作範圍 |x|,|z| ≤ 2`);
      else if (inBin) add('warn', k, '放置點', `任務 #${k}：放置點在料箱內，可能壓到其他物件`);
      for (const d of drops) {
        const dist = Math.hypot(drop[0] - d.p[0], drop[2] - d.p[2]);
        if (dist < 0.12) add('warn', k, '放置點', `任務 #${k}：放置點與任務 #${d.k} 只相距 ${cm(dist)}，可能堆疊`);
      }
      drops.push({ k, p: drop });
    }
  });
  return finish(items, nodes.length);
}

function finish(items, tasks) {
  const errors = items.filter((x) => x.level === 'err').length;
  const warnings = items.filter((x) => x.level === 'warn').length;
  return { items, errors, warnings, tasks };
}

/** BT 結構樹（Groot / py_trees_js 風格的節點樹，給主程式預覽用）→ [{ depth, label, kind, detail }] */
export function btTree(bt) {
  const rows = [];
  const visit = (n, depth) => {
    if (!n || typeof n !== 'object') return;
    if (Array.isArray(n)) { n.forEach((c) => visit(c, depth)); return; }
    const kind = n.Node || n.Action || n.type || '(節點)';
    const isLeaf = !Array.isArray(n.Nodes) && !Array.isArray(n.children);
    let detail = '';
    if (n.Node === 'FindGraspPoint') detail = String(n.Target ?? '?');
    rows.push({ depth, kind, leaf: isLeaf, detail, target: n.Target });
    (n.Nodes || n.children || []).forEach((c) => visit(c, depth + 1));
  };
  visit(bt, 0);
  return rows;
}
