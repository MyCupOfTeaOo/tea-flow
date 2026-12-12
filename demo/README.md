# Tea Flow 看板演示

**直接体验**　下载 [index.html](index.html)，用浏览器打开即可查看离线演示。六个任务视图、四个项目页面和全部示例数据都在同一个文件中。离线版可搜索、筛选、切换主题和阅读报告，数据固定在导出时刻，不访问本机服务。

**启动本地服务**　在 Linux 或 WSL2 中准备 Python 3.10+ 和 Git。克隆仓库后，从仓库根目录运行以下命令，无需安装 Python 依赖。

```bash
python3 demo
```

已经安装 Tea Flow 的用户可在任意目录运行 `tea-flow web --demo`。打开终端打印的本机地址，默认从 [3000 端口](http://127.0.0.1:3000/) 开始，遇到占用自动顺延。可以用 `--port 3100` 指定起始端口。按 Ctrl+C 停止并清理临时目录。

演示使用虚构的参与者、会话、问答和测试结果。每次启动都会在独立临时目录创建 9 个关于 Tea Flow 自身的任务，不读取当前项目的任务或源码，不启动 Agent，也不调用模型。示例停留在不同的协作阶段，便于反复查看。

## Agent 工作台

首页默认打开「按会话筛选执行记录」的 Graph。点击任务名切换任务，点击「任务概况」查看阶段进入和启动执行次数、工作范围、验证限制、分工和审查批次。点击任意截图可打开原图。

[![Graph 展示并行实施、执行检查器和实时事件流](../docs/assets/demo/graph.png)](../docs/assets/demo/graph.png)

### 建议体验路径

1. **从阻塞追到原问题**　在「按会话筛选执行记录」中选择「执行列表筛选」节点，切换到 Timeline 和 Agent 核对同一次执行及负责会话。点击「待确认」标记打开 Questions，再从问题定位回关联执行。观察「查询与会话关联」仍在执行。
2. **核对认领与分工**　切到「流程图展示提前认领」，在 Graph 选择「全流程」。打开「提前认领」，选择报告人，检查审查讨论和汇总报告两个节点。此时任务仍在设计审批，认领没有增加执行次数。
3. **复查修复证据**　打开「看板端口自动递增」，在 Graph 选择「按次展开」，核对首审、修复和复审。进入 Findings，点击「端口上限被占用时越界」，从关联入口打开修复结果、测试记录和复核证据。在 Agent 搜索 `demo-ports-core`，可核对同一参与者的实施与修复职责。
4. **阅读历版报告**　从项目级「报告中心」打开 `R-000002`。在 Artifacts 的文档目录切换版本，尝试原文、复制和专注阅读。按 Esc 退出专注阅读。回到工作台后，底栏仍可筛选实时事件流或执行日志。

看板只读。审批、答复和职责登记仍由原会话处理。时间、状态和身份的口径见[本机只读看板](../docs/usage.md#本机只读看板)。

## 任务视图与活动面板

| Graph · 浅色主题与待确认分工 | 阶段进入记录与分工 |
| --- | --- |
| [![Graph · 浅色主题与待确认分工](../docs/assets/demo/light.png)](../docs/assets/demo/light.png) | [![阶段进入记录与分工](../docs/assets/demo/stage.png)](../docs/assets/demo/stage.png) |

| Timeline · 并行执行和等待 | Timeline · 执行列表与详情 |
| --- | --- |
| [![Timeline · 并行执行和等待](../docs/assets/demo/timeline.png)](../docs/assets/demo/timeline.png) | [![Timeline · 执行列表与详情](../docs/assets/demo/execution.png)](../docs/assets/demo/execution.png) |

| Agent · 同一会话的两份职责 | 活动面板 · 协作事件详情 |
| --- | --- |
| [![Agent · 同一会话的两份职责](../docs/assets/demo/agents.png)](../docs/assets/demo/agents.png) | [![活动面板 · 协作事件详情](../docs/assets/demo/activity.png)](../docs/assets/demo/activity.png) |

| Questions · 待确认与审批记录 | Findings · 审查发现与证据入口 |
| --- | --- |
| [![Questions · 待确认与审批记录](../docs/assets/demo/questions.png)](../docs/assets/demo/questions.png) | [![Findings · 审查发现与证据入口](../docs/assets/demo/findings.png)](../docs/assets/demo/findings.png) |

## Artifacts 文档阅读

| 汇总报告与文档目录 | Markdown 原文 |
| --- | --- |
| [![汇总报告与文档目录](../docs/assets/demo/report.png)](../docs/assets/demo/report.png) | [![Markdown 原文](../docs/assets/demo/source.png)](../docs/assets/demo/source.png) |

| 历史设计版本 | 专注阅读 |
| --- | --- |
| [![历史设计版本](../docs/assets/demo/design.png)](../docs/assets/demo/design.png) | [![专注阅读](../docs/assets/demo/reading.png)](../docs/assets/demo/reading.png) |

| 修复结果与测试记录 | 独立复核证据 |
| --- | --- |
| [![修复结果与测试记录](../docs/assets/demo/evidence.png)](../docs/assets/demo/evidence.png) | [![独立复核证据](../docs/assets/demo/verification.png)](../docs/assets/demo/verification.png) |

## 项目导航

| 项目总览 · 浅色 | 项目总览 · 深色 |
| --- | --- |
| [![项目总览 · 浅色](../docs/assets/demo/overview.png)](../docs/assets/demo/overview.png) | [![项目总览 · 深色](../docs/assets/demo/dark.png)](../docs/assets/demo/dark.png) |

| 跨任务执行情况 | 跨任务待确认 |
| --- | --- |
| [![跨任务执行情况](../docs/assets/demo/executions.png)](../docs/assets/demo/executions.png) | [![跨任务待确认](../docs/assets/demo/pending.png)](../docs/assets/demo/pending.png) |

[查看报告中心完整截图](../docs/assets/demo/reports.png)

## Graph 全流程与按次展开

| 设计审批中，后续角色已认领 | 无人认领，等待实施者 |
| --- | --- |
| [![设计审批中，后续角色已认领](../docs/assets/demo/claims.png)](../docs/assets/demo/claims.png) | [![无人认领，等待实施者](../docs/assets/demo/vacancy.png)](../docs/assets/demo/vacancy.png) |

| 局部分工受阻，其他分工继续 | 缺陷审查等待定向澄清 |
| --- | --- |
| [![局部分工受阻，其他分工继续](../docs/assets/demo/parallel.png)](../docs/assets/demo/parallel.png) | [![缺陷审查等待定向澄清](../docs/assets/demo/dependency.png)](../docs/assets/demo/dependency.png) |

| 独立审查收集中，初稿暂不可见 | 设计查漏进入联合讨论 |
| --- | --- |
| [![独立审查收集中，初稿暂不可见](../docs/assets/demo/collect.png)](../docs/assets/demo/collect.png) | [![设计查漏进入联合讨论](../docs/assets/demo/discussion.png)](../docs/assets/demo/discussion.png) |

| 修复与复审路径 | 按次展开，查看第二次代码审查 |
| --- | --- |
| [![修复与复审路径](../docs/assets/demo/repair.png)](../docs/assets/demo/repair.png) | [![按次展开，查看第二次代码审查](../docs/assets/demo/trace.png)](../docs/assets/demo/trace.png) |

| 同阶段失败后重试 | 仅设计模式，已确认交付 |
| --- | --- |
| [![同阶段失败后重试](../docs/assets/demo/retry.png)](../docs/assets/demo/retry.png) | [![仅设计模式，已确认交付](../docs/assets/demo/complete.png)](../docs/assets/demo/complete.png) |

## 手机布局

| Graph · 缩放与平移 | 认领详情抽屉 |
| --- | --- |
| [![Graph · 缩放与平移](../docs/assets/demo/mobile.png)](../docs/assets/demo/mobile.png) | [![认领详情抽屉](../docs/assets/demo/mobile-flow.png)](../docs/assets/demo/mobile-flow.png) |

| 问题和审批记录 | 专注阅读报告 |
| --- | --- |
| [![问题和审批记录](../docs/assets/demo/mobile-questions.png)](../docs/assets/demo/mobile-questions.png) | [![专注阅读报告](../docs/assets/demo/mobile-reader.png)](../docs/assets/demo/mobile-reader.png) |

## 更新演示与截图

示例输入集中在 `src/tea_flow/demo.py`，通过 CLI 同一套命令处理逻辑生成协议记录。只修改固定的示例输入，不复制真实项目的任务、消息、会话或报告。

在仓库根目录运行 `python3 demo/export.py` 重新导出单文件。脚本只读取新生成的临时演示项目，按看板入口模板内联样式、脚本和图标。

只有浏览器验收和重新截图需要 Playwright、Chromium 和中文字体。在独立 Python 环境中运行以下命令。

```bash
python3 -m pip install pytest playwright
python3 -m playwright install chromium
python3 -m pytest -q tests/integration/test_web.py tests/integration/test_workspace.py
python3 demo/screenshots.py
```

如已有 Chromium，可用环境变量 `CHROMIUM_PATH` 指定可执行文件。浏览器测试同时检查本机服务和已导出的离线文件。截图脚本自行绑定独立演示服务，更新 [docs/assets/demo](../docs/assets/demo/) 中的 PNG 后退出。没有安装浏览器测试工具时，常规测试会跳过浏览器用例。
