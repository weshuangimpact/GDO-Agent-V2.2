# sim2real（里程碑 12）

GDO Sim-to-Real 可行性驗證程式。說明與結果見同資料夾的 `SIM2REAL_RESEARCH.md`。

```
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python gdo_mujoco.py ..\desktop\app\demo\bt_pass.json --json out\mujoco\bt_pass.json --render out\mujoco\bt_pass
.venv\Scripts\python gdo_bt_export.py ..\desktop\app\demo\bt_pass.json examples\bt_pass
```

- `gdo_mujoco.py`：把 GDO 沙盒場景搬到 MuJoCo，以摩擦夾持（不黏附）執行同一份 BT，輸出與沙盒報告相同欄位。
- `gdo_bt_export.py`：GDO BT JSON → BehaviorTree.CPP v4 XML＋時間排序的單層 key-value 指令 JSON（SVG 可逐 key 解析，含雜湊鏈）。
- `sandbox_runs.mjs`：以 headless Chromium 執行 GDO 3D 沙盒取得對照報告。
- `draw_flow.py`：產生指令流程圖 `fig_command_flow.png`。
