# 1.1 高擬真模擬器調查（Sim-to-Real 用）

- 查核日期：**2026-12-02**
- 範圍：NVIDIA Isaac Sim / Isaac Lab、MuJoCo（含 Menagerie、mujoco Python）、Gazebo（Harmonic/Jetty）+ ROS 2 + MoveIt 2、PyBullet、ManiSkill3（SAPIEN）、Genesis
- 標記規則：
  - 【事實】＝ 有附官方來源 URL 的內容（本次實際讀過的頁面）
  - 【推論】＝ 根據事實所做的判斷，未經官方明文
  - 「未確認」＝ 本次查不到官方依據
- 背景：GDO BT 的格式是 `Sequence` → 多個 `FindGraspPoint{Target, offset_xyz, rot_euler, drop_xyz}`，搭配平行夾爪在料箱內 pick-and-place。現行驗證用 three.js + cannon-es 沙盒。

---

## 一、比較總表

| 模擬器 | 最新版本／日期（已查證） | 授權／費用 | Windows 原生 | GPU 需求／純 CPU | Python API | ROS 2 bridge | 抓取／接觸品質 | Headless／批次 | GDO BT 對應方式 |
|---|---|---|---|---|---|---|---|---|---|
| **Isaac Sim 6.2 / Isaac Lab 3.0** | Isaac Sim pip `isaacsim` 6.2.0.0（2026-10-13）；`isaaclab` 3.0.0（PyPI 2026-10-19） | Sim 原始碼 Apache-2.0；內部 R&D 免費；轉交第三方／turn-key 部署需 NVIDIA AI Enterprise（價格未列）。Isaac Lab：BSD-3 | **有**（Windows 11；Win10 不支援） | **需 RTX GPU**：最低 RTX 4080 16GB VRAM、建議 32GB RAM；純 CPU：未確認（官方未提）【推論：實務上不可行】 | 有（pip `isaacsim`，限 Python 3.12） | 有，官方內建；Windows 走 Pixi + ROS 2 Jazzy（Zenoh），預設關閉需手動啟用 | PhysX 5（GPU）；有 ParallelGripper（6.0 起舊 API deprecated）、Surface Gripper；高擬真 | 支援 headless 與大量平行環境（Isaac Lab 用途） | Isaac Lab 狀態機／差分 IK 控制器；或經 ROS 2 bridge 接 MoveIt 2 |
| **MuJoCo 4.1 (+Menagerie)** | MuJoCo 4.1.0（2026-12-01）；Menagerie pip `2026.9.0` | Apache-2.0，免費；Menagerie 各模型自帶授權（Robotiq 2F-85：BSD-2；Panda：Apache-2.0） | **有**（`pip install mujoco`，4.1.0 為 `py3-none-any` wheel） | **純 CPU 即可**（主引擎）；GPU 版為 MJX（JAX）/ MuJoCo Warp（為 NVIDIA 最佳化，亦有 CPU 路徑） | 官方 `mujoco` 綁定、`mujoco-core`（純 numpy，適合 headless） | 官方 ros-controls `mujoco_ros2_control`（0.1.4，Humble/Jazzy/Kilted/Rolling，主要為 Ubuntu） | 軟接觸（不採嚴格互補）、solref/solimp、elliptic/pyramidal 摩擦錐、condim 1/3/4/6（含扭轉、滾動摩擦）；防滑建議 elliptic + 大 impratio + Newton solver | `mujoco.batch.Batch`、`rollout`（執行緒池）；離屏渲染 `GLContext`/Filament | mocap body + weld 拖曳末端，或自寫 IK + 位置控制夾爪；BT 每節點 → 一段 waypoint |
| **Gazebo Jetty/Harmonic + ROS 2 + MoveIt 2** | gz-sim 10.0.0 Jetty（公告 2025-10-02，LTS 至 2031-05）；Harmonic gz-sim 8.0.0（2023-10，LTS 至 2029-05）；最新 patch 版：未確認 | Apache-2.0（Gazebo／MoveIt 為開源，免費）【授權細節本次未逐一開 LICENSE 檔：未確認】 | **實驗性**：Windows 經 conda-forge／Pixi 安裝，官方寫 "experimental"；正式支援為 Ubuntu | 物理在 CPU；GPU 需求：未確認【推論：GUI/感測器渲染需 OpenGL，物理不需 GPU】 | 有 gz Python bindings（本次未逐頁查證：未確認細節） | **原生**（ros_gz）；建議配對 Jazzy↔Harmonic、Lyrical↔Jetty、Kilted↔Ionic | 預設 DART；Bullet／Bullet-Featherstone 為 "preliminary"；抓取品質：未確認【推論：平行夾爪摩擦抓取需調參，社群常用 DetachableJoint 輔助】 | 有 server-only 套件 `gz-sim10-server`（無 Qt/GUI） | **MoveIt Task Constructor**（pick/place stage 直接對應）＋ ros2_control 驅動夾爪 |
| **PyBullet** | 3.2.7（2025-01-30） | zlib，免費 | **弱**：PyPI 3.2.7 只有 Linux wheel，Windows 需從 sdist 編譯【推論：需 MSVC Build Tools】 | 純 CPU【推論：官方頁未明文，但 Bullet 為 CPU 引擎】 | 有 | 無官方 bridge：未確認 | 硬接觸 LCP 類；摩擦／夾爪可用但擬真度一般【推論】；issue tracker 已關閉，維護度低 | `p.DIRECT` 模式可 headless【推論，本次未取得官方頁面】 | `calculateInverseKinematics` + `setJointMotorControl2`【推論】 |
| **ManiSkill3 (SAPIEN)** | mani_skill 3.0.1（2026-04-21） | 程式碼 Apache-2.0；**資產 CC BY-NC 4.0（非商用）** | **有限**：Windows 只支援 CPU 模擬＋渲染，**不支援 GPU 模擬**；SAPIEN 頁寫需 Linux | Linux＋NVIDIA 才有 GPU 平行模擬；渲染需 Vulkan | 有（gymnasium 風格） | 無：未確認（官方頁未提） | SAPIEN 底層 PhysX 5；內建 Panda 夾爪 PickCube 等任務 | GPU 平行（僅 Linux） | 內建 `mplib` motion planning 範例：上方對位→下降→夾→移到目標，與 BT 幾乎一對一 |
| **Genesis** | genesis-world 1.5.0（2026-11-23）；1.0 部落格 2026-05 | Apache-2.0，免費 | **有**：官方矩陣列 Windows＋NVIDIA/AMD/Intel（Intel 只能 CPU 模擬；AMD 不穩） | **純 CPU 可**（`gs.cpu`）；GPU：CUDA/ROCm/Metal | 有（Python 3.12–3.14） | 無官方：未確認 | 多求解器：剛體、FEM、MPM、PBD/SPH、IPC（IPC 限 Linux/Windows＋NVIDIA）、SAP coupling；Franka 抓方塊範例 | 官方矩陣：所有組合皆支援 headless 渲染 | `inverse_kinematics` → `plan_path`（需另裝 OMPL）→ `control_dofs_position`；夾爪用 `control_dofs_force` |

