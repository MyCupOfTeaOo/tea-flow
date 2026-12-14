# CLI 使用参考

本文面向需要调试协议或手工操作底层 CLI 的开发者。日常使用通过 Agent Skills 完成，安装、快速开始与自然语言调用示例见 [README](../README.md) 和 [Skill 用户指南](skill-guide.md)。

## 本机只读看板

```bash
# 体验隔离的 Tea Flow 示例
tea-flow web --demo

# 在业务 Git 项目内启动
tea-flow web

# 从其他目录启动，或为非 Git 项目指定绝对路径
tea-flow --project /绝对路径/业务项目 web --port 3100
```

服务在前台运行，仅监听 `127.0.0.1`。默认从 3000 开始，`--port` 可指定 1 至 65535 之间的起始端口。仅在端口已被占用时递增，直到绑定成功或到达 65535。浏览器打开终端输出的实际地址，按 Ctrl+C 停止服务。`tea-flow --json web` 启动后输出一行 JSON，`result.url` 为访问地址。看板按项目启动，无需指定 Task 或参与者。

`--demo` 在独立的临时目录生成示例，不能与 `--project` 同用。可配合 `--port` 和 `--json`。按 Ctrl+C 正常退出时会删除本次演示目录。若临时目录位于 Git 工作树内，请先将 `TMPDIR` 指向独立目录。参见[演示案例与截图](../demo/README.md)。

### 项目导航与任务切换

首页默认打开工作台的 Graph。优先选择最近更新且有执行正在运行的活动任务，其次是最近更新的活动任务或其他任务。没有可读任务时显示项目总览。点击任务名可按名称或编号切换任务，点击右上角图标可切换深浅主题。

| 项目入口 | 浏览范围 | 选中记录后 |
| --- | --- | --- |
| 项目总览 | 当前项目下的任务，可搜索、按生命周期筛选或按更新时间排序 | 打开任务的 Graph |
| 执行情况 | 全部任务的执行和预留记录，可按状态、角色、会话 ID 和执行编号查找 | 在 Timeline 定位。未启动的记录自动打开执行列表 |
| 待确认 | 尚待用户处理的问题，按条数统计 | 在 Questions 打开原问题 |
| 报告中心 | 已公开的独立审查报告与各版汇总报告 | 在 Artifacts 打开指定版本 |

项目总览的进行中任务包括等待认领或答复的所有 `active` 任务。暂停、完成和关闭分开统计。读取异常的任务单独提示并排除在统计之外。执行、参与者和其他对象编号仅在所属 Task 内唯一。

### 任务工作台

六个视图共用一份只读快照。点击记录查看右侧检查器，点击关联对象可继续追溯。点击「任务概况」查看工作范围、设计版本、审批、代码快照、验证限制、当前执行、阶段记录、实施与修复分工、审查批次和最新报告。长记录可在中央展开。窄屏上检查器以抽屉打开。

- **Graph** 默认展示当前阶段附近最多四列，用箭头移动窗口。「全流程」查看工作流拓扑，重复阶段默认取最近一次。「按次展开」按实际提交顺序呈现每次进入、同一分工的重试、补审和重开。实线表示实际流转，虚线表示可能路径，金色实线标出回退、复审或重试。遇到常规拓扑之外的流转，可按画布提示切到按次展开。可拖动画布、双指缩放，或使用缩放、适应画布和定位当前阶段按钮。点击节点图标查看对应 Agent，点击节点正文查看该记录。
- **Timeline** 在同一时间轴上显示已启动的执行。阶段模式按实际进入顺序查看各段跨度。执行列表还包括预留和未启动的记录。点击执行查看起止、阻塞、重试来源、启动身份、最新公开进度、路径和交付物。可按状态、成员、会话或执行编号筛选。
- **Agent** 按参与者显示最近登记的身份、模型、思考程度、原生会话、认领职责和执行。点击认领可核对目标批次、关联分工和该认领下的执行。已释放的历史职责仍可查询。
- **Questions** 将待确认问题排在历史记录前面，保留影响范围、发起人、关联执行、建议、审批结论、答复修订、取消和合并关系。只有已回答的主问题计入已答轮数。修复轮次另按已启动轮数和配置上限显示。
- **Findings** 按严重程度、审查轮次和状态筛选。点击发现核对触发条件、行为差异、影响、建议和证据，并定位到来源报告、修复结果、测试及复核记录。
- **Artifacts** 从目录选择初始需求、历版需求和设计、审查报告、汇总报告、实施与修复结果、测试或复核证据。支持搜索文件和正文、查看排版或原文、复制原文。结构化证据可查看 JSON。点击「专注阅读」临时收起其他区域，退出后恢复原布局。窄屏可用「目录」切换文档。

