# Tea Flow Skill 用户指南

本指南面向使用 Agent 完成业务工作的操作者。首次安装和完整模式入门见 [README](../README.md)。通常通过平台的 Skill 选择器或自然语言点名即可；实际 CLI 调用、身份记录、状态校验和提交由 Agent 按 Skill 规则执行。

## 安装维护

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

```mermaid
flowchart TD
    A["打开同一项目"] --> B["选择明确 Task ID"]
    B --> C{"是否恢复已有参与者？"}
    C -->|是| D["使用原 participant ID"]
    C -->|否| E["登记独立新会话身份"]
    D --> F["认领或读取已有职责"]
    E --> F
    F --> G{"是否存在独占冲突？"}
    G -->|否| H["读取 next"]
    G -->|是| I["展示原负责人和影响"]
    I --> J{"用户确认强制接管？"}
    J -->|是| K["接管并继承有效待答问题"]
    K --> L["等待旧执行实际停止及回执"]
    L --> H
    J -->|否| M["不替换原负责人"]
    H --> N{"是否具备当前执行资格？"}
    N -->|是| O["执行、提交、重查状态"]
    O --> H
    N -->|否| P["等待依赖，或原生会话结束"]
    P -->|同会话恢复| H
```

`once` 适合一次性审查，完成必要澄清与讨论后释放；`persistent` 适合后续轮次持续参与。暂停和强制接管不是操作系统级进程终止；操作者需要回到相应窗口引导停止，在实际停止后登记回执。不要通过删除认领文件或降低审查人数绕过等待。

### 独立初审、联合讨论与争议裁决

```mermaid
flowchart TD
    INPUT["相同设计版本或源码快照"] --> R1["Reviewer A 独立初审"]
    INPUT --> R2["Reviewer B 独立初审"]
    R1 --> GATE{"有效人数达标且纳入成员已提交？"}
    R2 --> GATE
    GATE -->|否| WAIT["等待剩余成员或解决依赖"]
    WAIT --> GATE
    GATE -->|是| SEAL["批次封口 · 保留独立原稿"]
    SEAL --> DISCUSS["共享意见、补充发现、联合讨论"]
    DISCUSS --> DISPUTE{"争议是否解决？"}
    DISPUTE -->|已解决| SETTLE["登记讨论完成"]
    DISPUTE -->|继续讨论| DISCUSS
    DISPUTE -->|达到上限或要求升级| USER["用户裁决 · 保留各方证据"]
    USER --> SETTLE
    SETTLE --> REPORT["Designer 处置查漏 / Reporter 汇总去重"]
```

初审期间不得直接阅读其他 Reviewer 的结论；只有达到最低有效结果数且所有纳入成员提交后才进入联合讨论。推荐审查人数为 3，各必需角色至少需要 1 份有效结果；实际以当前任务配置为准。取消或跳过不算有效结果。同根因问题合并时保留全部原始记录，意见冲突不能靠简单投票消除。

### 用户问题与阻塞

```mermaid
flowchart TD
    ASK["Agent 发现需用户决定的问题"] --> EXIST{"已有等价有效决定？"}
    EXIST -->|是| REUSE["引用共享决定"]
    EXIST -->|否| INT["登记 Interaction 和阻塞范围"]
    INT --> UI["在原生会话展示问题、方案与影响"]
    UI --> ANSWER{"有明确用户回答？"}
    ANSWER -->|否：超时、取消、沉默| WAIT["保持待答"]
    WAIT --> UI
    ANSWER -->|是| RECORD["任一参与会话登记用户原话及选项"]
    RECORD --> CHECK["核对决定与依赖"]
    CHECK --> NEXT["满足条件的执行继续"]
    REUSE --> NEXT
```

阻塞可仅影响一个执行或批次，其他独立工作可以继续。推荐选项、自动选择、沉默、工具空返回或泛称“继续”都不代表审批。不同会话的冲突回答需要重新确认，而非覆盖原决定。

### 需求变更、修复和交付

```mermaid
flowchart TD
    C["登记需求或设计变更"] --> S["列出受影响执行及停止请求"]
    S --> A{"实际停止回执齐全？"}
    A -->|否| W["引导相关会话停止"]
    W --> A
    A -->|是| D["保留已有工作 · Designer 修订"]
    D --> M{"实质变化？"}
    M -->|是| R["重新独立查漏与完善"]
    M -->|仅编辑修订| G["新版设计审批"]
    R --> G
    G -->|用户批准| I["按新版本重新取得执行资格"]
```

源码被外部修改、原快照失效时，先核对变化并按需在稳定新快照上补审。每轮修复以用户批准的主 Finding 为边界；新增问题或扩大范围需重新决定。Fixer 的完成声明不能替代独立复核。达到修复上限且问题未解决时保持阻塞，用户可明确调整配置或接受已披露的限制。完成与关闭不同：交付需要用户确认实际测试和剩余风险；关闭仅终止任务并保留历史。

## 其他 Skill 与项目规范

项目自己的规范、测试 Skill 或审查 Skill 仍可使用。Agent 需实际阅读对应说明，判断其与当前职责、阶段及 Tea Flow 协议是否兼容，登记绑定和使用。要求绕过审批、覆盖历史、代答或抢占职责的其他 Skill 应完整拒绝，而不是部分执行。平台安装、模型选择、账号和全局规范仍由操作者自行管理。

## 常见等待与异常

| 状态或现象 | 操作 |
| --- | --- |
| 审查人数不足 | 用 monitor 看哪个角色缺有效结果；由独立会话认领，等待全部纳入成员提交和讨论结束。 |
| 用户问题待答 | 查看具体 Interaction，在参与会话回答实际问题；不要让 Agent 自动代答。 |
| 会话结束或上下文压缩 | 回原会话使用 resume，核对 Task ID、participant ID 和当前资格。 |
| 负责人离线 | 先尝试恢复原会话，确需替换时使用 force-claim；等待真实停止回执。 |
| 设计或源码发生变化 | 使用 change 或 review 处理，重新核对版本、快照和批准范围。 |
| Task 已结束但同一需求需要补审 | 使用 reopen，明确目标及要恢复的持续认领，再追加审查。 |
| 文件异常或 CLI 报错 | 查看 monitor，保留 Task 数据；按[协议合同](protocol.md)的错误与恢复规则处理，不手工修改状态投影。 |

需要直接调试 CLI 时，见 [CLI 使用参考](usage.md)。需要人工验收真实平台行为时，见 [人工验收指南](local-validation.md)。
