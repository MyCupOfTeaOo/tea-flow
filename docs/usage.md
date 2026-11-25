# 使用说明

## 开始一项需求

所有参与者打开同一真实工作区。用 `tea-flow list` 查看本项目 Task。新需求由新会话 `open`，同一需求的后续修复或补审沿用原 Task。列表不按模糊标题选择。全局参数放在命令前，正文通过 `--file`、结构化对象通过 `--input` 或 stdin 传入。

创建时可把以下 JSON 保存到项目外的文件后运行 `tea-flow --json open --input 文件路径`。expected count 按职责分别计算，表示最低有效结果数。推荐值为 3，每种必需职责的最低有效结果为 1。

```json
{"title":"库存汇总","requirements":"按品类汇总，空库存显示零。","mode":"full","scope":["stock.py"],"review_expected_counts":{"design-reviewer":2,"bug-reviewer":2},"max_fix_rounds":5}
```

| 入口 | 后续工作 |
|---|---|
| full | 需求、设计查漏、完善、设计审批、实施、并行审查、去重、按需修复和交付。 |
| design | 完成设计审批后单独确认设计交付。同一需求后来实施可显式 reopen，重新校验设计。 |
| implement | 提供明确需求和已有设计正文 design。用户确认局部路径；推荐先查漏，明确选择 skip_review 才直接进入设计审批。也可由 Designer 分步提交导入材料。 |
| review | 指定 scope 与已有业务/设计约束 design，确认后在稳定清单上进行 Design Audit 与 Bug Review。缺少设计可在回答中补充，或明确选择 bug_only。 |
| bug-review | 指定 scope 并确认，执行 Bug Review 与 Reporter 汇总。可明确追加其他审查；要改源码仍须有效设计和范围批准。 |

`review` 模式如果用户同时明确批准已有设计作为后续修复基线，在入口回答中提供 `approved_design_sha256` 和对应用户原话。没有该批准且需要修复时走 Change、查漏及设计审批。非 Git 项目在 open 的 JSON 中提供例如 `"scope":["src"],"excludes":["src/build/*"],"baseline":"操作者核对过的源目录"`。

## 参与、等待和交接

用 `join --identity-file /绝对路径/identity.json` 首次登记身份。保存输出的 participant ID 和 Task ID。已知 session_id 的同平台会话可恢复该参与者；未知时可登记明确的新会话确认，或选用已有 ID 恢复。竞相认领独占职责时仅一方成功。并行角色可多会话加入。认领后使用 `next`，其就绪项可能是 claim ID 或已预留的 reviewer execution ID，执行 `begin` 时均传对应的 claim_id。

以下 shell 函数适用于当前会话已设置 `project`、`task_id`、`participant_id` 的情形。将临时参数文件放在项目外，避免它们被识别为未忽略的业务文件。

```bash
tf() {
  tea-flow --project "$project" --task "$task_id" --participant "$participant_id" --json "$@"
}
tf claim --role design-reviewer --scope once --target current
tf next
```

`--target next` 跳过当前同角色批次，等待下一批。具名未来批次用完整的 B 编号。once Reviewer 完成本轮独立审查、澄清和联合讨论后才释放；persistent 持续参与。自审风险需二次确认。等待由该会话按阶段自行安排；Turn 结束由用户回原窗口继续，明确 resume 后再读取资格。所有显示时间都是登记时间。

`release` 只释放本人的指定认领。用户通过 skip 决定跳过一次执行，保留取消原因。替换负责人使用 `force-claim` 指定旧 claim ID 及 generation，查看原身份、问题及影响后明确答复。旧写入执行仍须停止。用户直接终止外部进程时，由其他参与者申请人工 stop ack，并登记用户核实的证据。

## 一个完整阶段流转

