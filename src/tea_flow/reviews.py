from .claims import enroll
from .model import ACTIVE, REVIEWERS, enum, inputs, needed, now, require

INVALID = ("cancelled", "skipped", "failed", "stale", "stopped")


def batch(ctx, role, wid):
    b = ctx.add("batches", "B", "batch_id", wave_id=wid, role=role, phase=ctx.s["phase"], input=inputs(ctx.db),
                state="collecting", members=[], recommended_count=3, min_completed=1, sealed_at=None,
                discussion_refs=[], expected_count=ctx.db["task"]["config"]["review_expected_counts"].get(role))
    ctx.s["active_batches"].append(b["batch_id"])
    for claim in ctx.claims(role=role):
        enroll(ctx, b, claim)
    return b


def start_review(ctx, roles):
    s = ctx.s
    require(roles and set(roles) <= set(REVIEWERS), "无效审查职责")
    design = roles == ["design-reviewer"]
    require(design or "design-reviewer" not in roles, "设计查漏与代码审查使用不同输入")
    s.update(active_batches=[], phase="design_review" if design else "code_review", current_wave_id=None)
    wid = None
    if not design:
        w = ctx.add("waves", "W", "wave_id", input=inputs(ctx.db), roles=list(roles), batches=[], status="collecting")
        wid = w["wave_id"]
        s["current_wave_id"] = wid
    for role in roles:
        batch(ctx, role, wid)
    if wid:
        w["batches"] = list(s["active_batches"])


def reconcile(ctx):
    s = ctx.s
    if not s["active_batches"] or s["phase"] not in ("code_review", "design_review") or s["lifecycle"] != "active" or s["stop_action"] or s.get("invalidated"):
        return
    batches = [ctx.row("batches", key) for key in s["active_batches"]]
    for b in batches:
        members = [ctx.row("executions", e) for e in b["members"]]
        valid = [e for e in members if e["status"] not in INVALID]
        if (len(valid) < (b["expected_count"] or 1) or any(e["status"] not in ("submitted", "completed") for e in valid)
                or ctx.blocked(batch=b["batch_id"]) or any(ctx.blocked(e["execution_id"], b["batch_id"]) or e["dependencies"] for e in valid)):
            return
    if any(b["state"] == "collecting" for b in batches):
        for b in batches:
            b.update(state="discussing", sealed_at=b["sealed_at"] or now())
        if s["current_wave_id"]:
            ctx.row("waves", s["current_wave_id"])["status"] = "discussing"
    if any(c["status"] in ("open", "disputed") for c in ctx.rows("conflicts")):
        return
    valid = [ctx.row("executions", eid) for b in batches for eid in b["members"]
             if ctx.row("executions", eid)["status"] not in INVALID]
    if all(e.get("discussion_done") for e in valid):
        for b in batches:
            b["state"] = "settled"
        for e in valid:
            ctx.finish(e)
        s["last_batches"] = s["active_batches"]
        s["active_batches"] = []
        if s["current_wave_id"]:
            ctx.row("waves", s["current_wave_id"])["status"] = "settled"
            s["phase"] = "report"
        else:
            s["phase"] = "design_revision"


def add_finding(ctx, ex, data, message):
    fields = ("title", "scenario", "actual", "expected", "impact", "suggestion", "verification")
    values = {k: needed(data, k) for k in fields}
    evidence = data.get("evidence")
    require(isinstance(evidence, list) and evidence and all(isinstance(x, (dict, str)) and x for x in evidence),
            "发现需要可核对的证据")
    category = enum(data.get("category"), ("design_gap", "design_mismatch", "engineering_quality", "bug"))
    scope = enum(data.get("scope"), ("introduced", "exposed_existing", "unrelated_existing", "uncertain"))
    severity = enum(data.get("severity"), ("P0", "P1", "P2", "P3"))
    return ctx.add("findings", "F", "finding_id", **values, source_execution_id=ex["execution_id"],
                   source_participant_id=ctx.actor, source_message_ids=[message], design_version=ctx.s["design_version"],
                   snapshot_id=ctx.s["snapshot_id"], wave_id=ex["wave_id"], batch_id=ex["batch_id"], status="open",
                   category=category, scope=scope, severity=severity, evidence=evidence, uncertainties=data.get("uncertainties", []),
                   duplicate_of=None, merged_from=[], conflict_id=None, fix_execution_id=None)