底部实时事件流汇集公开协作记录，执行日志按执行记录列出。支持关键词、类型或状态筛选，点击记录查看详情或定位相关对象。可折叠底栏，拖动分隔线调整底栏高度和检查器宽度，也可聚焦分隔线后使用方向键调整。

### 记录口径与可见性

- 阶段进入次数和执行启动次数分别统计。三份实施分工并行开工计进入 1 次、启动 3 次。失败后新建并启动执行会增加启动次数，重复 `begin` 或恢复同一执行只计一次。预留但未启动的审查和提前认领不计启动。审批退回、修复后复审和补审返回原阶段可再次计入进入次数。局部模式的范围确认单列。
- 执行跨度截至结束时间或快照最后更新时间，包含等待时间。阶段跨度按本次进入至下次进入或快照最后更新时间计算。等待区间来自已提交的执行状态转换。峰值并行统计筛选范围内执行区间的最大重叠数。登记状态和区间重叠均不能证明会话在线。
- 提前认领清单按 `claim_id` 去重，以紫色虚线标出相关节点。点击认领可定位到对应阶段，并高亮同一参与者的其他节点。仅指定后续批次的认领不占用本轮名额。无人认领不会生成执行，也不会凭认领获得写入权限。并行分工分别显示阻塞情况，一份等待答复时其他分工仍可能继续。
- 使用任务内的 `participant_id` 关联会话、认领和执行。执行使用首次启动时的身份，预留执行和提前认领使用当前登记身份，报告和文档使用提交时的身份。原生 `session_id` 取自登记，缺失时显示「未登记」。定向消息正文不可见，只展示相关执行等待的回复数。
- 独立审查收集期沿用 `message list` 的可见范围，隐藏审查报告、讨论、异议、关联发现和复核证据。重新进入收集期时，已失效或不可见的选中项会清除。

### 刷新和链接

页面可见时每 10 秒读取一次，也可手动刷新。切换视图时保留对应的选中对象、筛选、图的缩放和平移、阅读位置和面板状态。不同任务分别管理。离线版使用导出时的固定快照，不自动同步。

地址片段 `#/task/<任务编号>/<视图>/<对象类型>/<对象编号>` 可直接定位记录。图模式使用 `?mode=map` 或 `?mode=trace`，时间线可使用 `?mode=list` 或 `?mode=stages`，`at` 用于区分阶段进入记录。旧任务进度、执行详情、协作记录、报告、文档和完整流程图链接会映射到对应工作区。复制地址不会复制任务数据，接收方需要有相同的项目快照。

页面直接读取本机项目，没有额外登录验证。报告、问答和测试证据可能包含内部信息，请勿公开转发端口。看板不会登记参与者、修改任务、推进流程或调用模型。需要答复时在原会话处理。

## 开始一项需求

所有参与者打开同一真实工作区。用 `tea-flow list` 查看本项目 Task。新需求由新会话 `open`，同一需求的后续修复或补审沿用原 Task。列表不按模糊标题选择。全局参数放在命令前，正文通过 `--file`、结构化对象通过 `--input` 或 stdin 传入。

创建时可把以下 JSON 保存到项目外的文件后运行 `tea-flow --json open --input 文件路径`。设计查漏至少 2 人，设计审计和 Bug Review 各至少 1 人。完整代码审查与复审需要至少 2 名不同的独立审查者，主持人另计。每类推荐 3 人，可用 `review_expected_counts` 提高下限。

```json
{"title":"库存汇总","requirements":"按品类汇总，空库存显示零。","mode":"full","scope":["stock.py"],"review_expected_counts":{"design-reviewer":2,"design-auditor":1,"bug-reviewer":1},"max_fix_rounds":5}
```

