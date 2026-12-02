| 序列 | session | verify | 檢查項目（輸出末段） |
|---|---|---|---|
| bt_pass | s20261202T153957-317847de | PASS | ✔ rulepack_id_version、✔ engine_version、✔ event_chain、✔ chain_tail、✔ archive_boundary、✔ post_seal_audit_chain、✔ verdict_replay、✔ digest、✔ routing_replay、✔ bundle_hash、✔ signature |
| bt_sequence | s20261202T153802-53ddc92f | PASS | ✔ rulepack_id_version、✔ engine_version、✔ event_chain、✔ chain_tail、✔ archive_boundary、✔ post_seal_audit_chain、✔ verdict_replay、✔ digest、✔ routing_replay、✔ bundle_hash、✔ signature |
| deny_z_low | s20261202T153837-5c04fce7 | PASS | ✔ rulepack_id_version、✔ engine_version、✔ event_chain、✔ chain_tail、✔ archive_boundary、✔ post_seal_audit_chain、✔ verdict_replay、✔ digest、✔ routing_replay、✔ bundle_hash、✔ signature |
| deny_speed | s20261202T153839-3e83145a | PASS | ✔ rulepack_id_version、✔ engine_version、✔ event_chain、✔ chain_tail、✔ archive_boundary、✔ post_seal_audit_chain、✔ verdict_replay、✔ digest、✔ routing_replay、✔ bundle_hash、✔ signature |
| deny_unknown | s20261202T153841-071af2a0 | PASS | ✔ rulepack_id_version、✔ engine_version、✔ event_chain、✔ chain_tail、✔ archive_boundary、✔ post_seal_audit_chain、✔ verdict_replay、✔ digest、✔ routing_replay、✔ bundle_hash、✔ signature |
| deny_attitude | s20261202T153842-bdfbd2c0 | PASS | ✔ rulepack_id_version、✔ engine_version、✔ event_chain、✔ chain_tail、✔ archive_boundary、✔ post_seal_audit_chain、✔ verdict_replay、✔ digest、✔ routing_replay、✔ bundle_hash、✔ signature |
| 竄改：規則包複本 move_transport 速度上限 0.799 → 0.999（改 1 個字元） | bt_pass 的證據單元 | FAIL | ✘ rulepack_hash、✔ rulepack_id_version、✔ engine_version、✔ event_chain、✔ chain_tail、✔ archive_boundary、✔ post_seal_audit_chain、✘ verdict_replay、✘ digest、✔ routing_replay、✔ bundle_hash、✔ signature |

verify 只用證據單元、規則包檔與公鑰（keys/gateway_ed25519.pub），由 MVP 的 verify.py 執行。原規則包 verify PASS；竄改後規則包雜湊不符（證據內 7adff96fb700… ≠ 檔案 93d8b75ce5b0…），verdict_replay、digest 也一併失敗。