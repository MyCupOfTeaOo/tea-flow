# Tea Flow

**基于共享文件的多 Agent 研发协作工作流。**

让 Codex、Google Antigravity（AGY）或其他支持 Agent Skills 的独立会话，在同一个业务工作区共同完成需求分析、设计、实施、独立审查、修复和交付。

Tea Flow 不是一个新的 Agent 平台，也不是一个自动启动子 Agent 的编排服务。你仍然使用原来的 Agent、模型、账号和原生会话；Tea Flow 提供通用 Skills、短生命周期 CLI 和可追溯的文件协议，协调各会话的工作。

[快速安装](#快速安装) · [快速开始](#快速开始) · [工作流模式](#工作流模式) · [Skills](#skills) · [完整用户指南](docs/skill-guide.md)

## 为什么使用 Tea Flow

多个 Agent 各自有独立上下文，直接让它们修改同一个项目，容易出现设计理解不一致、重复审查、写入冲突、用户反复回答问题以及无法追溯的决策。

Tea Flow 将这些协作问题显式化：

- **独立角色与并行审查**：设计、实施、查漏、设计审计和 Bug Review 分工；审查者先独立提交，再共享意见、讨论和去重。
- **文件即接口**：共享 Task 目录保存状态、版本、身份、消息、证据与用户决定，不依赖某个平台的跨会话通信 API。
- **用户控制权**：需要决定时先登记问题，再通过原生界面询问；设计、修复范围、交付等关键审批不能由 Agent 代答。
- **明确写入资格**：同一 Task 内只有获授权的 Implementer 或 Fixer 能写业务源码，设计变更、暂停和接管要求实际停止回执。
- **可恢复、可追溯**：上下文压缩、会话结束、补审、需求变更和接管不必丢弃历史。
- **平台与模型解耦**：可以使用同一平台、同一账号、同一模型的多个独立会话，也可组合不同平台或模型。无需额外模型 API Key 或常驻 Tea Flow 服务。

## 系统架构

```mermaid
flowchart TB
    subgraph HOST["Agent 平台：原生会话、模型、用户交互"]
        direction LR
        subgraph CODEX["Codex"]
            CS["Tea Flow Skills"]
        end
        subgraph AGY["Antigravity / AGY"]
            AS["Tea Flow Skills"]
        end
    end
    CS --> CLI
    AS --> CLI
    CLI["Tea Flow CLI<br/>短生命周期 · 文件操作 · 加锁 · 状态校验<br/>不调用模型，不管理 Agent 运行"]
    CLI <--> TASK
    subgraph TASK["共享 Task 目录 · .tea-flow/任务ID/"]
        direction TB
        subgraph ROW1[" "]
            direction LR
            STATE["结构化工作流状态"] --- CLAIM["参与者与职责认领"]
        end
        subgraph ROW2[" "]
            direction LR
            MSG["追加式交流记录"] --- INT["用户交互与阻塞"]
        end
        subgraph ROW3[" "]
            direction LR
            DESIGN["版本化设计文档"] --- REVIEW["独立审查与报告"]
        end
        subgraph ROW4[" "]
            direction LR
            DEC["争议与用户决策"] --- LOCK["执行历史与文件锁"]
        end
        ROW1 ~~~ ROW2 ~~~ ROW3 ~~~ ROW4
    end
```

图中的四组文件仅表示职责分类，不表示文件之间存在额外的调用关系。Skills 指导 Agent 如何工作，CLI 校验协议与执行资格，共享文件保存实际状态。Agent 的启动、推理、用户交互和恢复由原生平台及操作者负责。

## 完整研发工作流

```mermaid
flowchart TD
    OPEN["创建 Task"] --> REQ["需求分析与设计 · Designer"]
    REQ --> DR["独立设计查漏 · Design Reviewer × N"]
    DR --> DD["批次封口 · 联合讨论 · 争议处理"]
    DD --> REFINE["设计完善 · Designer"]
    REFINE --> MATERIAL{"实质性修改？"}
    MATERIAL -->|是| DR
    MATERIAL -->|否| APPROVE{"用户批准具体设计版本？"}
    APPROVE -->|修改设计| REFINE
    APPROVE -->|批准| IMPL["实施与测试 · Implementer"]
    IMPL --> SNAP["稳定源码快照"]
    SNAP --> DA["独立设计审计 · Design Auditor × N"]
    SNAP --> BR["独立缺陷审查 · Bug Reviewer × N"]
    DA --> DISCUSS["批次封口 · 联合讨论"]
    BR --> DISCUSS
    DISCUSS --> REPORT["汇总证据、去重、争议裁决 · Reporter"]
    REPORT --> GATE{"如何处置报告？"}
    GATE -->|设计缺陷需变更| CHANGE["登记变更 · 停止受影响执行"]
    CHANGE --> REQ
    GATE -->|批准修复范围| LIMIT{"仍有可用修复轮次？"}
    LIMIT -->|是| FIX["限范围修复与测试 · Fixer"]
    FIX --> SNAP
    LIMIT -->|否| WAIT["保持阻塞，等待用户决定"]
    WAIT -->|调整轮次或明确接受风险| GATE
    GATE -->|满足交付条件或明确接受限制| DELIVERY{"用户确认交付？"}
    DELIVERY -->|确认| DONE["Task Completed"]
    DELIVERY -->|拒绝并重新处置| REPORT
```

这是 full 模式的概念图，并非底层状态机的逐状态映射。每个审查角色可以有多个独立会话；审查人数不足、待答问题、争议未决和审批未完成都会使相应节点等待。默认修复轮次上限为 5，修复后必须重新审查与验证，而不是由修复者自行关闭问题。

## 快速安装

### 1. 环境准备

- Python 3.10+（含 venv 和 pip）、Git。
- Linux 或 WSL2：使用支持 `flock` 和原子文件替换的同一本地 Linux 文件系统，例如 WSL2 内的 ext4。
- 所有参与会话打开同一个真实项目绝对路径，并可调用同一版本的 `tea-flow` CLI。不要让各会话使用互相隔离的 Git worktree。
- Windows 上运行 Agent 桌面端时，实际命令执行环境仍须满足上述条件。Windows 原生或跨 Windows/WSL 混合写入未验证。

运行时仅依赖 Python 标准库。下面安装的是本仓库的 Python 包和 Skills，不要求安装特定的 Agent 平台。

### 2. 安装 Tea Flow CLI

在 Linux / WSL2 中执行一次。私有仓库需要已有 GitHub 访问权限；若已克隆仓库，直接进入现有源码目录即可。

```bash
git clone https://github.com/MyCupOfTeaOo/tea-flow.git
cd tea-flow

tea_env="$HOME/.local/share/tea-flow/venv"
python3 -m venv "$tea_env"
"$tea_env/bin/python" -m pip install .
mkdir -p "$HOME/.local/bin"
# 首次安装：如果同名路径已存在，先核对其来源，不要覆盖其他安装。
ln -s "$tea_env/bin/tea-flow" "$HOME/.local/bin/tea-flow"
export PATH="$HOME/.local/bin:$PATH"

tea-flow --help
tea-flow reference common
```

确保 `$HOME/.local/bin` 持久加入实际 Agent 执行环境的 PATH（例如 Linux shell 启动配置）。桌面端/远程执行环境可能不继承当前终端的 PATH，须从实际 Agent 会话验证。CLI 安装在持久虚拟环境中，不需要每次进入虚拟环境。

### 3. 安装 Skills

Tea Flow 提供 13 个独立的标准 `SKILL.md` 目录。推荐项目级安装：Codex 与 AGY 可共享同一份 `.agents/skills/`，无需安装两套。

进入实际业务项目根目录（不是 Tea Flow 源码目录），执行：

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

如果希望所有业务项目都可使用，则改用对应平台的全局 Skill 根目录（替换上面脚本的 `skill_root`）：

| 平台 | 项目级目录 | 全局目录 | 显式调用 |
| --- | --- | --- | --- |
| Codex | `.agents/skills/` | `$HOME/.agents/skills/` | CLI/IDE 使用 `$tea-flow-open` 或 Skill 选择器 |
| Antigravity App / CLI | `.agents/skills/` | `$HOME/.gemini/config/skills/` | `/tea-flow-open` |
| 其他 Agent Skills 平台 | 平台原生目录 | 平台原生目录 | 平台原生方式或自然语言点名 |

目录以 Agent 实际发现 Skills 的环境为准。项目级安装与全局安装选其一，避免同名入口重复；若平台的用户目录与命令运行环境不同，需分别核对加载位置和 CLI 可执行性。官方路径参考：[Codex Skills](https://learn.chatgpt.com/docs/build-skills)、[Antigravity Skills](https://antigravity.google/docs/skills)。

### 4. 验证安装

在实际业务目录打开 Agent，新建或刷新会话。要求 Agent 确认发现 `tea-flow-open`、`tea-flow-claim`、`tea-flow-monitor`，并运行：

```bash
pwd -P
command -v tea-flow
tea-flow --help
tea-flow reference common
tea-flow reference roles
tea-flow reference protocol
tea-flow list
```

Codex CLI 可通过 `/skills` 检查；AGY CLI 可使用 `/skills`，新增后可通过 `/skills reload` 刷新。所有参与者应得到相同的项目路径、CLI 版本和协议资源。

[更新、卸载、安装排查及局部模式教程](docs/skill-guide.md)。

## 快速开始

通常只需要用户点名 Skill，**不需要手动执行 open、join、claim、next 等底层 CLI 命令**。以下以一个库存汇总需求为例。

### 1. 创建任务

打开业务项目的第一个 Agent 会话，使用 `tea-flow-open`：

> 使用 tea-flow-open 创建一个 full 模式任务。需求：按品类汇总库存，保留合计为零的品类。你负责 Designer；设计查漏需要 2 人，设计审计和 Bug Review 各 1 人，最多修复 5 轮。

Agent 将创建 Task、登记参与者、认领 Designer 并开始需求分析与设计。记下真实 Task ID。

### 2. 其他会话加入并认领

在**同一个业务目录**新建独立会话，明确加入上一步的 Task ID。下面是一个覆盖全部七种职责、避免自审的角色分配示例；并非必须同时打开八个窗口。

| 会话 | 调用示例 |
| --- | --- |
| A | `tea-flow-open`：负责 Designer（上一步）。 |
| B | `tea-flow-claim`：加入该 Task，认领 design-reviewer，持续参与。 |
| C | `tea-flow-claim`：加入该 Task，认领 design-reviewer，持续参与。 |
| D | `tea-flow-claim`：加入该 Task，认领 implementer，待设计批准后实施。 |
| E | `tea-flow-claim`：加入该 Task，认领 design-auditor，持续参与。 |
| F | `tea-flow-claim`：加入该 Task，认领 bug-reviewer，持续参与。 |
| G | `tea-flow-claim`：加入该 Task，认领 reporter，持续参与。 |
| H | `tea-flow-claim`：加入该 Task，认领 fixer，待批准修复范围后执行。 |

例如，给会话 B 的完整消息：

> 使用 tea-flow-claim，加入 Task（填写实际 Task ID），认领 design-reviewer，scope=persistent。按 Tea Flow 的规则独立审查设计。

各会话可提前认领，未到执行阶段时等待。`persistent` 表示持续参与后续相关阶段，`once` 表示完成一次工作及其必要讨论后释放。可以在同一平台和模型中完成全部分工。

### 3. 审批、处理问题并查看进度

在任意会话使用：

> 使用 tea-flow-monitor 查看该 Task 当前阶段、有效审查人数、缺少的职责、待答问题和修复轮数。

Monitor 不需要认领职责，不会推进状态。参与者遇到需要用户决定的问题会先登记 Interaction 再提问；可在任意已参与会话通过 `tea-flow-answer` 登记明确回答。批准设计时核对版本与哈希，批准修复时核对报告及主 Finding ID，最终核对实际测试与剩余风险后确认交付。

若某个 Agent 因平台结束 Turn 而停止等待，回到原会话：

> 使用 tea-flow-resume 恢复原 Task 和参与者身份，按当前状态继续已认领的职责。

Tea Flow 不负责自动启动、唤醒或杀死其他 Agent 会话。任务推进依赖必要参与者实际执行及用户明确决定。

## 工作流模式

同一需求不必从头执行全部阶段，可根据当前工作选择入口。

| 模式 | 适用场景 | 覆盖范围 |
| --- | --- | --- |
| `full` | 新需求、较复杂重构 | 需求 → 设计 → 查漏 → 审批 → 实施 → 审查 → 按需修复 → 交付 |
| `design` | 只需要一份可实施设计 | 需求 → 设计 → 查漏 → 审批 → 设计交付 |
| `implement` | 已有设计，需要实施 | 导入设计 → 确认路径（推荐查漏）→ 审批 → 实施 → 审查 → 按需修复 → 交付 |
| `review` | 已有实现，需要设计与代码审查 | 确认范围与设计约束 → 设计审计、Bug Review → 报告；按批准范围修复 |
| `bug-review` | 仅关注现有代码缺陷 | 确认范围 → Bug Review → 报告；可按需补充审查 |

局部审查不自动获得源码写入资格。修复仍需要有效设计审批和具体范围批准。已有 Task 的补审、变更和修复应沿用原 Task，不必新建重复任务。

## Agent 角色

| 职责（role） | 工作 |
| --- | --- |
| `designer`（Designer） | 调研需求、产出设计、处置设计查漏并提交审批。 |
| `design-reviewer`（Design Reviewer） | 独立检查设计的遗漏、边界、契约、可实施性和验收条件。 |
| `implementer`（Implementer） | 按已批准版本实施及测试，提交变更证据。 |
| `design-auditor`（Design Auditor） | 核对代码与设计一致性、工程合理性及过度设计。 |
| `bug-reviewer`（Bug Reviewer） | 独立检查代码运行路径、异常、边界、并发、回归与风险。 |
| `reporter`（Reporter） | 整理原始证据，合并同根因问题，记录争议并提交报告。 |
| `fixer`（Fixer） | 仅修复批准的主 Finding，提交测试证据并等待独立复核。 |

Designer、Implementer、Reporter、Fixer 为独占职责；三类 Reviewer/Auditor 支持多人并行。同一会话可以按授权认领多个职责，但要遵守独立性规则，自审风险需要二次确认。

## Skills

| Skill | 用法 |
| --- | --- |
| [`tea-flow-open`](skills/tea-flow-open/SKILL.md) | 创建新 Task 并进入指定职责。 |
| [`tea-flow-claim`](skills/tea-flow-claim/SKILL.md) | 加入或恢复 Task，认领职责及批次。 |
| [`tea-flow-monitor`](skills/tea-flow-monitor/SKILL.md) | 只读查看任务、进度、阻塞与停止对象。 |
| [`tea-flow-answer`](skills/tea-flow-answer/SKILL.md) | 登记明确的用户回答、审批或争议裁决。 |
| [`tea-flow-change`](skills/tea-flow-change/SKILL.md) | 登记需求或设计变更，停止受影响执行并重新评估。 |
| [`tea-flow-review`](skills/tea-flow-review/SKILL.md) | 追加设计查漏、设计审计或 Bug Review。 |
| [`tea-flow-pause`](skills/tea-flow-pause/SKILL.md) | 暂停 Task 或参与者，保留历史和认领。 |
| [`tea-flow-resume`](skills/tea-flow-resume/SKILL.md) | 恢复原会话或已暂停 Task。 |
| [`tea-flow-release`](skills/tea-flow-release/SKILL.md) | 释放自己的职责或退出任务。 |
| [`tea-flow-force-claim`](skills/tea-flow-force-claim/SKILL.md) | 经用户确认接管指定职责。 |
| [`tea-flow-skip`](skills/tea-flow-skip/SKILL.md) | 经用户确认跳过执行或取消未完成审查。 |
| [`tea-flow-close`](skills/tea-flow-close/SKILL.md) | 停止并关闭 Task，保留历史；不等同于验收通过。 |
| [`tea-flow-reopen`](skills/tea-flow-reopen/SKILL.md) | 重开同一需求的已完成或已关闭 Task。 |

[每个 Skill 的调用示例及进阶流程](docs/skill-guide.md)。

## Task 目录与协作协议

Task 状态持久化在业务项目下的 `.tea-flow/<task-id>/`。以下为关键目录的简化视图，文件会随工作推进生成。

```text
.tea-flow/<task-id>/
├── events.jsonl                 # 权威事件日志（可重放）
├── task.json / state.json       # 任务与当前状态投影
├── participants.json            # 参与者身份
├── claims.json / executions.json# 职责认领与执行
├── requirements/                # 初始需求与版本化需求
├── design/                      # 设计版本、工作稿、查漏记录
├── implementation/              # 实施结果与测试证据
├── review/                      # 各轮独立审查
├── fixes/                       # 修复结果及测试证据
├── communication/messages.md    # 追加式消息
├── interactions/                # 用户交互与阻塞
├── conflicts/ / changes/        # 争议与需求变更
├── decisions/decisions.jsonl    # 用户决定
├── snapshots/                   # 不可变源码清单
└── locks/task.lock              # 短期事务锁
```

文件是协作接口，不代表可以直接编辑所有状态文件。应通过 Skills 和 CLI 变更协议状态；仅指定的需求/设计工作稿支持外部编辑并需登记变更。Task 锁保护协作事务，写入许可依赖参与者遵守协议，无法拦截不遵守协议的编辑器或另一 Task 的直接源码写入。

按项目的数据治理要求决定是否忽略 `.tea-flow/`；其中可能包含业务需求、代码证据和内部决策。不要把不应公开的 Task 数据提交到远端。Tea Flow 不自动提交、推送或部署业务源码。

## 兼容性与验证状态

当前实现：Tea Flow 1.0.2，文件协议 1。

| 环境 | 状态 |
| --- | --- |
| Linux / WSL2 本地文件系统 | 多进程自动化验证；仓库记录 96 项测试通过。 |
| Codex CLI 多独立会话 | 1.0.0 曾在 WSL2 使用 9 个真实原生会话覆盖七种职责；审批使用隔离测试夹具或保持待答，1.0.2 修复已自动化回归，真实会话尚待复验。 |
| Antigravity（AGY）及其他平台 | 使用通用 Agent Skills 的设计兼容；真实原生交互尚未验收。 |
| Windows 原生、Windows/WSL 混合写入、网络文件系统 | 未验证。 |
| 跨机器分布式同步、自动管理 Agent 生命周期 | 不在当前实现范围。 |

详见[实施状态与限制](docs/implementation-status.md)和[真实会话验收记录](docs/live-validation-results.md)。真实会话遵守规则、独立初审及真人审批仍需要实际平台和使用者配合，CLI 不保证模型输出的正确性。

## 开发、测试与文档

开发者可在独立虚拟环境中执行：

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
