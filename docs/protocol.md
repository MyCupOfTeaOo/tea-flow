# Tea Flow 文件与 CLI 合同

协议版本为整数 1。Task 的权威状态来自 `events.jsonl`。UTF-8 JSON 使用 snake_case，不透明 ID 由 CLI 生成，时间为 UTC RFC3339。业务项目的绝对路径保存在 task.json。所有进程从同一项目根目录工作。

## 事务与恢复

每次修改打开固定的 `locks/task.lock` 并通过 Linux `flock` 排他加锁，竞争超过短超时返回 LOCK_BUSY。用户沟通、Agent 推理、测试和业务源码清单扫描在锁外完成。提交时复核具体 claim generation、执行状态、输入版本、快照、审批和写入所有者。与工作无关的消息增长不会使审批失效。

完整事件包含 seq、operation_id、request_hash、actor、kind、at、previous、checksum、changes、result。changes 按实体表及稳定 ID 记录确定性更新，正文经 SHA-256 引用不可变内容。内容先持久化，事件随换行追加并 fsync 后逻辑提交，追加型产物的事件记录本次新增内容的 `chunk` 哈希和完整正文的 `hash`，重放按顺序拼接并核验。随后以同目录临时文件、os.replace、目录 fsync 更新投影，state.json 最后写。重复 operation_id 且请求内容相同返回原收据；相同 ID 不能另作他用。响应丢失可用 operation show 查询。

| 路径 | 所有权与恢复 |
|---|---|
| task.json、state.json、participants.json、claims.json、executions.json、skills.json | CLI 所有。状态由事件重建。monitor 可只读显示投影滞后的权威视图。 |
| requirements/initial.md、requirements/vNNN.md、design/versions/vNNN.md | 已登记版本不可覆盖。requirements/versions.json 与 design/versions/index.json 记录版本、正文哈希、作者身份和来源执行。 |
| requirements/current.md、design/current.md | 用户可编辑的工作稿。发现外部变化保留原文，暂停执行资格，登记 Change 评估。 |
| design/reviews/B-…/、review/W-…/ | 每名 Reviewer 的报告以执行 ID 区分。findings.json 保留稳定引用和去重关系。report.md 是当前便捷副本，reports/R-….md 保留历版。 |
| implementation/、fixes/ | 带来源的执行结果、进度与测试证据。 |
| communication/messages.md、各阶段 discussion.md、decisions/decisions.jsonl | 逻辑只追加。消息头包含登记时身份、角色、执行、阶段、版本、类型和关联 ID。正文中的伪造头不参与解析。 |
| changes/、conflicts/、interactions/、snapshots/ | 单项变更、争议、用户交互投影与不可变源码清单。 |
| .internal/content/、.internal/messages/ | 事件引用的内容和消息正文。篡改投影的原文按内容哈希另存至 .internal/conflicts/，诊断信息随命令返回。 |

`recover` 验证日志连续性、哈希链及全部内容引用，然后重建投影。仅在确认 JSONL 撕裂尾部后，用 `recover --input 文件` 并传 `{"repair_tail":true}`。无法解析的尾部保留副本；中间损坏、可解析但缺换行的末记录、缺少内容等情况需人工检查。保留整个 Task 供核对或从可信备份恢复。初始化时使用排他 mkdir；列出未能初始化的目录时会显示错误，已有目录不会被覆盖。

## 状态、资格和计数

生命周期为 active、paused、completed、closed。phase 采用固定研发阶段，gate 汇总主要等待原因。各 Execution、Interaction、Batch 仍分别保存实际状态和阻塞范围。角色与可执行节点独立，只有有效 implementer/fixer execution 才可持有 write_owner_execution_id。暂停或替换不会终止外部进程。变更、接管和关闭先记录停止对象，再接受实际执行者或明确人工终止的回执。

collecting 可加入；每个必需角色至少提交 max(1, expected_count) 份有效结果、全部纳入的有效成员均提交且必要阻塞结束后，整轮原子封口。discussing 等所有成员显式完成讨论及争议处置后才 settled。取消、跳过、过期都不增加有效人数。collecting 中失效的执行及其 Finding 仅保留历史。已封口后保留初稿并经用户授权取消讨论的场景单独记录。Reviewer 暂停后保留执行 ID、批次资格和待答依赖。独占角色确认停止后，由同一认领接续执行。原执行的待答问题继续阻塞 `next` 和 `begin`，写入角色须重新取得写入资格。

