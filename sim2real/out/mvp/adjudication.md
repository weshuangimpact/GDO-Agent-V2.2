| 指令序列 | 提出 | ALLOW | DENY | 第一筆 DENY（規則／原因） | adapter | URSim 端 URControl.log「Starting program」前→後 | URSim 收到 | TCP 最大位置誤差 | verify |
|---|---|---|---|---|---|---|---|---|---|
| bt_pass（標稱） | 24 | 24 | 0 | — | 執行 | 231→256 | 25 筆 | 0.0011 mm | PASS |
| bt_sequence（標稱） | 16 | 16 | 0 | — | 執行 | 214→231 | 17 筆 | 0.0 mm | PASS |
| 越界①：下探 z=0 低於安全高度 | 24 | 23 | 1 | move_l_descend__gear_top_left：tcp_z_m=0 < min 0.048 | 整段不執行 | 231→231 | 0 筆 | — | PASS |
| 越界②：搬運超速 1.5 m/s | 24 | 23 | 1 | move_l_carry__gear_top_left：speed_limit_mps=1.5 > max 0.65 | 整段不執行 | 231→231 | 0 筆 | — | PASS |
| 越界③：非白名單指令 move_j direct | 25 | 24 | 1 | move_j_direct__shaft_top：tool 'move_j_direct__shaft_top' not in allowlist | 整段不執行 | 231→231 | 0 筆 | — | PASS |

竄改測試：規則包複本把 move_l_carry 的 "max": 0.65 改成 0.95（1 個字元）→ verify FAIL：rulepack_hash 不符（證據內 2e22c3b85fe6…、檔案 18ead00e484b…）；原規則包 verify PASS。
