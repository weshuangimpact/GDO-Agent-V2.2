// 只暴露受控 API 給頁面（contextIsolation + sandbox）
const { contextBridge, ipcRenderer } = require('electron');

contextBridge.exposeInMainWorld('gdo', {
  isDesktop: true,
  getSettings: () => ipcRenderer.invoke('settings:get'),
  setSettings: (patch) => ipcRenderer.invoke('settings:set', patch),
  gemini: (args) => ipcRenderer.invoke('gemini:generate', args),
  openPreview: (bt, opts) => ipcRenderer.invoke('preview:open', bt, opts || {}),
  getLaunchOptions: () => ipcRenderer.invoke('preview:launchOptions'),
  getBT: () => ipcRenderer.invoke('preview:getBT'),
  setBT: (bt) => ipcRenderer.invoke('preview:setBT', bt),
  onBT: (cb) => ipcRenderer.on('bt:update', (_e, bt, opts) => cb(bt, opts || {})),
  saveRun: (report) => ipcRenderer.invoke('runs:save', report),
  notifyResult: (summary) => ipcRenderer.invoke('sandbox:notify', summary),
  onSandboxResult: (cb) => ipcRenderer.on('sandbox:result', (_e, r) => cb(r)),
  saveProject: (p) => ipcRenderer.invoke('project:save', p),
  loadProject: () => ipcRenderer.invoke('project:load'),
  openDataDir: () => ipcRenderer.invoke('data:open'),
  simDetect: () => ipcRenderer.invoke('sim:detect'),
  simConfig: (patch) => ipcRenderer.invoke('sim:config', patch),
  simRun: (args) => ipcRenderer.invoke('sim:run', args),
  mvpStatus: () => ipcRenderer.invoke('mvp:status')
});
