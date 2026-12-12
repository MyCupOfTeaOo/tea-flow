"""看板演示。用固定的协作输入走 CLI 的命令处理流程，不依赖真实项目或模型。"""
from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory

from .artifacts import project_root
from .model import require
from .service import execute


PEOPLE = {
    "designer": ("需求设计", "Codex", "gpt-5.4", "high"),
    "contract": ("契约查漏", "AGY", "Gemini 3 Pro", "high"),
    "edge": ("边界查漏", "Codex", "gpt-5.3-codex", "xhigh"),
    "core": ("协议实现", "Codex", "gpt-5.4", "high"),
    "ui": ("看板开发", "AGY", "Gemini 3 Flash", "medium"),
    "docs": ("文档维护", "Codex", "gpt-5.3-codex", "medium"),
    "design-auditor": ("设计审计", "Codex", "gpt-5.3-codex", "high"),
    "bug-reviewer": ("缺陷审查", "AGY", "Gemini 3 Pro", "high"),
    "reporter": ("审查主持", "Codex", "gpt-5.4", "medium"),
}


class Scenario:
    def __init__(self, root, key, title, goal, scope, mode="full", **options):
        self.root, self.key, self.goal = root, key, goal
        self.people, self.claims = {}, {}
        data = dict(title=title, requirements=goal, scope=scope, mode=mode, baseline="Tea Flow 演示", **options)
        # 固定创建操作 ID，重新启动演示后仍可用原链接定位同一案例。
        self.task = execute(root, None, None, "open", data, "tea-flow-demo-" + key)["task_id"]

    def run(self, who, command, **data):
        actor = self.people[who] if who else None
        return execute(self.root, self.task, actor, command, data)["result"]

    def claim(self, who, role=None, scope="persistent", **options):
        if who not in self.people:
            name, platform, model, effort = PEOPLE[who]
            identity = dict(agent_name=name, platform=platform, model=model, reasoning_effort=effort,
                            session_id=f"demo-{self.key}-{who}")
            self.people[who] = self.run(None, "join", identity=identity)["participant_id"]
        claim = self.run(who, "claim", role=role or who, scope=scope, **options)
        self.claims[who] = claim["claim_id"]

    def begin(self, who, **options):
        return self.run(who, "begin", claim_id=self.claims[who], **options)["execution_id"]

    def approve(self, who="designer", **options):
        [question] = self.run(None, "monitor")["pending"]
        self.run(who, "interaction answer", interaction_id=question["interaction_id"],
                 source="explicit_user_response", user_evidence="演示答复，同意本次申请。",
                 answer=dict(option_id="approve", **options))

    def review(self, who, body, **options):
        eid = self.begin(who, independence="independent", independence_basis="独立的模拟审查会话")
        return self.run(who, "review submit", execution_id=eid, body=body, **options)

    def conclude(self, host, submissions, summary):
        for who, review, message in submissions:
            self.run(who, "review discussion-done", execution_id=review["execution_id"], body=message)
        chair = self.run(None, "monitor")["discussion"]
        self.run(host, "review conclude", claim_id=chair["claim_id"], batch_id=chair["batch_id"], body=summary)

    def plan(self, design, checks, parts=None):
        self.claim("designer")
        self.run("designer", "execution submit", execution_id=self.begin("designer"), body=self.goal)
        self.run("designer", "design submit", execution_id=self.begin("designer"), body=design)
        submissions = []
        for who, check in zip(("contract", "edge"), checks):
            self.claim(who, "design-reviewer", scope="once")
            review = self.review(who, f"# {PEOPLE[who][0]}\n\n{check}")
            submissions.append((who, review, "同意将这项检查写入验收条件。"))
        self.conclude("designer", submissions, "两项检查均已采纳，随设计定稿一并提交审批。")
        final = design + "\n\n## 验收条件\n\n- " + "\n- ".join(checks)
        options = dict(implementation_plan=parts) if parts else {}
        self.run("designer", "design submit", execution_id=self.begin("designer"), body=final,
                 change_type="editorial", reason="将已讨论的检查项整理成清单，方案不变。", **options)

    def reserve_review(self):
        self.claim("design-auditor", scope="once")
        self.claim("bug-reviewer", scope="once", target="next")
        self.claim("reporter")

    def submit(self, who, eid, path, body, check, **options):
        tests = [dict(status="passed", command=check, evidence="演示用固定结果，未运行真实测试。")]
        self.run(who, "execution submit", execution_id=eid, paths=[path], body=body,
                 writes_stopped=True, tests=tests, **options)


