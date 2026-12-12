"""从单次只读快照生成项目看板，浏览器不接触原始协议表和任意文件路径。"""
from collections import Counter

from . import monitor
from .context import Context
from .model import Error, PHASE_ROLE, REVIEW_HOSTS, REVIEWERS, require
from .service import check_view, drift, visible_messages
from .store import Store, lock, safe, task_dir
from .workflow import code_roles

AGENT_FIELDS = ("participant_id", "platform", "agent_name", "model", "reasoning_effort")


def fields(row, *keys):
    return {key: row.get(key) for key in keys}


class FlowHistory:
    """按提交顺序归集阶段、分支和启动身份。同阶段添加成员或重试不会重复计入进入次数。"""

    def __init__(self):
        self.visits = []
        self.entries = Counter()
        self.starts = Counter()
        self.agents = {}
        self.executions = set()
        self.questions = set()
        self.waits = {}
        self.lifecycle = None

    def record(self, event, db):
        state, changes = db["state"], event["changes"]
        phase = "entry" if state.get("entry_confirmed") is False else state["phase"]
        previous = self.visits[-1] if self.visits else None
        reopened = self.lifecycle in ("closed", "completed") and state["lifecycle"] == "active"
        self.lifecycle = state["lifecycle"]
        wave = state.get("current_wave_id")
        if (not previous or previous["phase"] != phase or reopened or
                phase == "code_review" and previous["wave_id"] != wave):
            self.entries[phase] += 1
            # 补审归来时可能直接接续被挂起的原执行，不能把它算成一次新的启动。
            resumed = [eid for eid in state.get("active_executions", []) if eid in self.executions
                       and db["executions"][eid]["phase"] == phase]
            self.visits.append(dict(seq=event["seq"], phase=phase, number=self.entries[phase],
                                    at=event.get("at"), wave_id=wave, reopened=reopened,
                                    executions=resumed, interactions=[], batches=[]))
        visit = self.visits[-1]
        for bid in state.get("active_batches", []):
            if bid not in visit["batches"]:
                visit["batches"].append(bid)
        for iid in changes.get("interactions", {}):
            if iid not in self.questions:
                self.questions.add(iid)
                visit["interactions"].append(iid)
        for eid, ex in changes.get("executions", {}).items():
            if eid not in self.executions:
                self.executions.add(eid)
                visit["executions"].append(eid)
            # Reviewer 可以先预留执行再修改身份。只在第一次实际启动时取身份快照。
            if ex.get("started_at") and eid not in self.agents:
                self.agents[eid] = fields(db["participants"][ex["participant_id"]], *AGENT_FIELDS)
                self.starts[ex["phase"]] += 1
            # 仅按已提交的状态转换标注等待区间，未开工的预留不计时，也不读取定向消息。
            if ex.get("started_at") and event.get("at"):
                waits = self.waits.setdefault(eid, [])
                if waits and not waits[-1].get("end"):
                    if waits[-1]["status"] == ex["status"]:
                        continue
                    waits[-1]["end"] = ex.get("finished_at") or event["at"]
                if ex["status"] in ("waiting_for_user", "waiting_for_dependency", "stop_requested", "paused"):
                    waits.append(dict(status=ex["status"], start=event["at"]))


def execution_view(ctx, execution_id, detail, history):
    ex = ctx.row("executions", execution_id)
    item = fields(ex, "execution_id", "phase", "role", "status", "started_at", "finished_at",
                  "assignment", "round", "batch_id", "discussion_done")
    item["agent"] = history.agents.get(execution_id)
    if detail:
        # 不把执行的原始输出或定向消息带到页面，报告和进度均通过公开消息关联。
        item.update(fields(ex, "failure", "skip_reason", "write_paths", "paths", "retry_of", "claim_id", "wave_id"))
        item["waits"] = history.waits.get(execution_id, [])
        item["dependency_count"] = len(ex["dependencies"])
        for table in ("requirement_versions", "versions"):
            for v in ctx.rows(table):
                if v["path"] == ex.get("result_artifact"):
                    item["document_id"] = f'{table}-{v["version"]}'
    return item