---

## 二、各模擬器筆記

### 1. NVIDIA Isaac Sim / Isaac Lab

【事實】
- 系統需求：Ubuntu 22.04/24.04 與 **Windows 11**（Windows 10 不支援）；GPU 最低 **GeForce RTX 4080 16GB**，理想為 RTX PRO 6000 Blackwell 48GB；不支援沒有 RT Core 的 GPU（A100/H100）。頁面沒有提到純 CPU 能否執行。
  https://docs.isaacsim.omniverse.nvidia.com/latest/installation/requirements.html
- pip 套件 `isaacsim` 6.2.0.0，2026-10-13 發布；提供 Windows x86-64 與 Linux wheel；**限 Python 3.12**；分類為 NVIDIA Proprietary。
  https://pypi.org/project/isaacsim/
- 授權 FAQ：GitHub 原始碼為 Apache 2.0；「Isaac Sim is free to use for internal R&D and development purposes」；把 Isaac Sim（含 Omniverse Kit）以服務形式交付第三方，或在客戶硬體上 turn-key 安裝，需要 **NVIDIA AI Enterprise** 授權。FAQ 沒有列出價格。
  https://docs.isaacsim.omniverse.nvidia.com/latest/common/license-faq.html
  https://github.com/isaac-sim/IsaacSim
