# 達明機器人 TMflow Simulator 詢問信（定稿；目前為內部試跑，暫不寄出）

> 依 `GDO_TASK_RULEPACK_V3.md` 第 4 項：內部試跑階段不對外詢問，列為待辦（PROGRESS.md、SIM2REAL_RESEARCH.md 13.10），等對外階段再寄。
> 由 Wes 自行寄送；agent 沒有寄出、沒有註冊或登入任何帳號。
> 公開資訊查核與來源見 `TM_inquiry.md` Part 1（2026-12-02 查核）。
> 寄送對象建議：達明機器人官網聯絡表單或業務窗口（官網 https://www.tm-robot.com/ 。公開頁面查不到專責 Simulator 的電子郵件，請 Wes 依實際窗口填入收件人）。
> 電話欄位沒有提供，所以不列出；如需要，請 Wes 自行補上。

---

## 中文版

**主旨：** 詢問 TMflow Simulator 授權、取得方式及 Listen Node 離線測試支援事宜

達明機器人股份有限公司　敬啟者：

您好。我們是可信智慧整合有限公司（WesmartAI），正在開發 GDO 工具：使用者以自然語言描述作業目標，GDO 會自動產生機器人行為樹（Behavior Tree），並依序完成模擬前預檢、物理模擬驗證，再用模擬結果產生的規則包，對每一筆動作指令做落地前的裁決。

我們希望與 TM 協作機器人整合，在接觸實機之前，先用 TMflow Simulator 搭配 Listen Node 完成離線整合測試。目前已用其他廠牌的官方模擬器驗證過同一套流程（行為樹 → 指令 → 模擬器執行 → 回讀軌跡比對），希望能將 TM 機器人納入相同的驗證流程。為了規劃開發與授權，懇請 貴公司協助說明以下事項：

1. **授權條件**：TMflow Simulator 是否免費？評估用途與商業用途的授權條件為何？能否在產品整合測試中以自動化方式（例如 CI 流程）使用？
2. **取得方式**：Simulator 如何下載？是否需要會員帳號？帳號可以自行註冊，還是需要經代理商或 貴公司核准？
3. **執行環境**：Simulator 能否在完全不連網的環境執行（是否需要線上啟用或授權驗證）？支援哪些作業系統？建議的硬體需求為何？
4. **Listen Node 支援**：Simulator 是否完整支援 Listen Node（TCP 5890）與 TMscript 外部腳本（`$TMSCT` 封包）測試？與實機相比，有沒有功能或連線上的限制（例如只能本機連線）？
5. **ROS 2 驅動**：tm2_ros2 與 tmr_ros2 目前分別支援哪些 TMflow 版本與 ROS 2 發行版？能否連接 TMflow Simulator 進行測試？
6. **RTRS**：RTRS（Real-Time Remote Control）能否在 Simulator 中使用？是否有正式的規格文件可以提供？
7. **實機評估**：台灣是否有評估用實機或測試場域可以申請使用？申請方式為何？
8. **技術窗口**：上述事項如需進一步討論，能否請 貴公司提供技術聯絡窗口？

以上問題懇請撥冗回覆。如果需要我們提供更多背景資料，也請隨時告知。謝謝！

敬祝　商祺

可信智慧整合有限公司（WesmartAI）
聯絡人：Wes
電子郵件：weshuang@wesmartai.net

---

## English version

**Subject:** Inquiry about TMflow Simulator licensing, access, and offline Listen Node testing

Dear Techman Robot team,

We are WesmartAI (可信智慧整合有限公司). We are developing GDO, a tool that turns a goal described in natural language into a robot Behavior Tree. The tree then goes through a pre-simulation check and physics-simulation verification. Before execution, every motion command is adjudicated against a rule pack derived from the simulation results.

We would like to integrate with TM collaborative robots, and to run offline integration tests with TMflow Simulator and the Listen Node before working with a physical robot. We have already verified the same pipeline with another vendor's official simulator (Behavior Tree → commands → simulator execution → trajectory read-back and comparison), and we would like to add TM robots to that pipeline. To plan our development and licensing, could you please help us with the following questions?

1. **Licensing**: Is TMflow Simulator free of charge? What are the license terms for evaluation and for commercial use? May it be used automatically in product integration testing (for example, in a CI pipeline)?
2. **Access**: How can the Simulator be downloaded? Is a member account required? If so, can we register ourselves, or does a distributor or Techman need to approve the account?
3. **Runtime environment**: Can the Simulator run in a fully offline environment, without online activation or license checks? Which operating systems are supported, and what hardware do you recommend?
4. **Listen Node support**: Does the Simulator fully support testing the Listen Node (TCP 5890) and external TMscript (`$TMSCT` packets)? Are there any functional or connection limits compared with a physical robot (for example, localhost-only connections)?
5. **ROS 2 drivers**: Which TMflow versions and ROS 2 distributions do tm2_ros2 and tmr_ros2 currently support? Can either driver connect to TMflow Simulator for testing?
6. **RTRS**: Can RTRS (Real-Time Remote Control) be used with the Simulator? Is a formal specification document available?
7. **Hardware evaluation**: Is an evaluation robot or test site available in Taiwan? If so, how can we apply?
8. **Technical contact**: Could you share a technical contact for follow-up discussion?

Thank you for your time. Please let us know if you need any further background information.

Best regards,

Wes
WesmartAI (可信智慧整合有限公司)
Email: weshuang@wesmartai.net
