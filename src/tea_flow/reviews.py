from . import implementation
from .claims import enroll
from .model import ACTIVE, REVIEW_HOSTS, REVIEW_MINIMUM, REVIEWERS, enum, inputs, needed, now, require, upgrade_protocol

INVALID = ("cancelled", "skipped", "failed", "stale", "stopped")


def batch(ctx, role, wid):
    # 旧版 CLI 会把最低人数为 1 的批次当作无需主持的旧批次。
    upgrade_protocol(ctx.db)
    b = ctx.add("batches", "B", "batch_id", wave_id=wid, role=role, phase=ctx.s["phase"], input=inputs(ctx.db),
                state="collecting", members=[], recommended_count=3, min_completed=REVIEW_MINIMUM[role],
                requires_host=True, sealed_at=None,
                discussion_refs=[], expected_count=ctx.db["task"]["config"]["review_expected_counts"].get(role))
    ctx.s["active_batches"].append(b["batch_id"])
    if wid:
        wave = ctx.row("waves", wid)
        wave["batches"].append(b["batch_id"])
        if role not in wave["roles"]:
            wave["roles"].append(role)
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


def retire_wave_conflicts(ctx, invalid_wave=None):
    for c in ctx.rows("conflicts"):
        wid = c["wave_id"]
        if not wid or c["status"] not in ("open", "disputed"):
            continue
        if wid != invalid_wave and ctx.row("waves", wid)["status"] != "stale":
            continue
        c["status"] = "superseded"
        if c["interaction_id"]:
            ctx.row("interactions", c["interaction_id"]).update(status="superseded", apply_on_resume=False)
        # 跨波次争议可能引用上轮修复项，旧裁决失效后恢复其待核验状态。
        for fid, status in c.get("prior_status", {}).items():
            f = ctx.row("findings", fid)
            if f["status"] == "disputed" and f["conflict_id"] == c["conflict_id"]:
                f.update(status="stale" if f["wave_id"] == wid else status, conflict_id=None)


def minimum(b):
    return max(b["min_completed"], b["expected_count"] or 0)


def requires_host(b):
    # 协议 1、2 的批次下限为 1，无主持环节。协议 3 的批次下限为 2，须由主持人收尾。
    return b.get("requires_host", b["min_completed"] >= 2)


def host(ctx):
    role = REVIEW_HOSTS.get(ctx.s["phase"])
    if role:
        for claim in ctx.claims(role=role):
            if ctx.row("participants", claim["participant_id"])["status"] != "paused":
                return claim


def counted(ctx, b, pending=False):
    """同一会话每轮只能占一类审查名额，其他角色的意见仍保留。"""
    if "counted" in b:
        return b["counted"]
    members = [ctx.row("executions", eid) for eid in b["members"]]
    if not requires_host(b):
        return [e["participant_id"] for e in members if e["status"] not in INVALID]
    chair = host(ctx)

    def eligible(e):
        return e["status"] not in INVALID and (e["independence"] == "independent" or pending and not e["started_at"])

    assigned = {}
    if b["wave_id"]:
        for bid in ctx.row("waves", b["wave_id"])["batches"]:
            other = ctx.row("batches", bid)
            for pid in other.get("counted", []):
                assigned[pid] = other["role"]
        for e in ctx.rows("executions"):
            if e["wave_id"] == b["wave_id"] and e["role"] in REVIEWERS and eligible(e):
                assigned.setdefault(e["participant_id"], e["role"])
    return sorted({e["participant_id"] for e in members if eligible(e)
                   and (not chair or chair["participant_id"] != e["participant_id"])
                   and assigned.get(e["participant_id"], b["role"]) == b["role"]})


def discussion_state(ctx):
    s = ctx.s
    if not s["active_batches"] or s["phase"] not in REVIEW_HOSTS:
        return None
    batches = [ctx.row("batches", bid) for bid in s["active_batches"]]
    if not any(requires_host(b) for b in batches):
        return None
    chair = host(ctx)
    discussing = all(b["state"] == "discussing" for b in batches)
    ready = (discussing and bool(chair) and not s["stop_action"] and not s.get("invalidated")
             and s["lifecycle"] == "active" and not any(ctx.blocked(batch=b["batch_id"]) for b in batches)
             and not any(c["status"] in ("open", "disputed") for c in ctx.rows("conflicts"))
             and all(e.get("discussion_done") and not e["dependencies"] and not ctx.blocked(e["execution_id"])
                     for b in batches for eid in b["members"] if (e := ctx.row("executions", eid))["status"] not in INVALID))
    return dict(role=REVIEW_HOSTS[s["phase"]], participant_id=chair and chair["participant_id"],
                claim_id=chair and chair["claim_id"], batch_id=batches[-1]["batch_id"],
                discussing=discussing, can_conclude=ready)


