# Third-Party Notices

GDO Agent 地端版隨程式打包了以下第三方程式（位於 `app/vendor/`，由 `npm run vendor` 自 node_modules 複製）：

| 套件 | 版本 | 授權 | 來源 |
|---|---|---|---|
| three.js（含 addons：OrbitControls、CSS2DRenderer、RoomEnvironment） | 0.170 | MIT | https://github.com/mrdoob/three.js |
| cannon-es | 0.20 | MIT | https://github.com/pmndrs/cannon-es |
| Electron（執行環境） | 33 | MIT | https://github.com/electron/electron |

## 參考概念（未複製程式碼）
以下功能參考了其他專案的**概念**，程式碼由 GDO 自行撰寫，未複製任何原始碼：

| GDO 功能 | 參考專案 | 該專案授權 |
|---|---|---|
| BT 靜態預檢（`app/bt_check.js`） | AIRLab-POLIMI/BTGenBot（bt_validator） | MIT |
| Step 4 BT 結構樹 | BehaviorTree/Groot、splintered-reality/py_trees_js | — |
| 沙盒執行回放、跳到上一個／下一個失敗事件 | johanubbink/klein-bt、rerun-io/rerun | MIT、Apache-2.0 |

