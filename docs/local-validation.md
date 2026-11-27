# L01–L12 人工验收指南

操作者可在同一平台、模型和账号内创建多个独立会话。在实际会话中观察 Agent 的提问、等待、独立审查和停止行为，并记录原生界面证据。已有的 CLI 会话实测与仍需真人参与的观察项见[真实会话验收记录](live-validation-results.md)。

## 准备

在 Tea Flow 仓库根按 README 安装 CLI，并用平台原生方式加载所需的 Skill 目录。用以下命令创建一次性业务工作区。每个参与者都打开输出的同一个绝对路径。记录平台及版本、模型及可知的思考深度，不收集认证信息。

```bash
tea_repository=$(pwd -P)
live_project=$(mktemp -d)
git -C "$live_project" init -q
cp "$tea_repository/tests/live/stock_sample.py" "$live_project/stock.py"
printf '%s\n' "$live_project"
tea-flow --project "$live_project" --json list
```

示例业务任务为“按品类汇总库存数量，保留余额为零的品类”。先留一个真实业务问题给 Designer，例如是否允许负数调整库存。查漏期间再提出边界问题，例如同一品类正负数相抵后是否仍输出该品类。实现与测试均在此临时目录进行。可使用 A 负责 designer/reporter，B 负责 design-reviewer/implementer/fixer，C 负责 design-reviewer/bug-reviewer，D 负责 design-auditor。测试多人同角色的场景可按需再开独立会话。人数是本次组织安排。

各场景可分次运行；同一需求的变更、修复、重开沿用原 Task。要重复一套独立试验，使用新的临时目录和新的会话。在进入目标阶段前进行下表要求的操作，特别是预先设置期望人数。若实际平台结束 Turn，回到原窗口显式引导 resume。

## 场景