def conclude(ctx, data):
    ctx.active()
    s = ctx.s
    info = discussion_state(ctx)
    require(info and info["participant_id"] == ctx.actor and info["claim_id"] == needed(data, "claim_id"),
            "只有当轮主持人可以提交结论", "INVALID_CLAIM")
    require(info["batch_id"] == needed(data, "batch_id"), "讨论批次已变化，请重新读取 next", "STALE_EXECUTION")
    require(info["can_conclude"], "请等待全部成员完成讨论并解决阻塞和争议", "BLOCKED")
    path = (f"review/{s['current_wave_id']}/discussion.md" if s["current_wave_id"]
            else f"design/reviews/{info['batch_id']}/discussion.md")
    msg = ctx.log(needed(data, "body"), "discussion", role=info["role"], path=path)
    result = dict(role=info["role"], participant_id=ctx.actor, claim_id=info["claim_id"],
                  message_id=msg["message_id"], batch_ids=list(s["active_batches"]))
    for bid in s["active_batches"]:
        b = ctx.row("batches", bid)
        require(ctx.actor not in b.get("counted", []), "主持人不能占用独立审查名额")
        b["conclusion"] = result
        b["discussion_refs"].append(msg["message_id"])
    return result


def reconcile(ctx):
    s = ctx.s
    if not s["active_batches"] or s["phase"] not in ("code_review", "design_review") or s["lifecycle"] != "active" or s["stop_action"] or s.get("invalidated"):
        return
    # 旧任务可能已为新快照开波，但仍挂有过期波次的裁决。
    retire_wave_conflicts(ctx)
    batches = [ctx.row("batches", key) for key in s["active_batches"]]
    for b in batches:
        members = [ctx.row("executions", e) for e in b["members"]]
        valid = [e for e in members if e["status"] not in INVALID]
        if (len(counted(ctx, b)) < minimum(b) or any(e["status"] not in ("submitted", "completed") for e in valid)
                or ctx.blocked(batch=b["batch_id"]) or any(ctx.blocked(e["execution_id"], b["batch_id"]) or e["dependencies"] for e in valid)):
            return
    moderated = any(requires_host(b) for b in batches)
    if moderated and not host(ctx):
        return
    if any(b["state"] == "collecting" for b in batches):
        for b in batches:
            b.update(state="discussing", sealed_at=b["sealed_at"] or now(), counted=counted(ctx, b))
        if s["current_wave_id"]:
            ctx.row("waves", s["current_wave_id"])["status"] = "discussing"
    if moderated and not all(b.get("conclusion") for b in batches):
        return
    if any(c["status"] in ("open", "disputed") for c in ctx.rows("conflicts")):
        return
    valid = [ctx.row("executions", eid) for b in batches for eid in b["members"]
             if ctx.row("executions", eid)["status"] not in INVALID]
    if all(e.get("discussion_done") for e in valid):
        for b in batches:
            b["state"] = "settled"
        for e in valid:
            ctx.finish(e)
        for extra in ctx.rows("extras"):
            if extra["status"] == "active" and not extra.get("suspended_phase") and extra.get("batches") and all(
                    ctx.row("batches", bid)["state"] == "settled" for bid in extra["batches"]):
                extra["status"] = "settled"
        s["last_batches"] = (list(ctx.row("waves", s["current_wave_id"])["batches"]) if s["current_wave_id"]
                             else list(s["active_batches"]))
        s["active_batches"] = []
        if s["current_wave_id"]:
            ctx.row("waves", s["current_wave_id"])["status"] = "settled"
            s["phase"] = "report"
        else:
            s["phase"] = "design_revision"


CATEGORIES = ("design_gap", "design_mismatch", "engineering_quality", "bug")
SCOPES = ("introduced", "exposed_existing", "unrelated_existing", "uncertain")
SEVERITIES = ("P0", "P1", "P2", "P3")


