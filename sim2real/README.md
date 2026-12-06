# sim2real（里程碑 12、13、14、15）

GDO Sim-to-Real 程式。說明與實測結果見 `SIM2REAL_RESEARCH.md`（里程碑 13 在第 11 節）。

架構（里程碑 13）：① GDO 語意目標→BT → ② Sim-to-Real（3D 沙盒 → MuJoCo／Newton → URSim／TMflow）→ ③ Sim-to-Rule 規則包 → ④ SVG 裁決 → ⑤ 具身智能。**展示以中介層裁決 MVP（P3 軟體實施例）代替；正式落地為 SVG 硬體。**

## 環境

```
py -3.12 -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt          # MuJoCo 4.1、ur_rtde、fastapi／uvicorn／httpx
py -3.12 -m venv .venv-newton
.venv-newton\Scripts\python -m pip install -r requirements-newton.txt   # Newton 1.8（需 MuJoCo 3.17，所以另建 venv）
```

GDO 地端版預設偵測 `C:\agent\gdo\sim2real\.venv` 與 `.venv-newton`，也可在 GDO 區塊 1「模擬器後端設定」改 python.exe 路徑。安裝檔不含 Python。

## 檔案

| 檔案 | 用途 |
|---|---|
| `gdo_mujoco.py` | GDO 沙盒場景 → MuJoCo，摩擦夾持（不黏附）執行同一份 BT；放置門檻 3 cm。GDO「mujoco」後端呼叫它 |
| `gdo_newton.py` | 同一份 MJCF 場景 → Newton 1.8（SolverMuJoCo，CPU）；GDO「newton」後端呼叫它 |
| `gdo_bt_export.py` | GDO BT → BehaviorTree.CPP v4 XML＋時間排序的單層 key-value 指令 JSON（含雜湊鏈） |
| `sandbox_runs.mjs` | headless Chromium 執行 GDO 3D 沙盒，取得對照報告 |
| `consistency.py` | 預檢／沙盒 vs MuJoCo 逐任務一致性表（`out/consistency.md`） |
| `threeway.py` | 沙盒／MuJoCo／Newton 三方對照（`out/threeway.md`） |
| `sim_to_rule.py` | Sim-to-Rule v2（里程碑 14）：擾動掃描（6 程序平行）→ 依指令群組蒸餾 → `rulepacks/rp-gdo-robot.v2.0.0.json`＋`rulepack_meta/`（provenance 含 v1/v2 覆蓋率、violation_set、tool_naming）；v1 移到 `rulepacks_archive/` |
| `cmd_replay.py` | 指令重放器（里程碑 15）：直接在 MuJoCo 場景執行匯出的指令序列（gdo.commands/2），判定與 BT 執行器相同（119/120 次判定一致） |
| `sim_to_rule_v3.py` | Sim-to-Rule v3（里程碑 15）：`fidelity`（重放器一致性）→ `attribute`（失敗歸因 a／b1／b2）→ `boxes`（盒內抽樣＋拆分／收窄直到 0 失敗）→ `test`（保留測試集掃描＋歸因）→ `v2sample`（v2 盒同樣抽樣對照）；每 100 筆存檔可接續，工作程序數 `GDO_S2R_WORKERS`（預設 3） |
| `s2r_v3_finalize.py`、`v3_tables.py` | 寫出 `rulepacks/rp-gdo-robot.v3.0.0.json`＋`rulepack_meta/`（provenance 含 v1/v2/v3 對照、失敗歸因表、逐盒抽樣、`deny_combo.json`），v2 移到 `rulepacks_archive/`；表格輸出到 `out/v3/` |
| `diag_aligned.py` | 診斷：接近指令對齊下降後，a 類失敗是否仍失敗（621/632 仍失敗） |
| `consistency4.py` | 預檢／沙盒／MuJoCo／Newton 四方逐任務一致性表（`out/v2/consistency_4way.md`） |
| `v2_tables.py`、`mvp_tables.py` | 規則包 v1 vs v2、規則盒、裁決測試與 URSim 誤差表（`out/v2/`、`out/mvp/`） |
| `TM_inquiry_final.md` | 達明 TM 詢問信定稿（繁中＋英文，未寄出） |
| `gdo_upstream.py` | OpenAI 相容上游（只驗 token），把指令序列以 tool_calls 回傳給中介層裁決 MVP |
| `gdo_adapter.py` | 機器人唯一出口：送 MVP 裁決 → 任一 DENY 整段不執行 → 全部 ALLOW 才送 URSim；執行 MVP verify.py |
| `mvp_stack.ps1` | 背景啟動／停止上游與 MVP 閘道（環境變數設定、埠被佔用自動換、token 只在環境變數） |
| `tamper_check.py` | 規則包複本改 1 個字元（第一個 move_transport 速度上限）→ verify 必須判雜湊不符；參數為版本（里程碑 15 用 3.0.0） |
| `ursim/ursim_io.py` | URSim 連線：URScript（30002）、RTDE 回讀（500 Hz）、座標轉換 |
| `ursim/Ui.java`、`Shot.java`、`dash.sh` | URSim 容器內 Xvfb 截圖／操作與 dashboard 指令（不碰主機桌面） |
| `TM_inquiry.md` | 達明 TM 詢問信草稿＋公開資訊整理 |