| 入口 | 后续工作 |
|---|---|
| full | 需求、设计查漏、完善、设计审批、实施、并行审查、去重、按需修复和交付。 |
| design | 完成设计审批后单独确认设计交付。同一需求后来实施可显式 reopen，重新校验设计。 |
| implement | 提供明确需求和已有设计正文 design。用户确认局部路径；推荐先查漏，明确选择 skip_review 才直接进入设计审批。也可由 Designer 分步提交导入材料。 |
| review | 指定 scope 与已有业务/设计约束 design，确认后在稳定清单上进行 Design Audit 与 Bug Review。缺少设计可在回答中补充，或明确选择 bug_only。 |
| bug-review | 指定 scope 并确认，执行 Bug Review 与 Reporter 汇总。可明确追加其他审查；要改源码仍须有效设计和范围批准。 |

`review` 模式如果用户同时明确批准已有设计作为后续修复基线，在入口回答中提供 `approved_design_sha256` 和对应用户原话。也可仅确认审查范围。若报告产生需修复的问题，先批准主 Finding 集合，再在新的设计审批中核对导入版本、正文哈希和报告。批准后 Fixer 才能开始写入。拒绝或取消补批会返回报告，原独立审查与报告保留。非 Git 项目在 open 的 JSON 中提供例如 `"scope":["src"],"excludes":["src/build/"],"baseline":"操作者核对过的源目录"`。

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

`release` 只释放本人的指定认领。用户通过 skip 决定跳过一次执行，保留取消原因。替换负责人使用 `force-claim` 指定旧 claim ID 及 generation，查看原身份、问题及影响后明确答复。旧写入执行仍须停止。collecting 中失效的执行只保留原稿，其发现退出正式处置。已封口的有效初稿经用户批准可保留并结束讨论。审查执行在暂停回执后保留原 ID；恢复时原待答问题和澄清继续生效。用户直接终止外部进程时，由其他参与者申请人工 stop ack，并登记用户核实的证据。

## 外部平台读取协作状态

已有的多 Agent 管理平台可以在同一工作区调用 CLI，用自己的能力启动或恢复会话。先用真实项目绝对路径和 Task ID 查询全局进度，再由已登记的参与者查询本人的下一步。下面两条命令只读，变量沿用上节的设置。

```bash
tea-flow --project "$project" --task "$task_id" --json monitor
tea-flow --project "$project" --task "$task_id" --participant "$participant_id" --json next
```

| 查询 | 关注的返回字段 | 如何使用 |
| --- | --- | --- |
| `monitor` | `result.state.phase`、`result.state.gate`、`result.missing_role`、`result.batches` | 查阶段、等待原因和缺少的职责。参与者状态只代表最近登记的情况。 |
| `monitor` | `result.pending`、`result.stop_requests` | 将待答问题交给用户，通知相关会话实际停止写入。沉默、超时和进程退出都不能代替用户决定或停止回执。 |
| `next` | `result.kind`、`result.ready_executions`、`result.discussion`、`result.stop_requests` | 恢复后先检查停止请求，再核对就绪工作和主持职责。`waiting` 是正常查询结果，`ready` 本身不授予写入许可。 |

平台按参与者区分可见信息，初审期间不要向其他会话转发独立结论。状态变化后重新查询。写操作响应丢失时，用原 `operation_id` 查询收据，或以相同身份、内容和操作 ID 重试。协议升级前先统一 CLI 版本，详见[文件与 CLI 合同](protocol.md)。

## 一个完整阶段流转

