# Tea Flow

**基于共享文件的多 Agent 研发协作协议。**

在同一个项目里，让独立的 Agent 会话分头设计、实施和交叉审查。你可以沿用 Codex、Google Antigravity（AGY）或其他支持 Agent Skills 的平台，使用同一模型的多个会话，也可以混用不同平台和模型。

[看演示](#项目看板) · [选择工作流](#工作流模式) · [快速安装](#快速安装) · [快速开始](#快速开始) · [角色分工](#agent-角色) · [多视角审查](#多视角审查) · [Skills](#skills) · [用户指南](docs/skill-guide.md) · [TODO List](#todo-list)

## 为什么使用 Tea Flow

- **你批准设计版本后，实施者才能开工。** 设计者组织独立查漏，定稿时判断能否按路径拆分给多个会话并行实施。
- **审查者先独立提交，再共同讨论。** 参与者基于同一版设计或源码快照核对证据，保留异议，争议由你裁决。修复后仍需独立复核。
- **同一需求的记录保存在同一个任务（Task）里。** 即使会话中断或换人接手，也能查到谁在等答复、哪版设计获批、哪些问题已经复核。

**Tea Flow 约束协作流程，Agent 自主选择工作方法。** CLI 校验角色、阶段、版本和授权。Agent 判断风险、选择审查视角，按需组合兼容的设计、测试或审查 Skill。会话的启动、唤醒和调度交给操作者或外部平台。Tea Flow 无需额外的模型 API Key 或常驻服务。

## 项目看板

[下载单文件离线演示](demo/index.html)后用浏览器打开，或直接[浏览截图](demo/README.md)。想在本地试用，可在仓库根目录运行 `python3 demo`，已安装 CLI 时运行 `tea-flow web --demo`。演示使用 9 个示例任务，不读取业务项目，也不调用模型。

[![Tea Flow 工作台展示并行分工、执行详情和协作事件，点击查看演示](docs/assets/demo/graph.png)](demo/README.md)

在业务项目根目录运行 `tea-flow web`，打开终端打印的地址。默认从 `http://127.0.0.1:3000/` 开始，端口被占用时自动顺延。按 Ctrl+C 停止看板不影响协作。

用 **Graph** 看当前进度，沿 **Timeline** 和 **Agent** 找到负责会话，在 **Questions** 查看阻塞，沿 **Findings** 和 **Artifacts** 追溯报告及复核证据。看板只读，答复和审批仍在参与会话中登记。[看板使用说明](docs/usage.md#本机只读看板)

## 工作流模式

新需求用 `tea-flow-open` 选择入口。同一需求的变更、补审和修复沿用原 Task。

| 你的起点 | 模式 | 工作范围 |
| --- | --- | --- |
| 从需求开始 | `full`（默认） | 设计、查漏、审批、实施、审查、按需修复与复审、交付 |
| 只需要一份设计 | `design` | 设计、查漏、审批与设计交付 |
| 已有设计 | `implement` | 导入设计、确认范围、建议先查漏，审批后实施并审查 |
| 已有代码和设计约束 | `review` | 设计审计与 Bug Review，汇总报告 |
| 只查代码缺陷 | `bug-review` | Bug Review 与报告，可追加审查 |

审查本身不授予写入资格。需要修复时，仍须有有效的设计审批和明确获批的修复范围。[各模式调用示例](docs/skill-guide.md#选择入口)

## 快速安装

准备 Linux 或 WSL2、Python 3.10+（含 venv 和 pip）和 Git。运行时仅依赖 Python 标准库。项目须位于支持 `flock` 和原子替换的本地 Linux 文件系统，例如 WSL2 内的 ext4。

所有参与会话使用**同一业务项目绝对路径**和相同版本的 CLI、Skills。不要把同一 Task 的会话分散到互相隔离的 Git worktree。

<details>
<summary><strong>展开首次安装步骤</strong>（CLI 和项目级 Skills）</summary>

### 1. 安装 CLI

在 Tea Flow 源码目录安装。已有本地副本时，跳过克隆并进入已有目录。若 `$HOME/.local/bin/tea-flow` 已存在，先核对来源，避免覆盖其他安装。

```bash
git clone https://github.com/MyCupOfTeaOo/tea-flow.git
cd tea-flow

tea_env="$HOME/.local/share/tea-flow/venv"
python3 -m venv "$tea_env"
"$tea_env/bin/python" -m pip install .
mkdir -p "$HOME/.local/bin"
ln -s "$tea_env/bin/tea-flow" "$HOME/.local/bin/tea-flow"
export PATH="$HOME/.local/bin:$PATH"

tea-flow --help
tea-flow reference common
```

将 `$HOME/.local/bin` 持久加入 Agent 实际执行命令的环境变量 `PATH`。桌面端和远程环境可能不继承当前终端的设置。

### 2. 安装 Skills

**切换到要协作的业务项目根目录**，再执行以下命令。Codex 和 AGY 可共享同一份 `.agents/skills/`。脚本遇到同名目录会停止。

```bash
(
    set -eu
    tea_env="$HOME/.local/share/tea-flow/venv"
    skill_root="$(pwd -P)/.agents/skills"
    mkdir -p "$skill_root"
    for skill in "$tea_env"/share/tea-flow/skills/tea-flow-*; do
        name=$(basename "$skill")
        test -f "$skill/SKILL.md"
        if [ -e "$skill_root/$name" ] || [ -L "$skill_root/$name" ]; then
            printf 'Skill 已存在，请先核对：%s\n' "$skill_root/$name" >&2
            exit 1
        fi
    done
    cp -R "$tea_env"/share/tea-flow/skills/tea-flow-* "$skill_root/"
)
```

### 3. 验证安装

刷新平台的 Skill 列表或新建会话，确认可以找到 `tea-flow-open`、`tea-flow-claim` 和 `tea-flow-monitor`。在各会话执行以下命令，核对项目路径、CLI 和协议资源。

```bash
pwd -P
command -v tea-flow
tea-flow --help
tea-flow reference common
tea-flow reference roles
tea-flow reference protocol
tea-flow list
```

</details>

[平台目录与全局安装](docs/skill-guide.md#平台目录与全局安装) · [更新](docs/skill-guide.md#更新) · [卸载](docs/skill-guide.md#卸载) · [安装排查](docs/skill-guide.md#安装排查)

## 快速开始

下面用“按品类汇总库存，保留合计为零的品类”演示 `full` 模式。日常操作只需在原生会话中点名 Skill，Agent 负责调用 CLI。

### 1. 创建任务

在业务项目的第一个会话发送以下指令，记下返回的 Task ID。

> 使用 tea-flow-open 创建 full 任务。按品类汇总库存，保留合计为零的品类。你负责 designer，先核对需求，再提交设计并主持查漏讨论。

### 2. 邀请其他会话独立查漏

在同一业务目录打开两个独立会话，把下列指令分别发给它们。将 `<Task ID>` 替换为上一步的实际编号。

> 使用 tea-flow-claim 加入 `<Task ID>`，认领 design-reviewer，scope=persistent。独立检查候选设计，提交后等本轮初审结束再讨论。

`persistent` 适合跨轮参与。只参加一轮可用 `once`，仍需完成本轮澄清和讨论。

### 3. 查看进度，按阶段补齐角色

在任意会话查看进度，无需认领职责。

> 使用 tea-flow-monitor 查看 `<Task ID>` 的当前阶段、缺少的角色、待答问题和阻塞原因。

设计定稿后，核对设计版本、哈希和路径分工。确认无误并批准后，在实施会话发送以下指令。

> 使用 tea-flow-claim 加入 `<Task ID>`，认领 implementer。开工前核对批准的路径，按分工实施并提交测试证据。

如需[多人实施](docs/skill-guide.md#由-designer-决定实施人数)，可用 `assignment=2` 认领第 2 份分工。再按下方[角色表](#agent-角色)，请其他会话分别认领 `design-auditor`、`bug-reviewer` 和 `reporter`。

### 4. 回答问题并确认交付

参与者先登记问题，再向你提问。可在任一参与会话用 `tea-flow-answer` 登记明确答复。批准修复时核对报告和主问题（Finding）ID，确认交付前核对实际测试、复核结果和剩余风险。原会话中断时，回到该会话用 `tea-flow-resume` 恢复身份和职责。

## 完整研发工作流

<details open>
<summary>查看从需求到交付的完整流程图</summary>

![设计查漏、审批、按路径实施、独立审查、修复与复审](docs/assets/full-workflow.svg)

</details>

### Agent 角色

| 认领职责 `role` | 会话安排 | 负责的工作 |
| --- | --- | --- |
| `designer` | 1 个 | 分析需求、提交设计、主持查漏讨论，定稿时决定实施人数和路径分工 |
| `design-reviewer` | 至少 2 个独立会话 | 对同一候选设计查漏，检查业务边界、可实施性和验收条件 |
| `implementer` | 每份分工 1 个 | 按批准的设计和路径实施，提交测试证据并停止写入 |
| `design-auditor` | 至少 1 个独立会话 | 核对代码与批准设计的一致性及工程合理性 |
| `bug-reviewer` | 另用至少 1 个独立会话 | 检查运行路径、异常、并发和回归风险 |
| `reporter` | 1 个 | 主持代码审查和复审讨论，合并重复发现、保留异议、汇总报告和修复分工 |
| `fixer` | 优先复用对应实施会话 | 获批后认领修复，提交证据，等待独立复核 |

能拆出互不重叠的路径时可并行实施。所有分工都已提交并停止写入后，审查者基于同一份快照审查。跨分工问题由各自的实施者分别修复，统一复审。默认最多修复 5 轮。

完整代码审查和复审各需至少 2 名不同的独立审查者。主持人另计，自审和独立性不明的结果不计入下限。达到人数后，仍需等所有纳入的有效成员提交，再讨论和记录结论。

<details open>
<summary>查看各阶段的角色分工与会话复用图</summary>

![实心标记表示首次参与，空心标记表示可以复用原会话](docs/assets/agent-participation.svg)

</details>

### 多视角审查

**独立会话也可能漏掉同一个问题。** Designer 根据任务风险决定是否建议不同的审查视角，需要时在设计正文中写明关注点和原因。

以库存汇总为例，一位审查者可以核对“已有品类的余额为零”和“没有任何库存记录”在输出上有何区别。另一位可以用同一品类的 `+5` 和 `-5` 两条记录验证，检查汇总逻辑是否误删了该品类。

审查者自主选择方法，也可以质疑设计假设、报告建议之外的风险。建议视角不改变认领和人数要求，CLI 不判断风险是否已被充分覆盖。[审查示例](docs/skill-guide.md#按风险选择审查视角) · [角色参考](references/roles.md)

## Skills

| 操作 | 入口 |
| --- | --- |
| 新建任务、加入并认领、查看进度 | [`tea-flow-open`](skills/tea-flow-open/SKILL.md)、[`tea-flow-claim`](skills/tea-flow-claim/SKILL.md)、[`tea-flow-monitor`](skills/tea-flow-monitor/SKILL.md) |
| 回答问题与审批、登记变更、追加审查 | [`tea-flow-answer`](skills/tea-flow-answer/SKILL.md)、[`tea-flow-change`](skills/tea-flow-change/SKILL.md)、[`tea-flow-review`](skills/tea-flow-review/SKILL.md) |
| 暂停、恢复、释放职责 | [`tea-flow-pause`](skills/tea-flow-pause/SKILL.md)、[`tea-flow-resume`](skills/tea-flow-resume/SKILL.md)、[`tea-flow-release`](skills/tea-flow-release/SKILL.md) |
| 申请接管、跳过指定执行 | [`tea-flow-force-claim`](skills/tea-flow-force-claim/SKILL.md)、[`tea-flow-skip`](skills/tea-flow-skip/SKILL.md) |
| 关闭、重开同一需求 | [`tea-flow-close`](skills/tea-flow-close/SKILL.md)、[`tea-flow-reopen`](skills/tea-flow-reopen/SKILL.md) |

[13 个 Skills 的调用示例](docs/skill-guide.md#13-个-skills-的操作示例) · [使用其他 Skill 与项目规范](docs/skill-guide.md#其他-skill-与项目规范)

## 系统架构

每个会话通过通用 Skills 调用本地 CLI，共享文件保存状态和证据。[外部平台可以读取 CLI 的 JSON 输出](docs/usage.md#外部平台读取协作状态)，用平台自己的调度能力安排会话。所有参与者遵守同一套认领和审批规则。

<details>
<summary>查看会话、Skills、CLI 与共享文件的关系</summary>

![Tea Flow 系统架构](docs/assets/architecture.svg)

</details>

### Task 目录与协作协议

每个任务保存在业务项目的 `.tea-flow/<task-id>/`。CLI 可根据 `events.jsonl` 重建状态。通过 Skills 或 CLI 变更状态。Task 目录中只有需求和设计工作稿支持外部编辑，改动后需登记变更。[文件清单与恢复规则](docs/protocol.md#事务与恢复)

- **Task 锁只保护本任务的协作事务。** 路径许可无法拦截编辑器或其他 Task 写入。共享源码的多个 Task 需协调写入时段。[源码快照](docs/protocol.md#源码快照)可检测内容差异，无法还原历史源码。
- **参与者需如实登记身份、独立性和用户原话。** 任务目录可能包含业务资料和内部决定，请按项目要求管理访问与版本控制。Tea Flow 不自动提交、推送或部署源码。

## 兼容性与验证状态

新任务使用文件协议 4。CLI 可读取协议 1–3 的任务，已有批次保留原规则，新建审查批次时升级。请先统一更新所有会话的 CLI 和 Skills。

| 环境 | 验证情况 |
| --- | --- |
| Linux / WSL2 本地文件系统 | [本地多进程测试](tests/integration/test_parallel_implementation.py)覆盖并行认领、分工写入和统一审查。 |
| Codex CLI | 1.0.0 在 WSL2 使用 9 个真实会话覆盖七种职责，审批使用隔离夹具或保持待答。1.0.2 的修复已做自动化回归，协议 4 仍待真实会话复验。 |
| AGY 及其他平台 | 按通用 Agent Skills 设计，原生交互待验收。 |
| Windows 原生、Windows/WSL 混合写入、网络文件系统 | 未验证。跨机器同步不在当前范围内。 |

## TODO List

### 协议与集成

- [ ] **修复跨 Task 的会话重复绑定**，为并发创建、加入和分步补录身份补齐回归测试，确保同一原生会话只绑定一个独立需求。[已复现场景与规避方法](docs/implementation-status.md#跨-task-会话重复绑定)
- [ ] **验证审查输入的版本关联**，补测清单采集期间的外部编辑、内容相同但 Git HEAD 变化等场景，明确哪些变化需要补审。
- [ ] **验证外部平台接入的兼容性**，针对旧任务升级、查询阻塞和操作重试，检查 CLI 的 JSON 字段、错误码和事件引用能否被已有调用方正确解析。
- [ ] **测量大项目的性能**，在大型工作树、多任务和长事件历史下记录清单扫描、事件重放、查询延迟和锁竞争，再决定优化方向。

### 审查效果与验收

- [ ] **评估多视角审查的效果**，对照独立初稿、讨论和复核证据，检查各自发现的问题、共同遗漏和改变判断的依据。[观察方法](docs/local-validation.md#多视角审查观察)
- [ ] **补齐真实业务与平台验收**，仅在用户主动明确要求时，按指定范围复验协议 4 的多人实施、跨分工修复和真人审批，补充 AGY 原生交互及复杂业务中组合外部 Skill 的案例。[验收指南](docs/local-validation.md)

## 开发、测试与文档

默认使用本地自动化测试，多进程协作用模拟参与者验证。**只有用户主动、明确要求时，才执行可能消耗模型额度的[真实 Agent 验收](docs/local-validation.md)。** 常规测试和完整回归均不包含真实 Agent 调用。

在独立虚拟环境中运行本地测试。

```bash
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -e '.[test]'
python -m pytest tests/unit tests/integration
```

| 文档 | 内容 |
| --- | --- |
| [Skill 用户指南](docs/skill-guide.md) | 安装维护、局部模式、全部 Skills 示例、常见协作流程与排查。 |
| [CLI 使用参考](docs/usage.md) | 底层命令、参数、阶段推进与 CLI 试运行。 |
| [协议合同](docs/protocol.md) | 文件所有权、状态、事务、幂等与恢复。 |
| [正式实施规格](docs/tea-flow-implementation-spec.md) | 完整设计与验收场景。 |
| [实施状态](docs/implementation-status.md) | 实现范围、自动化测试、已知限制。 |
| [人工验收指南](docs/local-validation.md) | 真实会话测试剧本。 |
| [真实会话验收记录](docs/live-validation-results.md) | Codex CLI 实测证据、问题及复测结果。 |

## 许可证

Tea Flow 采用 MIT 许可证。完整条款见仓库根目录的 `LICENSE`，或安装包中的 `tea_flow-*.dist-info/licenses/LICENSE`。
