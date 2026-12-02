# Sim2Real 研究：1.2 廠商模擬器與實機介面／1.3 指令層／1.5 台灣資源

- 查證日期：2026-12-02（網頁檢索；未安裝、未執行任何軟體）
- 標記規則：**[事實]** = 有來源 URL 支撐；**[推論]** = 本文作者根據事實推導，需再驗證；**未確認** = 查不到可靠來源。
- 價格只列官方頁面或明確標示的第三方數字，其餘一律「未確認」。

---

## 1.2 廠商模擬器與實機介面

### 1.2.0 總表（重點欄位）

| 廠商 | 模擬器 / 免費與否 | 可否本機 Windows / Docker | 外部指令介面（協定／速率／接受什麼） | ROS 2 |
|---|---|---|---|---|
| Techman（達明） | TMflow Simulator（TMflow 2.16 起內建，可測 Listen/Network Node）；TMstudio Pro（離線編程）。是否免費：**未確認** | TMflow 裝在 PC/筆電上連虛擬機器人 [事實]；作業系統、Docker：**未確認** | Listen Node：TCP server，port 5890，接受 TMscript（Expression）腳本封包 `$TMSCT`；Ethernet Slave 回傳狀態；Modbus TCP（Slave）；TMflow 2.22 有「Real-Time Remote Control (RTRS)」（細節未確認） | tmr_ros2（Dashing/Foxy/Humble，TMflow 1.76–1.88）、tm2_ros2（Foxy/Humble，TMflow 2.14+） |
| HIWIN（上銀） | HRSS offline software 存在 [事實，次級來源]；官方下載、是否免費：**未確認** | **未確認** | HRSDK：PC 端 SDK（C++/C#/VB），乙太網路，需 HRSS ≥ V3.2.5；速率：**未確認** | HIWINCorporation/hiwin_ros（內容/ROS 版本未確認）；Intel ECI motion-control gateway 提供 HIWIN ROS 2 Humble + ros2_control + MoveIt2（需 HRSS ≥ 3.2.16） |
| Universal Robots | URSim 免費下載（Linux 原生；非 Linux 為 VM 映像）；官方 Docker 映像 `universalrobots/ursim_e-series` | Windows 需 VM 或 Docker | RTDE（TCP 30004，e-Series 最高 500 Hz、CB3 125 Hz）；30001–30003 client interfaces；External Control URCap（ROS 驅動用） | Universal_Robots_ROS2_Driver（Humble/Jazzy/Kilted/Lyrical/Rolling，BSD-3） |
| Franka | 無官方「控制器模擬器」[推論：查無]；franka_ros2 提供 Gazebo（franka_gazebo_bringup） | Gazebo 屬 Linux/ROS 生態 [推論] | FCI：1 kHz，關節力矩／關節位置速度／笛卡兒位姿速度指令；需 RTT < 1 ms，建議 PREEMPT_RT | franka_ros2（libfranka + ros2_control） |
| ABB | RobotStudio：有 Freemium（無期限、基本功能）與 Premium（30 天試用）；價格未公開 | RobotStudio 為 Windows 桌面軟體 [推論，未在本次來源明寫] | EGM：UDP + Protocol Buffers（egm.proto），RobotWare 選項 689-1 需授權；RWS：REST/HTTP（RWS 2.0 隨 RobotWare 7/OmniCore） | 無官方公開 ROS 2 驅動；社群 sam-xl/abb_ros2（EGM 硬體介面 + RWS client） |
| FANUC | ROBOGUIDE：30 天試用；價格官方未公開（第三方估 HandlingPRO 約 US$6,000，**未確認**） | **未確認** | 官方 ROS 2 driver 需 J519 Stream Motion + R912 Remote Motion (RMI)，或 S636 External Control Package；HMI Device 選項（Modbus TCP 交換狀態/I/O） | 官方 fanuc_driver（Humble / Jazzy；scaled JTC、forward position 等） |
| RoboDK | 30 天試用（50 指令上限）；Professional €3,995 永久；Educational €145/年 | Windows 可（產品通用）[推論] | RoboDK API（Python `robodk` 套件，pip）；100+ post processors、50+ 廠牌（含 TM、HIWIN 是否支援需逐一確認） | 非 ROS 原生 [推論] |

---

### 1.2.1 Techman Robot（達明，TM）— 優先

**[事實]**
- TM 官方 ROS repos：`tmr_ros1`（Melodic/Noetic）、`tmr_ros2`（Dashing/Foxy/Humble，TMflow 1.76–1.88）、`tm2_ros1`（Noetic）、`tm2_ros2`（Foxy/Humble，TMflow 2.14 以上）。
  來源：https://www.tm-robot.com/en/support/developer-area/tm-ros-repositories
