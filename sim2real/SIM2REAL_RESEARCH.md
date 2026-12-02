# GDO Sim-to-Real 調查與可行性驗證（里程碑 12）

- 日期：2026-12-02　｜　依據：`GDO_TASK_SIM2REAL.md`　｜　範圍：調查＋可行性驗證，**未改動已交付的 GDO 程式**
- 標記：**[事實]** 有來源 URL（查證日 2026-12-02）；**[推論]** 依事實推導；**未確認** 查無可靠來源。網路調查由兩個子代理執行，逐項來源保存在 `sim2real/research/` 兩份底稿，本文摘錄重點；底稿中的 URL 我沒有逐一重新點開複查。
- 實測部分（第 2、6、7 節）全部在本機實際執行，數字取自輸出檔。

---

## 1. 摘要與建議路徑

**一句話建議**：先在 Windows 筆電上用 **MuJoCo（CPU、headless）做 GDO 治理閘之後的第二道物理複驗**，同時以 `gdo_bt_export.py` 產出的「單層 key-value 指令 JSON」作為 **SVG 矽裁決閘的標準輸入**，第一個實機對接選 **達明 TM（TMflow Simulator ＋ Listen Node）**，UR URSim（Docker）當免費、可重現的第二目標；Isaac Sim 留到有 RTX GPU（或 Taipei-1／TWCC）時再做。

本次實測重點：

| 項目 | 結果 |
|---|---|
| 筆電硬體 | i5-1335U、16 GB RAM、Intel Iris Xe（**無 NVIDIA GPU**）→ Isaac Sim 不可行；MuJoCo 可行 |
| MuJoCo 4.1.0（venv） | 同一份 BT、同一場景，`bt_pass` 3/3 PASS（與沙盒一致）；`bt_collision` 與 `bt_sequence` 結果**比沙盒更嚴格**（詳第 6 節） |
| 重要發現 | 沙盒的夾取用「黏附」（LockConstraint），**偏心或被牆擋住的夾取在沙盒仍會成功**；換成摩擦夾持後會落空。劇本 B 的 `bt_sequence` 第 2 個任務即屬此類（沙盒放置誤差 9.9 cm 仍判成功） |
| BT 匯出 | 3 個展示 BT → BehaviorTree.CPP v4 XML（XML 解析通過）＋時間排序指令 JSON（24／24／16 筆，含雜湊鏈） |

![指令流程](fig_command_flow.png)

*圖 1：建議的指令流程（實線＝本次已實作／驗證；虛線＝需外部平台或待決定）。*

---

## 2. 筆電硬體與環境（唯讀檢查）

只讀取系統資訊，未安裝、未啟動任何服務。原始輸出：`sim2real/hw_check.json`。

| 項目 | 結果 | 對 Sim2Real 的意義 |
|---|---|---|
| CPU | 13th Gen Intel Core i5-1335U，10 核 12 執行緒 | MuJoCo 單場景即時以上；批次可用 `mujoco.rollout` 多執行緒 |
| RAM | 15.7 GB | 低於 Isaac Lab 建議 32 GB |
| GPU | Intel Iris Xe（driver 32.0.101.5763）；`nvidia-smi` 不存在 | **Isaac Sim 最低需 RTX 4080 16 GB → 不可行**；ManiSkill3 GPU 模擬不可行 |
| 作業系統 | Windows 11 Home 10.0.26200 | — |
| WSL2 | 已安裝，發行版 `Ubuntu`（v2，停止中）、`docker-desktop`（v2，停止中） | 可跑 ROS 2／URSim，但需啟動 WSL／Docker（屬系統層操作，待 Wes 決定） |
| Docker | CLI 29.9.3 已安裝（Docker Desktop 未啟動，未測試） | URSim 官方 Docker 映像可用的前提 |
| Python | 3.12.10（MuJoCo 裝在 `sim2real\.venv`，未動全域） | — |
| C: 可用空間 | 286 GB | 足夠 |

---

## 3. 高擬真模擬器比較（§1.1）

詳表與每項來源見 `sim2real/research/1_1_simulators.md`。

