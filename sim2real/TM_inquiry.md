# 達明機器人（Techman Robot, TM）TMflow Simulator 查核與詢問信

- 查核日期：2026-12-02
- 查核方式：只讀取公開網頁與搜尋結果。**沒有**註冊帳號、登入、下載或安裝任何東西。
- 標記方式：〔事實〕表示官方頁面上有寫，並附來源網址；〔推論〕表示由事實推出、未經官方證實；「未確認」表示查不到或無法驗證。

---

## Part 1　官方下載與授權查核結果

### 1.1 查核結果總表

| # | 項目 | 查核結果 | 類別 | 來源（2026-12-02 查核） |
|---|---|---|---|---|
| 1 | TMflow Simulator 的出現版本 | TMflow 2.16 新功能。可在 PC 上建立、編輯、執行專案（含 DI/AI 控制），能在不停下實機的情況下離線驗證流程，也可匯入／匯出專案。文件表頭標示「TMflow 2.16 or above、HW3.2 or above」，但沒有說明這個條件是否也適用於 Simulator。 | 事實 | https://www.tm-robot.com/en/support/technical-document/introducing-tmflow-216-en |
| 2 | Simulator 能否測試 Listen Node | 2.16 介紹文說，使用者可以在 Simulator 中測試 Listen Node 與 Network Node 的通訊。 | 事實 | 同上 |
| 3 | Simulator 的運作方式 | TMflow 產品頁列出三種操作模式：Local（控制器上）、Remote（電腦遠端）、Offline（在電腦上用 TMflow 模擬並控制虛擬機器人）。 | 事實 | https://www.tm-robot.com/en/product/tmflow |
| 4 | Simulator 的新功能（2.24+） | 「判斷理想機型與工作範圍」技術文件標示適用「TMflow 2.24 or above / TMflow Simulator only」。搜尋摘要提到 2.24 新增 TMscene（匯入 CAD、碰撞檢查、教點）。 | 事實（適用版本）；TMscene 細節只見於搜尋摘要，未逐字核對全文 | https://www.tm-robot.com/en/support/technical-document/how-to-quickly-determine-ideal-robot-en |
| 5 | Simulator 是否完全離線（不需網路或授權伺服器） | 官方用語是「offline」，意思是不需要實機。但沒有說明是否需要連網啟用或授權驗證。 | 「離線＝不需實機」是事實；「完全不需網路」未確認 | 同 #1、#3 |
| 6 | 支援的作業系統 | 官方頁面沒有寫 Simulator 支援哪些作業系統。較早的 TMflow Client 安裝說明提到從 Download Center 下載、解壓縮後執行 `TMSetup64.exe`，最低需求為 Windows 7 SP1（舊資料）。 | Simulator 的作業系統未確認；Client 部分為事實，但可能已過時 | https://www.tm-robot.com/en/?p=44297 （Software Install Location: External IPC/PC，WebFetch 只取得首頁殼層，相關內容來自搜尋摘要） |
| 7 | 硬體需求 | 查無資料。 | 未確認 | — |
| 8 | 授權與費用（Simulator） | 官方頁面沒有寫免費、付費或商用條件。 | 未確認 | — |
| 9 | 下載位置 | 官網 Download Center 的「Support Software」分類包含 TMflow、TMmanager、TMvision、TMcraft、Embedded TM ROS Driver、TMstudio 等。沒有獨立名為「TMflow Simulator」或「TMstudio Pro」的項目。 | 事實 | https://www.tm-robot.com/en/support/download-center |
| 10 | 下載是否需要登入或會員 | Download Center 有「Log In」連結（/en/login）。可見的機械手臂檔案（TM5S～TM25S 等）都標示 **「Members Only」**。TMflow 軟體檔案在公開頁面上沒有列出個別檔案與權限標示，無法確認是否也是會員限定。產品頁另有「Sign up to try out our latest TMflow functions」。 | 「部分檔案為 Members Only」是事實；「TMflow／Simulator 安裝檔需登入」未確認（依現況推測很可能需要會員，屬推論） | https://www.tm-robot.com/en/support/download-center ；https://www.tm-robot.com/en/product/tmflow |
| 11 | 會員資格如何取得（是否要代理商核准） | 公開頁面沒有說明。 | 未確認 | — |
| 12 | TMstudio Pro | 官方產品頁說它是 TM AI Cobot 專用的離線程式與多機場景模擬軟體，可做碰撞檢查與可達性檢查，也能與實機互相匯入／匯出。下載、授權與價格都查無資料。該頁（www2 子網域）在查核時 SSL 憑證已過期，無法直接讀取，內容來自搜尋摘要。 | 功能描述來自搜尋摘要；授權未確認 | https://www2.tm-robot.com/en/tmstudio-pro/ |
| 13 | Listen Node 規格 | Listen Node 會建立 Socket Server，Port 為 **5890**，IP 取自 HMI → System → Network。專案開始執行時建立，停止時關閉。執行 `ScriptExit()` 或項目停止時為 Pass；連線逾時或資料逾時為 Fail。指令格式請參考 Expression Editor and Listen Node 手冊。 | 事實（來自官方說明頁的搜尋摘要） | https://www.tm-robot.com/en/?p=46731 |
| 14 | Simulator 中的 Listen Node 是否有限制（例如綁定 localhost 或只限本機 IP） | 查無資料。 | 未確認 | — |
| 15 | tmr_ros2 支援版本 | 官方開發者頁：ROS 2 Dashing、Foxy、Humble，適用 **TMflow 1.76～1.88**。GitHub About 寫明「not support the new TM AI Cobot S Series」。 | 事實 | https://www.tm-robot.com/en/support/developer-area/tm-ros-repositories ；https://github.com/TechmanRobotInc/tmr_ros2 |
| 16 | tm2_ros2 支援版本 | 官方開發者頁：ROS 2 Foxy、Humble，適用 **TMflow 2.14 or above**。GitHub README 另列 `jazzy` 分支，並寫「applies to TMflow Version 2.14 or above and adapts to HW5.0 mainly」。驅動透過 TMflow Ethernet Slave 控制（README 沒有寫 port 號），README 也提到 Listen Node。 | 事實 | 同上；https://github.com/TechmanRobotInc/tm2_ros2 |
| 17 | ROS 驅動能否連 TMflow Simulator | ROS repo 的模擬功能是用 Gazebo（Fortress）與 MoveIt 2（`sim:=True`），沒有提到可以連 TMflow Simulator。 | 「沒有提到」是事實；能否相容未確認 | https://github.com/TechmanRobotInc/tmr_ros2 ；https://github.com/TechmanRobotInc/tm2_ros2 |
| 18 | 第三方工具連 Simulator 的佐證 | Visual Components 的 Techman 插件說明：本機連線時「it is enough to have the simulator running in TMflow」，以 TMflow／TMcraft 2.16 開發，兩套軟體需裝在同一台 PC。 | 事實 | https://help.visualcomponents.com/5.0/Premium/en/English/Connectivity/techman_robot.htm |
| 19 | RTRS（Real-Time Remote Control） | 需要 TMflow **2.22+**、HW **5.0+**。Port 5895 用於資料交換，5896 用於運動控制。最高 500 Hz，封包格式為 `$TMRTS`／`$TMRTC`。 | 事實（技術文件標題與搜尋摘要） | https://www.tm-robot.com/en/support/technical-document/how-to-use-real-time-remote-control-en |
| 20 | RTRS 能否在 Simulator 中使用 | 查無資料。 | 未確認 | — |
| 21 | 品牌與通路 | OMRON 的機器人網站（robotics.omron.com）也有提供 TMflow 文件與傳單（例如 TMflow 2.24 Leaflet）。OMRON 2.16 傳單在搜尋摘要中把它稱為「TMSimulator」，並說 1.8x 以前只有不能執行專案的離線編輯器。 | 搜尋摘要；PDF 本文無法解析，未逐字核對 | https://robotics.omron.com/wp-content/uploads/2026/05/TMflow-2.24-Leaflet-TM-S-Series-Collaborative-Robots.pdf ；https://assets.omron.eu/downloads/latest/brochure/en/m106_tmflow_2.16_software_leaflet_en.pdf?v=2 |

