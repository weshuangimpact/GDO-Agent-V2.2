| 項目 | 內容 |
|---|---|
| 規則包 | rp-gdo-robot v1.0.0（schema wesmartai.rulepack.v2，default_action ALLOW） |
| 規則包雜湊（MVP canonical，證據單元內） | 2e22c3b85fe691ed32defd345bcf6d42b80430e7ddf3b99680206c606af28983 |
| 檔案 SHA-256 | ac21116f84f9cc61374d4a1fadd55d23d9917fda1de50e3b0f9fbd86ec7e14a8 |
| 規則數 | 193 條（白名單 1 條＋每工具 robot_id EQ＋參數上下限；24 個工具＝指令×階段×物件） |
| 來源 | MuJoCo 4.1.0 擾動掃描：訓練 122 次（PASS 90）、驗證 42 次（PASS 34，不參與定規則）；排除 FAIL 40 次 |
| 安全餘裕（每側） | 水平位置 3 mm、高度 2 mm、速度 0.01 m/s、角速度 0.05 rad/s、開口 3 mm、力 3 N；取 min(餘裕, 範圍/4) |
| 標稱指令誤擋 | 0/40 |
| 越界指令誤放（必須 0） | 0/340 |
| 訓練集安全指令誤擋 | 1078/1800（59.9%） |
| 驗證集安全指令誤擋率 | 434/688（63.1%） |
