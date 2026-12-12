# Tea Flow 看板演示

**直接体验**　下载 [index.html](index.html)，用浏览器打开即可查看离线演示。页面、图片和示例数据都在同一个文件中，可以直接转发。离线版保留搜索、筛选、流程图和报告阅读功能，数据固定在导出时刻。

**启动本地服务**　在 Linux 或 WSL2 中准备 Python 3.10+ 和 Git。克隆仓库后，从仓库根目录运行以下命令，无需安装 Python 依赖。

```bash
python3 demo
```

已经安装 Tea Flow 的用户可在任意目录运行 `tea-flow web --demo`。打开终端打印的本机地址，默认从 [3000 端口](http://127.0.0.1:3000/) 开始，遇到占用自动顺延。可以用 `--port 3100` 指定起始端口。按 Ctrl+C 停止并清理临时目录。

演示使用虚构的参与者、会话、问答和测试结果。每次启动都会在独立临时目录创建 9 个关于 Tea Flow 自身的任务，不读取当前项目的任务或源码，不启动 Agent，也不调用模型。示例停留在不同的协作阶段，便于反复查看。

## Agent 指挥中心

首页打开「按会话筛选执行记录」。选中「执行列表筛选」查看待确认的问题，切到 Timeline 查看同时间段的其他执行，再切到 Agent 核对同一成员的职责和会话。底部可以在实时事件流和执行日志间切换。离线版只显示导出时的事件。

[![Graph 视图](../docs/assets/demo/graph.png)](../docs/assets/demo/graph.png)

| Timeline 视图 | Agent 视图 | 浅色主题 |
| --- | --- | --- |
| [![时间线](../docs/assets/demo/timeline.png)](../docs/assets/demo/timeline.png) | [![成员协作](../docs/assets/demo/agents.png)](../docs/assets/demo/agents.png) | [![浅色主题](../docs/assets/demo/light.png)](../docs/assets/demo/light.png) |

## 建议先看这三个任务

点击任务名切换任务，或从「项目总览」打开任务详情。

1. 打开 **流程图展示提前认领**，点击「完整流程图」。任务仍在等设计审批，点击紫色认领卡可查看两份实施分工。选中报告人可同时看到审查讨论和汇总报告两个节点。
2. 打开 **按会话筛选执行记录**。文档分工已提交，查询实现仍在进行，页面开发等待用户答复。点击 Graph 中的「执行列表筛选」或完整流程图上的红色提示可定位阻塞问题。
3. 打开 **看板端口自动递增**，进入完整流程图并切换到「按次展开」查看首审、修复和复审。在「执行情况」搜索 `demo-ports-core`，可看到同一会话先实施、后修复的记录。

## 项目看板

点击下方任意截图可打开原图。

[![Tea Flow 项目总览](../docs/assets/demo/overview.png)](../docs/assets/demo/overview.png)

| 跨任务执行情况 | 待确认的问题 |
| --- | --- |
| [![跨任务执行情况](../docs/assets/demo/executions.png)](../docs/assets/demo/executions.png) | [![待确认的问题](../docs/assets/demo/pending.png)](../docs/assets/demo/pending.png) |

| 报告中心 | 深色模式 |
| --- | --- |
| [![报告中心](../docs/assets/demo/reports.png)](../docs/assets/demo/reports.png) | [![深色模式](../docs/assets/demo/dark.png)](../docs/assets/demo/dark.png) |

## 任务详情

| 任务进度与并行分工 | 同一会话的多个职责 |
| --- | --- |
| [![任务进度与并行分工](../docs/assets/demo/progress.png)](../docs/assets/demo/progress.png) | [![同一会话的多个职责](../docs/assets/demo/members.png)](../docs/assets/demo/members.png) |

| 执行详情与阻塞原因 | 协作时间线 |
| --- | --- |
| [![执行详情与阻塞原因](../docs/assets/demo/execution.png)](../docs/assets/demo/execution.png) | [![协作时间线](../docs/assets/demo/activity.png)](../docs/assets/demo/activity.png) |

| 用户交互与审批记录 | 审查发现与复核证据 |
| --- | --- |
| [![用户交互与审批记录](../docs/assets/demo/questions.png)](../docs/assets/demo/questions.png) | [![审查发现与复核证据](../docs/assets/demo/findings.png)](../docs/assets/demo/findings.png) |

| 汇总报告 | Markdown 原文 |
| --- | --- |
| [![汇总报告](../docs/assets/demo/report.png)](../docs/assets/demo/report.png) | [![Markdown 原文](../docs/assets/demo/source.png)](../docs/assets/demo/source.png) |

| 历版设计文档 | 修复结果与测试记录 |
| --- | --- |
| [![历版设计文档](../docs/assets/demo/design.png)](../docs/assets/demo/design.png) | [![修复结果与测试记录](../docs/assets/demo/evidence.png)](../docs/assets/demo/evidence.png) |

## 流程图

| 设计审批中，后续角色已认领 | 实施者无人认领，等待加入 |
| --- | --- |
| [![设计审批中，后续角色已认领](../docs/assets/demo/claims.png)](../docs/assets/demo/claims.png) | [![实施者无人认领，等待加入](../docs/assets/demo/vacancy.png)](../docs/assets/demo/vacancy.png) |

| 一份分工受阻，其他分工继续 | 缺陷审查等待定向澄清 |
| --- | --- |
| [![一份分工受阻，其他分工继续](../docs/assets/demo/parallel.png)](../docs/assets/demo/parallel.png) | [![缺陷审查等待定向澄清](../docs/assets/demo/dependency.png)](../docs/assets/demo/dependency.png) |

| 独立审查收集中，初稿暂不可见 | 设计查漏进入联合讨论 |
| --- | --- |
| [![独立审查收集中，初稿暂不可见](../docs/assets/demo/collect.png)](../docs/assets/demo/collect.png) | [![设计查漏进入联合讨论](../docs/assets/demo/discussion.png)](../docs/assets/demo/discussion.png) |

| 修复与复审的完整路径 | 按次展开，查看第二轮审查 |
| --- | --- |
| [![修复与复审的完整路径](../docs/assets/demo/repair.png)](../docs/assets/demo/repair.png) | [![按次展开，查看第二轮审查](../docs/assets/demo/trace.png)](../docs/assets/demo/trace.png) |

| 同阶段失败后重试 | 仅设计模式，已确认交付 |
| --- | --- |
| [![同阶段失败后重试](../docs/assets/demo/retry.png)](../docs/assets/demo/retry.png) | [![仅设计模式，已确认交付](../docs/assets/demo/complete.png)](../docs/assets/demo/complete.png) |

## 手机布局

| 项目总览 | 认领卡与流程节点详情 |
| --- | --- |
| [![项目总览](../docs/assets/demo/mobile.png)](../docs/assets/demo/mobile.png) | [![认领卡与流程节点详情](../docs/assets/demo/mobile-flow.png)](../docs/assets/demo/mobile-flow.png) |

## 更新演示与截图

示例输入集中在 `src/tea_flow/demo.py`，通过 CLI 同一套命令处理逻辑生成协议记录。请修改示例输入，避免复制真实项目的 `.tea-flow/`、消息或报告。

在仓库根目录运行 `python3 demo/export.py` 可更新离线文件。脚本只导出新建的示例项目。

只有重新截图时才需要 Playwright、Chromium 和中文字体。在仓库根目录的独立 Python 环境中运行以下命令。

```bash
python3 -m pip install playwright
python3 -m playwright install chromium
python3 demo/screenshots.py
```

如已有 Chromium，可用环境变量 `CHROMIUM_PATH` 指定可执行文件。截图脚本会启动自己的隔离演示服务，自动选择可用端口，更新 [docs/assets/demo](../docs/assets/demo/) 中的 PNG 后退出。