1. Designer 在 requirements 节点 begin，先调查现状，必要时登记问题。用 `execution submit --execution-id ID --file 需求稿` 提交。下一次 begin 后用 `design submit` 提交完整设计。批准指向具体版本及 SHA-256。
2. Reviewer 以各自的 claim 开始，独立提交 Markdown 和 findings。所有有效人数达到要求并全部提交后，可读其它报告，逐一 `review discussion-done`。Designer 完善时用 dispositions 对应全部原始 Finding ID，明确 accepted 等处置及理由。改动时提供 change_type 和 reason。实质变化重新查漏。
3. 在设计审批 Interaction 明确批准对象。Implementer begin 得到唯一写入许可和起始清单；重要修改和测试前后查 next。完成后提交实施说明、修改路径、测试命令/实际结果、停止声明。失败与未执行的测试记录原因，留在交付限制中。
4. Design Auditor 检查设计一致性和工程合理性，Bug Reviewer 检查运行路径。各人在独立文件提交，到整轮封口才讨论。同一平台模型的多个会话可独立认领。若源码漂移，核实用户修改，申请在新快照补审。
5. Reporter 在所有必要审查和讨论汇合后整理证据。相同缺陷用 finding merge 保留主 ID 和全部来源。争议使用 conflict open/update，达到讨论上限或任何一方明确要求升级时提交全部相关交流，让用户裁决。已解决的争议仍须按其结论处置关联发现。将全部有效主 ID 交 report submit。
6. 用户批准明确的 finding_ids，逐项说明其余风险。Fixer begin 后只修改该范围，逐项记录 fixes 及测试。每轮复审对原主 ID 提交 verifications。缺少独立复核证据时不关闭。相同范围、设计及有效授权可在复核失败后沿用；新增项、设计变化或范围扩大需重新决定。
7. 用户核对最终设计、快照、报告、测试、取消/缺失项与剩余风险，明确回答 delivery_approval。存在已披露限制的交付登记 accepted_with_limitations。仅要终止工作使用 close。重开指定同一需求的目标及要恢复的持续认领；历史交付和累计修复轮数可查。

## 用户交互与定向澄清

每次需要用户决定，先登记 Interaction，再在原生 UI 提问。创建、审批、接管等命令返回交互时，使用该 ID。任一参与者都可记录明确用户回答。保留下列 JSON 的结构，替换为真实的 Interaction、选项和用户原话。

```json
{"interaction_id":"INT-000003","source":"explicit_user_response","user_evidence":"批准已展示的 v2 设计和库存汇总范围。","answer":{"option_id":"approve"}}
```

用 `tf interaction answer --input 文件路径` 登记。推荐、超时、取消、沉默均不授权。冲突回答建立新的确认问题；对于已回答的同义问题可引用原决定。Dedupe 由 Reporter 或设计阶段 Designer 核对含义、输入、依赖和选项后执行。针对执行的 Agent 间阻塞澄清用 message append，回复时引用原消息；本人标记 handled 后才从其待办消息消失。

## 外部变更与修复

- 用户改设计工作稿后，保留编辑，登记 change request。检查 monitor 的停止对象，到对应窗口主动引导，对方确认命令结束后 stop ack。Designer 综合用户工作稿提交新版本，重新审批。
- 审查时改动源码使先前快照失效。用 snapshot verify 核对，review extra 申请重开必要独立批次。实施/修复提交发现声明路径以外的变化时，根据错误返回核对 paths 和 manifest_sha256；确认保留外部改动、重新测试后在提交中提供 external_paths、external_assessment、verified_manifest。
- 要把设计发布至业务 docs 时，由操作者明确目标并核对目标已有内容，复制已批准的 versions/vNNN.md，核对目标 SHA-256 与批准记录一致。Task 内批准版本继续保留。
- 进程突然退出时使用原 operation ID 查询或安全重试。投影损坏或滞后用 recover。日志中段损坏或缺失内容时保留现场并检查备份。不要用编辑 JSON、降低审查人数或清理工作树来绕过阻塞。
