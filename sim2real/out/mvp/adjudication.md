| 指令序列 | 提出 | ALLOW | DENY | 第一筆 DENY（規則／原因） | adapter | URSim 端 URControl.log「Starting program」前→後 | URSim 收到 | TCP 最大位置誤差 | verify |
|---|---|---|---|---|---|---|---|---|---|
| bt_pass（標稱） | 24 | 24 | 0 | — | 執行 | 0→25 | 25 筆 | 0.0026 mm | PASS |
| bt_sequence（標稱） | 16 | 16 | 0 | — | 執行 | 25→42 | 17 筆 | 0.0011 mm | PASS |
| 越界①：下探 z=0 低於安全高度 | 24 | 23 | 1 | move_grasp__gear_top_left__yaw0：tcp_z_m=0 < min 0.048 | 整段不執行 | 42→42 | 0 筆 | — | PASS |
| 越界②：搬運速度 1.5 m/s | 24 | 23 | 1 | move_transport__carry__gear_top_left：speed_limit_mps=1.5 > max 0.799 | 整段不執行 | 42→42 | 0 筆 | — | PASS |
| 越界③：插入非白名單指令 move_j_direct | 25 | 24 | 1 | move_j_direct：tool 'move_j_direct' not in allowlist | 整段不執行 | 42→42 | 0 筆 | — | PASS |
| 越界④：下降時夾爪傾斜 ry=25°（姿態） | 24 | 23 | 1 | move_grasp__gear_top_left__yaw0：ry_deg=25 > max 0.0 | 整段不執行 | 42→42 | 0 筆 | — | PASS |
| 越界⑤：單一指令參數組合越界（各參數都在 v2 範圍內，組合落在 v3 盒外） | 24 | 23 | 1 | move_grasp__central_t_assembly__yaw90：tcp_x_m=-0.0097 < min -0.001724 | 整段不執行 | 42→42 | 0 筆 | — | PASS |

規則包 rp-gdo-robot v3.0.0（MVP 雜湊 ad755921f0a0a5c9…）。展示以中介層裁決 MVP（P3 軟體實施例）代替；正式落地為 SVG 硬體。執行的序列 URSim 收到的筆數含 1 筆預備定位（movej）。session 層 decision 為訊息層判定；逐筆 tool_call 各自 ALLOW／DENY，adapter 只要看到一筆 DENY 就整段不送。