- Isaac Lab：PyPI `isaaclab` 3.0.0 於 2026-10-19 發布，授權 BSD-3-Clause，需 Python 3.12。GitHub Releases 上 v3.0.0 標示 targets Isaac Sim 6.2。
  https://pypi.org/project/isaaclab/
  https://github.com/isaac-sim/IsaacLab/releases
- Isaac Lab 3.x 安裝文件：需要 32GB RAM 與 16GB VRAM。另有不需要 Isaac Sim（kit-less）的 **Newton** 物理後端路徑，但完整的 PhysX、ROS、URDF/MJCF importer 仍要裝 Isaac Sim。Windows 要先開啟 long path。
  https://isaac-sim.github.io/IsaacLab/main/source/setup/installation/pip_installation.html （透過搜尋摘要取得，未逐字開頁：部分未確認）
- ROS 2：Linux 測試過 Humble 與 Jazzy；**Windows 走原生 Pixi + Jazzy**（Zenoh）。Windows bridge 預設關閉；WSL 流程已 deprecated。Pixi 流程需要 Windows 11 x64、Pixi ≥0.68.0、MSVC Build Tools 2022。
  https://docs.isaacsim.omniverse.nvidia.com/latest/installation/install_ros.html
- 夾爪：舊的 `isaacsim.robot.manipulators` 擴充（內含 `ParallelGripper`、`PickPlaceController` 狀態機）自 6.0.0 起 deprecated；Surface Gripper 擴充仍持續維護。
  https://docs.isaacsim.omniverse.nvidia.com/latest/py/source/deprecated/isaacsim.robot.manipulators/docs/index.html
  https://docs.isaacsim.omniverse.nvidia.com/6.2.0/robot_simulation/ext_isaacsim_robot_surface_gripper.html

【推論】
- 一般筆電 GPU（RTX 4060/4070 Laptop 為 8GB VRAM）低於官方最低需求，**不適合拿筆電做第一階段**。適合後期在桌機或雲端 GPU 上做高擬真與合成資料生成。
- GDO BT 對應方式：每個 `FindGraspPoint` → 目標物位姿 + `offset_xyz`/`rot_euler` → 差分 IK 或 RMPflow 產生末端軌跡 → 夾爪關閉 → 移到 `drop_xyz` → 打開。也可以透過 ROS 2 bridge 交給 MoveIt 2 規劃。

### 2. MuJoCo（+ Menagerie、mujoco Python）

【事實】
- 最新版 **4.1.0（2026-12-01）**，前兩版為 4.0.1（2026-11-11）、4.0.0（2026-11-06）。
  https://github.com/google-deepmind/mujoco/releases
- PyPI：Apache-2.0。4.1.0 的發佈檔是 `mujoco-4.1.0-py3-none-any.whl` 加上 sdist，所以 Windows 可以直接 pip 安裝。
  https://pypi.org/project/mujoco/
  https://pypi.org/simple/mujoco/
- Python：`pip install mujoco`，套件內已附 MuJoCo 函式庫；`mujoco-core` 只相依 numpy，適合 headless 與 RL；`mujoco.viewer.launch_passive` 為非阻塞 viewer；`mujoco.batch.Batch` 與 `rollout` 用執行緒池平行跑多個模擬，結果 bit-identical；`GLContext` 可做離屏渲染。
  https://mujoco.readthedocs.io/en/stable/python.html
- 接觸模型：去掉 LCP 的嚴格互補條件，形成軟接觸；摩擦錐可選 elliptic 或 pyramidal；condim 可設 1/3/4/6（含扭轉摩擦與滾動摩擦）。
  https://mujoco.readthedocs.io/en/latest/computation/index.html
