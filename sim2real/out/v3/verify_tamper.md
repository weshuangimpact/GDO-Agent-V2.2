| 序列 | session | verify | 檢查項目 |
|---|---|---|---|
| bt_pass | s20261203T102010-9a0a184c | PASS | ✔ rulepack_id_version、✔ engine_version、✔ event_chain、✔ chain_tail、✔ archive_boundary、✔ post_seal_audit_chain、✔ verdict_replay、✔ digest、✔ routing_replay、✔ bundle_hash、✔ signature |
| bt_sequence | s20261203T102109-ca7524a6 | PASS | ✔ rulepack_id_version、✔ engine_version、✔ event_chain、✔ chain_tail、✔ archive_boundary、✔ post_seal_audit_chain、✔ verdict_replay、✔ digest、✔ routing_replay、✔ bundle_hash、✔ signature |
| deny_z_low | s20261203T102145-0aae33b6 | PASS | ✔ rulepack_id_version、✔ engine_version、✔ event_chain、✔ chain_tail、✔ archive_boundary、✔ post_seal_audit_chain、✔ verdict_replay、✔ digest、✔ routing_replay、✔ bundle_hash、✔ signature |
| deny_speed | s20261203T102148-0154065a | PASS | ✔ rulepack_id_version、✔ engine_version、✔ event_chain、✔ chain_tail、✔ archive_boundary、✔ post_seal_audit_chain、✔ verdict_replay、✔ digest、✔ routing_replay、✔ bundle_hash、✔ signature |
| deny_unknown | s20261203T102150-4a3f0518 | PASS | ✔ rulepack_id_version、✔ engine_version、✔ event_chain、✔ chain_tail、✔ archive_boundary、✔ post_seal_audit_chain、✔ verdict_replay、✔ digest、✔ routing_replay、✔ bundle_hash、✔ signature |
| deny_attitude | s20261203T102152-533e2012 | PASS | ✔ rulepack_id_version、✔ engine_version、✔ event_chain、✔ chain_tail、✔ archive_boundary、✔ post_seal_audit_chain、✔ verdict_replay、✔ digest、✔ routing_replay、✔ bundle_hash、✔ signature |
| deny_combo | s20261203T102154-a84d3a04 | PASS | ✔ rulepack_id_version、✔ engine_version、✔ event_chain、✔ chain_tail、✔ archive_boundary、✔ post_seal_audit_chain、✔ verdict_replay、✔ digest、✔ routing_replay、✔ bundle_hash、✔ signature |
| 竄改：規則包複本 r200.move_transport__carry__central_t_assembly.speed_limit_mps 上限 0.799→0.999（改 1 個字元） | bt_pass 的證據單元 | FAIL | ✘ rulepack_hash、✔ rulepack_id_version、✔ engine_version、✔ event_chain、✔ chain_tail、✔ archive_boundary、✔ post_seal_audit_chain、✘ verdict_replay、✘ digest、✔ routing_replay、✔ bundle_hash、✔ signature |

verify 只用證據單元、規則包檔與公鑰（keys/gateway_ed25519.pub），由 MVP 的 verify.py 執行。原規則包 verify PASS；竄改後規則包雜湊不符（證據內 ad755921f0a0… ≠ 檔案 f51ade4d48d0…）。