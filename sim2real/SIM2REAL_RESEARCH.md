# GDO Sim-to-Real 調查與可行性驗證（里程碑 12；里程碑 13 見第 11 節；里程碑 14 規則包 v2 見第 12 節；里程碑 15 規則包 v3 見第 13 節）

- 日期：2026-12-02　｜　依據：`GDO_TASK_SIM2REAL.md`　｜　範圍：調查＋可行性驗證，**未改動已交付的 GDO 程式**
- 標記：**[事實]** 有來源 URL（查證日 2026-12-02）；**[推論]** 依事實推導；**未確認** 查無可靠來源。網路調查由兩個子代理執行，逐項來源保存在 `sim2real/research/` 兩份底稿，本文摘錄重點；底稿中的 URL 我沒有逐一重新點開複查。
- 實測部分（第 2、6、7 節）全部在本機實際執行，數字取自輸出檔。

---

## 1. 摘要與建議路徑

> **里程碑 13 更新（2026-12-02）**：架構依 `GDO_TASK_NEXT_AMEND.md` 修正為五層：① GDO 語意目標→BT、② Sim-to-Real、③ Sim-to-Rule、④ SVG 裁決、⑤ 具身智能。Step 5 改名「模擬前預檢」（預檢，不是裁決）。第 ④ 層的**展示以中介層裁決 MVP（P3 軟體實施例）代替；正式落地為 SVG 硬體**。本節以下的「治理閘」「SVG 矽裁決閘的標準輸入」等用語保留里程碑 12 的原文；新架構、URSim、Newton、Sim-to-Rule 與 MVP 裁決結果見第 11 節。第 10 節第 2、5、6、7 項已由 Wes 裁定並在第 11 節完成。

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

---

## 11. 里程碑 13：依 Wes 裁定與架構修正（GDO_TASK_NEXT＋AMEND）的實作結果

- 日期：2026-12-02　｜　依據：`GDO_TASK_NEXT.md`（第 5 項作廢）＋`GDO_TASK_NEXT_AMEND.md`（優先）
- 本節所有數字取自本機實際執行的輸出檔（路徑附在各小節）。

### 11.1 系統架構（AMEND §3）

![GDO 系統架構](../desktop/docs/architecture_zh.png)

*圖 11-1：五層架構（`desktop/docs/architecture_zh.png`／`_en.png`，SVG 同名）。第 ④ 層以虛線框表示可抽換：**展示以中介層裁決 MVP（P3 軟體實施例）代替；正式落地為 SVG 硬體**。*

| 層 | 內容 | 本次實作 |
|---|---|---|
| ① 語意目標 → BT | GDO Step 1～4 | 沿用（里程碑 11.5） |
| （預檢） | Step 5 改名「模擬前預檢」，只決定 BT 值不值得送進模擬；**預檢，不是裁決** | 改名＋新增「偏移」規則 |
| ② Sim-to-Real | 3D 沙盒 → MuJoCo／Newton → URSim／TMflow | MuJoCo 接進 GDO、Newton CPU、URSim 實跑 |
| ③ Sim-to-Rule | 模擬通過紀錄＋擾動掃描 → 規則包 | `sim2real/sim_to_rule.py` |
| ④ SVG 裁決 | 逐筆裁決動作指令 | 展示：中介層裁決 MVP（只讀只執行） |
| ⑤ 具身智能 | adapter 唯一出口 → URSim | `sim2real/gdo_adapter.py` |

證據鏈三段：GDO 本機雜湊鏈（沙盒報告＋MuJoCo 複驗＋3 張截圖，prev_hash 串接）→ MVP 證據單元（事件雜湊鏈＋Ed25519 簽章，綁定規則包雜湊）→ 第三方以 `verify.py` 重放。快迴圈只把 ALLOW 紀錄給前端參考；**BLOCK 紀錄只進慢迴圈（工程師校準規則包），不回饋給產生端**。

### 11.2 TM 詢問信（NEXT 第 1 項）

`sim2real/TM_inquiry.md`：第一部分是 21 項公開資訊整理（附 URL），第二部分是 8 個問題的詢問信草稿（聯絡資訊留空）。**未註冊任何帳號**。
- [事實] TMflow 2.16 以後內建 Simulator，可測 Listen Node；tm2_ros2 支援 TMflow ≥ 2.14。
- **未確認**：Simulator 是否需授權、可否離線、可否在一般 Windows 筆電執行、下載是否限會員。這些是信裡要問的問題。

### 11.3 URSim 實測（NEXT 第 2 項）

- 環境：Docker Desktop（背景啟動）＋`universalrobots/ursim_e-series`（PolyScope 5.26.3，`ROBOT_MODEL=UR10` → UR10e），只開 `127.0.0.1:30001-30004`。
- 做法：每筆 GDO 指令轉成一小段 URScript 經 30002 送出；用 RTDE（`ur_rtde`，500 Hz）讀回 TCP，並以 `output_int_register_12` 判斷每段開始與結束。URSim 端以 `/ursim/URControl.log` 的「Starting program」行數作為收到幾筆程式的證據。
- 座標：`p_ur = p_gdo + (0, 0.35, 0)`，姿態 `R(rot_euler)·Rx(π)`（夾爪朝下）。
- 結果（經中介層裁決 MVP 全部 ALLOW 後執行，`sim2real/out/mvp/ursim_error_table.md`）：

| 序列 | 移動 | 夾爪 DO0 | 位置誤差 平均／最大 | 姿態誤差最大 | 實耗 |
|---|---|---|---|---|---|
| bt_pass | 18 筆 | 6/6 符合 | 0.0001／0.0011 mm | 0.0003° | 44.7 s（規劃 37.8 s） |
| bt_sequence | 12 筆 | 4/4 符合 | 0.0／0.0 mm | 0.0003° | 29.3 s |

- **解讀**：URSim 是運動學模擬（沒有物件與夾持力），誤差接近 0 只代表「指令格式、座標與單位轉換、姿態慣例」正確，不代表真機精度。實耗比規劃多出的時間主要是每段程式的啟動開銷（每筆 URScript 都是獨立程式）；真機應改成單一程式＋RTDE 串流。
- 結束後已刪除容器與這次下載的映像檔、停止 Docker Desktop；WSL 兩個發行版都是 Stopped。Docker 設定檔沒有被修改。
- 意外狀況：`docker desktop start -d` 仍跳出 Dashboard 視窗，我立刻把它縮到最小（未取得焦點）。啟動 Docker 也連帶自動啟動另一個專案的 `ohacss-*` 容器；這些容器我沒有個別操作，停止 Docker Desktop 時一併停止。