- 調參建議：用 solref/solimp 設定剛度與阻尼；要抑制滑動，官方建議「use elliptic cones, large impratio」，搭配 Newton solver 與極小 tolerance，必要時改用 NoSlip。
  https://mujoco.readthedocs.io/en/latest/modeling.html
- MuJoCo Warp：為 NVIDIA 最佳化，也可以 `wp.set_device("cpu")` 在 CPU 跑；MJX（JAX 版）可微分，MJWarp 目前不可微分。頁面沒有說明 Windows 支援。
  https://mujoco.readthedocs.io/en/latest/mjwarp/index.html
- Menagerie：有 Robotiq 2F-85（BSD-2）、Panda Gripper（Apache-2.0）、xArm7 Gripper、UMI-Gripper 等平行夾爪；各模型 README 註明所需的最低 MuJoCo 版本。
  https://github.com/google-deepmind/mujoco_menagerie
- ROS 2：ros-controls 官方的 `mujoco_ros2_control` 為 0.1.4、Apache-2.0，支援 Humble/Jazzy/Kilted/Rolling，2026-02-24 公告。注意：MuJoCo 不支援 URDF/xacro 的全部功能。
  https://index.ros.org/p/mujoco_ros2_control/
  https://control.ros.org/kilted/doc/mujoco_ros2_control/doc/index.html
  https://discourse.openrobotics.org/t/introducing-mujoco-ros2-control-high-fidelity-simulation-for-ros-2/52683

【推論】
- mocap body 搭配 weld 約束拖曳末端，是 MuJoCo 常見的腳本控制手法；不過本次沒讀到官方頁面的明文說明，列為「未確認」。
- GDO BT 對應方式：MJCF 場景用 Menagerie 的 UR5e/Panda + 2F-85 加上料箱。每個 `FindGraspPoint` 展開成 pre-grasp（target + offset）→ 下降 → 夾爪 actuator 關閉 → 抬升 → 移到 `drop_xyz` → 張開。末端用 IK（自寫 damped least squares，或 mocap）。成功判定可以直接讀 `data.contact` 與物體位姿。
- 純 CPU、Windows pip 一行就能裝、Electron 可以用子行程呼叫 Python，所以**最適合筆電可行性原型**。

### 3. Gazebo（Harmonic / Jetty）+ ROS 2 + MoveIt 2

【事實】
- 版本表：Jetty（2025-09，LTS，EOL 2031-05）、Ionic（2024-09，EOL 2026-12）、Harmonic（2023-09，LTS，EOL 2029-05）；下一版 M 預計 2027-03。
  https://gazebosim.org/docs/latest/releases/
- gz-sim 最新 release tag：`gz-sim10_10.0.0`（Jetty）；Harmonic 為 `gz-sim8_8.0.0`。之後的 patch 版號：未確認。
  https://github.com/gazebosim/gz-sim/releases
- Jetty 正式公告於 2025-10-02；另有 server-only 套件 `gz-sim10-server` 10.1.1-2，不含 Qt 與 GUI。
  https://discourse.openrobotics.org/t/gazebo-jetty-released/50349
  https://discourse.openrobotics.org/t/gazebo-jetty-server-only-installation-for-ubuntu/53375
- Jetty 正式支援 Ubuntu Noble/Resolute（amd64）；Windows 與 macOS 為 best-effort。
  https://gazebosim.org/docs/latest/install/
- Windows：經 conda-forge 加 Pixi 安裝，官方原文「Current Windows support is experimental」；不帶 world 檔執行 `gz sim` 會失敗。
  https://gazebosim.org/docs/latest/install_windows/
- ROS 2 配對：Jazzy↔Harmonic、Lyrical↔Jetty、Kilted↔Ionic、Humble↔Fortress。
  https://gazebosim.org/docs/latest/ros_installation/
- 物理引擎：預設 DART；Bullet 與 Bullet-Featherstone 為 "preliminary support"。
  https://gazebosim.org/api/sim/10/physics.html
