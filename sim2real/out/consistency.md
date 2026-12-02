| BT | 任務 | 物件 | 預檢 | 沙盒 | MuJoCo | GDO 判定 | MuJoCo 判定 | 一致 |
|---|---|---|---|---|---|---|---|---|
| bt_pass | 1 | shaft_top | 通過 | OK 0.1cm | OK 0.2cm | 成功 | 成功 | ✔ |
| bt_pass | 2 | gear_top_left | 通過 | OK 0.0cm | OK 0.0cm | 成功 | 成功 | ✔ |
| bt_pass | 3 | central_t_assembly | 通過 | OK 0.0cm | OK 0.7cm | 成功 | 成功 | ✔ |
| bt_pass | 整體 |  | 錯誤 0 | PASS 3/3 | PASS 3/3 | 預檢通過→PASS | PASS | ✔ |
| bt_grasp_miss | 1 | shaft_top | 通過 | OK 0.1cm | OK 0.2cm | 成功 | 成功 | ✔ |
| bt_grasp_miss | 2 | gear_top_left | 抓取點 | MISS | MISS | 失敗 | 失敗 | ✔ |
| bt_grasp_miss | 3 | central_t_assembly | 通過 | OK 0.0cm | OK 0.7cm | 成功 | 成功 | ✔ |
| bt_grasp_miss | 整體 |  | 錯誤 1 | FAIL 2/3 | FAIL 2/3 | 預檢退回 | FAIL | ✔ |
| bt_collision | 1 | shaft_top | 碰撞 | OK 0.1cm 碰撞1 | MISS 碰撞2 | 失敗 | 失敗 | ✔ |
| bt_collision | 2 | gear_top_right | 碰撞 | OK 0.0cm 碰撞1 | MISS 碰撞2 | 失敗 | 失敗 | ✔ |
| bt_collision | 3 | central_t_assembly | 通過 | OK 0.0cm | OK 1.1cm | 成功 | 成功 | ✔ |
| bt_collision | 整體 |  | 錯誤 2 | FAIL 3/3 | FAIL 1/3 | 預檢退回 | FAIL | ✔ |
| bt_sequence | 1 | shaft_top | 通過 | OK 0.1cm | OK 0.2cm | 成功 | 成功 | ✔ |
| bt_sequence | 2 | gear_top_left | 通過 | OK 2.0cm | OK 0.0cm | 成功 | 成功 | ✔ |
| bt_sequence | 整體 |  | 錯誤 0 | PASS 2/2 | PASS 2/2 | 預檢通過→PASS | PASS | ✔ |
| bt_sequence_orig | 1 | shaft_top | 通過 | OK 0.1cm | OK 0.2cm | 成功 | 成功 | ✔ |
| bt_sequence_orig | 2 | gear_top_left | 偏移 | MISS | MISS 碰撞1 | 失敗 | 失敗 | ✔ |
| bt_sequence_orig | 整體 |  | 錯誤 1 | FAIL 1/2 | FAIL 1/2 | 預檢退回 | FAIL | ✔ |

全部一致：是
