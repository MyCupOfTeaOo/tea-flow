---
name: tea-flow-monitor
description: 只读查看 Tea Flow 项目任务、人数、进展、阻塞及停止对象。
---

# 只读查看 Tea Flow 项目任务、人数、进展、阻塞及停止对象

先读取「共享参与规则」（运行 `tea-flow reference common`）。未选择 Task 用 list；指定 Task 后 monitor，可用 --json。展示最后登记状态、每批有效结果、缺少职责、修复轮数和待答问题。多人实施时列出 Designer 确定的分工编号、路径、负责人、缺口和提交进度。从 discussion 说明主持角色和是否待提交结论，从 repairs 说明获批修复项与对应原实施者。初审阶段只共享数量和必要阻塞。此次查询无需参与者身份。

具体命令见「协议速查」（运行 `tea-flow reference protocol`）。执行已认领工作时读取对应的「角色职责」（运行 `tea-flow reference roles`）。