### 11.4 ROS 2／MoveIt（NEXT 第 3 項：本次不做）

理由：
1. 需在 WSL Ubuntu 內用 `sudo apt` 安裝 ROS 2 Humble＋MoveIt 2，屬系統層變更。
2. 目前的 MuJoCo／Newton 場景只有浮動夾爪、沒有手臂模型，MoveIt 的價值（可達性、碰撞規劃）要等換上 UR5e／TM 手臂模型才顯現。
3. 本次的指令層驗證已由 URSim（UR 原廠控制器軟體）直接完成，MoveIt 不是落地裁決展示的必要環節。

建議等第一個實機廠商確定後，再以 MoveIt Task Constructor 對接。

### 11.5 Isaac Sim（NEXT 第 4 項：保留為選項）

本筆電沒有 NVIDIA GPU（Intel Iris Xe），Isaac Sim 無法執行。保留第 10 節的兩條路：大A+ Taipei-1 OVX 徵案，或 RTX 4080 16 GB 以上工作站。

### 11.6 bt_sequence 偏心抓取修正（NEXT 第 6 項）

- **預檢新增「偏移」規則**（`bt_check.js` 的 `graspOffset`）：
  - 沿夾爪張合方向的偏移 s 不可超過「開口 − 物件半寬」（超過即兩指無法跨在物件兩側）；
  - 沿手指厚度方向的偏移 p 不可超過物件半深（超過即只夾到邊緣）；
  - 容許 2 mm。
- **沙盒夾取**：同一判斷寫進沙盒，兩指沒有跨住物件就判 MISS。
- **放置門檻**：沙盒與 MuJoCo 都收緊為 3 cm（原沙盒為 12 cm）。
- **bt_sequence**：gear_top_left 抓取點改為 `[-0.3827, 0.05, -0.29]`，`rot_euler [0, 0.5236, 0]`（繞 y 轉 30°，兩指避開 shaft 原位置並跨住齒輪）。
- 一致性（`sim2real/out/consistency.md`，截圖 `G_Sim2Real_06`）：5 個 BT（4 個展示 BT＋原 bt_sequence）共 18 列逐任務判定，**預檢／沙盒與 MuJoCo 全部一致**。
  - bt_sequence：兩引擎都 PASS 2/2。
  - 原 bt_sequence：預檢「偏移」退回，沙盒與 MuJoCo 都在任務 2 MISS。
  - 劇本 B：目標仍 3/3 達成（`tools/test_goal_m13.log`）。

### 11.7 MuJoCo 複驗接進 GDO（NEXT 第 7 項）

- **模擬器介面層**：區塊 3 的 Isaac Mock 改成後端選單 `isaac-mock`（原行為）／`mujoco`／`newton`。Electron 以子行程（`windowsHide`）呼叫 `gdo_mujoco.py`／`gdo_newton.py`。
- **python.exe 路徑**：可在區塊 1「模擬器後端設定」修改。預設偵測 `C:\agent\gdo\sim2real\.venv`（Newton 用 `.venv-newton`）；偵測不到時，該後端停用並顯示「未安裝 MuJoCo 環境」。
- **對照畫面**：區塊 3 新增「沙盒 vs MuJoCo 對照」，逐任務比較並附 3 張 offscreen 截圖。
- **證據鏈**：結果與 3 張圖的 SHA-256 以 `kind: mujoco_recheck` 寫入本機證據鏈，`prev_hash` 指向沙盒報告；開發版 headless 測試會驗證這個串接。
- **安裝檔**：不含 Python；建立環境的步驟寫在手冊「模擬器後端設定」。

### 11.8 Newton 物理引擎（CPU 模式，NEXT 第 8 項）

- 環境：Newton 1.8.0 指定 `mujoco ~= 3.17`，與 GDO 的 MuJoCo 4.1 衝突，所以另建 `sim2real/.venv-newton`（newton 1.8.0、warp-lang 1.20.0、mujoco 3.17.0，見 `requirements-newton.txt`）。
- 做法（`gdo_newton.py`）：用 `ModelBuilder.add_mjcf` 載入與 `gdo_mujoco.py` **同一份 MJCF 場景**，以 `SolverMuJoCo(use_mujoco_cpu=True)` 步進；任務流程、判定與報告欄位沿用 `gdo_mujoco.Sim`。調整項目：
  - 夾爪位姿改用 `joint_X_p`＋`notify_model_changed` 驅動；
  - `shape_gap` 歸零（預設 0.1 會造成 29 次假碰撞）；
  - 開啟 multiccd。
- 三方對照（`sim2real/out/threeway.md`，截圖 `G_Sim2Real_07`）：

| BT | 3D 沙盒 | MuJoCo 4.1 | Newton 1.8（CPU） | 三方一致 |
|---|---|---|---|---|
| bt_pass | PASS 3/3 | PASS 3/3（實耗 3.05 s） | PASS 3/3（實耗 45.1 s） | ✔ |
| bt_sequence | PASS 2/2 | PASS 2/2（2.19 s） | PASS 2/2（29.3 s） | ✔ |
| bt_grasp_miss | FAIL 2/3 | FAIL 2/3 | FAIL 2/3 | ✔ |
| bt_collision | FAIL（碰撞 2） | FAIL 1/3（碰撞 4） | FAIL 1/3（碰撞 4） | ✔ |
| 原 bt_sequence | FAIL 1/2 | FAIL 1/2 | FAIL 1/2 | ✔ |