- MoveIt 2：apt binary 給 Jazzy/Rolling（Ubuntu 24.04）、Humble（22.04）；Windows binary 透過 RoboStack（conda），其中 `ros-jazzy-moveit` 有 win-64 版本。
  https://moveit.ros.org/install-moveit2/binary
  https://moveit.ros.org/install-moveit2/binary-windows/
  https://anaconda.org/robostack-jazzy/ros-jazzy-moveit
- MoveIt Task Constructor 的 pick-and-place 範例：CurrentState → Connect → (MoveRelative approach → GenerateGraspPose → ComputeIK → ModifyPlanningScene allow collision → close hand → attach → lift) → Connect → (GeneratePlacePose → ComputeIK → open hand → detach → retreat) → MoveTo ready。手爪用 SRDF 定義的 "open"/"close" 姿態。
  https://moveit.picknik.ai/main/doc/tutorials/pick_and_place_with_moveit_task_constructor/pick_and_place_with_moveit_task_constructor.html

【推論】
- GDO BT 與 MTC 幾乎一對一：`Target`→物體 frame；`offset_xyz`/`rot_euler`→GenerateGraspPose 或固定 grasp frame；`drop_xyz`→GeneratePlacePose。**最接近真實產線堆疊（ROS 2 + MoveIt）**，有利於後續上真機。
- 在 Windows 筆電上同時跑 Gazebo、ROS 2、MoveIt 的複雜度與風險偏高。建議在 WSL2/Ubuntu 或 Linux 機器上做，屬於後期階段。
- Gazebo 的抓取擬真度（DART 的摩擦抓取穩定性）本次沒有查到官方評估：未確認。

### 4. PyBullet

【事實】
- PyPI 最新 3.2.7，發布於 2025-01-30，zlib 授權；**3.2.7 只提供 Linux x86-64 wheel 與 sdist**，沒有 Windows wheel。
  https://pypi.org/project/pybullet/
- bullet3 repo 採 zlib 授權；issue tracker「is closed until it is cleaned up」，支援導向論壇。Windows 的說明只有從原始碼用 Visual Studio 建置的步驟。
  https://github.com/bulletphysics/bullet3

【推論】
- 在 Windows 上 `pip install pybullet` 會從 sdist 編譯，需要 MSVC Build Tools，安裝摩擦較大。
- 將近兩年沒有新版、issue 也關閉，**維護風險高**。擬真度大致與現行 cannon-es 同級或略好，對 Sim-to-Real 的增益有限。不建議作為主線，只能當備援。

### 5. ManiSkill3（SAPIEN）

【事實】
- PyPI `mani-skill` 3.0.1，2026-04-21 發布，需 Python ≥3.9。
  https://pypi.org/project/mani-skill/
- 授權：剛體環境為 Apache-2.0 等寬鬆授權；**資產為 CC BY-NC 4.0（非商用）**。
- 平台：Linux 支援最完整。Windows（NVIDIA/AMD）只有 CPU 模擬與渲染，**沒有 GPU 模擬**；WSL 只能 CPU 模擬；渲染需要 Vulkan。
  https://github.com/haosulab/ManiSkill
- SAPIEN 3.0 支援 PhysX 5 GPU 模擬；SAPIEN repo 寫「requires Linux」。
  https://github.com/haosulab/SAPIEN
- 內建 Panda motion planning 解法（`mplib`），涵蓋 PickCube-v1、StackCube-v1：先移到方塊上方並對齊方向 → 下降 → 夾 → 把 TCP 移到目標位置。
  https://maniskill.readthedocs.io/en/latest/user_guide/data_collection/motionplanning.html

【推論】
- 腳本化流程和 GDO BT 非常吻合，適合做「BT → 軌跡 → 成功率」的批次評估；但 GPU 平行只能在 Linux 上跑。
- 資產是非商用授權，若 GDO 有商用打算，必須換成自有資產。ROS 2 bridge：未確認。

### 6. Genesis

【事實】
- PyPI `genesis-world` 1.5.0，2026-11-23 發布，Apache-2.0，需 Python 3.12–3.14。
  https://pypi.org/project/genesis-world/
