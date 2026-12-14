# 实施状态与验证证据

新 Task 使用文件协议 4。旧 Task 保留历史批次，新建审查批次时升级。[正式规格](tea-flow-implementation-spec.md)的 SHA-256 为 `8b8743a5dbfac42d04a4d00922357f2043a87d23c95fe98f23258bdbcf1cac70`。

## 交付范围

| 里程碑 | 状态 | 可核对交付 |
|---|---|---|
| M0 | implemented | pyproject.toml、统一命令入口、协议常量、临时项目夹具。 |
| M1 | implemented | 排他创建、固定 inode 的 flock、事件哈希链与提交点、幂等收据、投影及恢复。 |
| M2 | implemented | 会话身份、职责和执行代际、风险确认、停止屏障、Interaction、消息、只读监控和[本机看板](usage.md#本机只读看板)。 |
| M3 | implemented | 五种入口、版本化需求与设计、定稿分工、批准、按路径并行实施、统一快照、变更及稳定检查点补审。 |
| M4 | implemented | 按角色设置独立审查下限、分阶段主持讨论、争议、去重、按原实施分工修复、统一复审、交付与重开。 |
| M5 | implemented | 13 个通用入口、3 份共享参考、其他 Skill 的适用性登记与使用校验、标准 wheel。 |
| M6 | implemented | T01–T50 自动化套件及运行记录、L01–L12 剧本、临时样例与只读证据工具。 |

## 设计决策与证据

| 决策 | 实现及验证位置 |
|---|---|
| D01、D02、D25 | 项目定位、稳定 participant ID、同平台同模型的独立模拟会话。T01–T03、T45、T46、T50。实际原生参与见 L01、L02、L07。 |
| D03、D04 | next/advance、固定状态与参与规则。T09、T16、T44，实际等待行为见 L04。 |
| D05、D06、D07、D10 | 各角色独占或并行、once/persistent、期待人数、接管、停止回执和取消。T04–T10、T26–T31。 |
| D08、D09 | 自审二次确认、初审可见性、独立输出、多方交流与裁决。T06、T29、T32，真实独立性见 L05、L06。 |
| D11、D12、D13 | 先登记问题、可追溯回答、只读 Monitor 和历史身份快照。T03、T11、T17–T23。 |
| D14、D15 | 追加事件和消息、不可变产物、原子投影、短期锁和输入资格核验。T11–T16、T24、T34、T48。 |
| D16、D21、D22 | 批准版本授权、变更停止与新审批、补审及局部路径。T24、T25、T33–T37、T42–T44。 |
| D17、D18、D19 | 角色参考、证据字段、历史问题分类、主 Finding 及去重来源、正式报告证据附录。T28、T38、T39、T49。语义判断见 L05、L06、L10。 |
| D20 | 修复范围和轮次、复核证据、达到上限的阻塞与最终用户确认。T39–T41、T50。 |
| D23、D24 | 通用发行资源、用户管理加载、显式及自主 Skill 的阶段归属和冲突拒绝。T46、T47、L11。 |

## 自动化结果

[本机看板集成测试](../tests/integration/test_web.py)覆盖端口顺延、静态资源、任务读取、异常隔离、私信和独立初审可见性、报告正文与测试证据。[工作台浏览器测试](../tests/integration/test_workspace.py)使用独立的临时项目和离线 Demo，检查跨视图定位、历史记录、自动刷新、复审可见性和窄屏操作。运行方式见[演示与截图](../demo/README.md#更新演示与截图)。

[审查与主持集成测试](../tests/integration/test_review_hosts.py)覆盖独立人数、主持人接管、争议和代修确认。[多人实施集成测试](../tests/integration/test_parallel_implementation.py)覆盖定稿权限、路径冲突、并发开工和提交、分工修复与统一复审、暂停、变更、接管与重开。协议 4 的真实 Agent 验收仅在用户主动明确要求时进行，见[验收指南](local-validation.md)。

**原有自动化记录为 96 passed，164.69 秒，覆盖 T01–T50，含 35 个评审回归用例。** 环境为 Linux x86_64、WSL2、Python 3.14.6、pytest 9.2.0、Git 2.53.0。以下命令以磁盘支持的 ext4 临时目录运行；pytest 夹具为各用例创建临时 HOME 和工作区。[逐项运行输出](automated-results.txt)

```bash
tea_disk_tests=$(mktemp -d /var/tmp/tea-flow-tests-XXXXXXXX)
TMPDIR="$tea_disk_tests" python -m pytest -v -p no:cacheprovider tests/unit tests/integration
```

T14 在真实子进程的事件提交前后、投影替换前后注入退出。T12 还让独立进程持续解析原子替换中的 JSON。T50 通过独立 CLI 进程跑完整流程，并在临时项目真实执行空库存回归检查。其需求讨论、审查意见与用户决定均使用测试输入。跨阶段回归另覆盖暂停恢复、历史隔离、补批、裁决与复审、目录排除和追加日志重建。[评审回归用例](../tests/integration/test_review_regressions.py)

下表的 automated_pass 表示文件和协议断言通过；mock_pass 仅标识模拟会话层面的覆盖。

| 场景 | 验证内容 | 状态 | 测试文件 |
|---|---|---|---|
| T01 | 初始化 Task | automated_pass | [test_storage.py](../tests/integration/test_storage.py) |
| T02 | 多个会话选择 Task | automated_pass | [test_storage.py](../tests/integration/test_storage.py) |
| T03 | 参与者身份 | automated_pass | [test_collaboration.py](../tests/integration/test_collaboration.py) |
| T04 | 同角色并发认领 | automated_pass | [test_storage.py](../tests/integration/test_storage.py) |
| T05 | 多角色与不同 scope | automated_pass | [test_collaboration.py](../tests/integration/test_collaboration.py) |
| T06 | 独立性风险提示 | automated_pass | [test_collaboration.py](../tests/integration/test_collaboration.py) |
| T07 | 强制接管 | automated_pass | [test_collaboration.py](../tests/integration/test_collaboration.py) |
| T08 | 旧写入者仍在执行 | automated_pass | [test_collaboration.py](../tests/integration/test_collaboration.py) |
| T09 | 暂离与恢复 | automated_pass | [test_collaboration.py](../tests/integration/test_collaboration.py) |
| T10 | 跳过/取消 | automated_pass | [test_collaboration.py](../tests/integration/test_collaboration.py) |
| T11 | 统一消息头 | automated_pass | [test_storage.py](../tests/integration/test_storage.py) |
| T12 | 文件并发 | automated_pass | [test_storage.py](../tests/integration/test_storage.py) |
| T13 | 幂等操作 | automated_pass | [test_storage.py](../tests/integration/test_storage.py) |
| T14 | 崩溃恢复 | automated_pass | [test_storage.py](../tests/integration/test_storage.py) |
| T15 | 短期锁 | automated_pass | [test_storage.py](../tests/integration/test_storage.py) |
| T16 | 状态机权限 | automated_pass | [test_collaboration.py](../tests/integration/test_collaboration.py) |
| T17 | 阻塞交互登记 | automated_pass | [test_collaboration.py](../tests/integration/test_collaboration.py) |
| T18 | 超时及默认答案 | automated_pass | [test_collaboration.py](../tests/integration/test_collaboration.py) |
| T19 | 多方回答 | automated_pass | [test_collaboration.py](../tests/integration/test_collaboration.py) |
| T20 | 重复用户问题 | automated_pass | [test_collaboration.py](../tests/integration/test_collaboration.py) |
| T21 | 接管待答问题 | automated_pass | [test_collaboration.py](../tests/integration/test_collaboration.py) |
| T22 | 定向通信 | automated_pass | [test_collaboration.py](../tests/integration/test_collaboration.py) |
| T23 | Monitor | automated_pass | [test_collaboration.py](../tests/integration/test_collaboration.py) |
| T24 | 设计版本与审批 | automated_pass | [test_workflow.py](../tests/integration/test_workflow.py) |
| T25 | 查漏循环 | automated_pass | [test_workflow.py](../tests/integration/test_workflow.py) |
| T26 | 不确定人数 | automated_pass | [test_workflow.py](../tests/integration/test_workflow.py) |
| T27 | 动态加入与封口竞态 | automated_pass | [test_workflow.py](../tests/integration/test_workflow.py) |
| T28 | 并行审查汇合 | automated_pass | [test_workflow.py](../tests/integration/test_workflow.py) |
| T29 | 独立初审 | automated_pass | [test_workflow.py](../tests/integration/test_workflow.py) |
| T30 | Once 完整生命周期 | automated_pass | [test_workflow.py](../tests/integration/test_workflow.py) |
| T31 | Reviewer 取消/替换 | automated_pass | [test_workflow.py](../tests/integration/test_workflow.py) |
| T32 | 联合讨论及冲突 | automated_pass | [test_workflow.py](../tests/integration/test_workflow.py) |
| T33 | 实施与源码写入许可 | automated_pass | [test_workflow.py](../tests/integration/test_workflow.py) |
| T34 | 内容快照 | automated_pass | [test_workflow.py](../tests/integration/test_workflow.py) |
| T35 | 需求变更 | automated_pass | [test_workflow.py](../tests/integration/test_workflow.py) |
| T36 | 手工修改设计 | automated_pass | [test_workflow.py](../tests/integration/test_workflow.py) |
| T37 | 手工修改源码 | automated_pass | [test_workflow.py](../tests/integration/test_workflow.py) |
| T38 | Review 去重 | automated_pass | [test_delivery.py](../tests/integration/test_delivery.py) |
| T39 | 修复范围 | automated_pass | [test_delivery.py](../tests/integration/test_delivery.py) |
| T40 | 修复验证闭环 | automated_pass | [test_delivery.py](../tests/integration/test_delivery.py) |
| T41 | 5 轮上限 | automated_pass | [test_delivery.py](../tests/integration/test_delivery.py) |
| T42 | 额外审查 | automated_pass | [test_delivery.py](../tests/integration/test_delivery.py) |
| T43 | 局部入口衔接 | automated_pass | [test_delivery.py](../tests/integration/test_delivery.py) |
| T44 | 暂停、关闭、重开 | automated_pass | [test_delivery.py](../tests/integration/test_delivery.py) |
| T45 | 平台/模型无关 | automated_pass / mock_pass | [test_delivery.py](../tests/integration/test_delivery.py) |
| T46 | 通用资源与无平台配置副作用 | automated_pass | [test_resources.py](../tests/unit/test_resources.py) |
| T47 | 其他 Skill | automated_pass | [test_resources.py](../tests/unit/test_resources.py) |
| T48 | 协议和路径错误 | automated_pass | [test_resources.py](../tests/unit/test_resources.py) |
| T49 | 角色职责完整性 | automated_pass | [test_resources.py](../tests/unit/test_resources.py) |
| T50 | 完整模拟协作 | automated_pass / mock_pass | [test_delivery.py](../tests/integration/test_delivery.py) |


13 个 SKILL.md 通过 frontmatter 和命名校验。wheel 在独立虚拟环境安装后，分别单独复制 13 个入口，从每个目录运行 3 条 reference 命令，核验输出与发行资源一致。[独立 CLI 试运行](usage.md#独立-cli-试运行)中的创建、加入、认领、next、monitor 示例和人工验收证据工具均已在临时项目运行。

## 人工验收状态

此前的 Codex CLI 原生会话实测覆盖全部七种职责。1.0.2 的评审修复通过自动化回归验证，真实会话尚待复验。L01–L12 的逐项结果、测试输入来源、缺陷及复测证据见[真实会话验收记录](live-validation-results.md)。其他平台或需要真人决定的复验可按[人工验收指南](local-validation.md)执行。

## 已知限制和待验证事项

后续改进统一列在 [TODO List](../README.md#todo-list)。以下说明当前行为、证据和使用限制。

### 跨 Task 会话重复绑定

同一项目内，一个原生会话应只参与一个独立需求。已在临时工作区用模拟参与者复现两种例外。

| 场景 | 观察结果 |
| --- | --- |
| 两个进程用相同的 `platform` 和 `session_id`，以不同操作 ID 并发 `open` | 两次操作可能都成功，两个 Task 的 `participants.json` 中出现同一会话。 |
| 会话已在 Task A 登记，Task B 的参与者只登记了相同平台，再通过 `identity update` 仅补填该 `session_id` | 更新可以成功，最终两个 Task 的平台和会话 ID 相同。 |

顺序执行两次携带相同完整身份的跨 Task `join` 时，第二次会返回 `CLAIM_CONFLICT`。[现有 T02 用例](../tests/integration/test_storage.py)覆盖该顺序路径。当前 `tea_flow.service.require_session` 的跨任务检查与目标 Task 的登记分开执行，部分更新时只检查本次提交的身份字段。

**新需求使用新会话，恢复时沿用原 Task 和 participant ID。** 同一会话串行登记。补录身份前核对已有任务，一并提供已知的 `platform` 和 `session_id`，不要猜测缺失字段。不同 Task 即使使用不同会话，共享源码时仍需协调写入。

### 适用环境与验证边界

- 文件协作适用于同一绝对路径和支持 flock、原子替换的本地 Linux 文件系统。此次运行验证了本机文件系统的多进程与进程中断恢复。断电、网络文件系统和 Windows/WSL 混合原生写入未做验证。
- [业务快照](protocol.md#源码快照)记录内容清单。外部编辑器在两次检查间改动后恢复原内容、与写入者同时修改同一行等情况，需结合实际工作区人工判断。
- 身份描述、用户回答来源、初审独立性及其他 Skill 的语义判断依赖参与者如实登记。文件工具可以校验引用、授权和阶段，无法认证真人输入或拦截不遵守协议的直接编辑。
- [多视角审查](../references/roles.md#按风险选择审查视角)通过角色文档指导。CLI 校验人数与流程条件。独立会话仍可能有共同盲区，测试记录、讨论共识和流程完成都不能单独证明业务正确性。
- 历史实测验证了 Codex CLI 的项目 Skill 发现、原生会话标识、标题修改、上下文压缩后的恢复和显式 resume。真人选择器操作及其他平台的原生行为仍待验证。
- 当前包声明 Python 3.10+，本次实测解释器版本为 3.14.6。Git 子模块等非普通业务文件需明确排除或单独安排范围。大型工作树清单及超长事件历史的吞吐量未做基准测试。
- 心跳、跨 Task 源码调度与分布式同步不在 v1 范围内。平台加载、账号、模型、全局规范与其他 Skill 配置由用户自行管理。
