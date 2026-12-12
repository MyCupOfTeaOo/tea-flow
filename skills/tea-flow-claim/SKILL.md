---
name: tea-flow-claim
description: 加入指定 Tea Flow Task，认领或恢复会话职责。
---

# 加入指定 Tea Flow Task，认领或恢复会话职责

先读取「共享参与规则」（运行 `tea-flow reference common`）。用 list 和 monitor 让操作者选择明确 Task。恢复用原 participant ID；新会话用 join。按 role、once/persistent 及批次目标 claim。独占冲突时展示现有负责人，自审组合先登记二次确认。随后持续读取 next。

若负责最终完善设计，自主判断是否需要多人实施，必要时按角色参考在定稿时提交分工。认领 implementer 时查看 monitor 的 implementation，多人时按 assignment 编号认领一份。开工前核对设计已批准及 begin 返回的 write_paths。只改本人分工内的路径，各自提交测试和停止证据，等待所有分工完成后统一审查。

设计查漏由 designer 主持，代码审查与复审由 reporter 主持。依据 next.discussion 组织讨论并在 can_conclude 时提交结论。收到已批准的修复任务时，优先由对应原实施会话另行认领 fixer，核对 repairs 的原分工编号与问题范围。代修先取得明确确认。

具体命令见「协议速查」（运行 `tea-flow reference protocol`）。执行已认领工作时读取对应的「角色职责」（运行 `tea-flow reference roles`）。