- 官方平台矩陣：Windows + NVIDIA/AMD 可 GPU 模擬（AMD「may be unstable, especially on Windows」）；Windows + Intel 只能 CPU 模擬；**所有組合都支援 viewer 與 headless 渲染**；`gs.gpu` 找不到 GPU 時會退回 `gs.cpu`。
  https://genesis-world.readthedocs.io/en/latest/user_guide/overview/installation.html
- 求解器：剛體、FEM、MPM、PBD/SPH、IPC（pyuipc，限 Linux/Windows x86 + NVIDIA）、SAP coupling；有可微分 IK、batched IK；範例包含 Franka 抓方塊。
  https://github.com/Genesis-Embodied-AI/Genesis
- IK／規劃教學：`franka.inverse_kinematics` → `plan_path(qpos_goal, num_waypoints)`（**需另外安裝 OMPL**）→ `control_dofs_position`；夾持時對手指施加 `control_dofs_force`。完整腳本在 `examples/tutorials/IK_motion_planning_grasp.py`。
  https://genesis-world.readthedocs.io/en/latest/user_guide/robot_control/inverse_kinematics_motion_planning.html

【推論】
- Windows 原生、能純 CPU 跑、API 精簡，是 MuJoCo 之外第二個適合筆電原型的選項。不過專案仍在快速演進（1.0 到 1.5 才約半年），API 穩定性與接觸擬真度的第三方驗證不如 MuJoCo 成熟。ROS 2 bridge：未確認。

---

## 三、建議

### 階段 A：Windows 筆電優先的可行性原型 → **MuJoCo（首選）**，Genesis 為次選
理由（【推論】，依據上文事實）：
1. `pip install mujoco` 在 Windows 直接可用，**不需要 GPU**，Apache-2.0 免費。
2. 接觸模型（軟接觸、elliptic 摩擦錐、扭轉與滾動摩擦）明顯比 cannon-es 擬真，可以直接量化「夾得住或滑掉」。
3. Menagerie 已有 Robotiq 2F-85 與 Panda 夾爪模型，省去建模時間。
4. `mujoco.batch` / `rollout` 可以在 CPU 上批次驗證多組 BT 參數。
5. 未來可以接 `mujoco_ros2_control`，也可以換 MJX/Warp 做 GPU 加速，路線連續。
- 建議做法：在 GDO 治理閘門之後加一個 Python 子行程（Electron `child_process`），把 BT JSON 轉成 MJCF 場景與 waypoint 腳本，以 headless 方式執行，回傳成功率、接觸力、滑移量與離屏截圖。

### 階段 B：後期高擬真／接近真機
- **Gazebo（Jetty 或 Harmonic）+ ROS 2 Jazzy/Lyrical + MoveIt 2（MTC）**：最貼近真機軟體堆疊，BT 可直接對應 MTC 的 pick/place stage。建議在 Ubuntu 或 WSL2 上做。
- **Isaac Sim 6.2 / Isaac Lab 3.0**：需要 RTX 4080 等級以上（16GB VRAM）的 GPU。用於 PhysX 高擬真、合成影像（視覺抓點）與大規模平行 domain randomization。內部 R&D 免費；若要交付客戶，需評估 NVIDIA AI Enterprise 授權。
- ManiSkill3 適合在 Linux GPU 上做大量批次評估，但要注意 CC BY-NC 資產授權。PyBullet 不建議採用（沒有 Windows wheel、維護停滯）。

---

## 四、未確認事項清單
- Isaac Sim 純 CPU 能否執行（官方需求頁未提）。
- Gazebo Harmonic/Jetty 最新 patch 版號與日期；Windows 上 GUI、感測器與物理的限制；平行夾爪摩擦抓取的品質評估。
- PyBullet 是否有官方 ROS 2 bridge；`p.DIRECT` headless 的官方說明頁（本次未取得）。
- ManiSkill3、Genesis 的 ROS 2 bridge。
- MuJoCo Warp／MJX 在 Windows 上的支援情況；mocap + weld 的官方說明（本次未讀到該段）。
- MoveIt 2 在 Windows（RoboStack）上搭配 Kilted／Lyrical 的可用性。
- NVIDIA AI Enterprise 的價格（官方 FAQ 只給連結，沒有列金額）。