- 驅動架構：Topic Publisher 透過 **Ethernet Slave** 連 TMflow，發佈 feedback state、joint states、tool pose；Service Server 負責送 script、stop/pause/resume、I/O、運動指令（PTP、LINE、CIRC、PLINE）；指令送往 **Listen Node**，經 ROS 控制運動必須先在 TMflow 執行含 Listen Node 的 project；Action Server 提供 `/follow_joint_trajectory` 給 MoveIt。官方頁提供 Gazebo/MoveIt 模擬檔。
  來源：同上；https://www.tm-robot.com/en/?p=80329
- `tmr_ros2` 標示實驗性、不支援新 S-Series；新機種用 `tm2_ros2`。`/tm_driver/send_script`、`/tm_driver/set_event` 服務；`demo_send_script` 範例。
  來源：https://github.com/uml-robotics/tmr_ros2 、https://www.tm-robot.com/en/?p=80329
- Listen Node 是在 TMflow 內建立的 TCP/IP server，供外部裝置以 Expression Editor 語法通訊。
  來源：https://files.omron.eu/downloads/latest/manual/en/i848_tm_expression_editor_and_listen_node_reference_manual_en.pdf?v=1
- Listen Node 使用 **port 5890**（RoboDK 設定文件）。
  來源：https://robodk.com/doc/en/Robots-Omron-TM-Setup-Listen-Node.html
- `$TMSCT` 封包：script ID + 程式碼，外包 TMSCT 標頭、長度、逗號；回應含 OK 表示語法正確（**來源為 RoboDK 論壇腳本，非官方規格**）。
  來源：https://robodk.com/forum/attachment.php?aid=5772
- Modbus：在 HMI 的「Modbus Slave」頁設定；Modbus TCP 只能用控制箱上標示的 LAN 埠；啟用前需確認機器人 IP。
  來源：https://www.tm-robot.com/wp-content/uploads/2021/05/robot_modbus-instruction_rev1.0_20171213_en.pdf 、https://www2.tm-robot.com/ko/docs/modbus-communication-setup/
- TMflow 2.16 內含 Simulator：在 PC/筆電上離線測試流程、可測 Listen Node 與 Network Node 通訊、I/O、TMcraft Shell/Toolbar、匯入匯出 project。
  來源：https://www.tm-robot.com/en/support/technical-document/introducing-tmflow-216-en 、https://assets.omron.eu/downloads/latest/brochure/en/m106_tmflow_2.16_software_leaflet_en.pdf?v=2
- TMstudio Pro：離線編程，可多台 cobot 場景模擬，無需實體手臂。價格未公開。
  來源：https://www2.tm-robot.com/en/tmstudio-pro/
- TMflow 2.22 有「Real-Time Remote Control (RTRS)」文件（內容細節本次未讀，**未確認**速率/格式）。
  來源：https://www.tm-robot.com/en/support/technical-document/how-to-use-real-time-remote-control-en

**未確認**：TMflow Simulator 是否免費、是否僅 Windows、是否可 Docker；Ethernet Slave 埠號（常見說法 5891，本次未找到官方來源）；Listen Node 速率上限。

**[推論] 對 GDO 的意義**：TM 是最直接的「JSON→文字腳本」路徑——GDO 的 FindGraspPoint 可轉成 TMscript（PTP/Line + 夾爪 I/O）字串，透過 Listen Node TCP 5890 送出。SVG 可在 TCP 送出前檢查 GDO JSON；但 Listen Node 本身收的是 TMscript 文字而非 JSON，因此 SVG 若要「在線上」裁決，需解析 TMscript 或在轉譯前裁決。TMflow Simulator 支援 Listen Node 測試，可作為不碰實機的整合測試環境（前提：授權確認）。

---

### 1.2.2 HIWIN（上銀）— 優先

**[事實]**
- HRSDK：使用者可用 C++、C#、VB 開發 client 程式經乙太網路遠端控制機器人；需求：HRSS V3.2.5 以上且控制器啟用 HRSDK 功能；硬體需求寫「Hiwin Robot (or HRSS offline software)」。**來源為 Scribd 上的 HIWIN 手冊副本（次級來源）**。
  來源：https://www.scribd.com/document/542354312/Software-Development-Kit-E
- 第三方開發筆記（RA605）：HRSDK 3.0.13，C# 用 `HRobot.cs` + `HRSDK.dll`，C++ 用 `HRSDK.h`/`HRSDK.lib`；DLL 位元數需一致（x64 對 x64）。
  來源：https://hackmd.io/@johnt/RA605_Dev_ref