def activity(ctx, messages):
    task = ctx.db["task"]
    yield dict(type="open", timestamp=task["created_at"], participant_id=task.get("created_by"))
    for c in ctx.rows("claims"):
        yield dict(type="claim", timestamp=c["created_at"], **fields(c, "claim_id", "participant_id", "role"))
    for e in ctx.rows("executions"):
        if e["started_at"]:
            yield dict(type="begin", timestamp=e["started_at"], **fields(e, "execution_id", "participant_id", "role", "phase"))
        if e["status"] == "failed" and e["finished_at"]:
            yield dict(type="failed", timestamp=e["finished_at"], **fields(e, "execution_id", "participant_id", "role", "phase"))
        if e["role"] == "designer" and e["status"] == "completed":
            yield dict(type="submit", timestamp=e["finished_at"], **fields(e, "execution_id", "participant_id", "role", "phase"))
    for i in ctx.rows("interactions"):
        yield dict(type="question", timestamp=i["created_at"], participant_id=i["created_by"],
                   **fields(i, "interaction_id", "phase"))
    for d in ctx.rows("decisions"):
        yield dict(type="answer", participant_id=d["recorded_by"], **fields(d, "timestamp", "interaction_id", "decision_id"))
    yield from messages


def interactions(ctx, detail):
    answers = {}
    if detail:
        for d in ctx.rows("decisions"):
            answers.setdefault(d["interaction_id"], []).append(
                fields(d, "decision_id", "answer", "timestamp", "recorded_by", "supersedes", "confirmed_by"))
    for row in ctx.rows("interactions"):
        item = fields(row, "interaction_id", "kind", "question", "status", "phase", "created_by", "created_at",
                      "duplicate_of", "scope", "options", "recommendation", "answer")
        if row.get("decision_id"):
            item["answered_at"] = ctx.row("decisions", row["decision_id"])["timestamp"]
        if detail:
            item.update(fields(row, "cancelled_by", "successor_claim_id", "apply_on_resume"))
            item["decisions"] = answers.get(row["interaction_id"], [])
        yield item


def documents(ctx):
    yield dict(id="initial", type="initial", body=ctx.store.file_bytes("requirements/initial.md").decode())
    for table in ("requirement_versions", "versions"):
        for version in ctx.rows(table):
            yield dict(id=f'{table}-{version["version"]}', type=table, version=version["version"],
                       **fields(version["author"], *AGENT_FIELDS),
                       body=ctx.store.file_bytes(version["path"]).decode())


def claim_preview(ctx, view, history):
    """只投影有效认领。实际批次成员、执行资格和审查人数仍由协议决定。"""
    phases = list(view["phases"])
    remaining = [ph for ph in phases[phases.index(ctx.s["phase"]):] if view["phases"][ph] != "outside_scope"]
    upcoming = {ph for ph in remaining if not history.entries[ph]}
    reserved, later = {}, []
    used = {e["claim_id"] for e in ctx.rows("executions")}
    underway = {ctx.row("executions", eid)["claim_id"] for eid in ctx.s["active_executions"]}
    assignments = {"implementer": (view["implementation"] or {}).get("assignments"), "fixer": view["repairs"]}
    for c in ctx.claims():
        role, cid = c["role"], c["claim_id"]
        if role in REVIEWERS:
            # 已创建的批次以实际预留的 Execution 为准。指定未来编号的认领不能占用未定的批次。
            if cid in used or c["target"] in ctx.db["batches"]:
                continue
            phase = "design_review" if role == "design-reviewer" else "code_review"
            if (phase not in upcoming or c["target"] not in ("current", "next")
                    or phase == "code_review" and role not in code_roles(ctx)):
                later.append(cid)
            else:
                reserved.setdefault(phase, []).append(cid)
            continue

        if role in assignments:
            parts, number = assignments[role], c.get("assignment", 1)
            # 多人分工以 Monitor 的实际编号和状态为准，定稿前只允许预认领第一份。
            if parts and not any(p["assignment"] == number and p["status"] == "claimed" for p in parts):
                continue
            if not parts and number != 1:
                continue
        for phase in remaining:
            if phase in upcoming and REVIEW_HOSTS.get(phase) == role:
                reserved.setdefault(phase, []).append(cid)
            if PHASE_ROLE.get(phase) != role:
                continue
            if phase in upcoming or (phase == ctx.s["phase"] and cid not in underway):
                reserved.setdefault(phase, []).append(cid)
            # 单次设计者完成当前执行后释放，不能同时预填后续设计节点。
            if c["scope"] == "once":
                break
    return dict(by_phase=reserved, later=later)