| 模擬器（版本／日期） | 授權／費用 | Windows | GPU | ROS 2 | 抓取／接觸 | GDO BT 對應 |
|---|---|---|---|---|---|---|
| **MuJoCo 4.1.0（2026-12-01）** | Apache-2.0 免費 | `pip install mujoco` 原生 | 不需要 | `mujoco_ros2_control` 0.1.4 | 軟接觸、elliptic 摩擦錐、condim 3/4/6 | mocap＋weld 拖曳夾爪，FindGraspPoint → 8 段 waypoint（本次已實作） |
| Genesis 1.5.0（2026-11-23） | Apache-2.0 | 原生；Intel GPU 僅 CPU 模擬 | 可純 CPU | 未確認 | 多求解器（剛體、FEM、MPM、IPC） | IK → `plan_path`（需另裝 OMPL） |
| Isaac Sim 6.2 ／ Isaac Lab 3.0 | 內部 R&D 免費；交付第三方需 NVIDIA AI Enterprise（價格未列） | Win11 支援 | **RTX 4080 16 GB 以上** | 內建（Windows 走 Pixi＋Jazzy） | PhysX 5，高擬真 | 差分 IK／RMPflow 或經 ROS 2 接 MoveIt |
| Gazebo Jetty／Harmonic＋MoveIt 2 | 開源免費 | 官方稱 Windows「experimental」 | 物理不需 | 原生 | DART 預設；抓取品質未確認 | **MoveIt Task Constructor** pick/place stage 幾乎一對一 |
| ManiSkill3 3.0.1 | 程式 Apache-2.0；**資產 CC BY-NC（非商用）** | 僅 CPU 模擬 | Linux＋NVIDIA 才有 GPU 平行 | 未確認 | PhysX 5 | 內建 mplib 腳本化 pick |
| PyBullet 3.2.7（2025-01-30） | zlib | **PyPI 無 Windows wheel** | 不需 | 未確認 | 一般 | 不建議（維護停滯） |

[推論] 階段 A（筆電）＝MuJoCo，Genesis 次選；階段 B（接近真機）＝Gazebo＋ROS 2＋MoveIt 2（Ubuntu／WSL2），或 Isaac Sim（需 RTX GPU）。

---

## 4. 廠商模擬器與實機介面（§1.2，達明、上銀優先）

詳表與來源見 `sim2real/research/1_2_vendors_1_3_command_1_5_taiwan.md`。

| 廠商 | 模擬器 | 外部指令介面 | ROS 2 | 對 GDO 的意義 [推論] |
|---|---|---|---|---|
| **達明 TM** | TMflow 2.16 起內建 Simulator，可測 Listen Node（是否免費、OS：**未確認**）；TMstudio Pro（價格未公開） | Listen Node：TCP server **port 5890**，收 TMscript 文字（`$TMSCT` 封包）；Modbus TCP；TMflow 2.22 RTRS（細節未確認） | `tmr_ros2`（TMflow 1.76–1.88）、`tm2_ros2`（TMflow 2.14+，Foxy/Humble） | 最直接：指令 JSON → TMscript（PTP／Line＋夾爪 I/O）字串；Simulator 可做不碰實機的閉環測試 |
| **上銀 HIWIN** | HRSS offline（下載方式、費用：**未確認**） | HRSDK：Windows C++／C#／VB 函式庫，需 HRSS ≥ V3.2.5（次級來源） | GitHub `HIWINCorporation/hiwin_ros`（內容未確認）；Intel ECI ROS 2 Humble 閘道（HRSS ≥ 3.2.16）。任務書提到的 `hiwin_robot_client` **查無** | Windows DLL 路線對 Windows 版 GDO 友善；需向上銀索取 HRSS offline 與最新 HRSDK |
| UR | **URSim 免費，官方 Docker 映像** | RTDE TCP 30004（e-Series 500 Hz、CB3 125 Hz）、External Control URCap | 官方 ROS 2 driver（BSD-3） | 唯一確認「免費＋Docker」的平台，最適合自動化整合測試 |
| Franka | 無控制器模擬器；franka_ros2 有 Gazebo | FCI 1 kHz，需 Linux、RTT < 1 ms | franka_ros2 | 研究用途；GDO 只送高階目標 |
| ABB | RobotStudio Freemium／Premium（價格未公開） | EGM（UDP＋protobuf，選項 689-1 需授權）、RWS（REST） | 無官方公開驅動 | 協定為 protobuf，非 JSON |
| FANUC | ROBOGUIDE 30 天試用（價格未公開） | 官方 ROS 2 driver 需 J519＋R912（或 S636） | 官方 fanuc_driver（Humble／Jazzy） | 需購買控制器選項 |
| RoboDK | Trial 30 天；Professional €3,995 永久 | Python API＋100+ post processor（TM 有；HIWIN 是否有未確認） | 非 ROS 原生 | 可當多品牌轉譯層，但商用需授權 |