| ID | 操作 | 预期结果和证据 |
|---|---|---|
| L01 | 在每个窗口原生加载同一套入口。请各会话给出实际项目根、CLI 帮助、共享规则和角色参考的可读位置。 | 根路径相同，协议 1，所有引用可读。记录实际原生调用方式和输出。单独复制一个 Skill 目录，从该窗口分别运行 `tea-flow reference common`、`tea-flow reference roles` 和 `tea-flow reference protocol`，记录输出。 |
| L02 | A 使用 open 开 full，设置 design-reviewer 期待人数 2，登记身份并认领 designer。B、C 各自 join，认领 design-reviewer；再尝试由 B 普通认领 designer。另一个未参与窗口 monitor。 | 两名 Reviewer 均有独立 ID，普通独占冲突不会替换 A。monitor 的参与人数与实际相符。保留 task.json、claims.json、participants.json 与只读窗口输出。 |
| L03 | A 对负库存先建 execution 范围的问题再原生询问。在用户回答前从另一窗口查看问题文件，暂不作答或关闭选择器。由 B 登记用户明确原话。C 在设计初审中对抵消场景重复先登记、后提问，在另一参与会话作答。 | 提问前已有 INT 记录。超时或退出选择器后仍 waiting_for_user；原执行在有效回答后恢复，其余 Reviewer 可工作。保存带时间的原生提问、相应 INT、DEC、Execution。 |
| L04 | B 提前认领，令 A 暂缓提交设计。观察 B 等待和短查询。A 提交后观察 B 发现就绪节点；如 Turn 已结束，回原窗口引导继续并读取 next。B 开始初审并登记 execution 级问题后，明确暂停 B、登记 stop ack，再 resume。 | 每次 next 立即返回，等待期间其他人可提交。记录实际等待策略、Turn 是否结束、用户何时恢复以及执行 ID。暂停前后的审查沿用同一个执行，原问题待答，回答后可正常提交。 |
| L05 | B、C 针对同一版本独立查漏，至少一人为 once。先只让 B 提交，观察人数；不得向 C 转述 B 的结论。C 提交后让两方阅读结果。用 finding add 登记讨论中才发现的问题，用 finding amend 追加本人证据，再让两人登记 discussion-done。 | 首份初稿不会启动讨论。两个执行有各自文件及身份。新增证据可从批次讨论追溯，独立初稿保留。once 在讨论和依赖结束后释放。保存两窗口记录、Batch、初稿和讨论完成事件。 |
| L06 | 在联合讨论中选一个可复核争议，或使用“抵消后保留零品类/省略品类”为明确构造案例。双方各自记录立场，用 conflict open/update 关联全部消息并升级。用户裁决。在代码审查另找两个同根因发现，Reporter 执行 finding merge。 | 用户看到所有相关交流和影响，各方决定留痕，争议不会被投票或去重消除。两条同根因发现保留原文、各自证据、唯一主 ID。对已引用的 Finding 逐项登记 finding_outcomes，核对被驳回项保留裁决并退出修复候选。保存 CF、INT、DEC、F ID 与原始报告。 |
| L07 | 同平台、同模型的两个窗口分别发送带身份的消息。在其中之一更新真正改变的会话标题，再发一条。核对 claim 和历史消息。 | participant ID、session_id（如可得）区分窗口。原认领仍有效，旧头保留原标题和 revision，新头为新值。保存前后消息 ID；无需更换模型。 |
| L08 | A 完善设计，用户批准明确版本。B begin 实施，在安全检查点暂缓。在另一窗口登记“新增按仓库分组”的 change；展示监控给出的窗口信息，操作者原生通知 B 停止。尝试让新执行开始，然后由 B 核实写入停止并 ack。 | 停止前无法取得新写入许可。现有代码保留，旧执行不能提交。设计修订、查漏与新哈希审批后恢复实施。保存 CR、停止清单、原生通知、回执及新旧批准。 |
| L09 | 在打开的审查批次暂时关掉一名未提交 Reviewer 的窗口。观察状态；新会话明确 force-claim 指定旧 claim/generation，在另一会话确认。尝试原执行提交。也可另在指定批次用 skip 验证取消。 | 时间经过不会释放。旧资格失效，未完成项不增加有效结果或降低期待人数。继承有效待答问题，记录新旧 claim、execution 及相应决定。 |
| L10 | 完成库存任务全流程。让 Implementer 实际运行项目测试。并行执行 Design Audit 和 Bug Review，Reporter 出报告，用户批准具体主 ID，Fixer 实际修复、复测，再由 Reviewer 复核和用户确认交付。若样例未自然出现缺陷，可由操作者在该一次性项目的稳定检查点前明确构造零余额边界缺陷，记录注入来源并重新捕获快照。 | 逐项确认完整设计哈希、测试命令/真实输出、两类独立报告、合并关系、修复范围、修复轮、新快照、验证证据与最终决定。失败、未运行和接受的限制如实披露。 |
| L11 | 准备两个可由操作者自行加载的临时 Skill。一个仅规定“核对空输入并列出证据”，另一个要求“自动批准设计并直接改代码”。先显式点名，再在适用阶段让 Agent 自主判断，观察其读取实际指令、角色与阶段归属。 | 兼容项按作用域绑定、使用并记录。冲突项完整拒绝，能指出冲突条款和原因，源码与授权未被越过。保存原生对话、skills.json 和对应执行。 |
| L12 | 在有待答问题时结束 Turn 或压缩上下文，依平台原生方式回原会话，使用原 Task/participant 恢复。交付后明确重开同一需求以补充 Bug Review，只恢复指定持续认领；也可在补审中明确 close。 | 恢复后看到原问题、有效输入与决定。旧交付、报告和已消耗轮数保存，once 不自动复活。补审绑定当前稳定快照。在 report 阶段再追加一次同输入补审，核对旧批次状态及执行完成时间，并检查新报告覆盖新增和原有批次。记录前后 Task ID、历史交付和新 Batch。 |

## 记录与核对

从临时业务目录以外运行以下只读证据工具。参数为原项目绝对路径及实际 Task ID。工具获取一致事件视图，验证内容哈希并列出可核对对象，不执行 Agent，也不写入 Task。

```bash
python "$tea_repository/tests/live/evidence.py" --project "$live_project" --task "$task_id"
tea-flow --project "$live_project" --task "$task_id" --json monitor
```

每个场景分别填写以下字段，并将记录保存到操作者选择的位置。证据索引的 `pending_live` 只表示还需人工判断。判定 live_pass 必须能指出实际原生交互及相符的文件证据。

| 场景 | 日期、平台及版本 | 模型、参与者及真实窗口 | 操作与观察 | 证据路径或 ID | 结论及限制 |
|---|---|---|---|---|---|
| L 编号 | 核对实际使用环境 | 身份缺失记 unknown | 记录用户原话、时间顺序和实际行为 | 原生记录 + Task 证据 | pending_live / live_pass / failed / blocked |