对已汇合 wave 的同输入补审只建立新批次，报告汇总该 wave 的全部有效批次。源码变化后，补审使用新快照，重新覆盖原波次所需的职责。旧波次的未决争议和待答裁决一并作废，先前修复项继续按新快照复核。设计查漏与代码审查计数独立。修复轮在取得该轮首次写入资格时计数，复审报告提交后计为完成。额外审查与初审不占修复轮次。

Git 项目按 ls-files 所列 tracked 与 non-ignored untracked 建立排序清单，含删除、文件 mode/内容哈希、符号链接目标。记录 HEAD、基线、scope、excludes 及整体哈希。scope 声明工作范围；Git 清单同时检测范围外变化。排除模式 `build/` 覆盖该目录下的所有层级。清单用于检查同一工作树的稳定输入，不能还原旧源码。不同 Task 和外部编辑器不受写入许可约束。

## 输入与输出

全局参数放在子命令前。项目命令支持 `--input PATH` 或 `--input -` 传 JSON，对有正文的命令可用 `--file PATH`。`tea-flow reference NAME` 直接读取随包发行的 Markdown，NAME 可选 common、roles 或 protocol，无需项目或 Task 参数。完整旗标与字段运行 `tea-flow 命令 --help` 查看。成功退出码 0，`--json` 返回 ok、task_id、revision、result、warnings。失败以非零退出，stderr 提供 code、message、details。等待查询为成功。版本冲突、竞争回答或外部修改可能同时登记诊断及后续交互，重新读取 monitor。

| 命令 | 关键字段和约束 |
|---|---|
| open、list、monitor、status | title、requirements、mode、scope、excludes、baseline、review_expected_counts、max_fix_rounds、max_discussion_rounds。open 可附 identity。查询不认领、不推进。 |
| join、identity update | identity 中允许 platform、agent_name、model、reasoning_effort、account_nickname、session_id、session_title。identity_sources 为 user/native，未知显示 unknown。未知 session_id 可先登记确认；已有 ID 用于恢复。 |
| claim、force-claim、release、skip | role、scope=once/persistent、target=current/next/B 编号。接管绑定 claim_id/generation，释放本人 claim_id；跳过绑定 execution_id 并记录原因。 |
| next、begin、progress、execution fail | next 一次返回就绪、消息、已决策 ID 及停止对象。begin 指定 claim_id，可选 batch_id、independence 和 independence_basis。明确独立须同时提供 independent 与依据；省略声明为 unknown，同会话自审记录 self_review。进度用 execution_id、body；失败保留原因，写入者需 writes_stopped。 |
| message append/list/handled | type、body、to、reply_to、role、execution_id、interaction_id、blocking。无执行时可显式指定本人的角色。list 支持 after 消息序号、type、to。handled 指定 message_id。初审时辅助接口隐藏他人结论。 |
| interaction create/answer/cancel/dedupe | scope 为 execution、batch、wave、phase、task、operation；ids 必须对应目标。手工创建用户问题，特定审批由相应命令生成并绑定。answer 需真实用户来源及原话；撤销问题用 cancel，归并用 primary、duplicate、reason。重复问题聚合提出者、阻塞节点和引用。冲突回答返回决定修订确认 ID；确认后旧决定保留，变更作用于相应配置、授权或已消费旧答案的下游输入。 |
| design submit、execution submit | 前者提交设计，完善阶段含按原始 Finding ID 的 dispositions。后者提交需求/实施/修复结果；实施和修复须写 tests、paths、writes_stopped，修复另含 fixes。 |
| review configure/extra/submit/discussion-done | 人数设置用 role 或 batch_id 与 value；额外审查用 roles、reason。独立报告用 execution_id、body、findings，可选 verifications。讨论结束用 execution_id、body。 |
| conflict open/update | subject、source_ids、parties、message_ids；更新传 conflict_id、本人 message_ids、action=round/agree/withdraw/escalate，可附用户裁决选项。每一完整轮包括各方实际发言或明确无补充。Reporter 可代为登记和升级。回答关联 Finding 的裁决时，answer.finding_outcomes 按 ID 逐项列 upheld、dismissed、resolved 或 unresolved。resolved 需要本轮通过证据，dismissed 保留裁决并退出候选。 |
| finding add/amend | 讨论中以本人 execution_id、reason 补充完整 Finding，或用 finding_id 调整本人条目的 severity、category、scope、追加 evidence。保留独立初稿并记录讨论消息。 |
| finding merge/update、report submit | 合并用 primary、duplicate、reason；原始证据和身份按 ID 保留。update 支持作者撤回、重新打开、用户接受延期；修复与复核状态由对应节点转换。报告含全部有效主 finding_ids、正文、所依赖的原始记录。 |
| snapshot capture/verify | 稳定且尚未绑定审查输入时可登记快照。verify 可指定 snapshot_id，返回 matches、actual。 |
| change request、stop ack、advance | reason 描述变更。单独改动设计工作稿排版可指定 change_type=editorial，由 Designer 按登记的正文哈希重新提交并绑定新批准。停止回复给 execution_id、reason、writes_stopped。advance 根据当前记录核对合法推进条件。 |
| pause、resume、close、reopen、config set | pause/resume 指定 participant 或 task，恢复整 Task 附 user_evidence。close/reopen 需明确确认。重开列 goal、restore（持续认领 ID）、roles、reason。配置键仅 max_fix_rounds、max_discussion_rounds、expected_count。 |
| skill bind/reject/use | skill、origin、source=user/agent、roles、phases、scope=once/stage/task、reason，可附 sha256、conflicts。bind 须 compatible=true。use 校验 binding_id 和 execution_id。 |
| operation show、recover | 查原收据用 id；重放投影可由操作者执行。 |