def planning(root):
    t = Scenario(root, "guide", "会话恢复指南", "让新成员按任务编号和参与者编号恢复原会话。",
                 ["docs/skill-guide.md"], mode="design")
    t.plan("# 恢复协作\n\n先用 monitor 核对职责，再用 next 检查待办。",
           ["保留原参与者编号。", "无法确认原会话时，提示用户选择恢复或新建。"])
    t.approve()
    t.approve()

    t = Scenario(root, "retry", "命令行帮助示例", "为五种工作流入口补充最小命令示例。",
                 ["docs/usage.md"], mode="design")
    t.claim("designer")
    t.run("designer", "execution fail", execution_id=t.begin("designer"), reason="样例漏掉了局部审查入口。")
    eid = t.begin("designer")
    t.run("designer", "progress", execution_id=eid, body="已补齐五种入口，正在核对各入口需要提供的参数。")
    t.run("designer", "interaction create", scope="execution", ids=[eid],
          question="帮助页是否也要给出从标准输入读取 JSON 的示例？")

    t = Scenario(root, "discussion", "审查报告目录", "让读者按审查轮次查找历史报告。",
                 ["src/tea_flow/static/app.js"], mode="implement",
                 design="# 报告目录\n\n按轮次列出独立报告和汇总报告，保留报告编号。")
    t.claim("designer")
    t.approve()
    t.claim("contract", "design-reviewer", scope="once")
    t.claim("edge", "design-reviewer", scope="once")
    first = t.review("contract", "建议以报告编号关联历史版本，标题只用于展示。")
    t.review("edge", "补审可以属于同一轮，需保留批次编号来区分。")
    t.run("contract", "review discussion-done", execution_id=first["execution_id"],
          body="同意按轮次分组，组内保留批次编号。")


def reviews(root):
    t = Scenario(root, "dependency", "任务锁释放检查", "检查命令中断后能否再次读取同一任务。",
                 ["src/tea_flow/store.py"], mode="bug-review")
    t.claim("reporter")
    t.approve("reporter")
    t.claim("bug-reviewer")
    eid = t.begin("bug-reviewer", independence="independent", independence_basis="独立的模拟审查会话")
    t.run("bug-reviewer", "progress", execution_id=eid, body="已核对正常退出，异常中断样例等待主持人澄清。")
    t.run("bug-reviewer", "message append", execution_id=eid, type="clarification_request",
          to=["reporter"], blocking=True, body="请确认是否需要覆盖等待锁期间收到中断的情况。")

    t = Scenario(root, "collect", "独立审查可见范围", "审查收集期间保护各成员的独立意见。",
                 ["src/tea_flow/service.py"], mode="review", design="同轮意见在联合讨论开始时才公开。")
    t.reserve_review()
    t.approve("reporter")
    t.review("design-auditor", "已核对初稿隔离规则，收集期隐藏正文与关联发现。")
    eid = t.begin("bug-reviewer", independence="independent", independence_basis="独立的模拟审查会话")
    t.run("bug-reviewer", "progress", execution_id=eid, body="正在检查同波次补审时的可见范围。")


def recheck(root):
    path = "src/tea_flow/web.py"
    t = Scenario(root, "ports", "看板端口自动递增", "默认监听本机 3000 端口，遇到占用时逐个尝试下一个端口。", [path])
    t.plan("# 本机端口选择\n\n直接绑定候选端口。只有地址已被占用时才递增，其他错误原样返回。",
           ["两个端口连续被占用时选择第三个。", "到达 65535 后停止，不回绕。"])
    t.approve()
    t.claim("core", "implementer")
    t.submit("core", t.begin("core"), path, "增加候选端口循环，启动时输出实际地址。", "连续端口占用用例")
    for role in ("reporter", "design-auditor", "bug-reviewer"):
        t.claim(role)
    audit = t.review("design-auditor", "本机监听范围与设计一致，启动提示显示实际端口。")
    issue = dict(title="端口上限被占用时越界", scenario="从已被占用的 65535 开始监听",
                 actual="继续尝试 65536", expected="提示没有可用端口并停止",
                 impact="用户收到难以理解的越界异常", suggestion="在合法端口范围内重试",
                 verification="占用最后一个端口后启动看板", evidence=[dict(path=path, line=1)],
                 severity="P2", category="bug", scope="introduced")
    bug = t.review("bug-reviewer", "最后一个端口被占用时，重试超出了合法范围。", findings=[issue])
    ids = bug["findings"]
    t.conclude("reporter", [("design-auditor", audit, "超过端口上限时应明确停止。"),
                            ("bug-reviewer", bug, "建议补齐上限被占用的回归用例。")], "确认一项 P2 缺陷，申请修复。")
    t.run("reporter", "report submit", execution_id=t.begin("reporter"), finding_ids=ids,
          body="# 首轮审查\n\n普通端口冲突处理符合预期。请限制重试上限，补齐最后一个端口被占用的验证。")
    t.approve("reporter", finding_ids=ids)
    # 原实施会话再认领修复职责，保留相同的参与者和会话编号。
    t.claim("core", "fixer")
    t.submit("core", t.begin("core"), path, "限制候选端口范围，并在耗尽时返回明确提示。", "端口上限回归用例",
             fixes={ids[0]: "候选端口不超过 65535。"})
    audit = t.review("design-auditor", "复核监听范围和重试条件，均与设计一致。")
    bug = t.review("bug-reviewer", "上限场景复核通过。", verifications=[
        dict(finding_id=ids[0], outcome="resolved", evidence="65535 被占用后直接返回端口耗尽提示。")])
    t.conclude("reporter", [("design-auditor", audit, "设计约束已满足。"),
                            ("bug-reviewer", bug, "原问题复核通过。")], "同意关闭原缺陷，提交交付确认。")
    t.run("reporter", "report submit", execution_id=t.begin("reporter"), finding_ids=ids,
          body="# 端口选择复审\n\n**首轮 1 项缺陷已验证关闭。** 看板仍只监听本机地址。\n\n"
               "## 复核结果\n\n- 3000 可用时直接启动。\n- 3000、3001 均被占用时选择 3002。\n"
               "- 65535 被占用时停止重试，明确提示端口耗尽。\n\n## 结论\n\n建议确认交付。以上结果为演示输入。")