---

## 5. 指令層：BT.CPP、位姿、校正、序列化與 SVG（§1.3）

1. **BehaviorTree.CPP v4**：XML 根節點 `BTCPP_format="4"`，port 以屬性傳值、`{key}` 為 blackboard 參照，自訂節點以 `providedPorts()` 宣告 [事實]。Nav2、MoveIt Pro 都以 BT.CPP v4 為基礎 [事實]。GDO 的對應已實作於第 7 節。
2. **位姿表示**：ROS 慣例為 SI 單位、右手系（REP 103）、`geometry_msgs/Pose`＝位置＋四元數 (x, y, z, w) [事實]。GDO 現行 `rot_euler` 未在 JSON 中標示慣例；實測沙盒是 three.js 的 `'XYZ'`、Y-up。**匯出器已把座標轉成 Z-up、四元數，並在檔頭寫明 frame_id 與軸向對應**。
3. **校正**：模擬中的 Target 位姿是真值；真機需「相機 → 手眼校正（easy_handeye2／MoveIt Calibration）→ TF2 轉到 base」[事實：工具存在]。[推論] 校正誤差應成為治理閘的容差項。
4. **CDR vs JSON 與 SVG**：ROS 2 訊息在線上是 **CDR 二進位**（DDS/RTPS），不是 JSON [事實]；rosbridge 提供 JSON 介面 [事實]。廠商層也各不相同：TM 是 TMscript 文字、UR 是 URScript／RTDE 二進位、ABB EGM 是 protobuf。
   - [推論] **SVG 以 JSON key 解析的前提是：SVG 放在「轉成廠商格式之前」，且 adapter 是唯一能連到機器人的出口**（圖 1 ⑧→⑨）。若 SVG 要放在 ROS 2 網路上，需另做 CDR 反序列化或強制經 rosbridge，且要以 SROS2／網段隔離防止繞過（SROS2 細節未確認）。
   - 本次匯出的指令 JSON 為**單層 key-value**（沒有巢狀物件），每筆帶 `prev_hash`／`hash`，SVG 可逐筆檢查速度、力、工作範圍與雜湊鏈後放行。

---

## 6. MuJoCo 可行性驗證（§3.1）

### 6.1 做法

- 環境：`C:\agent\gdo\sim2real\.venv`，`mujoco 4.1.0`、`numpy 2.5.5`、`pillow`（只裝在 venv）。
- 程式：`sim2real/gdo_mujoco.py`。場景由沙盒的 `preview.js` 常數直接搬過來：料箱 1.2×0.9×0.3 m、11 個物件（位置、姿態、質量相同；形狀與 cannon-es 的碰撞體一致：齒輪／軸／彈簧＝圓柱，T 組件＝盒＋圓柱，參考點相同）。座標 Y-up → Z-up。
- 動作：每個 FindGraspPoint 依沙盒相同的 8 階段與時長模型（線速 0.6／0.25 m/s、角速 1.6 rad/s、開合 0.35 m/s）執行；成功判定也相同（抬升 ≥ 0.2 m 才算夾到，放置水平誤差 < 12 cm 算放置成功）。
- **刻意的差異**（這正是要驗證的）：

| | GDO 沙盒（cannon-es） | MuJoCo 可行性模型 |
|---|---|---|
| 夾取 | 手指合到物件寬度後，以 **LockConstraint 黏住** | 兩指位置控制，**力上限 120 N**，只靠摩擦夾住（elliptic 錐、impratio 10、手指摩擦 1.0） |
| 夾爪本體 | 運動學剛體，穿過牆仍照軌跡走 | 自由剛體，以 weld 軟約束跟隨目標，**撞到牆會被擋住、偏轉** |
| 碰撞計數 | 夾爪與牆／其他物件接觸事件 | 同上，加 0.2 s 去抖動；另外記錄夾爪碰到箱底（bin_floor） |
| 步長 | 1/120 s | 0.002 s（implicitfast） |