補充說明：任務起點 `https://www.tm-robot.com/en/support/` 在查核時回應 HTTP 404，所以改用 Download Center 與開發者專區的頁面。

### 1.2 是否需要帳號、登入或向原廠申請

- **〔事實〕** 官網 Download Center 有會員登入機制，部分檔案明確標示「Members Only」。
- **未確認**：TMflow（含 Simulator）安裝檔本身是否也限會員。公開頁面看不到 TMflow 檔案的權限標示。依規定沒有嘗試登入。
- **未確認**：會員資格如何取得，例如自行註冊即可，或要經代理商或原廠核准。
- **〔推論〕** 依網站現有設計，下載 TMflow 安裝檔很可能需要會員帳號。實際條件請以 Part 2 詢問信向原廠確認。
- **〔事實〕** ROS 驅動（tmr_ros2、tm2_ros2）放在公開的 GitHub（TechmanRobotInc），不需登入即可瀏覽。

### 1.3 對 GDO 整合的意義（推論）

- 如果 Simulator 真的支援 Listen Node（#2 為事實），GDO 可以在 PC 上透過 TCP 5890 送出 `$TMSCT` 外部腳本，做到「接觸實機前的離線驗證」。不過以下幾點都尚未確認：授權（#8）、作業系統（#6）、是否需要連網（#5），以及 Simulator 中 Listen Node 有沒有限制（#14）。
- 要用 ROS 2 路線時，S 系列與 TMflow 2.x 應選 tm2_ros2。tmr_ros2 只支援 TMflow 1.76～1.88。