- GitHub `HIWINCorporation/hiwin_ros`：「ROS Packages to control and monitor HIWIN Robots and Electric Grippers」；第三方彙整頁顯示最後更新 2025-06-18。ROS 版本、套件清單、授權：**未確認**。
  來源：https://relatedrepos.com/gh/HIWINCorporation/hiwin_ros
- Intel「Industrial Motion-Control ROS2 Gateway」：支援 HIWIN 工業手臂的 ROS 2 Humble 監控與控制，使用 ros2_control 硬體介面與 MoveIt2（`ros-humble-run-hiwin-plc`、`ros-humble-run-hiwin-moveit`），走 PLCopen motion control 路線；HRSS 需 ≥ 3.2.16。
  來源：https://docs.openedgeplatform.intel.com/2025.2/edge-ai-suites/robotics-ai-suite/embodied/packages/mc_gateway.html 、https://eci.intel.com/embodied-sdk-docs/content/packages/mc_gateway.html
- 第三方免費工具 Taco HIWIN（Grasshopper/Rhino 外掛）可模擬與控制 HIWIN 手臂（非官方）。
  來源：https://www2.food4rhino.com/en/node/2862

**未確認**：使用者所稱 `hiwin_robot_client`（或 `hiwin_robot_client_library`）套件——本次檢索查無；HRSS offline simulator 官方下載與費用；HRSDK 指令速率、是否可串流關節指令；Modbus 位址表。

**[推論]**：HIWIN 路徑較依賴 Windows DLL（HRSDK），對 Windows 版 GDO 反而友善（可由 Node/Electron 以子程序呼叫 C# 小工具）。建議向上銀業務/技術窗口索取 HRSS offline 與最新 HRSDK、確認 ROS 2 套件的官方狀態。

---

### 1.2.3 Universal Robots

**[事實]**
- URSim 官方 Docker 映像 `universalrobots/ursim_e-series`（VNC 介面；另有 `ursim_cb3`、`ursim_polyscopex`）。
  來源：https://hub.docker.com/r/universalrobots/ursim_e-series 、https://hub.docker.com/r/universalrobots/ursim_polyscopex
- UR ROS 2 文件以 Docker 啟動 URSim，公開 5900（VNC）、6080（noVNC）；外部控制需在模擬器安裝 external_control URCap。
  來源：https://docs.ros.org/en/rolling/p/ur_client_library/doc/setup/ursim_docker.html
- URSim 免費下載；非 Linux 版為預建 Linux VM 映像（需 VMware Player/VirtualBox）；MathWorks 指出非 Linux 版不建議搭配 ROS driver。
  來源：https://www.universal-robots.com/download/software-ur-series/simulator-non-linux/offline-simulator-ur-series-e-series-ur-sim-for-non-linux-5260/ 、https://mathworks.com/help/robotics/urseries/ug/setup-ursim-offline-simulator.html
- RTDE：預設 TCP 30004；輸出頻率最高等於即時控制迴圈（e-Series/ur-Series 500 Hz）；CB3 為 125 Hz。
  來源：https://docs.universal-robots.com/tutorials/communication-protocol-tutorials/rtde-guide.html 、https://forum.universal-robots.com/t/rtde-comunication-frequency/6936
- 30001–30003 等 client interfaces 的頻率表（30003 Realtime：e-Series 500 Hz；Realtime 介面在 PolyScope X 已棄用）。
  來源：https://www.universal-robots.com/articles/ur/interface-communication/remote-control-via-tcpip/ 、https://docs.universal-robots.com/tutorials/communication-protocol-tutorials/realtime-guide.html
- External Control URCap：ROS/ROS2/Isaac SDK driver 與 UR Client Library 的使用者介面；支援 CB3 與 e-Series。
  來源：https://github.com/UniversalRobots/Universal_Robots_ExternalControl_URCap
- Universal_Robots_ROS2_Driver：Humble/Jazzy/Kilted/Lyrical/Rolling；支援 PolyScope X、PolyScope 5、CB3；`robot_ip` 指向 URSim 即可模擬；軌跡控制目前僅 position 指令；授權 BSD-3-Clause。
  來源：https://github.com/UniversalRobots/Universal_Robots_ROS2_Driver

**[推論]**：UR 是「完全免費、可 Docker 化、與實機行為幾乎一致」的最佳 sim2real 整合測試平台（Windows 上需 Docker Desktop/WSL2，此屬系統層安裝，須 Wes 同意）。

---

### 1.2.4 Franka

**[事實]**
- FCI：以 1 kHz 送控制值並回傳 1 kHz 量測；可下關節力矩、關節位置/速度、笛卡兒位姿/速度指令；FCI 啟用時 Desk/Apps 不能同時執行。
  來源：https://support.franka.de/docs/overview.html 、https://frankarobotics.github.io/docs/overview.html