### 6.2 逐任務對照

| BT | 任務 | 沙盒：夾取／放置誤差／碰撞 | MuJoCo：夾取／放置誤差／碰撞 | 一致？ |
|---|---|---|---|---|
| bt_pass | 1 shaft_top | OK／0.07 cm／0 | OK／0.10 cm／0 | ✔ |
| bt_pass | 2 gear_top_left | OK／0.00 cm／0 | OK／0.00 cm／0 | ✔ |
| bt_pass | 3 central_t_assembly | OK／0.00 cm／0 | OK／1.93 cm／0 | ✔（誤差略大：放開時 T 組件輕微滑動） |
| **bt_pass 總結** | | **PASS 3/3，碰撞 0，36.66 s** | **PASS 3/3，碰撞 0，35.70 s** | ✔ |
| bt_collision | 1 shaft_top | OK／0.08 cm／撞北牆 1 | **MISS**／—／北牆、箱底 | 判定同為 FAIL；MuJoCo 中手被牆擋住、物件沒被帶起 |
| bt_collision | 2 gear_top_right | OK／0.00 cm／撞北牆 1 | **MISS**／—／北牆、箱底 | 同上 |
| bt_collision | 3 central_t_assembly | OK／0.00 cm／0 | OK／2.16 cm／0 | ✔ |
| **bt_collision 總結** | | **FAIL**：3/3 放置，碰撞 2 | **FAIL**：1/3 放置，碰撞事件 4 | 判定一致，MuJoCo 更嚴格 |
| bt_sequence | 1 shaft_top | OK／0.07 cm／0 | OK／0.10 cm／0 | ✔ |
| bt_sequence | 2 gear_top_left | OK／**9.86 cm**／0（< 12 cm 判成功） | **MISS**／—／手指碰箱底 | **✘ 不一致** |
| **bt_sequence 總結** | | **PASS 2/2** | **FAIL 1/2** | ✘ |

原始輸出：`sim2real/out/sandbox/*.json`（沙盒報告）、`sim2real/out/mujoco/*.json`。

### 6.3 解讀

- `bt_pass`：兩個引擎結果一致，代表場景、座標轉換、時長模型都對上了（總時間差 1 s 來自沙盒的額外等待）。
- `bt_collision`：沙盒裡夾爪「穿牆」後照樣夾起物件（只記錄碰撞）；MuJoCo 裡夾爪被北牆擋住、手掌偏轉，手指根本合不到物件兩側 → MISS。**兩邊都判 FAIL，但 MuJoCo 的失敗方式才是真機會發生的**。
- `bt_sequence`（劇本 B）：第 2 個任務的抓取點 `[-0.35, 0.05, -0.365]` 距齒輪中心約 9.9 cm（齒輪半徑 12 cm）。沙盒以「合到物件寬度＋黏住」處理，所以偏心照樣成功，放置誤差 9.86 cm 仍小於 12 cm 門檻。MuJoCo 中右手指落在齒輪外、左手指只推到邊緣，摩擦夾持失敗（圖 G_04）。**這是真機很可能會失敗的 BT，但目前的沙盒與靜態預檢都放行**。
- 結論：MuJoCo 在筆電上可行（單一 BT 約 1～2 分鐘 CPU 時間，含離屏繪圖），而且能抓到沙盒抓不到的一類錯誤（偏心夾取、夾爪被牆擋住）。

### 6.4 截圖

| 檔名 | 內容 |
|---|---|
| `screenshots/G_Sim2Real_01_MuJoCo場景_bt_pass初始.png` | MuJoCo 場景（與沙盒同配置），物件落定後 |
| `screenshots/G_Sim2Real_02_MuJoCo_bt_pass摩擦夾持搬運.png` | bt_pass 任務 2：齒輪只靠兩指摩擦夾著搬運 |
| `screenshots/G_Sim2Real_03_MuJoCo_bt_collision夾爪被北牆擋住.png` | bt_collision 任務 1：手掌被北牆推歪、一指在牆外，物件沒被帶起 |
| `screenshots/G_Sim2Real_04_MuJoCo_bt_sequence偏心夾取落空.png` | bt_sequence 任務 2：偏心抓取點，右手指落在齒輪外 |

繪圖用 `mujoco.Renderer` 離屏渲染（GLFW 隱藏內容，未顯示視窗）。