---

## Part 2　給達明機器人的詢問信（草稿）

**主旨：** 詢問 TMflow Simulator 授權、取得方式及 Listen Node 離線測試支援事宜

達明機器人股份有限公司　敬啟者：

您好。敝司為可信智慧整合有限公司（WesmartAI），正在開發 GDO 工具：使用者以自然語言描述作業目標，GDO 會自動產生機器人行為樹（Behavior Tree），再經過治理閘門（governance gate）檢核與物理模擬驗證。

敝司希望與 TM 協作機器人整合，在接觸實機之前，先用 TMflow Simulator 搭配 Listen Node 完成離線整合測試。為了規劃開發與授權，懇請 貴公司協助說明以下事項：

1. **授權條件**：TMflow Simulator 是否免費？評估用途與商業用途的授權條件為何？能否在產品整合測試中以自動化方式（例如 CI 流程）使用？
2. **取得方式**：Simulator 如何下載？是否需要會員帳號？帳號是自行註冊，還是需經代理商或 貴公司核准？
3. **執行環境**：Simulator 能否在完全不連網的環境執行（是否需要線上啟用或授權驗證）？支援哪些作業系統？建議的硬體需求為何？
4. **Listen Node 支援**：Simulator 是否完整支援 Listen Node（TCP 5890）與 TMscript 外部腳本（`$TMSCT` 封包）測試？與實機相比有無功能或連線限制（例如只能本機連線）？
5. **ROS 2 驅動**：tm2_ros2 與 tmr_ros2 目前分別支援哪些 TMflow 版本與 ROS 2 發行版？能否連接 TMflow Simulator 進行測試？
6. **RTRS**：RTRS（Real-Time Remote Control）能否在 Simulator 中使用？是否有正式的規格文件可以提供？
7. **實機評估**：台灣是否有評估用實機或測試場域可以申請使用？申請方式為何？
8. **技術窗口**：上述事項若需進一步討論，能否請 貴公司提供技術聯絡窗口？

以上問題懇請撥冗回覆，若需要敝司提供更多背景資料，也請隨時告知。謝謝！

敬祝　商祺

可信智慧整合有限公司（WesmartAI）
〔聯絡人姓名〕
電子郵件：〔電子郵件〕
電話：〔電話〕