- libfranka：每週期 RTT 加其他延遲須 < 1 ms；建議 PREEMPT_RT 核心。
  來源：https://docs.ros.org/en/ros2_packages/humble/api/libfranka 、https://docsearch.algolia.com/mcp/docs/repo/frankarobotics/libfranka
- franka_ros2 透過 ros2_control 連接 libfranka；Gazebo 模擬：`franka_gazebo_bringup`（v2.7.0 起 Gazebo 相關從 franka_description 移至 franka_gazebo）。
  來源：https://frankarobotics.github.io/docs/franka_ros2/franka_gazebo_bringup/doc/index.html 、https://github.com/frankarobotics/franka_ros2/releases
- 是否一定要 RT kernel 有爭議（arXiv 2608.19740 在 stock kernel 跑通）。
  來源：https://arxiv.org/pdf/2608.19740

**[推論]**：Franka 偏研究用途、需 Linux + 即時網路，不適合 Windows 版 GDO 直接連；GDO 應只產生高階目標，由 Linux 端 ROS 2 節點負責 1 kHz 迴圈。

---

### 1.2.5 ABB RobotStudio（EGM / RWS）

**[事實]**
- RobotStudio 授權：有「Freemium」無期限基本功能（學習與基本編程/設定）；虛擬調試、自動路徑規劃屬付費層；Premium 可申請 30 天試用。價格未公開。
  來源：https://www.abb.com/global/en/areas/robotics/products/software/robotstudio-suite/robotstudio-license （本次直接讀取逾時，內容取自搜尋摘要）
- EGM：外部裝置以 UDP + Google Protocol Buffers 串流設定點；egm.proto 可從 RobotStudio Add-Ins 取得；需 RobotWare 選項 Externally Guided Motion（689-1）授權；可用於 RobotStudio 虛擬控制器。
  來源：https://library.e.abb.com/public/4c9bfa6a4e9542bf9386c87f5377a27f/3HAC073319%20AM%20Externally%20Guided%20Motion%20RW6-en.pdf 、https://github.com/ros-industrial/abb_libegm 、https://github.com/madelinegannon/abb_egm_hello_world
- RWS：HTTP RESTful API（XHTML/JSON）；RWS 2.0 隨 RobotWare 7/OmniCore，RWS 1.0 在 RW7 已棄用。
  來源：https://www.abb.com/gb/en/areas/robotics/downloads
- ROS 2：ABB 官方驅動未公開發佈；社群 `sam-xl/abb_ros2`（abb_libegm 為 ros2_control 硬體介面 + abb_rws_client）；RWS 僅做協調，運動靠 EGM；abb_libegm 不相容 RobotWare < 6.07.01。
  來源：https://github.com/sam-xl/abb_ros2 、https://answers.ros.org/question/379897/controlling-abb-robot-using-the-new-abb-driver/ 、https://discourse.ros.org/t/abb-ros-driver/39673

**未確認**：Freemium 是否可跑 EGM（虛擬控制器上的授權行為）；EGM 精確週期（常見 4 ms 之說本次未驗證）。

---

### 1.2.6 FANUC（ROBOGUIDE / RMI / Stream Motion / ROS 2）

**[事實]**
- FANUC 官方 ROS 2 driver（GitHub 發佈）；需 J519 Stream Motion + R912 Remote Motion（RMI），或 S636 External Control Package（含兩者）；不需要名稱帶「ROS 2」的 J568/J570；HMI Device 選項以 Modbus TCP 交換狀態與 I/O。
  來源：https://www.fanuc.co.jp/en/product/robot/academia/ros_driver.html 、https://fanuc-corporation.github.io/fanuc_driver_doc/main/docs/environment/system_requirements.html
- 支援 Ubuntu 22.04/Humble、24.04/Jazzy；控制器 R-30iB Plus / Mate Plus ≥ V9.40P/81，R-30iB Mini Plus ≥ V9.40P/77；主打 CRX 協作機器人。
  來源：同上；https://www.fanucamerica.com/products/software/robot-operating-system-interface-ros-2
- 控制器：scaled joint trajectory、forward position、forward command、GPIO、force sensor broadcaster；可用 mock hardware 模擬。
  來源：https://fanuc-corporation.github.io/fanuc_driver_doc/main/docs/fanuc_driver/fanuc_driver_overview.html
- RMI 逾時預設 60 分鐘未收指令會斷線。
  來源：https://fanuc-corporation.github.io/fanuc_driver_doc/main/docs/troubleshooting/troubleshooting.html