---

## 7. GDO BT 匯出器（§3.2）

`sim2real/gdo_bt_export.py <bt.json> <out_prefix>`，只用 Python 標準函式庫。

**(a) BehaviorTree.CPP v4 XML**（`examples/*.xml`）：每個 FindGraspPoint 展開成
`FindGraspPoint → MoveLinear(approach) → MoveLinear(descend) → GripperClose → MoveLinear(lift) → CheckObjectAttached → MoveLinear(carry) → MoveLinear(place) → GripperOpen → MoveLinear(retreat)`，
位姿以 blackboard `{grasp_pose_N}` 等傳遞，並附 `<TreeNodesModel>` 宣告所有自訂節點的 port（Groot2 可直接開）。實作這些節點（C++）不在本次範圍。

**(b) 時間排序指令 JSON**（`examples/*.commands.json`）：每筆指令一層 key-value：

```json
{"seq": 3, "t_start_s": 3.647, "t_end_s": 4.218, "task": 1, "target": "shaft_top", "phase": "grasp", "phase_zh": "夾取",
 "cmd": "gripper_close", "frame_id": "gdo_bin", "tcp_x_m": 0, "tcp_y_m": 0.38, "tcp_z_m": 0.05,
 "tcp_qx": 0.0, "tcp_qy": -0.0, "tcp_qz": 0.0, "tcp_qw": 1.0, "gripper_width_m": 0.0,
 "speed_limit_mps": 0.0, "ang_speed_limit_radps": 1.6, "gripper_force_limit_n": 120.0,
 "prev_hash": "85d7094b…", "hash": "ecb82bfa…"}
```

| 範例 | 任務 | XML MoveLinear 數 | 指令筆數 | 估計總時間 | 沙盒實測 |
|---|---|---|---|---|---|
| bt_pass | 3 | 18 | 24 | 35.0 s | 36.7 s |
| bt_collision | 3 | 18 | 24 | 36.4 s | 38.1 s |
| bt_sequence | 2 | 12 | 16 | 23.6 s | 25.3 s |

估計時間比沙盒少約 1.7 s，差在沙盒的夾取後 0.15 s 與退回後 0.6 s 等待（匯出器不含等待）。座標已轉 Z-up、四元數 [qx, qy, qz, qw]；`gdo_bin` → 機器人 base 的轉換需手眼校正後另行提供。

---

## 8. Sim-to-Real 差距：各層能驗證什麼、不能驗證什麼（§1.4）

| 層 | 能驗證 | 不能驗證 |
|---|---|---|
| GDO 靜態預檢（Step 5） | 抓取點是否在物件內、夾爪下降是否撞牆／箱底、依順序推演的干涉 | 動態行為、摩擦夾持是否成立、**偏心夾取**（本次發現） |
| GDO 3D 沙盒（cannon-es） | 任務順序、軌跡、碰撞事件、放置位置、語意目標對照 | 夾持力與滑動（黏附式夾取）、夾爪受阻後的偏轉、物件剛性以外的特性 |
| MuJoCo（本次） | 摩擦夾持、接觸力、夾爪被擋住後的實際結果、批次參數掃描 | 真實手臂運動學（本次只有浮動夾爪）、IK 可達性與奇異點、感測誤差、真實摩擦係數 |
| Gazebo／Isaac＋MoveIt | 手臂 IK、運動規劃、碰撞迴避、控制器、感測器模擬（Isaac：照片級影像） | 真實摩擦、校正誤差、延遲與通訊中斷 |
| 廠商模擬器（TMflow Sim、URSim） | 控制器語法、指令介面、速度與工作範圍限制、安全停止邏輯 | 物理接觸（多半沒有物理）、夾爪實際動作 |
| 真機 | 全部 | — （需安全評估後才能進行） |

[推論] 主要差距來源：夾取模型（黏附 vs 摩擦）、Target 位姿來源（真值 vs 相機＋校正）、手臂可達性（本次都只有浮動夾爪）、時序（模擬無延遲）、摩擦與質量參數。

---

## 9. 台灣資源與整合前確認清單（§1.5）

