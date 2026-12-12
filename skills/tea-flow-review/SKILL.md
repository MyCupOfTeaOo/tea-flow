---
name: tea-flow-review
description: 对 Tea Flow Task 请求追加查漏、设计审计或 Bug Review。
---

# 对 Tea Flow Task 请求追加查漏、设计审计或 Bug Review

先读取「共享参与规则」（运行 `tea-flow reference common`）。检查当前版本、范围及检查点，review extra 指定 roles、reason。开放批次可正常加入；已封口则补审。实施或修复在稳定检查点后审查。完成或关闭的 Task 先显式重开。

设计查漏至少 2 人，设计审计和 Bug Review 各至少 1 人，人员不能重复计数。补审与复审按对应角色的下限执行。主持人另计，设计查漏由 designer 主持，代码审查和复审由 reporter 主持。全部独立结果封口后讨论，每人确认完成，主持人提交 review conclude。

具体命令见「协议速查」（运行 `tea-flow reference protocol`）。执行已认领工作时读取对应的「角色职责」（运行 `tea-flow reference roles`）。