- ROBOGUIDE：30 天試用；官方價格未公開；第三方部落格估 OLPC Pro 約 US$2,000、HandlingPRO 約 US$6,000（**未確認**）。
  來源：https://fanuc.eu/be/en/robots/accessories/roboguide 、https://industrialmonitordirect.com/blogs/knowledgebase/fanuc-roboguide-pricing-and-free-trial-download-guide

**未確認**：Stream Motion 週期與 UDP 細節；ROBOGUIDE 能否作為官方 ROS 2 driver 的模擬對象。

---

### 1.2.7 RoboDK

**[事實]**（官方定價頁，EUR）
| 方案 | 價格 | 期限 | 備註 |
|---|---|---|---|
| Trial | 免費 | 30 天 | 程式產生上限 50 指令 |
| Professional | €3,995 | 永久 | 含 1 年維護，之後 €1,500/年 |
| Robot Calibration | €17,995 | 永久 | 之後 €4,000/年 |
| Educational | €145 | 1 年 | 1,000 指令上限，限大學 email |
| Enterprise/Classroom | 洽詢 | — | — |

來源：https://robodk.com/pricing
- API：Python 套件 `robodk`（PyPI）；100+ post processors、50+ 廠牌，每個 post 是單一 .py 檔，可自訂。
  來源：https://robodk.com/doc/en/RoboDK-API.html 、https://robodk.com/doc/en/Post-Processors.html 、https://pypi.org/project/robodk/
- TM 官網列 RoboDK 為 TM 模擬/離線編程工具；RoboDK 有 TM Listen Node 設定文件。
  來源：https://www.tm-robot.com/ko/?p=90622 、https://robodk.com/doc/en/Robots-Omron-TM-Setup-Listen-Node.html

**未確認**：API 是否在免費/試用模式完整可用；HIWIN post processor 是否存在（需查 Available Post Processors 清單：https://www.robodk.com/doc/en/Post-Processors-Available-Post-Processors.html）。

**[推論]**：RoboDK 可作為「GDO JSON → 多品牌原生程式」的單一轉譯層（API 匯入目標 → post processor 產出 TMscript/HRSS/URScript），但商用需 Professional 授權。

---

## 1.3 指令層：BT.CPP、ROS 2、位姿、校正、序列化

### 1.3.1 BehaviorTree.CPP v4 XML

**[事實]**
- v4 XML 根節點需 `BTCPP_format="4"`；`<BehaviorTree ID="...">`；Port 以屬性給值，`{key}` 表示 blackboard 參照；自訂節點在 `static PortsList providedPorts()` 宣告 `InputPort<T>` / `OutputPort<T>` / `BidirectionalPort<T>`，建構子需收 `NodeConfig`；`getInput<T>()`/`setOutput()`。
  來源：https://www.behaviortree.dev/docs/tutorial-basics/tutorial_02_basic_ports
- `SyncActionNode` 不可回傳 RUNNING；自訂型別（如 `Position2D`）需提供字串轉換。
  來源：https://docs.ros.org/en/api/behaviortree_cpp/html/t03__generic__ports_8cpp_source.html
- Nav2 使用 BehaviorTree.CPP v4；BT Navigator 從參數指定的 XML 檔載入；外掛以 `BT_REGISTER_NODES` 匯出、列在 `plugin_lib_names`；`nav2_behavior_tree` 提供把 ROS 2 action/service 包成 BT 節點的模板類別。
  來源：https://docs.nav2.org/jazzy/getting_started/navigation_concepts/behavior_trees/ 、https://docs.ros.org/en/iron/p/nav2_behavior_tree 、https://docs.nav2.org/plugin_tutorials/docs/writing_new_bt_plugin.html
- MoveIt Task Constructor（MTC）：把任務拆為多個 stages 規劃；官方 ROS 2 pick-and-place 教學（`mtc_tutorial.cpp`）；`moveit_task_constructor_demo` 有 `pick_place_demo`。
  來源：https://moveit.picknik.ai/main/doc/tutorials/pick_and_place_with_moveit_task_constructor/pick_and_place_with_moveit_task_constructor.html 、https://github.com/moveit/moveit_task_constructor
- MoveIt Pro（商用，PickNik）的 Behaviors 衍生自 BT.CPP `BT::TreeNode`，pick-and-place objective 結合 MTC；依賴 BT.CPP 4.5.2（舊名 MoveIt Studio）。
  來源：https://docs.picknik.ai/7/concepts/behavior_trees/ 、https://docs.picknik.ai/6/how_to/pick_and_place_using_mtc/ 、https://docs.picknik.ai/en/stable/release_and_migration_guides/release_notes/release_notes.html

### 1.3.2 GDO JSON BT → BT.CPP XML 對應（[推論] 設計草案）

