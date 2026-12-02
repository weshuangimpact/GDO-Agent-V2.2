// 將 three / cannon-es 複製到 app/vendor，讓程式完全離線運作（不依賴 CDN）
const fs = require('fs');
const path = require('path');
const root = path.join(__dirname, '..');
const nm = path.join(root, 'node_modules');
const out = path.join(root, 'app', 'vendor');
const files = [
  ['three/build/three.module.js', 'three/three.module.js'],
  ['three/examples/jsm/controls/OrbitControls.js', 'three/addons/controls/OrbitControls.js'],
  ['three/examples/jsm/renderers/CSS2DRenderer.js', 'three/addons/renderers/CSS2DRenderer.js'],
  ['three/examples/jsm/environments/RoomEnvironment.js', 'three/addons/environments/RoomEnvironment.js'],
  ['three/LICENSE', 'three/LICENSE'],
  ['cannon-es/dist/cannon-es.js', 'cannon-es/cannon-es.js'],
  ['cannon-es/LICENSE', 'cannon-es/LICENSE'],
];
for (const [src, dst] of files) {
  const s = path.join(nm, src), d = path.join(out, dst);
  if (!fs.existsSync(s)) { console.warn('skip (missing):', src); continue; }
  fs.mkdirSync(path.dirname(d), { recursive: true });
  fs.copyFileSync(s, d);
  console.log('vendored', dst);
}