def add_finding(ctx, ex, data, message):
    fields = ("title", "scenario", "actual", "expected", "impact", "suggestion", "verification")
    values = {k: needed(data, k) for k in fields}
    evidence = data.get("evidence")
    require(isinstance(evidence, list) and evidence and all(isinstance(x, (dict, str)) and x for x in evidence),
            "发现需要可核对的证据")
    category = enum(data.get("category"), CATEGORIES)
    scope = enum(data.get("scope"), SCOPES)
    severity = enum(data.get("severity"), SEVERITIES)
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
        require(ex["independence"] == "independent", "修复复核必须有独立审查依据", "BLOCKED")
        f = ctx.row("findings", needed(verification, "finding_id"))
        require(f in ctx.code_findings() and f["status"] in ("fixed_pending_verification", "closed_verified") and wid and
                f["wave_id"] != wid, "只能复核既有修复项")
        ex.setdefault("verifications", []).append(dict(finding_id=f["finding_id"], evidence=needed(verification, "evidence"),
                                                     outcome=enum(verification.get("outcome"), ("resolved", "unresolved"))))
    ex.update(status="submitted", submitted_revision=ctx.s["revision"] + 1, result_artifact=path, result_message_id=record["message_id"], findings=ids)
    return ex


def discussion_execution(ctx, data):
    ex = ctx.execution(data, ("submitted",))
    require(ex["batch_id"] in ctx.s["active_batches"] and
            all(ctx.row("batches", b)["state"] == "discussing" for b in ctx.s["active_batches"]),
            "请等待全部独立初稿封口", "BLOCKED")
    require(host(ctx) or not requires_host(ctx.row("batches", ex["batch_id"])), "请等待主持人", "BLOCKED")
    return ex


def discussion_message(ctx, ex, body):
    b = ctx.row("batches", ex["batch_id"])
    path = f"review/{ex['wave_id']}/discussion.md" if ex["wave_id"] else f"design/reviews/{b['batch_id']}/discussion.md"
    msg = ctx.log(body, "discussion", ex=ex, path=path)
    b["discussion_refs"].append(msg["message_id"])
    return msg["message_id"]


def changed_discussion(ctx):
    # 新证据需要本轮仍参与讨论的人再次核对，已获准退出者保留退出决定。
    for bid in ctx.s["active_batches"]:
        for eid in ctx.row("batches", bid)["members"]:
            ex = ctx.row("executions", eid)
            if ex["status"] == "submitted" and not ex.get("discussion_cancelled"):
                ex["discussion_done"] = False


def supplement(ctx, data):
    ex = discussion_execution(ctx, data)
    mid = discussion_message(ctx, ex, needed(data, "reason"))
    f = add_finding(ctx, ex, data, mid)
    ex["findings"].append(f["finding_id"])
    changed_discussion(ctx)
    return f


def amend(ctx, data):
    ex = discussion_execution(ctx, data)
    f = ctx.row("findings", needed(data, "finding_id"))
    require(f["source_execution_id"] == ex["execution_id"] and f["status"] == "open", "仅可补充本人本轮有效发现")
    fields = {k: data[k] for k in ("severity", "category", "scope", "evidence") if k in data}
    require(fields, "请提供需要修订的字段")
    if "severity" in fields:
        enum(fields["severity"], SEVERITIES)
    if "category" in fields:
        enum(fields["category"], CATEGORIES)
    if "scope" in fields:
        enum(fields["scope"], SCOPES)
    if "evidence" in fields:
        require(isinstance(fields["evidence"], list) and fields["evidence"] and
                all(isinstance(item, (str, dict)) and item for item in fields["evidence"]), "需要可核对的补充证据")
        fields["evidence"] = f["evidence"] + fields["evidence"]
    mid = discussion_message(ctx, ex, needed(data, "reason"))
    f.update(fields)
    f["source_message_ids"].append(mid)
    changed_discussion(ctx)
    return f


def discussion(ctx, data):
    ex = discussion_execution(ctx, data)
    discussion_message(ctx, ex, needed(data, "body"))
    ex["discussion_done"] = True
    return ex