GDO JSON（示意）：
```json
{"type":"Sequence","children":[
  {"type":"FindGraspPoint","Target":"red_cube","offset_xyz":[0,0,0.05],"rot_euler":[0,3.1416,0],"drop_xyz":[0.4,0.2,0.1]}
]}
```
對應 BT.CPP v4 XML（自訂 action node `FindGraspPoint`，或拆成標準子動作）：
```xml
<root BTCPP_format="4">
  <BehaviorTree ID="GdoTask">
    <Sequence>
      <FindGraspPoint target="red_cube" offset_xyz="0;0;0.05" rot_euler="0;3.1416;0"
                      grasp_pose="{grasp_pose}"/>
      <MoveToPose pose="{grasp_pose}"/>
      <GripperClose/>
      <MoveToPoint xyz="0.4;0.2;0.1" frame="base_link"/>
      <GripperOpen/>
    </Sequence>
  </BehaviorTree>
</root>
```
- 陣列以 `;` 分隔字串傳入，C++ 端用 `convertFromString<std::vector<double>>` 或自訂型別解析（BT.CPP 慣例，見上方 t03 來源）。
- 建議 JSON 增加 `frame`（如 `base_link`）與單位（m、rad）欄位，避免實機歧義。
- 一個 GDO `FindGraspPoint` 在實機上通常展開為「感知→approach→grasp→lift→transport→place→retreat」，與 MTC stages 對應（[推論]）。

### 1.3.3 位姿表示、座標系、校正

**[事實]**
- REP 103：SI 單位（m、rad），右手座標系。
  來源：https://reps.openrobotics.org/rep-0103/
- `geometry_msgs/Pose` = `Point position` + `Quaternion orientation`；ROS 2 四元數順序 (x, y, z, w)，w 在最後，須為單位長度；旋轉組合順序有關。
  來源：https://docs.ros.org/en/jazzy/p/geometry_msgs/msg/Pose.html 、https://docs.ros.org/en/humble/Tutorials/Intermediate/Tf2/Quaternion-Fundamentals.html
- Isaac Sim 有自己的座標/四元數慣例文件（需另比對）。
  來源：https://docs.isaacsim.omniverse.nvidia.com/6.1.0/reference_material/reference_conventions.html
- 手眼校正：easy_handeye2（ROS 2 版，開發中）支援 eye-in-hand / eye-on-base，結果以 TF 靜態轉換發佈；MoveIt Calibration（ros2 branch，ArUco/ChArUco，建議 ChArUco）；roboreg（無標記）。
  來源：https://github.com/marcoesposito1988/easy_handeye 、https://relatedrepos.com/gh/marcoesposito1988/easy_handeye2 、https://github.com/RIF-Robotics/moveit2_calibration 、https://index.ros.org/r/moveit_calibration/ 、https://discourse.openrobotics.org/t/roboreg-marker-free-hand-eye-calibration/50729

**[推論]**
- GDO 的 `rot_euler` 必須明確定義慣例（內旋/外旋、軸序 XYZ 或 ZYX、單位 rad/deg）；各廠商也不同（TM、HIWIN、UR 的 rotation vector、ABB 四元數），建議 GDO 內部以「位置 + 四元數 + frame_id」為標準，在 adapter 才轉為各廠格式。
- 模擬中的 Target 座標是 ground truth；實機需「相機→手眼校正→TF2 轉到 base_link」，校正誤差應納入治理閘的容差檢查。

### 1.3.4 序列化：CDR vs JSON，對 SVG 的影響

**[事實]**
- ROS 2 建構於 DDS/RTPS，由中介層提供探索、序列化、傳輸；訊息以 IDL 定義、序列化為 CDR；rmw 抽象層可替換（非 DDS 後端如 Zenoh 亦存在）。
  來源：https://docs.ros.org/en/ros2_documentation/humble/Concepts/Intermediate/About-Different-Middleware-Vendors.html 、https://arxiv.org/pdf/2211.07752 、https://docs.ros.org/en/kilted/Concepts/Advanced/About-Middleware-Implementations.html
- rosbridge_suite 提供 ROS 的 JSON 介面（rosbridge v2 protocol，WebSocket/TCP）；每則訊息需有 `op` 欄位；另有 CBOR / CBOR-RAW（傳回 ROS 2 序列化原始二進位）。
  來源：https://github.com/robotwebtools/rosbridge_suite 、https://www.github.com/voodoo-master/rosbridge_suite/blob/ros2/ROSBRIDGE_PROTOCOL.md
- ros2_medkit 有 JSON↔CDR 轉換庫（GenericPublisher/GenericClient）。
  來源：https://index.ros.org/p/ros2_medkit_serialization/