### 多字段提交示例

每个对象作为一个独立命令的 `--input`。示例中的 ID、原话、测试结果和证据必须替换为实际值。

```json
{"execution_id":"EXEC-000008","body":"按批准版本完成汇总，逐项验证已列出。","paths":["stock.py"],"writes_stopped":true,"tests":[{"command":"python -m unittest","status":"passed","evidence":"实际输出与退出码所在位置"}]}
```

```json
{"execution_id":"EXEC-000010","body":"空输入路径审查结果及尚未验证的场景。","findings":[{"title":"空输入结果","category":"bug","scope":"introduced","severity":"P2","scenario":"空库存列表","actual":"返回空值","expected":"返回零","impact":"调用者无法求和","evidence":[{"path":"stock.py","line":12,"description":"空列表分支"}],"suggestion":"使用空和","verification":"执行空输入回归","uncertainties":[]}]}
```

category 从 design_gap、design_mismatch、engineering_quality、bug 选择，scope 从 introduced、exposed_existing、unrelated_existing、uncertain 选择。提取缺陷等价关系是 Reporter 的语义判断。设计完善示例为 `"dispositions":{"F-000001":{"status":"accepted","reason":"v2 补充空输入边界"}}`；改稿需给 `change_type`（material 或 editorial）和 reason。

修复范围批准示例为 `"answer":{"option_id":"approve","finding_ids":["F-000001"],"defer":{"F-000003":"用户接受历史报表的现有风险"}}`。修复提交附 `"fixes":{"F-000001":"stock.py 的空集合分支，回归证据见 tests"}`。复审时附 `"verifications":[{"finding_id":"F-000001","outcome":"resolved","evidence":"新快照中空输入回归成功"}]`。若仍未解决则 outcome 为 unresolved。复核与本轮重新发现的同根因证据相反时，须先取得用户针对该主项的裁决；报告中的 resolutions 如提供，必须与有效证据及裁决一致。

设计争议在设计待批、仅设计交付待批或实施开写前改判时，Designer 须按新裁决重新处置并提交设计审批。修复范围先拒绝后改批时，若仍处于报告阶段，原报告、输入和候选项处置均有效，可直接按新决定授权。对象已变化时，按当前报告重新确认。

交付单的 `deferred` 列出当前需求仍有效的设计延期项和代码审查延期项。代码重审会保留设计延期决定。补审返回交付阶段时，若限制发生变化，用户须确认新的交付单。存在延期项或验证限制的交付记为 `accepted_with_limitations`。

## 错误与下一步

| code | 处理 |
|---|---|
| TASK_NOT_FOUND、INVALID_ARGUMENT | 核对真实项目、Task ID、输入类型、必需字段及稳定引用。 |
| UNSUPPORTED_PROTOCOL、STORE_CORRUPTED、ARTIFACT_INVALID | 检查版本或缺损证据。恢复前保留原文件。 |
| LOCK_BUSY | 稍后重试，保留 operation ID。 |
| CLAIM_CONFLICT、INVALID_CLAIM、STALE_EXECUTION | 重新核对认领、generation、批次与版本。接管须显式确认。 |
| CONFIRMATION_REQUIRED、CONFLICTING_ANSWER、BLOCKED | 查看 Interaction 或其他依赖，取得用户原话、等待必要步骤或停止回执。 |
| INVALID_TRANSITION、INPUT_CHANGED | 读取最新阶段和输入；核实人工修改并重新评估、查漏或补审。 |

协议建立在参与者遵守角色与原生用户输入来源的基础上。Task 锁保护协作事务；真实的人类来源、初审独立性及外部编辑行为需在实际平台观察。
