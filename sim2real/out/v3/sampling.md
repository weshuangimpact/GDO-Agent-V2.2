| 規則盒 | 最終抽樣點 | 失敗 | 建盒過程發現的失敗點（各輪） |
|---|---|---|---|
| gripper_set__close | 170 | 0 | 0 |
| gripper_set__open__central_t_assembly | 34 | 0 | 0 |
| gripper_set__open__gear_top_left | 68 | 0 | 0 |
| gripper_set__open__shaft_top | 68 | 0 | 0 |
| move_approach__central_t_assembly__yaw90 | 64 | 0 | 0 |
| move_approach__gear_top_left__yaw0 | 64 | 0 | 0 |
| move_approach__gear_top_left__yaw30 | 64 | 0 | 0 |
| move_approach__shaft_top__yaw0 | 128 | 0 | 0 |
| move_grasp__central_t_assembly__yaw90 | 96 | 0 | 113 |
| move_grasp__gear_top_left__yaw0 | 96 | 0 | 156 |
| move_grasp__gear_top_left__yaw30 | 96 | 0 | 65 |
| move_grasp__shaft_top__yaw0 | 192 | 0 | 82 |
| move_place__central_t_assembly | 48 | 0 | 0 |
| move_place__gear_top_left | 96 | 0 | 0 |
| move_place__shaft_top | 96 | 0 | 0 |
| move_retreat__central_t_assembly | 48 | 0 | 0 |
| move_retreat__gear_top_left | 96 | 0 | 0 |
| move_retreat__shaft_top | 96 | 0 | 0 |
| move_transport__carry__central_t_assembly | 40 | 0 | 0 |
| move_transport__carry__gear_top_left | 80 | 0 | 0 |
| move_transport__carry__shaft_top | 80 | 0 | 0 |
| move_transport__lift__central_t_assembly | 48 | 0 | 0 |
| move_transport__lift__gear_top_left | 96 | 0 | 0 |
| move_transport__lift__shaft_top | 96 | 0 | 0 |
| （拆分前的盒子：gripper_set__open、move_approach、move_approach__central_t_assembly、move_approach__gear_top_left、move_approach__shaft_top、move_grasp__central_t_assembly、move_grasp__gear_top_left、move_grasp__shaft_top、move_transport、move_transport__central_t_assembly、move_transport__gear_top_left、move_transport__shaft_top） | — | — | 870 |
| **合計** | **2,060** | **0** | 1,286 |

抽樣：每個盒子取其非常數管制參數的全部 2^d 角點（gripper_set 只取實際執行的開口／力）＋每個標稱情境 32 點拉丁超立方，在該盒涵蓋的每個標稱情境（兩個展示 BT、每個物件／任務）中替換那一筆指令、其他指令全部標稱，用 MuJoCo 重放。建盒共 15 輪：有失敗點就拆分（共用盒依物件；跨階段依階段；同物件不同標稱偏航依偏航）或收窄（邊界移到失敗值內 1 個餘裕），直到所有點都 PASS；最後再用新亂數種子（4242）對全部盒子重新抽樣一次，0 失敗才收斂。「建盒過程發現的失敗點」以盒子最後的名稱統計，拆分前的失敗點記在拆分前的名稱下。