**[推論] 對 SVG（以 JSON key 解析指令）的影響**
1. 原生 ROS 2 topic/service/action 在線上是 CDR 二進位，**SVG 無法直接以 JSON key 解析**。
2. 可行架構：
   - A. **閘在 ROS 之前**：GDO JSON → SVG 裁決 → 受信任的 adapter（唯一持有 ROS/廠商連線者）轉成 CDR / TMscript / URScript。最簡單，但 adapter 須被信任且不可繞過。
   - B. **rosbridge**：SVG 置於 WebSocket 路徑上，解析 `{"op":"publish","topic":...,"msg":{...}}`；缺點是 rosbridge 本身可被其他 DDS 參與者繞過。
   - C. **自訂序列化器/閘道節點**：以 JSON↔CDR（如 ros2_medkit_serialization 或 rclpy `message_to_ordereddict`）在閘內反序列化再檢查。
3. 廠商層（TM Listen 為 TMscript 文字、UR 為 URScript/RTDE 二進位、ABB EGM 為 protobuf、FANUC RMI 為 JSON-like？**未確認**）各不相同，SVG 若要做最後一道實體閘，需要「每廠商一個 parser」或強制所有流量經 A 架構的單一 adapter。
4. DDS 網路需配合 SROS2/網段隔離，否則任何節點可直接發 CDR 指令繞過閘（SROS2 本次未查證細節，**未確認**）。

---

## 1.5 台灣資源

### 1.5.1 研究機構與場域

| 單位 | 內容 | 來源 |
|---|---|---|
| 工研院（ITRI） | 智慧工廠示範場域導入 UR 協作機器人做裝配、鎖螺絲、檢測（與筑波） | https://www.ithome.com.tw/pr/169461 |
| 工研院 | 機器人皮膚（觸碰即停）、衍生新創原見精機；南分院「智慧機器人創新與應用研發中心（ARIDC）」 | https://www.businesstoday.com.tw/article/category/183015/post/202605250008/ |
| 經濟部／國發會／國科會 | 智慧機器人創新與應用研發中心設於工研院台南六甲院區，2026-05 成立，聚焦醫療、餐飲、物流、巡檢 | https://udn.com/news/story/7240/9511771 、https://www.gvm.com.tw/article/130240 |
| 工研院 AMRA | 自主移動機器人聯盟，推標準並規劃性能/安全驗證實驗室 | https://udn.com/news/story/7240/8953924 |
| 工研院機械所 | 技術授權（2023 年智慧機器人專利 26 案 51 件），非專屬授權限國內公司 | https://www.tmts.tw/storage/tmba/files/2023%20%E4%B9%9D%E6%9C%88/112%E5%B9%B4%E6%A9%9F%E6%A2%B0%E8%88%87%E6%A9%9F%E9%9B%BB%E7%B3%BB%E7%B5%B1%E7%A0%94%E7%A9%B6%E6%89%80%E3%80%8C%E8%A3%BD%E9%80%A0%E6%8A%80%E8%A1%93%EF%BC%8C%E5%B8%B6%E5%8B%95%E7%94%A2%E6%A5%AD%E6%B7%A8%E9%9B%B6%E8%BD%89%E5%9E%8B%E3%80%8D%E6%88%90%E6%9E%9C%E8%AA%AA%E6%98%8E%E6%9C%83.pdf |
| 經濟部技術司（2026 TAIROS） | 16 項機器人技術：工研院 AI 靈巧手、四足；精機中心雙臂協作搬運；金屬中心醫護協作 | https://cna.com.tw/news/afe/202608190184.aspx 、https://www.digitimes.com.tw/tech/dt/n/shwnws.asp?id=765590 |
| 金屬中心 | 共同辦理「臺灣機器人競賽」，評選含操作安全、系統穩定性等，目標建立驗證平台 | https://www.cna.com.tw/postwrite/chi/440834 |

**未確認**：工研院對外「協作機器人安全/性能驗證實驗室」的正式名稱、收費與申請流程；精機中心測試服務細節（需直接洽詢）。

### 1.5.2 GPU / HPC（Isaac Sim 用）

**[事實]**
- 經濟部「大A+」開放 NVIDIA Taipei-1 部分算力：DGX H100（16 台）與 OVX L40（8 台，每台 8 張 L40）；**OVX 限定**主題含 Isaac Sim 機器人模擬、強化學習、合成資料；每批 12 週（含 10 週運算）；成果宣傳需經 NVIDIA 同意、論文須致謝。
  來源：https://service.moea.gov.tw/EE514/wSite/public/Attachment/00106/f1782121776747.pdf 、https://service.moea.gov.tw/EE514/wSite/public/Attachment/00106/f1739431869589.pdf
