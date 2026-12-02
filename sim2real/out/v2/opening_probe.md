| 接近開口餘隙（開口 − 物件半寬） | bt_pass | bt_sequence | 結果說明 |
|---|---|---|---|
| −1.5 cm | FAIL 0/3 | FAIL 1/2 | 手指落在物件上，抓空 |
| −1.0 cm | FAIL 1/3 | FAIL 1/2 | 抓空 |
| −0.5 cm | FAIL 1/3（碰撞 4） | FAIL 1/2（碰撞 1） | gear_top_left 手指壓到軸、牆、箱底 |
| 0 cm（v1 shaft_top 標稱：半開口 0.20 = 軸半長 0.20） | PASS 3/3 | PASS 2/2 | 安全區下緣 |
| 0.5 cm、1.0 cm | PASS 3/3 | PASS 2/2 | 安全 |
| **2.0 cm（v2 標稱）** | **PASS 3/3** | **PASS 2/2** | **安全區中間，兩側各留 2 cm** |
| 3.5 cm（v1 其他物件標稱） | PASS 3/3 | PASS 2/2 | 安全 |
| 4.0 cm | PASS 3/3 | PASS 2/2 | 安全區上緣 |
| 4.5 cm | FAIL 3/3（碰撞 1） | FAIL 2/2（碰撞 3） | gear_top_left 手指撞彈簧／西牆 |
| 5.0 cm 以上 | FAIL | FAIL | 撞牆或鄰近物件 |

MuJoCo 4.1 單因子掃描（其他參數為標稱值，開口上限暫放寬到 0.32）。v2 標稱：接近／釋放半開口 = min(0.25, 物件沿閉合方向半寬 + 0.02)；沙盒、預檢、MuJoCo、Newton、指令匯出使用同一公式。
各物件 v2 標稱半開口：shaft_top 0.22（v1 0.20）、gear_top_left 0.14（v1 0.155）、central_t_assembly 0.170（v1 0.185）、bt_sequence 的 gear_top_left（轉 30°）0.184（v1 0.199）。