def submit(ctx, data):
    ex = ctx.execution(data)
    b = ctx.row("batches", ex["batch_id"])
    require(b["state"] == "collecting" and b["batch_id"] in ctx.s["active_batches"], "初审已封口", "STALE_EXECUTION")
    eid, wid = ex["execution_id"], ex["wave_id"]
    folder = {"design-reviewer": f"design/reviews/{b['batch_id']}", "design-auditor": f"review/{wid}/design-audit",
              "bug-reviewer": f"review/{wid}/bug-review"}[ex["role"]]
    path = f"{folder}/{eid}.md"
    record = ctx.log(needed(data, "body"), "review_result", ex=ex, path=path)
    ids = [add_finding(ctx, ex, f, record["message_id"])["finding_id"] for f in data.get("findings", [])]
    for verification in data.get("verifications", []):
        f = ctx.row("findings", needed(verification, "finding_id"))
        require(f["status"] in ("fixed_pending_verification", "closed_verified") and wid and
                f["wave_id"] != wid, "只能复核既有修复项")
        ex.setdefault("verifications", []).append(dict(finding_id=f["finding_id"], evidence=needed(verification, "evidence"),
                                                     outcome=enum(verification.get("outcome"), ("resolved", "unresolved"))))
    ex.update(status="submitted", result_artifact=path, result_message_id=record["message_id"], findings=ids)
    return ex


def discussion(ctx, data):
    ex = ctx.execution(data, ("submitted",))
    b = ctx.row("batches", ex["batch_id"])
    require(all(ctx.row("batches", key)["state"] == "discussing" for key in ctx.s["active_batches"]),
            "必须等待全部有效初审", "BLOCKED")
    path = f"review/{ex['wave_id']}/discussion.md" if ex["wave_id"] else f"design/reviews/{b['batch_id']}/discussion.md"
    msg = ctx.log(needed(data, "body"), "discussion", ex=ex, path=path)
    b["discussion_refs"].append(msg["message_id"])
    ex["discussion_done"] = True
    return ex


def merge(ctx, data):
    main = ctx.row("findings", needed(data, "primary"))
    other = ctx.row("findings", needed(data, "duplicate"))
    ctx.role("reporter" if main["wave_id"] else "designer")
    require(ctx.s["phase"] == ("report" if main["wave_id"] else "design_revision"), "等待独立审查及讨论汇合", "BLOCKED")
    require(main != other and not main["duplicate_of"] and not other["merged_from"] and
            main["status"] in ("open", "fixed_pending_verification", "closed_verified") and other["status"] == "open"
            and other["batch_id"] in ctx.s.get("last_batches", []) and not any(f["conflict_id"] and
            ctx.row("conflicts", f["conflict_id"])["status"] in ("open", "disputed") for f in (main, other)), "不能合并争议、重复链或无效发现")
    other.update(status="duplicate", duplicate_of=main["finding_id"], merge_reason=needed(data, "reason"))
    main["merged_from"].append(other["finding_id"])
    main.update(status="open", last_wave_id=other["wave_id"])
    return main


def report_evidence(ctx, wid, items):
    """正文由 Reporter 撰写，确定性附录把有效结论连接到所有原始证据。"""
    lines = ["", "## 审查依据", "", f"- Task {ctx.s['task_id']}，工作范围 {ctx.db['task']['scope']}",
             f"- 设计 v{ctx.s['design_version']}，审批 {ctx.s['approval_id']}，快照 {ctx.s['snapshot_id']}", ""]
    for bid in ctx.row("waves", wid)["batches"]:
        b = ctx.row("batches", bid)
        lines += [f"### {bid} · {b['role']}", "", f"推荐 {b['recommended_count']}，要求 {b['expected_count'] or b['min_completed']}。", ""]
        for eid in b["members"]:
            e = ctx.row("executions", eid)
            mid = e["result_message_id"]
            who = ctx.row("messages", mid) if mid else ctx.row("participants", e["participant_id"])
            lines.append(f"- {eid} · {e['participant_id']} · {who['model']} / {who['reasoning_effort']} · {e['independence']}"
                         f" · {e['status']} · {e['result_artifact'] or '未提交初审'}")
            if e.get("discussion_cancelled"):
                lines.append(f"  讨论已取消，决定 {e['discussion_cancelled']}。")
        lines.append("")
    for f in items:
        lines += [f"### {f['finding_id']} · {f['severity']} · {f['title']}", "",
                  f"{f['category']} · {f['scope']} · {f['status']}", "",
                  f"- 触发条件：{f['scenario']}", f"- 实际行为：{f['actual']}", f"- 预期及影响：{f['expected']}；{f['impact']}",
                  f"- 建议及验证：{f['suggestion']}；{f['verification']}"]
        for record in [f, *(ctx.row("findings", other) for other in f["merged_from"])]:
            ex = ctx.row("executions", record["source_execution_id"])
            lines.append(f"- {record['finding_id']} · {ex['result_artifact']} · 快照 {record['snapshot_id']} · "
                         f"{record['scenario']} · {record['evidence']}")
        lines.append("")
    for c in ctx.rows("conflicts"):
        lines.append(f"- 争议 {c['conflict_id']} · {c['subject']} · {c['status']} · 交流 {c['message_ids']} · 裁决 {c['decision_id']}")
    for limitation in ctx.s["limitations"]:
        lines.append(f"- 验证限制 {limitation}")
    return "\n".join(lines)