- 案例：淡江大學（主導單位先構技研）以 Isaac Sim 模擬醫院 AMR，入選第 5 次 OVX 徵案。
  來源：https://www.1111.com.tw/news/166357/amp/
- 國網中心 TWCC：需 iService 帳號與計畫；GPGPU 容器教學；早期新聞產業價每 GPU 每小時 NT$82（**舊資料，現行費率未確認**）。
  來源：https://github.com/twcc/AI-Services 、https://www.ithome.com.tw/news/130698
- 國網中心 2024–2028「新一代高速運算主機與AI評測環境建構計畫」目標約 16 PF GPU 算力。
  來源：https://www.nchc.org.tw/UploadImage/PageEdit/638920899584150350.pdf

**未確認**：TWCC 是否提供 Isaac Sim 映像或 RTX（光追）GPU——Isaac Sim 需 RTX 類 GPU 才能渲染（[推論]，依 NVIDIA 要求；TWCC 若為 V100/H100 等資料中心卡可能僅能 headless 物理/部分功能，需實測）；「創新育成」相關 GPU 補助方案。

### 1.5.3 與外部平台整合前的確認清單

| # | 項目 | 要問什麼 | 依據 |
|---|---|---|---|
| 1 | 軟體授權 | 模擬器（TMflow Sim、HRSS offline、RobotStudio、ROBOGUIDE、RoboDK）商用/評估授權；能否自動化呼叫 API；能否嵌入產品 | 見 1.2 各節（多項未確認） |
| 2 | 控制器選項授權 | ABB EGM 689-1、FANUC J519/R912/S636、UR URCap、HIWIN HRSDK 啟用 | 見 1.2.5、1.2.6 |
| 3 | 開源授權 | 各 ROS 2 driver 授權（UR=BSD-3；其餘逐一確認） | https://github.com/UniversalRobots/Universal_Robots_ROS2_Driver |
| 4 | 資料所有權 | 在 Taipei-1/TWCC 產生的模型、合成資料、log 之歸屬與揭露限制（Taipei-1 成果宣傳需 NVIDIA 同意） | 見 1.5.2 MOEA 文件 |
| 5 | 網路/隔離 | 實機控制網段是否 air-gap；GDO 是否需離線運行；DDS 多播是否允許；SVG 放在何處（不可被繞過） | [推論] |
| 6 | 安全標準 | ISO 10218-1:2025（Ed.3，工業機器人本體）、ISO 10218-2:2025（Ed.2，系統整合）；協作應用 ISO/TS 15066（ISO 頁稱 Part 2 與之互補；有學術文章稱已大幅併入新版，**以標準原文為準**） | https://www.iso.org/standard/73933.html 、https://www.iso.org/standard/73934.html 、https://www.arxiv.org/pdf/2602.17822 |
| 7 | 風險評估責任 | 整合商 vs 使用者 vs GDO 供應者誰簽風險評估；GDO 產生的軌跡是否被視為「程式」需驗證 | [推論] |
| 8 | 速度/力限制 | 協作模式 PFL/SSM 參數；GDO 治理閘是否應對照這些限制 | [推論]，依 ISO/TS 15066 |
| 9 | 座標與單位 | frame_id、單位、尤拉角慣例、TCP 定義、手眼校正流程與誤差 | 見 1.3.3 |
| 10 | 停止與失效 | E-stop、保護停止、通訊中斷行為（如 FANUC RMI 逾時、TM Listen 退出條件） | 見 1.2.1、1.2.6 |
| 11 | 版本相容 | 控制器韌體（TMflow 1.x vs 2.x、HRSS ≥ 3.2.16、RobotWare ≥ 6.07.01、FANUC V9.40P） | 見 1.2 |
| 12 | 支援與窗口 | 達明、上銀在台技術窗口；工研院/精機中心測試場域申請方式 | 未確認 |

---

## 建議下一步（[推論]）
1. **TM 優先**：取得 TMflow Simulator（確認授權），用 Listen Node TCP 5890 做「GDO JSON → SVG → TMscript」的離線閉環驗證。
2. **HIWIN**：向上銀索取 HRSS offline + 最新 HRSDK 與 ROS 2 套件官方說明；確認 `hiwin_robot_client` 名稱是否正確。
3. **UR URSim Docker** 作為第二個免費、可重現的整合測試目標（需 Docker，屬系統安裝，需 Wes 同意）。
4. GDO JSON schema 增加 `frame_id`、單位、四元數（或明確尤拉慣例），並定義到 BT.CPP XML 的轉譯器。
5. SVG 架構採「閘在 adapter 之前、adapter 為唯一出口」，避免需在 CDR 層解析。
