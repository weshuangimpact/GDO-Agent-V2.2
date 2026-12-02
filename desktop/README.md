# GDO Agent v5.0 — 地端安裝版

GDO 管線主程式 + 3D 動態沙盒（幾何預覽與物理驗證）的 Windows 桌面版。
three.js / cannon-es 都已內建在程式裡，**不需要網路也能使用**；只有呼叫 Gemini 時才會連網。

## 安裝

| 檔案 | 用途 |
|---|---|
| `GDO-Agent-Setup-5.0.0.exe` | 安裝程式：可選安裝位置、建立桌面捷徑「GDO Agent」。以目前使用者安裝，不需要系統管理員權限。 |
| `GDO-Agent-Portable-5.0.0.exe` | 免安裝版：直接雙擊執行，適合放在隨身碟。 |

> 安裝檔沒有程式碼簽章，第一次執行時 Windows SmartScreen 可能出現「Windows 已保護您的電腦」，請按「其他資訊 → 仍要執行」。

## 資料存放位置

| 內容 | 位置 |
|---|---|
| 沙盒驗證報告 | `文件\GDO-Agent\runs\run-<時間>.json` |
| 證據鏈 | `文件\GDO-Agent\evidence.jsonl`（每行一筆，`prev_hash` → `entry_hash` 以 SHA-256 串接） |
| 專案檔 | `文件\GDO-Agent\projects\*.json`（側欄「儲存專案／載入專案」） |
| 程式設定（模型、API Key） | `%APPDATA%\GDO Agent\settings.json` |

側欄「🗂️ 開啟資料夾」或選單「檔案 → 開啟資料夾」可以直接打開 `文件\GDO-Agent`。

### 證據鏈驗證方式
每筆 `entry` 的 `entry_hash = SHA-256(JSON.stringify({ ts, file, verdict, report_sha256, prev_hash }))`，
`report_sha256` 是對應報告檔內容的 SHA-256，第一筆的 `prev_hash` 為 `GENESIS`。
任何一份報告或任何一行被修改，後面的雜湊都會對不起來。

## API Key 的儲存方式
- 在主程式輸入 Gemini API Key 後按「儲存至本機」，Key 會以 Electron `safeStorage`（Windows DPAPI，綁定目前的 Windows 使用者）加密後寫入 `settings.json`。
- Key 不會存進瀏覽器 `localStorage`，也不會傳給頁面：Gemini 是由主程序（main process）呼叫，Key 放在 `x-goog-api-key` 標頭，不會出現在網址上。
- 欄位留空即沿用已儲存的 Key；儲存空值可刪除。
- 若系統沒有可用的加密金鑰庫，會改以 Base64 編碼保存，畫面上會提示。

## 使用方式
1. **管線主程式**：Step 1–5 以 stepper 顯示（待處理／進行中／已確認）。JSON 欄位會即時驗證，格式錯誤時會標出行列位置。
2. **3D 沙盒**：在 Step 4 按「👁️ 開啟動態沙盒預覽」，會開啟獨立視窗並載入 Candidate BT。執行結束後，結果會回傳到主程式第 3 區塊。
3. **證據鏈**：在沙盒「驗證報告」分頁按「🔒 存入本機證據鏈」。
4. **BT 靜態預檢與結構樹**：Step 4 貼上或生成 Candidate BT 後，下方立即顯示 BT 結構樹，並對每個任務做靜態預檢：Target 是否存在、抓取點是否落在物件上、夾爪（掌＋兩指）在抓取姿態下是否碰到料箱牆、放置點是否重疊。預檢結果也會出現在沙盒的 BT 分頁、任務卡片與驗證報告（`static_check`）。
   - **Step 5 治理裁決**：先做原本的 `Nodes` 檢查，再跑靜態預檢。
     - 有任何「錯誤」（Target 不存在、格式錯、抓取點不在物件內、夾爪撞牆）→ **REJECT**：裁決框逐條列出原因，停用「傳送至物理模擬」。
     - 只有「警告」（重複 Target、缺少 drop_xyz、放置點在料箱內或太近）→ **ALLOW**，裁決框以黃字列出警告。
     - 裁決結果會同步到側欄。
   - 預檢會依任務順序推演場景：每完成一個任務，該 Target 改放到它的 drop_xyz；後續任務的撞牆、干涉、抓取點檢查都用推演後的場景。障礙物包含料箱四面牆、箱底和其他物件。範例見 `demo/bt_sequence.json`：先移走 shaft_top，再夾原本會被它擋住的 gear_top_left。
   - 左下角「系統狀態」會隨流程更新：待機中 → Step N 進行中 → ALLOW／REJECT → 3D 沙盒執行中 → 沙盒 PASS／FAIL。新裁決會先清除舊的裁決提示。
   - Step 4 的「開啟動態沙盒預覽」不受 Step 5 影響，REJECT 的 BT 仍可在沙盒觀察失敗經過。
   - Step 4「呼叫 AI 生成」的預設輸出與沙盒的「預設範例」都是 `demo/bt_pass.json`。原本會撞北牆的那組保留在 `demo/bt_collision.json` 當反例。
