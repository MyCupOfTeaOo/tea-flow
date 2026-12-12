"""通过公开命令在临时工作树内运行协议；业务报告由固定测试输入提供。"""
import json
import os
import subprocess
import sys
from pathlib import Path

from tea_flow.service import execute


def identity(n):
    return dict(platform="same", agent_name="测试参与者", account_nickname="work", model="same-model", session_id=n)


def call(root, task, actor, cmd, data, cli=False):
    if cli:
        args = [sys.executable, "-m", "tea_flow", "--project", str(root), "--json"]
        if task:
            args += ["--task", task]
        if actor:
            args += ["--participant", actor]
        env = dict(os.environ, PYTHONPATH=str(Path(__file__).resolve().parents[1] / "src"))
        p = subprocess.run(args + cmd.split() + ["--input", "-"], input=json.dumps(data), text=True, capture_output=True, env=env)
        assert p.returncode == 0, (cmd, data, p.stderr)
        return json.loads(p.stdout)["result"]
    return execute(str(root), task, actor, cmd, data)["result"]


class Task:
    def __init__(self, root, cli=False, **args):
        self.root, self.cli, self.task = root, cli, None
        subprocess.run(["git", "init", "-q", str(root)], check=True)
        self.task = self.run("open", None, title="库存汇总", requirements="按品类汇总库存", **args)["task_id"]
        self.path = root / ".tea-flow" / self.task
        self.people = {}
        self.claims = {}

    def run(self, cmd, who=None, **fields):
        return call(self.root, self.task, who, cmd, fields, self.cli)

    def load(self, name):
        return json.loads((self.path / name).read_bytes())

    @property
    def s(self):
        return self.load("state.json")

    def join(self, name):
        p = self.run("join", identity=identity(name))["participant_id"]
        self.people[name] = p
        return p

    def claim(self, role, name=None, scope="persistent", **kw):
        name = name or role
        p = self.people.get(name) or self.join(name)
        c = self.run("claim", p, role=role, scope=scope, **kw)
        self.claims[name] = c["claim_id"]
        return p

    def begin(self, name, **kw):
        return self.run("begin", self.people[name], claim_id=self.claims[name], **kw)["execution_id"]

    def answer(self, iid=None, who=None, option="approve", **extra):
        i = iid or self.s["pending_interactions"][-1]
        return self.run("interaction answer", who or next(iter(self.people.values())), interaction_id=i,
                        source="explicit_user_response", user_evidence="用户明确选择 " + str(option) + str(extra),
                        answer=dict(option_id=option, **extra))

    def requirements(self):
        p = self.claim("designer")
        eid = self.begin("designer")
        self.run("execution submit", p, execution_id=eid, body="需求：库存按品类求和。")

    def design(self):
        self.requirements()
        self.run("design submit", self.people["designer"], execution_id=self.begin("designer"), body="同品类数量相加。")

    def review(self, name, findings=(), **kw):
        eid = self.begin(name, independence="independent", independence_basis="独立测试上下文")
        return self.run("review submit", self.people[name], execution_id=eid, body="审阅了库存汇总代码与约束。", findings=list(findings), **kw)

    def done(self, ex):
        return self.run("review discussion-done", ex["participant_id"], execution_id=ex["execution_id"], body="已核对证据，讨论完成。")

    def companions(self):
        """在当前批次补齐独立测试会话，留给用例控制讨论和主持时机。"""
        view = self.run("monitor")
        if not view["discussion"]["participant_id"]:
            self.claim(view["discussion"]["role"])
            view = self.run("monitor")
        extra = []
        for b in view["batches"]:
            if b["batch_id"] not in view["state"]["active_batches"]:
                continue
            for i in range(b["missing"]):
                name = f"{b['role']}-peer-{i}"
                if name in self.claims and self.load("claims.json")[self.claims[name]]["status"] == "active":
                    name += "-" + b["batch_id"]
                self.claim(b["role"], name, "once", target=b["batch_id"])
                extra.append(self.review(name))
        return extra

    def conclude(self):
        chair = self.run("monitor")["discussion"]
        return self.run("review conclude", chair["participant_id"], claim_id=chair["claim_id"],
                        batch_id=chair["batch_id"], body="主持人核对全部审查意见、争议和讨论结论。")

    def finish_reviews(self, *reviews):
        for ex in (*reviews, *self.companions()):
            self.done(ex)
        self.conclude()

    def design_gate(self):
        self.design()
        self.claim("design-reviewer")
        self.finish_reviews(self.review("design-reviewer"))
        self.run("design submit", self.people["designer"], execution_id=self.begin("designer"), body="同品类数量相加。")

    def implement(self, test_status="passed"):
        self.design_gate()
        self.answer()
        p = self.claim("implementer")
        eid = self.begin("implementer")
        (self.root / "stock.py").write_text("def total(items):\n    return sum(items)\n")
        self.run("execution submit", p, execution_id=eid, body="完成汇总。", writes_stopped=True, paths=["stock.py"],
                 tests=[dict(command="样例验证", status=test_status, evidence="固定业务证据输入")])

    def direct(self):
        self.join("operator")
        self.answer()

    def wave(self, findings=(), fixes=()):
        exs = []
        for role in ("design-auditor", "bug-reviewer"):
            if role not in self.claims:
                self.claim(role)
            exs.append(self.review(role, findings, verifications=fixes if role == "bug-reviewer" else []))
        self.finish_reviews(*exs)
        return exs

    def report(self, ids=()):
        if "reporter" not in self.claims:
            self.claim("reporter")
        return self.run("report submit", self.people["reporter"], execution_id=self.begin("reporter"),
                        body="汇总独立审查范围、来源与复核证据。", finding_ids=list(ids))

    def claim_fixer(self, owner="implementer"):
        if owner in self.people:
            self.people["fixer"] = self.people[owner]
        return self.claim("fixer")

    def fix(self, ids, paths=None):
        if "fixer" not in self.claims:
            self.claim_fixer()
        eid = self.begin("fixer")
        return self.run("execution submit", self.people["fixer"], execution_id=eid, body="修复已批准条目。",
                        writes_stopped=True, paths=paths if paths is not None else ["stock.py"], fixes={fid: "逐项修复记录" for fid in ids},
                        tests=[dict(command="样例回归", status="passed", evidence="固定业务证据输入")])


def finding(**kw):
    row = dict(title="空库存的结果", scenario="无库存项", actual="返回空值", expected="返回零", impact="调用者不能求和",
               suggestion="处理空集合", verification="运行空输入用例", evidence=[{"path": "stock.py", "line": 1}],
               severity="P2", category="bug", scope="introduced")
    return dict(row, **kw)
