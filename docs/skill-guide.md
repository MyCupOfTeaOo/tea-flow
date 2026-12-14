# Tea Flow Skill 用户指南

首次使用请先看[快速安装](../README.md#快速安装)和[完整模式入门](../README.md#快速开始)。在平台的 Skill 选择器中选取入口，或用自然语言点名。Agent 负责调用 CLI、登记身份、校验状态和提交结果。

[安装维护](#安装维护) · [选择入口](#选择入口) · [指令示例](#13-个-skills-的操作示例) · [协作机制](#协作机制) · [组合其他 Skill](#其他-skill-与项目规范) · [排查等待与异常](#常见等待与异常)

## 安装维护

### 平台目录与全局安装

默认按项目安装。希望所有业务项目共用一套 Skills 时，将[安装步骤](../README.md#快速安装)中的 `skill_root` 改为平台的全局目录。项目级和全局安装选一种，避免重复加载同名入口。

| 平台 | 项目级目录 | 全局目录 | 显式调用 |
| --- | --- | --- | --- |
| Codex | `.agents/skills/` | `$HOME/.agents/skills/` | CLI/IDE 使用 `$tea-flow-open` 或 Skill 选择器 |
| Antigravity App / CLI | `.agents/skills/` | `$HOME/.gemini/config/skills/` | `/tea-flow-open` |
| 其他 Agent Skills 平台 | 平台原生目录 | 平台原生目录 | 平台原生方式或自然语言点名 |

目录以平台实际发现 Skills 的环境为准。Codex CLI 可用 `/skills` 检查，AGY CLI 可用 `/skills` 查看、用 `/skills reload` 刷新。桌面端与命令运行环境的用户目录可能不同，请分别核对 Skill 加载位置和 CLI 可执行性。参考 [Codex Skills](https://learn.chatgpt.com/docs/build-skills) 和 [Antigravity Skills](https://antigravity.google/docs/skills)。

### 更新

在任务处于安全检查点、无在途写入或其他协作事务时更新。先保留原 Task 数据，确保全部会话统一升级；不要在同一个 Task 上混用不同版本的 CLI 和 Skills。

1. 在 Tea Flow 源码目录查看当前 Git 状态，更新到希望采用的提交（例如干净 main 分支执行 `git pull --ff-only`）。
2. 重新安装到此前的持久虚拟环境：

```bash
tea_env="$HOME/.local/share/tea-flow/venv"
"$tea_env/bin/python" -m pip install --force-reinstall .
"$tea_env/bin/python" -m pip show tea-flow
tea-flow --help
```

3. 对每个已经安装的 Skill 根目录，把 `$tea_env/share/tea-flow/skills/tea-flow-*` 中对应的目录重新复制过去。先核对路径与同名内容；只覆盖本项目安装的 Skill，存在自定义修改时先备份。若版本删除或改名入口，核对并移除旧入口。
4. 刷新或重新打开参与会话，分别验证 Skill 发现、CLI 可用及 `reference common/roles/protocol` 内容，再恢复原任务。

### 卸载

停止或正常关闭仍在执行的任务，保留所需 Task 历史。移除安装到项目级或全局目录中的本项目 13 个 `tea-flow-*` Skill 目录（[名称清单](../README.md#skills)），不要删除整个 Skills 根目录。

如果使用 README 的独立虚拟环境和符号链接安装 CLI，先执行以下检查：

```bash
readlink "$HOME/.local/bin/tea-flow"
ls -ld "$HOME/.local/share/tea-flow/venv"
```

确认链接目标是 `$HOME/.local/share/tea-flow/venv/bin/tea-flow`、虚拟环境专属于 Tea Flow 后，再删除该链接及该专用虚拟环境。卸载不要求删除业务项目的 `.tea-flow/`；该目录保存需求、审批、审查和交付历史。不要删除仍需恢复的任务数据。

### 安装排查

| 现象 | 排查 |
| --- | --- |
| Skill 列表中没有 Tea Flow | 检查实际平台读取的根目录、是否存在 `tea-flow-open/SKILL.md`；刷新 Skills 或新建会话。 |
| 出现重复同名 Skill | 检查项目级、父目录和全局目录，保留一套预期入口。 |
| Agent 找不到 tea-flow | 在实际 Agent 执行环境运行 `command -v tea-flow`，核对 PATH、符号链接与 Linux 运行环境。 |
| CLI 能执行但读取不到 reference | 核对是否从完整 wheel/源码包安装，执行 `tea-flow reference common`；不要只复制 CLI 脚本或 Skills。 |
| 各 Agent 看不到同一个 Task | 在各会话中运行 `pwd -P` 与 `tea-flow list`，确认同一真实项目根、同一文件系统与版本，避免独立 worktree。 |

## 选择入口

以下为给 Agent 发送的自然语言示例。`实际 Task ID`、文件路径、范围、人数和需求都应按真实情况填写。

| 场景 | 调用示例 |
| --- | --- |
| 完整研发 | 使用 tea-flow-open 创建 full 任务，需求是……；你负责 designer，设计查漏需要 2 人。 |
| 只做设计 | 使用 tea-flow-open 创建 design 任务，你负责 designer；完成需求、设计查漏及用户确认，不实施代码。 |
| 已有设计 | 使用 tea-flow-open 创建 implement 任务，导入 docs/design.md 和需求说明，核对设计及工作范围；保留推荐的查漏步骤，批准设计后再实施。 |
| 已有代码需要审查 | 使用 tea-flow-open 创建 review 任务，审查 src/ 指定范围，设计约束在 docs/design.md；你负责 design-auditor。 |
| 只查 Bug | 使用 tea-flow-open 创建 bug-review 任务，审查本次修改涉及的代码，你负责 bug-reviewer。 |
| 对原任务补审 | 使用 tea-flow-review，对原 Task 当前稳定快照追加 bug-reviewer，原因是……；如果原 Task 已结束，先按用户决定重开。 |

局部模式创建时需要确认实际覆盖范围。`implement` 仅在用户明确选择跳过查漏时可直接进入设计审批；`review` 若缺少设计约束，补充约束或明确选择 bug_only。无有效设计和范围授权时，审查者不能借审查直接改源码。

## 13 个 Skills 的操作示例

| Skill | 给 Agent 的指令示例 |
| --- | --- |
| `tea-flow-open` | 创建一个 full 任务，需求是……，你负责 designer。 |
| `tea-flow-claim` | 加入实际 Task ID，认领 design-reviewer，scope=persistent，目标为当前批次。 |
| `tea-flow-monitor` | 查看该 Task 的当前阶段、参与者、有效审查数、缺少的角色和待答问题。 |
| `tea-flow-answer` | 读取实际 Interaction ID 的对象和选项；我的明确决定是……，登记原话和相应选项。 |
| `tea-flow-change` | 在原 Task 中登记变更：……；列出受影响执行，保留已有修改。 |
| `tea-flow-review` | 针对当前设计或稳定源码快照追加指定审查职责，原因为……。 |
| `tea-flow-pause` | 暂停该 Task（或仅当前参与者），原因是……；展示需停止的执行供确认。 |
| `tea-flow-resume` | 恢复原 Task 的原参与者，按当前有效资格继续；如暂停的是整 Task，核对用户的恢复决定。 |
| `tea-flow-release` | 释放我认领的指定职责，说明原因及已有进度。 |
| `tea-flow-force-claim` | 核对实际 claim ID 与 generation，申请接管原负责人，展示风险和需停止的执行。 |
| `tea-flow-skip` | 对实际 execution ID 申请跳过，原因是……，展示影响并等待确认。 |
| `tea-flow-close` | 申请关闭原 Task，列出未完成工作和风险，等待我确认。 |
| `tea-flow-reopen` | 重开同一需求的已完成 Task，目标为 review，追加 bug-reviewer，恢复我明确指定的持续认领。 |

实际调用请通过平台的 Skill 选择器或在消息中明确点名对应 Skill，例如：使用 tea-flow-claim，加入上述 Task，认领 bug-reviewer，scope=once。

## 协作机制

### 职责认领与会话恢复

每个参与者都有稳定的 participant ID。会话标题、模型、平台或账号相同不代表是同一参与者；恢复原会话时使用原身份，新需求另开会话。独占职责发生冲突时普通认领不会替换原负责人。

同一原生会话只参与一个 Task。创建或加入前先查已有任务，避免在多个 Task 并发登记同一会话。补录身份时核对完整的 `platform` 和 `session_id`，详见[跨 Task 会话重复绑定](implementation-status.md#跨-task-会话重复绑定)。

![职责认领与会话恢复](assets/claim-and-resume.svg)

`once` 适合一次性审查，完成必要澄清与讨论后释放；`persistent` 适合后续轮次持续参与。暂停和强制接管不是操作系统级进程终止；操作者需要回到相应窗口引导停止，在实际停止后登记回执。不要通过删除认领文件或降低审查人数绕过等待。

### 由 Designer 决定实施人数

设计查漏结束后，最终完善设计的会话判断任务是否需要多人实施。若多个模块能独立开发和验证，Designer 在定稿时列出互不重叠的路径，由不同会话各认领一份。共用文件只交给一名实施者。用户仍按原流程审批设计，无需另选人数。

使用 `tea-flow-monitor` 查看每份分工和缺口。提前认领的实施会话负责第 1 份。其他会话可按编号加入。例如，使用 `tea-flow-claim` 加入实际 Task ID，认领 implementer 的第 2 份分工，assignment=2。设计批准后，已认领的会话可以先实施，所有分工都提交且停止写入后统一审查。缺人时按需打开会话，Tea Flow 不自动启动 Agent。

### 按风险选择审查视角

审查角色规定职责，审查视角提示本次值得追问的问题。Designer 根据复杂度、业务风险和影响范围自行决定是否建议多个视角。需要时在候选设计正文中说明理由，便于设计查漏和后续代码审查使用。无需额外的表单、角色或认领参数。

例如，库存扣减接口新增失败重试，Designer 可以在设计中写下这段建议。

> 请求超时后，原操作可能已经成功。建议关注重试是否会重复扣减，以及两个请求同时到达时是否会超卖。

审查者可从不同角度验证。一人可以沿“扣减成功、响应丢失、客户端重试”检查幂等性，另一人可以用并发请求检查库存边界。两人都可以质疑设计的前提，例如调用方能否在重试时提供同一个请求标识。

没有 Designer 参与的局部审查，或设计中没有建议时，审查者根据共同输入独立选择重点。发现新的风险可以建议在稳定检查点用 `tea-flow-review` 补审。视角不影响审查人数、写入范围或审批要求。

### 独立初审、联合讨论与争议裁决

![独立初审、联合讨论与争议裁决](assets/independent-review.svg)

初审期间不得直接读取其他 Reviewer 的结论。设计查漏至少 2 人。完整代码审查中，设计审计和 Bug Review 各至少 1 人，合计至少 2 名不同的独立审查者。每类推荐 3 人，可按任务调高下限。自审、独立性不明和主持人均不占名额。补审和复审按相同规则执行。

初审封口后，Designer 主持设计查漏讨论，Reporter 主持代码审查及复审讨论。对照原始意见、复现条件和测试证据，说明改变判断的依据以及仍未验证的风险。不能用多数意见消除异议，实质争议交给用户裁决。各成员确认讨论完成、争议处置后，由主持人登记结论。可用 `tea-flow-monitor` 查看主持人及待处理事项。

### 用户问题与阻塞

![用户交互与阻塞](assets/user-interaction.svg)

阻塞可仅影响一个执行或批次，其他独立工作可以继续。推荐选项、自动选择、沉默、工具空返回或泛称“继续”都不代表审批。不同会话的冲突回答需要重新确认，而非覆盖原决定。

### 需求变更、修复和交付

![需求变更与重新审批](assets/change-and-approval.svg)

源码被外部修改、原快照失效时，先核对变化并按需在稳定新快照上补审。每轮修复以用户批准的主 Finding 为边界，Reporter 按路径核对原分工。优先回原实施会话用 `tea-flow-claim` 认领 fixer，多人时沿用原 assignment。跨分工问题分别修复后统一复审。换人代修须明确确认。新增问题或扩大范围需重新决定。Fixer 的完成声明不能替代独立复核。达到修复上限且问题未解决时保持阻塞，用户可明确调整配置或接受已披露的限制。完成与关闭不同：交付需要用户确认实际测试和剩余风险；关闭仅终止任务并保留历史。

## 其他 Skill 与项目规范

用户可以点名其他 Skill，Agent 也可以按需选择。例如 Designer 用需求访谈 Skill 澄清规则，Implementer 用项目的测试 Skill 验证改动，Bug Reviewer 用事务审查 Skill 检查重试。各参与者可使用不同工具，交付物仍关联当前 Task、执行和输入版本。

Agent 先阅读对应的 `SKILL.md` 及必要引用，判断职责、阶段和作用域是否兼容。兼容时通过 `skill bind` 登记，实际执行前用 `skill use` 核对。只适用于后续阶段的工作留给届时的负责人。若 Skill 要求跳过审批、覆盖历史、代答或抢占职责，用 `skill reject` 完整拒绝并说明冲突。平台加载、模型、账号和项目规范仍由操作者管理。

## 常见等待与异常

| 状态或现象 | 操作 |
| --- | --- |
| 实施分工未齐 | 查看 monitor 的实施分工，补齐缺少的会话或按原编号接管，等待原写入者实际停止。 |
| 讨论未结束 | 查看 discussion，缺主持人时补齐 designer 或 reporter。成员完成且争议已解决后，请主持人提交 review conclude。 |
| 审查人数不足 | 用 monitor 看哪个角色缺有效结果；由独立会话认领，等待全部纳入成员提交和讨论结束。 |
| 用户问题待答 | 查看具体 Interaction，在参与会话回答实际问题；不要让 Agent 自动代答。 |
| 会话结束或上下文压缩 | 回原会话使用 resume，核对 Task ID、participant ID 和当前资格。 |
| 负责人离线 | 先尝试恢复原会话，确需替换时使用 force-claim；等待真实停止回执。 |
| 设计或源码发生变化 | 使用 change 或 review 处理，重新核对版本、快照和批准范围。 |
| Task 已结束但同一需求需要补审 | 使用 reopen，明确目标及要恢复的持续认领，再追加审查。 |
| 文件异常或 CLI 报错 | 查看 monitor，保留 Task 数据；按[协议合同](protocol.md)的错误与恢复规则处理，不手工修改状态投影。 |

需要直接调试 CLI 时，见 [CLI 使用参考](usage.md)。需要人工验收真实平台行为时，见 [人工验收指南](local-validation.md)。