5. **執行回放**：沙盒執行結束後，畫面上方會出現回放列。可以拖曳時間軸、播放，或按「⏮ 失敗／失敗 ⏭」（快捷鍵 `[` `]`）跳到每次碰撞或 MISS 前 0.4 秒；事件紀錄的每一行也可以點擊跳轉。按 ✕ 回到最終狀態。
6. **展示**：側欄「▶ 展示模式」右側可選劇本 A／B（`demo/demo_project_A.json`、`demo/demo_project_B.json`），會自動填入展示專案並確認 Step 1→4、裁決、開啟沙盒並自動播放；展示期間右上角固定顯示「展示模式・AI 輸出為預製資料」。「載入展示檔」可選 4 個案例（PASS／MISS／碰撞／依序推演）。沙盒頂列的「展示案例」下拉也能直接切換。
7. **語意目標（里程碑 11.5）**：Step 2 JSON 可加 `goal_clauses`（`{id, clause, intent, maps_to, check}`，check.type＝`target_placed`／`no_collision`／`cycle_time_max`／`order_before`），Step 2 下方顯示拆解、Step 4 下方顯示「語意目標追溯」（點子句高亮 BT 節點）。開啟沙盒時語意目標隨 BT 以 `_goal` 送出；沙盒上方顯示目標文字條，報告新增「目標達成對照」，`goal`／`goal_clauses`／`goal_result` 寫入報告 JSON（進證據鏈），主程式結果卡片顯示「語意目標 n/m 達成」。共用判定邏輯在 `app/goal_check.js`。沒有 `goal_clauses` 的舊專案顯示「未拆解」。

### 沙盒快捷鍵（輸入框聚焦時不觸發）
| 按鍵 | 功能 |
|---|---|
| `Space` | 執行／暫停 |
| `N` | 單步（跑完目前任務後暫停） |
| `R` | 重置場景 |
| `1` `2` `3` `4` | 等角／俯視／正視／側視 |
| `L` | 物件標籤開關 |
| `T` | TCP 軌跡開關 |
| `[` `]` | 回放：跳到上一個／下一個失敗事件（執行結束後） |

主程式選單：`Ctrl+P` 開啟 3D 沙盒。

## 從原始碼打包

需要 Node.js 18 以上（已在 Node 26 測過）。

```powershell
cd desktop
npm i
npm run vendor          # 把 three / cannon-es 複製到 app/vendor（離線用）
npm start               # 開發模式執行
npm run dist:win        # 產生 dist\GDO-Agent-Setup-5.0.0.exe 與 dist\GDO-Agent-Portable-5.0.0.exe
```

### Windows 打包常見問題
- **npm 11 擋下 Electron 安裝腳本**：執行 `npm install-scripts approve electron`，再跑一次 `npm i`。
- **Electron 解壓不完整（Node 26 + extract-zip）**：把 `%LOCALAPPDATA%\electron\Cache\...\electron-v33.4.11-win32-x64.zip` 解壓到 `node_modules\electron\dist`，並建立內容為 `electron.exe` 的 `node_modules\electron\path.txt`。
- **`Cannot create symbolic link`（winCodeSign）**：一般使用者沒有建立符號連結的權限。可以把 `winCodeSign-2.6.0.7z` 以 `7za x -x!darwin` 解壓到 `%LOCALAPPDATA%\electron-builder\Cache\winCodeSign\winCodeSign-2.6.0`，再重新打包。

### 自動化測試（headless，不開任何視窗）
```powershell
$env:GDO_HEADLESS_TEST = '1'
npx electron .                       # 或 dist\win-unpacked\"GDO Agent.exe"
```
測試會自動執行展示模式 → 沙盒自動播放到結束 → 截圖 → 寫入證據鏈並驗證 `evidence.jsonl` 多一行，然後結束（exit code 0 表示通過）。
截圖目錄可用 `GDO_SHOT_DIR` 指定，檔名前綴可用 `GDO_SHOT_PREFIX` 指定。

## 檔案結構
```
desktop/
  main.js            主程序：app:// 協定、IPC、safeStorage、證據鏈、測試模式
  preload.js         window.gdo API（contextIsolation + sandbox）
  scripts/vendor.js  複製 three / cannon-es 到 app/vendor
  build/icon.png     程式圖示
  app/index.html     管線主程式
  app/preview.html   3D 沙盒（preview.js / preview.css）
  app/bt_check.js    BT 靜態預檢規則（主程式與沙盒共用）
  app/demo/          展示專案（劇本 A／B）與 4 個展示 BT（隨程式打包）
  THIRD_PARTY_NOTICES.md  第三方授權與參考來源
```

## 參考來源
BT 靜態預檢參考了 BTGenBot（bt_validator）的概念，BT 結構樹參考了 Groot／py_trees_js，執行回放參考了 klein-bt／rerun。程式碼皆為自行撰寫，詳見 `THIRD_PARTY_NOTICES.md`。

## 操作手冊與 Demo 影片擷取（v5.0 里程碑 10）

- 操作手冊（APA 7 格式）：`docs/GDO_操作手冊_v5.0_zh-TW.docx/.pdf`、`docs/GDO_User_Manual_v5.0_en.docx/.pdf`。
- 擷取模式（只供產生 Demo 影片，不影響一般使用）：
  - 環境變數 `GDO_CAPTURE=1` 啟動時，兩個視窗都改為隱藏的 offscreen 1920×1080，沙盒以 `?capture=1` 開啟。
  - 沙盒停用 rAF，改由 `window.__gdoCapture.advance(1/30)` 推進固定模擬時間並重繪；`window.__gdoCapture.cam(pos, tgt, dur)` 用於運鏡。
  - 影片與 gif 不進 git。