def merge(ctx, data):
    main = ctx.row("findings", needed(data, "primary"))
    other = ctx.row("findings", needed(data, "duplicate"))
    if main["wave_id"] or not ctx.claims(ctx.actor, "designer"):
        ctx.role("reporter")
    require(ctx.s["phase"] == ("report" if main["wave_id"] else "design_revision"), "等待独立审查及讨论汇合", "BLOCKED")
    require(bool(main["wave_id"]) == bool(other["wave_id"]) and (main in ctx.code_findings() if main["wave_id"] else
            main["batch_id"] in ctx.s.get("last_batches", [])), "主记录属于其他审查范围")
    require(ctx.valid_finding_source(main) and ctx.valid_finding_source(other), "不能合并失效执行的发现")
    require(main != other and not main["duplicate_of"] and not other["merged_from"] and
            main["status"] in ("open", "fixed_pending_verification", "closed_verified") and other["status"] == "open"
            and other["batch_id"] in ctx.s.get("last_batches", []) and not any(f["conflict_id"] and
            ctx.row("conflicts", f["conflict_id"])["status"] in ("open", "disputed") for f in (main, other)), "不能合并争议、重复链或无效发现")
    other.update(status="duplicate", duplicate_of=main["finding_id"], merge_reason=needed(data, "reason"))
    main["merged_from"].append(other["finding_id"])
    if main.get("fix_execution_id") and main["wave_id"] != other["wave_id"]:
        main["rediscovered_wave"] = other["wave_id"]
        main["rediscovered_revision"] = ctx.s["revision"] + 1
    main.update(status="open", last_wave_id=other["wave_id"])
    return main


def report_evidence(ctx, wid, items, assignments):
    """正文由 Reporter 撰写，确定性附录把有效结论连接到所有原始证据。"""
    lines = ["", "## 审查依据", "", f"- Task {ctx.s['task_id']}，工作范围 {ctx.db['task']['scope']}",
             f"- 设计 v{ctx.s['design_version']}，审批 {ctx.s['approval_id']}，快照 {ctx.s['snapshot_id']}", ""]
    for bid in ctx.row("waves", wid)["batches"]:
        b = ctx.row("batches", bid)
        expected = b["expected_count"] if b["expected_count"] is not None else f"未设置（最低有效结果 {b['min_completed']}）"
        lines += [f"### {bid} · {b['role']}", "", f"推荐 {b['recommended_count']}，要求 {expected}。", ""]
        if b.get("conclusion"):
            chair = b["conclusion"]
            lines.append(f"- 主持人 {chair['participant_id']} · 讨论结论 {chair['message_id']}")
        for eid in b["members"]:
            e = ctx.row("executions", eid)
            mid = e["result_message_id"]
            who = ctx.row("messages", mid) if mid else ctx.row("participants", e["participant_id"])
            lines.append(f"- {eid} · {e['participant_id']} · {who['model']} / {who['reasoning_effort']} · {e['independence']}"
                         f" · {e['status']} · {e['result_artifact'] or '未提交初审'}")
            if e.get("discussion_cancelled"):
                lines.append(f"  讨论已取消，决定 {e['discussion_cancelled']}。")
        lines.append("")
    owners = implementation.fix_owners(ctx)
    for f in items:
        lines += [f"### {f['finding_id']} · {f['severity']} · {f['title']}", "",
                  f"{f['category']} · {f['scope']} · {f['status']}", "",
                  f"- 触发条件：{f['scenario']}", f"- 实际行为：{f['actual']}", f"- 预期及影响：{f['expected']}；{f['impact']}",
                  f"- 建议及验证：{f['suggestion']}；{f['verification']}"]
        if f["finding_id"] in assignments:
            parts = [f"分工 {n}（{owners[str(n)]}）" for n in assignments[f["finding_id"]] if str(n) in owners]
            lines.append("- 建议修复负责人 · " + ("、".join(parts) if parts else "无对应实施记录，需明确修复人"))
        for record in [f, *(ctx.row("findings", other) for other in f["merged_from"])]:
            ex = ctx.row("executions", record["source_execution_id"])
            lines.append(f"- {record['finding_id']} · {ex['result_artifact']} · 快照 {record['snapshot_id']} · "
                         f"{record['scenario']} · {record['evidence']}")
        lines.append("")
    for c in ctx.rows("conflicts"):
        if c.get("wave_id") != wid:
            continue
        lines.append(f"- 争议 {c['conflict_id']} · {c['subject']} · {c['status']} · 交流 {c['message_ids']} · 裁决 {c['decision_id']} · {c.get('finding_outcomes', {})}")
    for limitation in ctx.s["limitations"]:
        lines.append(f"- 验证限制 {limitation}")
    return "\n".join(lines)