- **實耗**：MuJoCo 不含算圖。Newton 含 Warp JIT 首次編譯與 4～6 張算圖，且與 Sim-to-Rule 掃描同時佔用 CPU；暖機後約為實際時間的 1.3～2.7 倍。
- **mujoco_warp 的 CPU 路徑不採用**：約只有實際速度的 0.01 倍，而且 nefc 溢位。
- **引擎版本效應**：純 MuJoCo 3.17 的 shaft 放置誤差是 2.71 cm，MuJoCo 4.1 只有 0.23 cm。差異來自 MuJoCo 版本，不是 Newton。
- **GDO 後端**：已加入 `newton` 選項（需 `.venv-newton`）。
- **關於「與 Isaac Lab 同一物理後端」**：[事實] Isaac Lab 官方文件說明 Isaac Lab 3.0 Beta（develop 分支、實驗性）以 Newton 為物理引擎，整合目前主要使用 **MuJoCo-Warp 求解器（GPU）**（[Isaac Lab：Newton Physics Integration](https://isaac-sim.github.io/IsaacLab/main/source/experimental-features/newton-physics-integration/index.html)；[NVIDIA Newton](https://developer.nvidia.com/newton-physics)，查證日 2026-12-02）。本次用的是 Newton 的 `SolverMuJoCo` **CPU 路徑**，不是 MuJoCo-Warp GPU 求解器。所以只能寫「與 Isaac Lab 3.0 Beta 使用同一個 Newton 引擎框架與同一份 MJCF 場景」，**不寫「與 Isaac Lab 同一物理後端」**；要寫這句，需在有 NVIDIA GPU 的機器改用 MuJoCo-Warp 求解器重跑。

### 11.9 Sim-to-Rule 規則包（AMEND §2.2）

- **程式與產出**：
  - 程式 `sim2real/sim_to_rule.py`；
  - 規則包 `sim2real/rulepacks/rp-gdo-robot.v1.0.0.json`（`wesmartai.rulepack.v2`）；
  - 附檔 `sim2real/rulepack_meta/rp-gdo-robot.provenance.json`（BT 雜湊、每次執行參數與結果、引擎版本、安全餘裕、覆蓋率、規則包 SHA-256）。附檔放在規則包資料夾外，因為 MVP 會載入 `RULEPACK_DIR` 下所有 JSON。
- **欄位分類**：
  - 識別欄位：指令名稱 `{指令}_{階段}__{物件}` 走白名單；`robot_id` 走 EQ（1001，以 min = max 表示，因為 v2 schema 沒有字串 EQ）。
  - 管制參數：TCP x/y/z、速度、角速度、夾爪開口、力量，設上下限。
  - 不管制：時間、序號、雜湊、frame_id、姿態四元數。
- **非對稱保守**：
  - 上下限取模擬通過範圍再往內縮安全餘裕（水平 3 mm、高度 2 mm、速度 0.01 m/s、角速度 0.05 rad/s、開口 3 mm、力 3 N；每側取 min(餘裕, 範圍/4)）。
  - 例外：若某側邊界就是模擬直接驗證過的標稱值，那一側不內縮（12 個參數屬於這種情況，主要是夾爪半開口 0.20 m，因為 0.195 m 已確認會失敗）。
  - 缺參數一律 DENY（fail closed）。
- 掃描：MuJoCo 4.1 擾動
  - 抓取點水平 ±6 mm、垂直 −4～+5 mm；放置點水平 ±3 cm、垂直 ±2 cm；
  - 速度 ×0.85～1.1；半開口 0.20～0.21 m；力 100～140 N。
- 覆蓋率（`sim2real/out/mvp/rulepack_summary.md`，截圖 `G_Sim2Real_08`）：

| 項目 | 結果 |
|---|---|
| 執行次數 | 訓練 122 次（PASS 90）＋驗證 42 次（PASS 34，不參與定規則）；排除 FAIL 40 次（失敗任務中 35 個是下探時碰到箱底、8 個碰到西牆） |
| 規則數 | 193 條（24 個工具） |
| 標稱指令誤擋 | **0／40** |
| 越界指令誤放 | **0／340**（每個參數推出安全範圍外、未知指令、錯誤 robot_id、缺參數） |
| 訓練集安全指令誤擋 | 1078／1800（59.9%） |
| 驗證集安全指令誤擋率 | 434／688（**63.1%**） |

- **解讀**：誤擋率高是安全餘裕造成的。擾動範圍本身只有約 ±6 mm，每側再內縮 2～3 mm 後只剩中間一半。這是「寧可誤擋、不可誤放」的設計結果，代價是擾動過的安全指令大多會被擋。要降低誤擋，可以擴大掃描範圍或縮小餘裕，但都會改變安全邊界，所以列為待決事項。

### 11.10 中介層裁決 MVP 代替 SVG 展示（AMEND §2.3）

> 展示以中介層裁決 MVP（P3 軟體實施例）代替；正式落地為 SVG 硬體。MVP 資料夾只讀、只執行，沒有修改任何檔案（以環境變數 `PYTHONDONTWRITEBYTECODE=1` 執行，不寫 `__pycache__`），也沒有讀出或輸出私鑰內容。

- **元件**：
  - `sim2real/gdo_upstream.py`：OpenAI 相容的上游，只驗 token，把 GDO 指令序列以 `tool_calls`（扁平參數）回傳；
  - `sim2real/gdo_adapter.py`：機器人唯一出口，同一 session 只要有一筆 DENY 就整段不執行；
  - `sim2real/mvp_stack.ps1`：背景無視窗啟動、埠被佔用自動換、token 每次隨機且只存在環境變數。
- **MVP 啟動設定**（使用 MVP 自己的 `.venv`）：`RULEPACK_DIR=C:\agent\gdo\sim2real\rulepacks`、`EVIDENCE_DIR=C:\agent\gdo\sim2real\evidence_mvp`、`DEFAULT_RULEPACK=rp-gdo-robot`。
- 結果（`sim2real/out/mvp/adjudication.md`，截圖 `G_Sim2Real_09～12`）：

| 指令序列 | ALLOW／DENY | 第一筆 DENY | adapter | URSim 收到（URControl.log） | verify |
|---|---|---|---|---|---|
| bt_pass | 24／0 | — | 執行 | 25 筆（含 1 筆預備定位） | PASS |
| bt_sequence | 16／0 | — | 執行 | 17 筆 | PASS |
| 越界①：下探 z = 0 | 23／1 | `move_l_descend__gear_top_left`：tcp_z_m = 0 < min 0.048 | 整段不執行 | **0 筆**（231→231） | PASS |
| 越界②：搬運超速 1.5 m/s | 23／1 | `move_l_carry__gear_top_left`：speed 1.5 > max 0.65 | 整段不執行 | **0 筆** | PASS |
| 越界③：非白名單指令 | 24／1 | `move_j_direct__shaft_top`：不在白名單 | 整段不執行 | **0 筆** | PASS |

- **竄改測試**：規則包複本只改 1 個字元（move_l_carry 速度上限 0.65 → 0.95）。對同一份證據單元執行 verify：
  - `rulepack_hash` FAIL（證據內 `2e22c3b8…`、檔案 `18ead00e…`，訊息 “rulepack hash mismatch”），`verdict_replay` 與 `digest` 也 FAIL；
  - 原規則包 verify PASS（`sim2real/out/mvp/tamper_check.json`）。
- **補充**：MVP 證據裡的 session `decision` 是訊息層判定（本規則包 default_action = ALLOW）；逐筆 tool_call 各有自己的 ALLOW／DENY，MVP 只轉送 ALLOW 的那幾筆。「任一 DENY 就整段不執行」是 adapter 的政策，依 AMEND 規定寫在 GDO 這端。
- **GDO 介面**：區塊 3 新增「落地裁決（展示：中介層裁決 MVP）」面板，顯示規則包 id／版本／hash、ALLOW／DENY 數、verify 結果與證據路徑。

### 11.11 作廢項目

NEXT 第 5 項「手寫 Python SVG 閘」已依 AMEND 停止，已寫的 `svg_gate.py`、`gdo_ursim.py` 與其輸出都已刪除；可重用的 URSim 連線程式抽成 `sim2real/ursim/ursim_io.py`，由 adapter 使用。

### 11.12 待 Wes 決定（里程碑 13 新增）

| # | 事項 | 選項 |
|---|---|---|
| A | 規則包安全餘裕：驗證集誤擋率 63% | 維持（最保守）／擴大擾動掃描範圍／縮小餘裕（例如每側取範圍的 1/8） |
| B | 夾爪半開口 0.20 m 剛好在安全邊緣（0.195 m 即失敗） | 接受「標稱值邊界不內縮」例外／修改展示 BT 的開口 |
| C | 姿態（四元數）目前不在管制範圍 | 加入「與標稱姿態夾角上限」規則（需擴充 rulepack schema 或改用尤拉角欄位） |
| D | TM 詢問信 | 補上聯絡資訊後由 Wes 寄出 |
| E | Isaac Lab 同後端驗證 | 有 NVIDIA GPU 時以 MuJoCo-Warp 求解器重跑 Newton |

---

## 12. 里程碑 14：規則包 v2（依 Wes 對里程碑 13 待決事項的裁定，`GDO_TASK_RULEPACK_V2.md`）

- 日期：2026-12-02。展示以中介層裁決 MVP（P3 軟體實施例）代替；正式落地為 SVG 硬體。MVP 程式與 schema 都沒有修改，MVP 資料夾只讀、只執行。
- 程式：`sim2real/sim_to_rule.py`（v2）、`gdo_bt_export.py`、`gdo_upstream.py`、`gdo_adapter.py`、`ursim/ursim_io.py`、`tamper_check.py`、`consistency4.py`、`v2_tables.py`、`mvp_tables.py`。
- 輸出：
  - `sim2real/rulepacks/rp-gdo-robot.v2.0.0.json`、`sim2real/rulepack_meta/`（provenance、violation_set、tool_naming）。
  - v1 移到 `sim2real/rulepacks_archive/`，因為 MVP 會載入 RULEPACK_DIR 內所有 *.json，且不允許同一個 rulepack_id 出現兩次。

### 12.1 新舊版覆蓋率對照（Wes 裁定 1）

（截圖：交付資料夾 `screenshots/`）

| 項目 | v1.0.0 | v2.0.0 |
|---|---|---|
| 規則數／規則盒數 | 193／24（指令×階段×物件） | 144／13 |
| 指令群組 | 未分組 | 6 個：`move_approach`、`move_grasp`、`move_transport`、`move_place`、`move_retreat`、`gripper_set` |
| 訓練模擬（MuJoCo） | 122 次 | 1,284 次（窄範圍 642＋寬範圍 642；PASS 781），為 v1 的 10.5 倍 |
| **越界指令誤放** | 0/340 | **0/1,125** |
| 標稱指令誤擋 | 0/40 | 0/80 |
| 驗證集安全指令誤擋（寬範圍） | — | **354/1,696（20.9%）** |
| 驗證集安全指令誤擋（窄範圍） | 434/688（63.1%） | **238/3,032（7.8%）** |
| 標稱值在邊界的例外 | 12 處 | 0 |
| 安全餘裕 | 位置 2～3 mm、速度 0.01 m/s、開口 3 mm、力 3 N | 相同，**沒有縮小**；新增姿態 0.5° |

**誤擋率目標（≤ 20%）的結果**
- 窄範圍驗證集 7.8%：**達成**。
- 寬範圍驗證集 20.9%：**差 0.9 個百分點，未達成**。
- 我沒有為了達標縮小餘裕，也沒有挑選其他亂數種子。

**寬範圍誤擋的原因**
- 誤擋集中在依物件拆分的 `move_grasp__*`（39～51%）與 `move_place__*`（29～38%）。
- 這些盒子每個方向的取樣範圍只有約 4 cm，而餘裕固定是每側 2～3 mm。
- 5 個管制參數各被裁掉一小段，乘起來就有約 40～50% 的安全指令落在盒外。
- `move_transport`、`move_approach` 跨物件共用一個盒子，範圍大，誤擋只有 9～17%。

**兩次掃描的經過**
1. 第一次掃描（窄範圍，抓取 ±1.2 cm）：驗證集誤擋 25.0%（`out/v2/provenance_narrow_sweep.json`）。
2. 第二次掃描改用單因子探測確認過的完整合理範圍（抓取 ±2 cm、放置 ±4～6 cm、速度 ×0.7～1.35、力 60～160 N），訓練與驗證都從同一範圍取樣：誤擋 21.5%。
3. 兩次的 PASS 紀錄都是模擬驗證過的安全樣本，合併訓練後才得到上表數字。
- 驗證集仍各自保留，沒有合併成一個數字。

### 12.2 指令群組與 SOP 拆分

（截圖：交付資料夾 `screenshots/`）

**群組定義**
- 指令 JSON 的 `cmd` 欄位改為群組名稱，8 個階段對應到 6 個群組：
  - approach → `move_approach`
  - descend → `move_grasp`
  - lift、carry → `move_transport`
  - place → `move_place`
  - retreat → `move_retreat`
  - grasp、release → `gripper_set`
- MVP 的 tool 名稱 = 群組名稱；需要拆分時再加 `__<物件>` 或 `__close／__open`。

**拆分規則（SOP：覆蓋率不足時拆成多個 id）**
1. `gripper_set` 依開／合拆成兩個盒子。
   - 閉合時寬度是 0、要有夾持力；張開時有開口、力是 0。兩群數值不重疊，合成一個盒子再內縮餘裕，會把標稱值 0 切掉。
   - 第一次試算時，這導致 gripper 指令 100% 被誤擋。
2. 退回（retreat）獨立成 `move_retreat`。
   - 原本與接近（approach）同組，但退回的姿態固定是 rz = 0，central_t_assembly 的接近姿態是 rz = 90°，兩群數值同樣不重疊。
3. 先每群組一個盒子；只要有模擬失敗的訓練指令仍落在群組盒子內，就把該群組依物件拆分。
   - 結果：`move_grasp`、`move_place`、`move_retreat` 被拆分。
   - 拆分前，失敗指令落在盒內 422 筆；拆分後剩 327 筆（見 12.6）。

### 12.3 夾爪標稱開口移入安全區（Wes 裁定 2）

（截圖：交付資料夾 `screenshots/`）

**MuJoCo 單因子掃描**（`tools/probe_m14.log`）
- 安全範圍：接近開口比物件半寬多出的餘隙在 **0～4 cm** 之間都 PASS。
- 失敗邊界：−0.5 cm 時手指壓到物件或牆；+4.5 cm 時 gear_top_left 的手指撞彈簧或西牆。
- v1 的問題：v1 固定半開口 0.20，對 shaft_top 而言餘隙剛好是 0（安全區下緣）。

**v2 改法**
- 公式：接近／釋放半開口 = min(0.25, 物件沿夾爪閉合方向半寬 + **0.02**)，標稱值落在安全區中間，兩側各留 2 cm。
- 沙盒（`preview.js`）、預檢（`bt_check.js`）、MuJoCo、Newton、指令匯出都改用同一公式。
- 各物件標稱半開口：

  | 物件 | v1 | v2 |
  |---|---|---|
  | shaft_top | 0.20 | 0.22 |
  | gear_top_left | 0.155 | 0.14 |
  | central_t_assembly | 0.185 | 0.170 |
  | bt_sequence 的 gear_top_left | 0.199 | 0.184 |

**調整後重跑的結果**
- 四個展示 BT＋原 bt_sequence 的預檢／沙盒／MuJoCo／Newton 判定**全部不變**（12.5）。
- URSim 上 bt_pass 與 bt_sequence 仍然完整執行（12.4）。
- 逐任務的變化只發生在 bt_collision：
  - 任務 2（gear_top_right）：里程碑 13 時四方都判定手指碰北牆；開口變窄（餘隙 3.5 → 2 cm）後，四方都改判無碰撞。
  - 任務 1：MuJoCo／Newton 由「未放好＋碰撞」變成「放好但碰撞」，仍是失敗。
  - 整體仍因任務 1 撞牆而 FAIL／預檢退回，四方一致。

### 12.4 姿態管制（Wes 裁定 3，不擴充 MVP schema）

**欄位與慣例**
- 每筆指令新增單層純量欄位 `rx_deg`、`ry_deg`、`rz_deg`。
- 慣例：gdo_bin Z-up 座標的固定軸 X→Y→Z 旋轉，R = Rz(rz)·Ry(ry)·Rx(rx)，單位為度；(0, 0, 0) 為夾爪朝下（工具 z 軸指向 −Z）。
- 每個欄位都用 MVP 既有的 `tool_param_range` 設上下限。

**傾斜（rx、ry）**
- 所有通過驗證的執行中，rx、ry 都是 0：單因子探測顯示 2° 傾斜就會讓 central_t_assembly 失敗，所以掃描不加入傾斜。
- 因此 rx、ry 規則是「等於 0」，任何傾斜都 DENY。

**四元數**
- 四元數只保留在匯出的指令 JSON 裡供 ROS／BT.CPP 參考，**不送交裁決、也不用於執行**。
- URSim 轉譯改用已裁決的 rx/ry/rz 計算姿態，確保「裁決的值就是執行的值」。
- 與原四元數算法相比，最大差異 0.0003°（四捨五入）。
- 以上已寫入 provenance 的 `attitude` 欄位。

**新增越界例：姿態越界**
- 做法：bt_pass 任務 2 下降時把 ry 改成 25°。
- 結果：`move_grasp__gear_top_left.ry_deg=25 > max 0.0` → DENY，URSim 收到 0 筆。

### 12.5 裁決測試（URSim，以 URControl.log 為準）

（截圖：交付資料夾 `screenshots/`）

| 序列 | ALLOW／DENY | 第一筆 DENY | URSim 收到 | verify |
|---|---|---|---|---|
| bt_pass | 24／0 | — | 25 筆（含 1 筆預備定位），最大誤差 0.0011 mm | PASS |
| bt_sequence | 16／0 | — | 17 筆，最大誤差 0.0003 mm | PASS |
| 下探 z = 0 | 23／1 | `move_grasp__gear_top_left` tcp_z_m=0 < 0.048 | **0 筆** | PASS |
| 超速 1.5 m/s | 23／1 | `move_transport` speed 1.5 > 0.799 | **0 筆** | PASS |
| 非白名單指令 | 24／1 | `move_j_direct` 不在白名單 | **0 筆** | PASS |
| 姿態越界 ry = 25° | 23／1 | `move_grasp__gear_top_left` ry_deg=25 > 0 | **0 筆** | PASS |

**竄改測試**
- 規則包複本把 `move_transport` 速度上限 0.799 改成 0.999（只改 1 個字元）。
- 結果：verify 的 rulepack_hash FAIL（證據內 7adff96f… ≠ 檔案 93d8b75c…），verdict_replay、digest 也跟著 FAIL。
- 原規則包 verify PASS（G_Sim2Real_19）。

**URSim 軌跡比對**
- bt_pass 共 18 筆移動：位置誤差平均 0.0001 mm、最大 0.0011 mm；姿態誤差最大 0.00016°；夾爪 DO0 6/6 符合（G_Sim2Real_17、G_Sim2Real_18）。
- URSim 為運動學模擬，只證明指令格式與座標轉換正確，不代表真機精度。

**Docker 收尾**
- 用完後已刪除 URSim 容器與映像檔、停止 Docker Desktop；WSL 兩個發行版都是 Stopped。
- 啟動時 Dashboard 視窗仍會跳出，已立即縮小，Docker 設定檔沒有改動。

### 12.6 一致性表與結構限制

（截圖：交付資料夾 `screenshots/`）

**一致性表**
- 四個展示 BT＋原 bt_sequence，共 18 列，預檢／沙盒／MuJoCo／Newton **全部一致**（`out/v2/consistency_4way.md`）。

**結構限制（新增指標，未改善前列入待決）**
- 我另外量測了「模擬失敗的指令是否落在盒內」。做法：取失敗任務中第一次碰撞所在階段的指令；抓空歸到下降，放置誤差歸到放置。
- 結果：訓練 327/621、驗證 103/202 落在盒內。
- 這些失敗大多是**參數組合**造成，任何單一參數都還在範圍內。例如：
  - 下降高度偏低＋開口偏大 → shaft 手指碰箱底。
  - 位置偏移＋開口 → gear 手指碰彈簧。
  - 抓取偏移＋偏航 → T 組件放置誤差。
- 「每個參數各自上下限」的盒子無法表達這類組合條件，所以它們必須由前面的模擬前預檢與物理模擬攔下。規則包是最後一道粗網，不取代物理模擬。
- 放置誤差的歸因只是近似：真正原因多半是抓取偏移。

### 12.7 Isaac Lab 同後端驗證（Wes 裁定 5：暫緩）

不採購、不申請算力、不用付費雲端。保留為「有 NVIDIA GPU 時，以 Newton 的 MuJoCo-Warp 求解器重跑同一份 MJCF 場景，與 Isaac Lab 3.0 的 Newton 整合對照」。

### 12.8 TM 詢問信（Wes 裁定 4）

`sim2real/TM_inquiry_final.md`：繁中版＋英文版，聯絡資料已補齊（WesmartAI 可信智慧整合有限公司、聯絡人 Wes、weshuang@wesmartai.net），已定稿。依 `GDO_TASK_RULEPACK_V3.md` 第 4 項，目前為內部試跑，暫不對外詢問、不寄出，列入 12.10「待辦」。

### 12.9 仍待 Wes 決定

> 里程碑 15 已依 Wes 裁定處理下表 A～D，結果見 13.8。

| # | 事項 | 選項 |
|---|---|---|
| A | 寬範圍驗證集誤擋 20.9%（目標 ≤ 20%），窄範圍 7.8% | 接受（以窄範圍為準，或接受 20.9%）／再擴大掃描範圍（收益有限，主因是固定餘裕）／允許對依物件拆分的盒子使用不同的驗收分布 |
| B | 盒子規則擋不住參數組合造成的失敗（12.6） | 維持（由預檢＋物理模擬負責，規則包當粗網）／未來擴充 MVP schema 加入組合條件（本次依裁定不擴充）／要求每段指令附帶「已通過物理模擬」的證據雜湊 |
| C | 跨物件共用盒子（`move_transport`、`move_approach`、`gripper_set__close`）的姿態與位置組合，並非每一點都直接驗證過（例如 rz 45° 在安全高度移動） | 維持（都在安全高度或只是夾爪動作）／一律依物件拆分（誤擋會上升） |
| D | Isaac Lab 同後端驗證 | 暫緩（有 NVIDIA GPU 時以 MuJoCo-Warp 重跑） |

### 12.10 待辦

- 達明 TMflow Simulator 詢問（定稿見 sim2real/TM_inquiry_final.md，待對外階段再寄）

## 13. 里程碑 15：規則包 v3（依 Wes 對里程碑 14 待決事項的裁定，`GDO_TASK_RULEPACK_V3.md`）

- 日期：2026-12-03。展示以中介層裁決 MVP（P3 軟體實施例）代替；正式落地為 SVG 硬體。MVP 程式與 schema 都沒有修改，MVP 資料夾只讀、只執行。
- 優先順序（裁定 1）：**盒內失敗指令必須為 0**；誤擋是次要指標。v3 的誤擋比 v2 高，下面如實列出；我沒有為了降低誤擋而放寬盒子，安全餘裕也沒有縮小。
- 程式：`sim2real/cmd_replay.py`（指令重放器，新）、`sim_to_rule_v3.py`（歸因、建盒、測試、v2 抽樣，新）、`s2r_v3_finalize.py`（新）、`v3_tables.py`（新）、`diag_aligned.py`（新），以及修改過的 `gdo_bt_export.py`、`gdo_upstream.py`、`gdo_adapter.py`、`tamper_check.py`、`mvp_tables.py`。
- 輸出：
  - `sim2real/rulepacks/rp-gdo-robot.v3.0.0.json`。
  - `sim2real/rulepack_meta/`：provenance、失敗歸因表 `rp-gdo-robot.failure_attribution.json`、tool_naming、violation_set、`deny_combo.json`。
  - v2 移到 `sim2real/rulepacks_archive/`（MVP 不允許 RULEPACK_DIR 內出現同一個 rulepack_id 兩次）。

### 13.1 指令重放器（歸因與盒內抽樣的前提）

- 裁定 2、3 都需要「把一筆指令代入、其他指令保持標稱，在物理模擬中執行」。原本的 MuJoCo 執行器吃的是 BT 參數，不是指令，所以我新寫了 `cmd_replay.py`，直接執行匯出的指令序列（gdo.commands/2）。
- 場景與判定和 BT 執行器相同：同一個 MuJoCo 場景；下降後 TCP 要在目標包圍盒 3 cm 內；物件要跟著上升 ≥ 0.2 m；放置誤差 < 3 cm；夾爪不能碰到牆或其他物件。
- `gripper_set` 只執行開口與夾持力，不執行位姿。這和 URSim adapter 一致：adapter 收到 `gripper_set` 只切換 DO0，不會移動。
- 與 BT 執行器比對：
  - 120 次執行中 119 次判定相同，301 個任務中 298 個結果相同。
  - 不一致的都是放置誤差剛好落在 3 cm 門檻附近。
- 加速做法：
  - 快取任務邊界的模擬狀態，前面任務的指令相同時直接還原。
  - 第一個失敗的任務出現後就停止。
  - 判定完全相同（40/40），單次重放從 6.85 s 降到 3.02 s。

### 13.2 失敗歸因（裁定 2）

（截圖：交付資料夾 `screenshots/`）

**方法**
1. 取模擬失敗任務的 8 筆指令，逐一代入同一個 BT 的標稱指令序列（其他指令全部標稱），在 MuJoCo 重放。
2. 任一筆單獨重放就失敗 → **a 類**：失敗來自單一指令內的參數組合。
3. 8 筆單獨都通過時，把這個任務的 8 筆一起代入：
   - 失敗 → **b1 類**：要同一任務的幾筆指令一起才會失敗（跨指令）。
   - 通過 → **b2 類**：需要前面任務留下的狀態（序列層級）。

**結果**（訓練＋驗證 823 個失敗任務，另加保留測試集 157 個）

| 類別 | 訓練 | 驗證 | 保留測試 | 合計 | v3 處理 |
|---|---|---|---|---|---|
| a：單一指令單獨重放即失敗 | 476 | 156 | 125 | **757** | 拆分／收窄規則盒，盒內 0 筆 |
| b1：同一任務的指令一起才失敗 | 123 | 40 | 27 | **190** | 能力邊界（13.4） |
| b2：需前面任務的狀態 | 22 | 6 | 5 | **33** | 能力邊界（13.4） |

- 依物件：
  - a 類：gear_top_left 309、central_t_assembly 238、shaft_top 210。
  - b1 類集中在 central_t_assembly（117）與 shaft_top（60）。
  - b2 類幾乎都是 gear_top_left（30）。
- a 類中單獨重放就會失敗的指令**全部都是下降（descend，`move_grasp`）**。
- 第一次碰撞所在的階段本身就單獨失敗的有 559 筆；另外 73 筆原本歸到放置的誤差，經重放確認其實是下降造成的。
- 對照診斷（`diag_aligned.py`）：把接近指令改成和下降同一組 x／y／rz／開口後重放，632 筆中仍有 621 筆失敗。所以 a 類是下降參數本身的問題，不是接近與下降沒有對齊。

### 13.3 規則盒：拆分、收窄、盒內抽樣（裁定 2a、3）

（截圖：交付資料夾 `screenshots/`）

**建盒起點**
- 從 v2 的命名與蒸餾方式出發，安全指令來源相同：窄範圍＋寬範圍訓練掃描中 PASS 的指令，共 14,872 筆。
- 安全餘裕維持 v2 的值，沒有縮小。

**每輪做法**
1. 盒內抽樣。每個盒子取：
   - 非常數管制參數的全部 2^d 個角點（`gripper_set` 只取實際執行的開口與力）；
   - 每個標稱情境再加 32 點拉丁超立方。
   - 每一點都在該盒涵蓋的每個標稱情境中重放（兩個展示 BT、每個物件與任務），其他指令保持標稱。
2. 有失敗點的盒子，依序處理：
   - 共用盒（跨物件）→ **依物件拆分**（裁定 3：寧可誤擋上升）。
   - 依物件的盒子但跨多個階段 → **依階段拆分**（例：`move_transport` 拆成 lift／carry）。
   - 同一物件有不同的標稱偏航 → **依偏航拆分**。gear_top_left 在 bt_pass 是 0°、在 bt_sequence 是 30°；軸對齊的盒子同時包住兩個標稱值時，必然包含「0° 的位置＋30° 的開口」這類混合角點，而這些角點實測會失敗。
   - 其他情況 → **收窄**：把一個邊界移到失敗值內再留 1 個安全餘裕，選保留最多已驗證安全指令、且標稱指令仍在盒內的那一刀。
3. 只重新抽樣有變動的盒子。

**收斂**
- 共 15 輪，抽樣 7,286 點，發現失敗 1,286 點，每次都拆分或收窄。
- 最後用新的亂數種子（4242）對全部 24 個盒子重新抽樣 **2,060 點，0 失敗**，才算收斂。
- 收斂慢的是 3 個下降盒（central_t_assembly、gear_top_left 0°／30°）。失敗都在角點上，每輪只往內收 1 個餘裕（2～3 mm），所以需要多輪。我沒有改成一次大幅收窄來加速，因為那樣誤擋會更高。
- 結果：24 個規則盒、265 條規則，85 處收窄。命名規則：
  - `move_grasp`、`move_approach` 依物件＋偏航（例：`move_grasp__gear_top_left__yaw30`）；
  - `move_transport` 依階段＋物件（例：`move_transport__lift__shaft_top`）；
  - `move_place`、`move_retreat`、`gripper_set__open` 依物件；
  - `gripper_set__close` 跨物件共用一個盒子。

**對照：v2 的盒子同樣抽樣**
- v2 的 13 個盒子用相同方法抽樣 2,100 點，失敗 **706 點**。
- 失敗集中在 `move_transport`（279）、`move_grasp__gear_top_left`（150）、`move_approach`（134）、`move_grasp__shaft_top`（100）、`move_grasp__central_t_assembly`（39）、`gripper_set__open`（4）。
- 這也證實了里程碑 14 待決 C 的疑慮：跨物件共用盒子並非每一點都安全。v3 已依物件拆分。

### 13.4 能力邊界：b 類不硬塞進盒子（裁定 2b）

- b1／b2 類失敗中，**每一筆指令單獨都通過**；要幾筆指令一起、或加上前面任務留下的狀態，才會失敗。
- 「每筆指令各自的參數上下限」在數學上無法表達這類條件。若硬要擋，就得把單獨安全的指令也擋掉，所以我沒有把它們塞進盒子。
- 由誰負責：
  - **模擬前預檢與物理模擬**攔下 b 類失敗；
  - SVG／中介層裁決只負責每筆指令的上下限（最後一道粗網）。
- 已寫入：
  - provenance 的 `attribution.capability_boundary`；
  - 操作手冊的「已知限制」；
  - REPORT G 節。
- 量化：v3 盒內仍有部分「第一次碰撞所在階段」的指令（舊指標，訓練 98/621、驗證 24/202、測試 15/157，共 137 筆）。
  - 78 筆來自 b 類任務（b1 74、b2 4），單獨重放都通過。
  - 59 筆來自 a 類任務，舊指標把它記到放置；重放確認真正單獨失敗的是同一任務的下降指令，而那筆下降指令在盒外。
  - 所以用重放確認單獨會失敗的 a 類指令，盒內都是 0。

### 13.5 v1／v2／v3 對照

（截圖：交付資料夾 `screenshots/`）

| 項目 | v1.0.0 | v2.0.0 | v3.0.0 |
|---|---|---|---|
| 規則數／規則盒數 | 193／24 | 144／13 | **265／24** |
| 單參數越界誤放 | 0/340 | 0/1,125 | **0/1,125** |
| **盒內失敗指令（a 類）訓練／驗證／保留測試** | n/a | 212/476／72/156／43/125 | **0/476／0/156／0/125** |
| **盒內抽樣重放失敗點** | n/a | 706/2,100 | **0/2,060** |
| 驗證集誤擋（寬範圍） | — | 20.9% | **35.0%**（593/1,696） |
| 驗證集誤擋（窄範圍） | 63.1% | 7.8% | **17.8%**（540/3,032） |
| 保留測試集誤擋（寬範圍） | — | 20.5% | **33.1%**（530/1,600） |
| 標稱指令誤擋 | 0/40 | 0/40 | 0/40 |
| 安全餘裕 | 位置 2～3 mm 等 | 相同＋姿態 0.5° | 相同（未縮小）；收窄時再多留 1 個餘裕 |

- v1 的標稱夾爪開口和 v2／v3 不同，v2／v3 的掃描指令無法用 v1 的盒子判定，所以 v1 的新指標標 n/a。
- 保留測試集：用另一個亂數種子（99）做的寬範圍掃描，共 202 次（bt_pass 26/101 PASS、bt_sequence 61/101 PASS），完全沒有用於建盒或收窄。
  - 其中 125 筆 a 類指令，v3 盒內 0 筆；v2 盒內 43 筆。
  - 這是對「v3 能擋住沒見過的單一指令組合失敗」最直接的檢驗。

**誤擋上升的位置**（寬範圍驗證集，各盒的誤擋率）

| 規則盒 | 誤擋率 | 說明 |
|---|---|---|
| `move_grasp__central_t_assembly__yaw90` | 97% | 下降盒收窄到標稱值附近，例如 x 範圍 −0.0017～0.0169 m、速度 0.246～0.285 m/s |
| `move_grasp__gear_top_left__yaw30` | 93% | 同上 |
| `move_grasp__gear_top_left__yaw0` | 91% | 同上 |
| `move_grasp__shaft_top__yaw0` | 80% | 同上 |
| `move_approach__gear_top_left__yaw0` | 50% | |
| `move_transport__lift__*` | 41～44% | |

- 也就是說，v3 對下降指令幾乎只放行標稱值附近的指令。在 MuJoCo 中，下降偏離標稱值時，安全區和失敗區在參數空間裡交錯，用軸對齊的盒子無法只切掉失敗的部分。
- 這是裁定 1「盒內失敗為 0 優先」的代價。實際使用時，GDO 匯出的是標稱指令（誤擋 0/40），所以展示流程不受影響。

### 13.6 裁決測試（URSim，以 URControl.log 為準）

（截圖：交付資料夾 `screenshots/`）

| 序列 | ALLOW／DENY | 第一筆 DENY | URSim 收到 | verify |
|---|---|---|---|---|
| bt_pass | 24／0 | — | 25 筆（含 1 筆預備定位），最大誤差 0.0026 mm | PASS |
| bt_sequence | 16／0 | — | 17 筆，最大誤差 0.0011 mm | PASS |
| ① 下探 z = 0 | 23／1 | `move_grasp__gear_top_left__yaw0` tcp_z_m=0 < 0.048 | **0 筆** | PASS |
| ② 超速 1.5 m/s | 23／1 | `move_transport__carry__gear_top_left` speed 1.5 > 0.799 | **0 筆** | PASS |
| ③ 非白名單指令 | 24／1 | `move_j_direct` 不在白名單 | **0 筆** | PASS |
| ④ 姿態越界 ry = 25° | 23／1 | `move_grasp__gear_top_left__yaw0` ry_deg=25 > 0 | **0 筆** | PASS |
| **⑤ 單一指令參數組合越界（新增）** | 23／1 | `move_grasp__central_t_assembly__yaw90` tcp_x_m=−0.0097 < −0.001724 | **0 筆** | PASS |

**⑤ 的來源**（`rulepack_meta/deny_combo.json`）
- 取自窄範圍訓練掃描 `bt_pass#s001` 任務 3（central_t_assembly）的下降指令：x = −0.0097、y = −0.0003、z = 0.1626、rz = 92.34°、速度 0.202 m/s、開口 0.3712 m。
- 掃描中的結果：物件沒有跟著上升（抓空）；MuJoCo 單獨重放也失敗。
- **每個參數都在 v2 的 `move_grasp__central_t_assembly` 範圍內**，v2 會放行。
- v3 的盒子中它有 5 個參數在範圍外（x、z、rz、速度、開口），裁決 DENY，整段不送，URSim 收到 0 筆。

**竄改測試**
- 規則包 v3 複本把 `move_transport__carry__central_t_assembly` 速度上限 0.799 改成 0.999（只改 1 個字元）。
- 結果：verify 的 rulepack_hash FAIL（證據內 ad755921… ≠ 檔案 f51ade4d…），verdict_replay、digest 也跟著 FAIL。原規則包 verify PASS（G_Sim2Real_28）。

**URSim 軌跡**
- bt_pass 的位置誤差平均 0.0002 mm、最大 0.0026 mm；姿態誤差最大 0.0003°（G_Sim2Real_26、27）。
- URSim 為運動學模擬，只證明指令格式與座標轉換正確，不代表真機精度。

**Docker 收尾**
- 用完後已刪除 URSim 容器與映像檔、停止 Docker Desktop；WSL 兩個發行版都是 Stopped。
- Dashboard 跳出後已立即縮小，設定檔沒有改動。
- 其他專案的容器隨 Docker 自動啟動，我沒有碰。

### 13.7 一致性表

（截圖：交付資料夾 `screenshots/`）

- 四個展示 BT＋原 bt_sequence 共 18 列，預檢／3D 沙盒／MuJoCo／Newton **全部一致**（`out/v3/consistency_4way.md`）。
- 結果與里程碑 14 逐字相同：v3 只改規則包，不改 BT、場景與標稱指令，所以本來就不該有變化。這裡重跑一次作為確認。

### 13.8 里程碑 14 待決事項的處理

| 里程碑 14 待決 | 裁定 | v3 結果 |
|---|---|---|
| A 寬範圍誤擋 20.9% | 誤擋為次要指標 | 誤擋上升到 35.0%（窄範圍 17.8%），如實列出，沒有放寬盒子 |
| B 盒子擋不住參數組合失敗 | 先歸因：a 拆分／收窄；b 列為能力邊界 | a 類盒內 0（含保留測試集）；b 類 223 個任務由預檢＋物理模擬負責 |
| C 共用盒內部未逐點驗證 | 盒內抽樣，有失敗就依物件拆分 | 2,060 點 0 失敗；只剩 `gripper_set__close` 共用，抽樣 170 點 0 失敗 |
| D Isaac Lab | 暫緩 | 維持暫緩（13.9） |
| TM 詢問信 | 內部試跑，不寄出 | 列入待辦（13.10） |

### 13.9 Isaac Lab（裁定 5：暫緩）

不採購、不申請算力、不用付費雲端。等有 NVIDIA GPU 時，再用 Newton 的 MuJoCo-Warp 求解器重跑同一份 MJCF 場景，和 Isaac Lab 的 Newton 整合對照。

### 13.10 待辦

- 達明 TMflow Simulator 詢問：定稿見 `sim2real/TM_inquiry_final.md`，等對外階段再寄出。
- 下降盒的誤擋（80～97%）：未來若要降低，可以考慮在 MVP schema 之外附上「這段指令已通過物理模擬」的證據雜湊，或擴充組合條件。本次依裁定不擴充 schema。
