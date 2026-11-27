# 命令速查 · 协议 1

使用 `tea-flow [--project PATH] [--task ID] [--participant ID] [--operation-id ID] [--json] 命令 [参数]`。全局参数在命令之前。每个叶命令的 `--help` 给出可用旗标和 JSON 字段。复杂输入写 JSON 文件，以 `--input FILE` 或 `--input -` 传入；Markdown 用 `--file FILE`。正文、原话均作为数据传递。成功结果在 stdout，失败的结构化诊断在 stderr。重试携带原操作 ID；可用 `operation show --id ID` 核实提交。

- 创建用 `open --title 名称 --requirements-file 路径`。参与者用 `join --identity-file 路径`。身份 JSON 可含 platform、agent_name、model、reasoning_effort、account_nickname、session_id、session_title。无可靠 session_id 时在完整 JSON 输入中明确 new_session_confirmed，恢复时使用既有 participant ID。
- `claim --role ROLE --scope once|persistent`；`--target current|next|B-000003`。创建确认问题后，读取 Interaction 的目标、选项、阻塞范围与引用，获取明确用户回答。接管另用 `force-claim --claim-id ID --generation N`。
- `next` 返回就绪 claim/execution ID。以 `begin --claim-id ID` 开始，多个批次时加 `--batch-id ID`，明确独立时提供 `--independence independent --independence-basis 依据`，未知或受影响时可用 unknown 并说明原因。需求用 execution submit，候选设计用 design submit，初审用 review submit，讨论中新增或修订本人发现用 finding add/amend，联合讨论完成用 review discussion-done，汇总用 report submit。携带 execution_id、body 及所需证据字段。
- `interaction create` 输入 question、kind、scope、ids、options（每个有 id）、可选 recommendation；`interaction answer` 输入 interaction_id、source=explicit_user_response、user_evidence、answer（option_id 或 text）。争议裁决的 answer 对每个关联 Finding 提供 finding_outcomes（upheld、dismissed、resolved、unresolved）。修复批准的 answer 同时有 finding_ids 数组和 defer 对象。未纳入范围的 exposed_existing 默认仅列报。支持多处登记、取消、重复问题归并及竞争回答确认。
- 定向消息使用 message append，to 为角色名或 participant ID 数组，可显式指定 role，reply_to 为消息 ID 数组。阻塞澄清使用 type=clarification_request、execution_id、blocking=true；收件人以 clarification_response 及原消息 ID 回复。
- `monitor` 显示角色人数、待答交互、停止对象、已登记状态。日志与状态位于项目根的 `.tea-flow/<task-id>/`，events.jsonl 为权威；不得直接改投影。recover 可重建投影，明确诊断末行撕裂后才使用 repair_tail。LOCK_BUSY 稍后重试，INPUT_CHANGED 或 STALE_EXECUTION 先核对资格和输入，损坏日志停止写入。