1. Designer 在 requirements 节点 begin，先调查现状，必要时登记问题。用 `execution submit --execution-id ID --file 需求稿` 提交。下一次 begin 后用 `design submit` 提交完整设计。批准指向具体版本及 SHA-256。
2. Reviewer 以各自的 claim 开始，明确独立时传 `--independence independent --independence-basis 依据`。已接触他人结论可传 `--independence unknown` 并写明经过；检测到自审时记录 self_review。每位 Reviewer 独立提交 Markdown 和 findings。所有有效人数达到要求并全部提交后，可读其它报告，进入联合讨论。讨论时可用 `finding add` 补充新发现、用 `finding amend` 修订本人发现的分类、严重度或证据。参与者重新核对后逐一 `review discussion-done`，Designer 主持并提交 `review conclude`。设计期的 Designer 或 Reporter 可合并重复项。Designer 完善时用 dispositions 对应全部有效来源的 Finding ID，明确 accepted 等处置及理由。改动时提供 change_type 和 reason。实质变化重新查漏。
3. 最终完善设计的 Designer 决定实施人数和各份可写路径。设计审批通过后，Implementer 分别 begin 并核对写入许可与起始清单。重要修改和测试前后查 next。各自提交实施说明、修改路径、测试命令/实际结果、停止声明。全部完成后统一审查。失败与未执行的测试记录原因，留在交付限制中。
4. Design Auditor 检查设计一致性和工程合理性，Bug Reviewer 检查运行路径。各人在独立文件提交，到整轮封口才讨论。同一平台模型的多个会话可独立认领。若源码漂移，核实用户修改，申请在新快照补审。
5. Reporter 在全部独立报告封口后主持联合讨论，提交 `review conclude` 后整理证据。相同缺陷用 finding merge 保留主 ID 和全部来源。争议使用 conflict open/update，达到讨论上限或任何一方明确要求升级时提交全部相关交流，让用户裁决。Reporter 可登记两位实际争议方。裁决回答用 `finding_outcomes` 按 ID 指定 upheld、dismissed、resolved 或 unresolved。dismissed 退出修复候选，resolved 还需要本轮复核通过的证据。提高讨论上限后，因原上限升级的争议可继续。将全部有效主 ID 交 report submit。
6. 报告区分必处置项、可选扩大的 exposed_existing 和仅列报的 unrelated_existing。design_gap 需要登记设计 Change，或由用户明确接受延期风险。用户批准明确的 finding_ids，逐项说明主动延期的风险。原实施者优先认领 fixer，begin 后只修改获批范围，逐项记录 fixes 及测试。每轮复审对原主 ID 提交 verifications。缺少独立复核证据时不关闭。新证据重现已修复主项且与通过结论相反时，Reporter 必须先登记争议并取得用户裁决。原授权范围内尚未解决的子集可继续修复；新增项、设计变化或范围扩大需重新决定。
7. 用户核对最终设计、快照、报告、测试、取消/缺失项与剩余风险，明确回答 delivery_approval。存在已披露限制的交付登记 accepted_with_limitations。若拒绝交付，可在 report 用 `finding update --status open` 提议重开延期项，用户确认后再出报告。仅要终止工作使用 close。重开指定同一需求的目标及要恢复的持续认领；历史交付和累计修复轮数可查。

### 主持联合讨论

设计查漏时主持人认领 `designer`，代码审查和复审时认领 `reporter`。各人确认讨论完成、分歧得到处置后，主持人检查 `tf next`。当 `discussion.can_conclude` 为 true 时，使用该对象返回的两个 ID。以下 ID 和文件名需替换为实际值。

```bash
tf review conclude --claim-id CL-000001 --batch-id B-000001 --file 讨论结论.md
tf next
```

一个结论覆盖当前全部活动批次。主持人记录共识、分歧、证据及用户裁决。成员未完成、争议未决或持有人已更换时无法提交。仅执行 `review discussion-done` 不会自动进入设计完善或报告阶段。

### 多人实施示例

需要拆分时，Designer 在最终一轮查漏处置完成后，用 `tf design submit --input 文件路径` 提交如下结构。示例假定正文与候选设计一致、无待处置发现，任务范围包含列出的目录。实际使用时替换执行 ID、正文和分工。单人实施省略 `implementation_plan`。

```json
{
  "execution_id": "EXEC-000005",
  "body": "按品类汇总库存。接口与页面按照已确定的返回结构分别实现和验证。",
  "dispositions": {},
  "implementation_plan": [
    {"name": "库存接口", "paths": ["api/stock", "tests/api"]},
    {"name": "库存页面", "paths": ["web/stock", "tests/web"]}
  ]
}
```

用 `tf monitor` 查看分工。在两个不同会话分别执行 `tf claim --role implementer --scope persistent --assignment 1` 和 `tf claim --role implementer --scope persistent --assignment 2`。已提前认领的会话占第 1 份。批准设计后，各自运行 `tf next` 和 `tf begin --claim-id 本人的认领ID`，按返回的 `write_paths` 开工。多人同时修改时，避免会改动其他分工路径的全仓格式化或生成命令。

