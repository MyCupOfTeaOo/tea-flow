---
name: tea-flow-answer
description: 从当前参与会话登记 Tea Flow 用户问题的明确回答、审批或争议裁决。
---

# 从当前参与会话登记 Tea Flow 用户问题的明确回答、审批或争议裁决

先读取「共享参与规则」（运行 `tea-flow reference common`）。先读 interaction_id 的具体对象、版本、范围、选项和上下文。原生询问后用 interaction answer 登记明确原话与结构化选项。空值、超时等继续等待。不同回答触发变更此前决定的交互。核对决定和后续依赖。

具体命令见「协议速查」（运行 `tea-flow reference protocol`）。执行已认领工作时读取对应的「角色职责」（运行 `tea-flow reference roles`）。