def implementation(root):
    t = Scenario(root, "vacancy", "报告原文复制", "在审查报告页提供复制 Markdown 原文的操作。",
                 ["src/tea_flow/static/app.js"])
    t.plan("# 复制报告原文\n\n读取用户选中的公开版本，复制时保留原始排版。",
           ["保留换行和代码块。", "剪贴板权限不足时允许手动选择原文。"])
    t.approve()
    t.claim("bug-reviewer", scope="once")
    t.claim("reporter")

    api, ui, guide = "src/tea_flow/dashboard.py", "src/tea_flow/static", "docs/usage.md"
    t = Scenario(root, "parallel", "按会话筛选执行记录", "在执行列表中用会话 ID 查找该会话参与的所有职责。",
                 [api, ui, guide])
    t.plan("# 执行记录检索\n\n- 数据层保留参与者标识。\n- 页面按会话 ID 筛选。\n- 文档补充示例。",
           ["同一会话的多个职责都应命中。", "会话 ID 未登记时保留参与者编号。"],
           [dict(name="查询与会话关联", paths=[api]), dict(name="执行列表筛选", paths=[ui]),
            dict(name="命令示例与说明", paths=[guide])])
    t.approve()
    t.reserve_review()
    for i, who in enumerate(("core", "ui", "docs"), 1):
        t.claim(who, "implementer", assignment=i)
    core_id, ui_id, docs_id = t.begin("core"), t.begin("ui"), t.begin("docs")
    t.submit("docs", docs_id, guide, "补充按会话 ID 查找实施与修复职责的示例。", "文档示例检查")
    t.run("docs", "message append", body="示例已补充。请用同一会话先实施再修复的案例核对检索结果。")
    t.run("core", "progress", execution_id=core_id, body="已关联参与者和原生会话，正在核对多职责记录。")
    t.run("ui", "progress", execution_id=ui_id, body="完整 ID 已支持精确匹配，等待确认缩写搜索规则。")
    t.run("ui", "interaction create", scope="execution", ids=[ui_id],
          question="是否支持按会话 ID 的末几位搜索？多个会话命中时将全部列出。")

    t = Scenario(root, "claims", "流程图展示提前认领", "进入后续阶段前就能看到已认领的会话、模型和思考程度。",
                 [api, "src/tea_flow/static/flow.js"])
    t.claim("core", "implementer")
    t.plan("# 提前认领\n\n读取有效认领并关联成员当前身份，在全流程图中标出对应的后续节点。",
           ["认领不增加进入和执行次数。", "同一认领覆盖多个节点时，顶部清单只列一次。"],
           [dict(name="认领与身份关联", paths=[api]), dict(name="流程图节点和定位", paths=["src/tea_flow/static/flow.js"])])
    t.claim("ui", "implementer", assignment=2)
    t.reserve_review()


@contextmanager
def demo_project():
    with TemporaryDirectory(prefix="tea-flow-demo-") as folder:
        root = Path(folder).resolve() / "tea-flow（演示）"
        root.mkdir()
        # TMPDIR 可能设在某个仓库内，不能让 CLI 向上发现并读写那个项目。
        require(project_root(root) == root, "临时目录指向其他项目，请将 TMPDIR 指向独立目录后重试")
        planning(root)
        reviews(root)
        recheck(root)
        implementation(root)
        yield root
