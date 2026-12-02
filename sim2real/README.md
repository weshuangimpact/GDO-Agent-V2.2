# sim2real（里程碑 12、13）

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
| `sim_to_rule.py` | Sim-to-Rule：擾動掃描 → `rulepacks/rp-gdo-robot.v1.0.0.json`＋`rulepack_meta/`（provenance、violation_set） |
| `gdo_upstream.py` | OpenAI 相容上游（只驗 token），把指令序列以 tool_calls 回傳給中介層裁決 MVP |
| `gdo_adapter.py` | 機器人唯一出口：送 MVP 裁決 → 任一 DENY 整段不執行 → 全部 ALLOW 才送 URSim；執行 MVP verify.py |
| `mvp_stack.ps1` | 背景啟動／停止上游與 MVP 閘道（環境變數設定、埠被佔用自動換、token 只在環境變數） |
| `tamper_check.py` | 規則包複本改 1 個字元 → verify 必須判雜湊不符 |
| `ursim/ursim_io.py` | URSim 連線：URScript（30002）、RTDE 回讀（500 Hz）、座標轉換 |
| `ursim/Ui.java`、`Shot.java`、`dash.sh` | URSim 容器內 Xvfb 截圖／操作與 dashboard 指令（不碰主機桌面） |
| `TM_inquiry.md` | 達明 TM 詢問信草稿＋公開資訊整理 |

`evidence_mvp/`（MVP 證據單元）、`.venv*`、算圖 PNG 不放進 git。

## 執行順序（裁決展示）

```
.venv\Scripts\python sim_to_rule.py --n 60 --val 20
powershell -NoProfile -ExecutionPolicy Bypass -File mvp_stack.ps1 start
.venv\Scripts\python gdo_adapter.py --scenario bt_pass        # 另有 bt_sequence / deny_z_low / deny_speed / deny_unknown
.venv\Scripts\python tamper_check.py
powershell -NoProfile -ExecutionPolicy Bypass -File mvp_stack.ps1 stop
```
URSim 需另以 Docker 啟動 `universalrobots/ursim_e-series`（只開 127.0.0.1:30001-30004）。