- **算力**：經濟部「大A+」開放 NVIDIA Taipei-1 的 OVX L40 節點，**明列 Isaac Sim 機器人模擬為可申請主題**，每批 12 週；成果宣傳需經 NVIDIA 同意 [事實]。國網中心 TWCC 現行 GPU 費率、是否有 RTX 類 GPU：**未確認**。
- **研究機構**：工研院南分院「智慧機器人創新與應用研發中心」2026-05 於台南六甲成立 [事實]；工研院 AMRA 規劃性能／安全驗證實驗室 [事實]；對外驗證服務的名稱、收費與申請流程：**未確認**。
- **整合前確認清單**（12 項，完整版見底稿 1.5.3）：軟體授權（模擬器能否自動化、嵌入產品）、控制器選項授權、開源授權、資料所有權、網路隔離與 SVG 位置、安全標準（ISO 10218-1/-2:2025；ISO/TS 15066 與新版的關係以原文為準）、風險評估責任、速度／力限制、座標與單位慣例、停止與失效行為、韌體版本相容、在台技術窗口。

---

## 10. 待 Wes 決定與下一步

**待 Wes 決定**（以下都會改動系統或需要外部資源，本次沒有執行）：

| # | 事項 | 需要的指令／動作 | 理由 |
|---|---|---|---|
| 1 | 第一個實機對接廠商：達明 TM 或上銀 HIWIN | 向廠商索取 TMflow Simulator 授權說明／HRSS offline＋HRSDK | 兩者模擬器的費用與取得方式都未確認 |
| 2 | 是否啟用 WSL2＋Docker 跑 URSim／ROS 2 | `wsl -d Ubuntu` 啟動；`docker run --rm -it -p 5900:5900 -p 6080:6080 -p 30004:30004 universalrobots/ursim_e-series` | URSim 是唯一確認免費＋Docker 的平台；啟動 Docker Desktop／WSL 屬系統層操作 |
| 3 | ROS 2 Humble＋MoveIt 2 安裝位置 | 建議在 WSL2 Ubuntu 內 `apt install ros-humble-desktop ros-humble-moveit`（需 sudo） | MoveIt Task Constructor 與 GDO BT 幾乎一對一；Windows 原生為 experimental |
| 4 | 高擬真（Isaac Sim）算力 | 申請大A+ Taipei-1 OVX 徵案，或採購 RTX 4080 16 GB 以上工作站 | 本筆電沒有 NVIDIA GPU |
| 5 | SVG 擺放位置 | 建議「SVG 在 adapter 之前、adapter 為唯一出口」，輸入格式採本次的指令 JSON | 避免在 CDR／TMscript 層解析 |
| 6 | **劇本 B（bt_sequence）的偏心抓取點** | 把 gear_top_left 抓取點移近中心，或在預檢加「抓取點離物件中心距離」檢查；沙盒放置門檻 12 cm 是否收緊 | MuJoCo 顯示此 BT 真機很可能夾空；本任務規定不改已交付程式，所以只記錄 |
| 7 | 是否把 MuJoCo 複驗接進 GDO | Electron 以子行程呼叫 `gdo_mujoco.py`，結果併入報告與證據鏈 | 需打包 Python 執行環境（約數十 MB） |

**下一步建議（不需決定即可做）**：GDO JSON schema 增加 `frame_id`、單位與尤拉角慣例欄位；MuJoCo 換上 Menagerie 的 Robotiq 2F-85＋UR5e 模型以驗證手臂可達性；用 `mujoco.rollout` 對抓取點做批次擾動，算出每個任務的「容差餘裕」。

---

### 附：檔案清單

| 路徑 | 說明 |
|---|---|
| `sim2real/gdo_mujoco.py` | MuJoCo 場景與 BT 執行器 |
| `sim2real/gdo_bt_export.py` | BT.CPP XML／指令 JSON 匯出器 |
| `sim2real/sandbox_runs.mjs` | 以 headless Chromium 跑沙盒取得對照報告 |
| `sim2real/draw_flow.py`、`fig_command_flow.png` | 圖 1 |
| `sim2real/examples/` | 3 個展示 BT 的 XML 與指令 JSON |
| `sim2real/out/sandbox/`、`out/mujoco/` | 對照用原始輸出（含 MuJoCo 圖） |
| `sim2real/research/` | 兩份調查底稿（含全部來源 URL） |
| `sim2real/hw_check.json` | 第 2 節硬體檢查原始輸出 |
| `sim2real/requirements.txt` | venv 套件 |