`evidence_mvp/`（MVP 證據單元）、`.venv*`、算圖 PNG、掃描快取（`out/s2r_*_runs*.json`）與重放存檔（`out/v3/ckpt_*.jsonl`）不放進 git。

## 執行順序（裁決展示）

```
.venv\Scripts\python sim_to_rule.py --n 320 --val 100                   # 寬範圍掃描（約 2×321 次訓練＋2×101 次驗證）
rem 里程碑 14 實際做法：窄、寬兩次掃描，快取改名為 out\s2r_v2_runs_narrow.json／_wide.json 後合併訓練：
.venv\Scripts\python sim_to_rule.py --ranges narrow --n 320 --val 100
.venv\Scripts\python sim_to_rule.py --combine
powershell -NoProfile -ExecutionPolicy Bypass -File mvp_stack.ps1 start
rem 里程碑 15：規則包 v3（2～3 個工作程序要數小時；中途被停止可直接重跑，從存檔接續）
.venv\Scripts\python sim_to_rule_v3.py fidelity
.venv\Scripts\python sim_to_rule_v3.py attribute
.venv\Scripts\python sim_to_rule_v3.py boxes
.venv\Scripts\python sim_to_rule_v3.py test
.venv\Scripts\python sim_to_rule_v3.py v2sample
.venv\Scripts\python s2r_v3_finalize.py
.venv\Scripts\python v3_tables.py
.venv\Scripts\python gdo_adapter.py --scenario bt_pass        # 另有 bt_sequence / deny_z_low / deny_speed / deny_unknown / deny_attitude / deny_combo
.venv\Scripts\python tamper_check.py 3.0.0
powershell -NoProfile -ExecutionPolicy Bypass -File mvp_stack.ps1 stop
```
URSim 需另以 Docker 啟動 `universalrobots/ursim_e-series`（只開 127.0.0.1:30001-30004）。

## 規則包 v2 重點（里程碑 14）

- 指令 JSON 的 `cmd` 為指令群組（move_approach、move_grasp、move_transport、move_place、move_retreat、gripper_set）；MVP tool 名稱為群組，必要時加 `__<物件>` 或 `__close／__open`（`rulepack_meta/rp-gdo-robot.tool_naming.json`）。
- 姿態欄位 `rx_deg／ry_deg／rz_deg`：gdo_bin Z-up 固定軸 X→Y→Z（R = Rz·Ry·Rx），度；(0,0,0) 為夾爪朝下。四元數不送交裁決，URSim 依已裁決的 rx/ry/rz 執行。
- 夾爪接近／釋放開口 = min(0.25, 物件半寬 + 0.02)；安全範圍見 `out/v2/opening_probe.md`。
- 安全餘裕與 v1 相同，未縮小；結果見 `SIM2REAL_RESEARCH.md` 第 12 節。

## 規則包 v3 重點（里程碑 15）

- 優先順序：盒內失敗指令必須為 0，誤擋是次要指標。
- 失敗歸因：一筆指令代入、其他標稱，在 MuJoCo 重放。
  - a 類（單獨即失敗）：拆分或收窄規則盒。
  - b 類（跨指令、序列）：能力邊界，由預檢＋物理模擬攔下；SVG／中介層裁決只管每筆指令的上下限。
- 每個盒子的內部用角點＋拉丁超立方抽樣重放，有失敗就拆分（物件／階段／偏航）或收窄，最後 2,060 點 0 失敗。
- 命名多了階段與偏航，例：`move_grasp__gear_top_left__yaw30`、`move_transport__lift__shaft_top`（`rulepack_meta/rp-gdo-robot.tool_naming.json`）。
- 結果與誤擋代價見 `SIM2REAL_RESEARCH.md` 第 13 節。
