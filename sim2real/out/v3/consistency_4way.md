| BT | 任務 | 物件 | 預檢 | 3D 沙盒 | MuJoCo 4.1 | Newton 1.8（CPU） | 一致 |
|---|---|---|---|---|---|---|---|
| bt_pass | 1 | shaft_top | 通過 | OK | OK | OK | ✔ |
| bt_pass | 2 | gear_top_left | 通過 | OK | OK | OK | ✔ |
| bt_pass | 3 | central_t_assembly | 通過 | OK | OK | OK | ✔ |
| **bt_pass** | 整體 |  | 預檢通過 | PASS | PASS | PASS | ✔ |
| bt_grasp_miss | 1 | shaft_top | 通過 | OK | OK | OK | ✔ |
| bt_grasp_miss | 2 | gear_top_left | 退回（抓取點） | MISS | MISS | MISS | ✔ |
| bt_grasp_miss | 3 | central_t_assembly | 通過 | OK | OK | OK | ✔ |
| **bt_grasp_miss** | 整體 |  | 預檢退回 | FAIL | FAIL | FAIL | ✔ |
| bt_collision | 1 | shaft_top | 退回（碰撞） | OK 碰撞1 | OK 碰撞2 | OK 碰撞2 | ✔ |
| bt_collision | 2 | gear_top_right | 通過 | OK | OK | OK | ✔ |
| bt_collision | 3 | central_t_assembly | 通過 | OK | OK | OK | ✔ |
| **bt_collision** | 整體 |  | 預檢退回 | FAIL | FAIL | FAIL | ✔ |
| bt_sequence | 1 | shaft_top | 通過 | OK | OK | OK | ✔ |
| bt_sequence | 2 | gear_top_left | 通過 | OK | OK | OK | ✔ |
| **bt_sequence** | 整體 |  | 預檢通過 | PASS | PASS | PASS | ✔ |
| bt_sequence_orig | 1 | shaft_top | 通過 | OK | OK | OK | ✔ |
| bt_sequence_orig | 2 | gear_top_left | 退回（偏移） | MISS | MISS 碰撞1 | MISS 碰撞1 | ✔ |
| **bt_sequence_orig** | 整體 |  | 預檢退回 | FAIL | FAIL | FAIL | ✔ |

里程碑 15：規則包 v3 完成後重跑（BT 與場景未變，結果與里程碑 14 相同）。任務成功＝放置成功且無碰撞；預檢欄為該任務沒有錯誤。全部一致：是。