每人用 `tf execution submit --input 文件路径` 提交本人的变更与测试记录。提交一份后，可用 `tf monitor` 查看尚缺的分工。已完成的分工不得继续编辑。补充或调整写入范围时，先登记变更，等待停止并由 Designer 重新定稿。详见[多人实施协议](protocol.md#多人实施)。

### 原实施者按需修复

Reporter 汇总主问题与合并来源，按结构化 `evidence[].path` 核对原实施编号。证据不足时在 `report submit` 的 JSON 中补充 `"fix_assignments":{"F-000001":[2],"F-000002":[1,2]}`。第一个问题只涉及页面，第二个需要接口和页面一起处理。用户批准具体主项后，查看 `tf next` 的 `repairs`。

原页面实施会话执行 `tf claim --role fixer --scope once --assignment 2`，再以返回的认领 ID 执行 `tf begin`。只修改本人路径，对分配给自己的每个主项提交证据。涉及接口时由原接口会话分别处理。全部修复提交后统一复审。单人实施可省略编号。非原实施者代修需用户确认，已有负责人时按接管流程办理。

## 用户交互与定向澄清

每次需要用户决定，先登记 Interaction，再在原生 UI 提问。创建、审批、接管等命令返回交互时，使用该 ID。任一参与者都可记录明确用户回答。保留下列 JSON 的结构，替换为真实的 Interaction、选项和用户原话。

```json
{"interaction_id":"INT-000003","source":"explicit_user_response","user_evidence":"批准已展示的 v2 设计和库存汇总范围。","answer":{"option_id":"approve"}}
```

用 `tf interaction answer --input 文件路径` 登记。推荐、超时、取消、沉默均不授权。冲突回答建立新的确认问题；对于已回答的同义问题可引用原决定。修订已答问题须确认后才替代原决定。配置决定按原设置和当前有效批次重算，已消费的设计或审查输入按影响范围重审。Dedupe 由 Reporter 或设计阶段 Designer 核对含义、输入、依赖和选项后执行。合并后主问题列出全部提出者、阻塞节点与上下文。定向消息可用 `--role` 指定本人认领的职责。针对执行的 Agent 间阻塞澄清用 message append，回复时引用原消息；本人标记 handled 后才从其待办消息消失。

## 外部变更与修复

- 用户改设计工作稿后，保留编辑，登记 change request。检查 monitor 的停止对象，到对应窗口主动引导，对方确认命令结束后 stop ack。Designer 综合用户工作稿提交新版本，重新审批。若唯一改动是设计排版，可用 `change request --change-type editorial --reason 说明` 登记工作稿，再用 `design submit --change-type editorial --reason 说明` 提交完全相同的正文。此路径保留需求版本，直接审批新版设计。
- 审查时改动源码使先前快照失效。用 snapshot verify 核对，review extra 申请重开必要独立批次。对已汇合且输入稳定的 wave 补审时，原批次和完成时间保留，新批次单独讨论后一起进入报告。实施/修复提交发现声明路径以外的变化时，根据错误返回核对 paths 和 manifest_sha256；确认保留外部改动、重新测试后在提交中提供 external_paths、external_assessment、verified_manifest。
- 要把设计发布至业务 docs 时，由操作者明确目标并核对目标已有内容，复制已批准的 versions/vNNN.md，核对目标 SHA-256 与批准记录一致。Task 内批准版本继续保留。
- 进程突然退出时使用原 operation ID 查询或安全重试。投影损坏或滞后用 recover。日志中段损坏或缺失内容时保留现场并检查备份。不要用编辑 JSON、降低审查人数或清理工作树来绕过阻塞。

## 独立 CLI 试运行

以下命令在新建的临时 Git 项目创建一个 Task，登记一个演示参与者并认领 Designer。实际会话使用自身可靠的描述信息；不清楚的字段可省略。

```bash
tea_demo=$(mktemp -d)
git -C "$tea_demo" init -q
printf '%s\n' '按品类汇总库存数量。' > "$tea_demo/requirement.txt"
task_id=$(tea-flow --project "$tea_demo" --json open --title '库存汇总' \
  --requirements-file "$tea_demo/requirement.txt" | python -c 'import json,sys; print(json.load(sys.stdin)["task_id"])')
printf '%s\n' '{"identity":{"agent_name":"本地演示"},"new_session_confirmed":true}' |
  tea-flow --project "$tea_demo" --task "$task_id" --json join --input -
tea-flow --project "$tea_demo" --task "$task_id" --participant P-000001 claim --role designer --scope persistent
tea-flow --project "$tea_demo" --task "$task_id" --participant P-000001 next
tea-flow --project "$tea_demo" --task "$task_id" monitor
```

参与者 ID 在当前示例的新 Task 内由工具分配。实际操作请使用返回的 ID。Monitor 可在未加入的会话运行。开始修改业务代码之前，必须取得已审批设计对应的实施或修复执行。