def snapshot(root, task_id, detail=False):
    path = task_dir(root, task_id)
    history = FlowHistory()
    with lock(path):
        store = Store(path, on_replay=history.record)
        ctx = Context(store, None)
        task, state = ctx.db["task"], ctx.s
        require(task["project_root"] == str(root) and task["task_id"] == task_id,
                "项目路径或任务编号与登记信息不同", "INPUT_CHANGED")
        check_view(ctx, drift(ctx))

    # 日志已重放到独立内存，正文是按哈希寻址的不可变内容，读取时不占用写入锁。
    view = monitor.view(ctx)
    people = []
    for p in view["participants"]:
        # 原生会话一经绑定就不能改写，按参与者提供一次，历史执行和报告通过 participant_id 关联。
        person = fields(p, *AGENT_FIELDS, "session_id", "status")
        person["executions"] = [execution_view(ctx, e["execution_id"], detail, history) for e in p["executions"]]
        if detail:
            person.update(updated_at=p["updated_at"],
                          claims=[fields(c, "claim_id", "role", "status", "assignment", "scope", "target",
                                         "after_batch", "created_at") for c in p["claims"]])
        people.append(person)

    messages, reports = [], []
    versions = {r["execution_id"]: r for r in ctx.rows("reports")}
    public = list(visible_messages(ctx))
    visible_reviews = {m["execution_id"] for m in public if m["type"] == "review_result"}
    findings = [f for f in ctx.rows("findings") if f["source_execution_id"] in visible_reviews] if detail else []
    visible_ids = {f["finding_id"] for f in findings}
    for m in public:
        item = fields(m, *AGENT_FIELDS, "message_id", "type", "timestamp", "phase", "role",
                      "execution_id", "batch_id", "review_round")
        ex = ctx.db["executions"].get(m["execution_id"], {})
        if m["type"] in ("report", "review_result"):
            report = versions.get(m["execution_id"], {})
            item.update(report_id=report.get("report_id"), wave_id=ex.get("wave_id"), status=ex.get("status"))
            reports.append(item)
        if detail:
            item["body"] = store.blob(m["body_sha256"]).decode()
            if m["type"] in ("implementation_result", "fix_result"):
                item["tests"] = ex.get("tests", [])
            # 证据仅挂在可见的消息上。重新进入收集期时，旧的修复结果不能带出隐藏的发现。
            if m["type"] == "fix_result":
                item["fixes"] = {key: text for key, text in ex.get("fixes", {}).items() if key in visible_ids}
            if m["type"] == "review_result":
                item["verifications"] = [v for v in ex.get("verifications", []) if v["finding_id"] in visible_ids]
            if m["type"] == "report":
                item["finding_ids"] = [key for key in report.get("finding_ids", []) if key in visible_ids]
        messages.append(item)

    feed = sorted(activity(ctx, messages), key=lambda row: row["timestamp"], reverse=True)
    questions = list(interactions(ctx, detail))
    result = dict(**fields(task, "task_id", "title", "created_at"), updated_at=store.updated_at or task["created_at"],
                  **fields(state, "mode", "phase", "lifecycle", "gate", "revision", "entry_confirmed"),
                  phases=view["phases"], people=people, warnings=store.warnings,
                  phase_entries=history.entries, execution_starts=history.starts,
                  collecting=any(b["state"] == "collecting" and b["batch_id"] in state["active_batches"]
                                 for b in view["batches"]))
    if not detail:
        result.update(pending=[fields(q, "question", "interaction_id", "created_at", "created_by", "phase")
                               for q in questions if q["status"] == "waiting_for_user"],
                      reports=reports, activity=feed[:6])
        return result

    result.update(activity=feed, interactions=questions, documents=list(documents(ctx)), scope=task["scope"],
                  visits=history.visits, claim_preview=claim_preview(ctx, view, history),
                  code_review_roles=code_roles(ctx),
                  findings=findings,
                  **fields(view, "batches", "discussion", "implementation", "repairs", "missing_role", "risks"),
                  **fields(state, "design_version", "approval_id", "snapshot_id", "fix_rounds_started",
                           "fix_rounds_completed", "max_fix_rounds", "active_batches", "active_executions", "report_id"))
    return result


def overview(root):
    base = safe(root, ".tea-flow")
    tasks, errors = [], []
    if base.is_dir():
        for path in sorted(base.iterdir()):
            try:
                if path.name.startswith(".") or not path.is_dir():
                    continue
                tasks.append(snapshot(root, path.name))
            except (Error, OSError, ValueError, KeyError, TypeError, AttributeError, RuntimeError) as exc:
                errors.append(dict(task_id=path.name, message=str(exc) if isinstance(exc, Error) else "任务数据不可读"))
    tasks.sort(key=lambda task: task["updated_at"], reverse=True)
    return dict(project=root.name or str(root), tasks=tasks, errors=errors)
