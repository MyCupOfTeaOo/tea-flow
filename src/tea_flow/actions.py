from . import claims, implementation, interactions, reviews, workflow
from .artifacts import capture
from .model import ACTIVE, PHASE_ROLE, ROLES, enum, inputs, needed, now, require


def messages(ctx, d):
    typ = enum(d.get("type", "notification"), ("notification", "clarification_request", "clarification_response",
               "discussion", "disagreement", "stop_request", "stop_ack", "user_decision", "progress"))
    to = set()
    for key in d.get("to", []):
        if key in ROLES:
            recipients = ctx.claims(role=key)
            require(recipients, "目标职责无人认领")
            to.update(c["participant_id"] for c in recipients)
        else:
            to.add(ctx.row("participants", key)["participant_id"])
    replies = interactions.refs(ctx, d.get("reply_to", []), ("messages",))
    ex = None
    if d.get("execution_id"):
        ex = ctx.row("executions", d["execution_id"])
        require(ex["participant_id"] == ctx.actor, "执行不属于当前参与者", "INVALID_CLAIM")
    collecting = any(ctx.row("batches", b)["state"] == "collecting" for b in ctx.s["active_batches"])
    if typ in ("discussion", "disagreement"):
        require(not collecting, "初审封口前禁止联合讨论", "BLOCKED")
    blocking = d.get("blocking", False)
    require(not blocking or (ex and ex["status"] in ("running", "submitted") and to and typ == "clarification_request"),
            "阻塞性澄清需关联有效执行与明确收件者")
    iid = d.get("interaction_id")
    if iid:
        ctx.row("interactions", iid)
    role = d.get("role")
    if role:
        require(ex["role"] == role if ex else ctx.claims(ctx.actor, role), "消息角色不属于当前参与者", "INVALID_CLAIM")
    elif not ex:
        own = ctx.claims(ctx.actor)
        role = own[0]["role"] if len(own) == 1 else None
    path = None
    design_batch = None
    if not to and typ in ("discussion", "disagreement"):
        if ctx.s["current_wave_id"]:
            path = f"review/{ctx.s['current_wave_id']}/discussion.md"
        else:
            design_batch = ex and ex["batch_id"]
            if not design_batch and len(ctx.s["active_batches"]) == 1:
                design_batch = ctx.s["active_batches"][0]
            path = f"design/reviews/{design_batch}/discussion.md" if design_batch else "design/discussion.md"
    if typ == "progress":
        require(ex and ex["status"] in ACTIVE, "进度需关联有效执行")
        path = "implementation/progress.md" if ex["role"] in ("implementer", "fixer") else None
    msg = ctx.log(needed(d, "body"), typ, ex=ex, to=sorted(to), replies=replies, interaction=iid, blocking=blocking, path=path, role=role)
    if design_batch:
        ctx.row("batches", design_batch)["discussion_refs"].append(msg["message_id"])
    if typ == "progress":
        ex["progress"] = msg["message_id"]
    if blocking:
        ex["dependencies"].append(msg["message_id"])
    if typ == "clarification_response":
        require(replies, "澄清回复需要原消息 ID")
        for mid in replies:
            req = ctx.row("messages", mid)
            require(ctx.actor in req["to"] and req["type"] == "clarification_request", "回复不属于自己的澄清请求")
            if req["blocking"]:
                owner = ctx.row("executions", req["execution_id"])
                owner["dependencies"] = [m for m in owner["dependencies"] if m != mid]
    return msg


def finding_update(ctx, d):
    ctx.active()
    require(ctx.s["phase"] in ("design_review", "design_revision", "code_review", "report"),
            "正式报告已绑定审批，先申请补审或变更", "INVALID_TRANSITION")
    f = ctx.row("findings", needed(d, "finding_id"))
    status = enum(d.get("status"), ("withdrawn", "open", "deferred_by_user"))
    require(not f["duplicate_of"] and f["status"] != "stale", "该记录无效")
    if f["wave_id"]:
        require(ctx.s["phase"] in ("code_review", "report") and f in ctx.code_findings(), "只可处理当前审查的有效主项")
    else:
        require(ctx.s["phase"] in ("design_review", "design_revision") and ctx.valid_finding_source(f)
                and f["batch_id"] in ctx.s["active_batches"] + ctx.s.get("last_batches", []),
                "只可处理当前设计查漏中的发现")
    if status == "withdrawn":
        require(f["source_participant_id"] == ctx.actor and f["status"] in ("open", "disputed"), "仅原审查者可撤回")
    else:
        if f["wave_id"] or not ctx.claims(ctx.actor, "designer"):
            ctx.role("reporter")
        require(f["status"] in ("disputed", "closed_verified", "open", "deferred_by_user", "reported_only"), "无效处置")
        if f["conflict_id"]:
            require(ctx.row("conflicts", f["conflict_id"])["status"] in ("resolved", "agreed", "withdrawn"), "先处理争议")
        if f["status"] == "deferred_by_user" and status == "open":
            return ctx.confirm("finding_disposition", "请确认重新打开已延期项。", dict(op="reopen_finding", finding_id=f["finding_id"], input=inputs(ctx.db), prior=f["status"], reason=needed(d, "reason")))
        if status == "deferred_by_user":
            return ctx.confirm("finding_disposition", "请确认接受这项剩余风险。", dict(op="defer", finding_id=f["finding_id"], input=inputs(ctx.db), prior=f["status"], reason=needed(d, "reason")))
    f.update(status=status, disposition_reason=needed(d, "reason"))
    return f


def dispatch(ctx, cmd, d):
    s = ctx.s
    routes = {"join": claims.identity, "claim": claims.claim_role, "force-claim": claims.force,
              "begin": workflow.begin, "execution submit": workflow.submit, "review submit": reviews.submit,
              "review conclude": reviews.conclude,
              "review discussion-done": reviews.discussion, "finding add": reviews.supplement, "finding amend": reviews.amend,
              "finding merge": reviews.merge, "finding update": finding_update,
              "report submit": workflow.report, "design submit": workflow.design_submit, "message append": messages,
              "interaction answer": interactions.answer, "interaction create": interactions.create,
              "interaction dedupe": interactions.dedupe, "stop ack": workflow.stop_ack}
    if cmd in routes:
        return routes[cmd](ctx, d)
    if cmd == "execution fail":
        ex = ctx.execution(d)
        if ex["execution_id"] in implementation.owners(s):
            require(d.get("writes_stopped") is True, "写入停止后才可登记失败")
            implementation.release_write(s, ex)
        ex.update(status="failed", failure=needed(d, "reason"), finished_at=now())
        if ex["batch_id"]:
            claims.enroll(ctx, ctx.row("batches", ex["batch_id"]), ctx.row("claims", ex["claim_id"]))
        return ex
    if cmd == "identity update":
        return claims.identity(ctx, d, update=True)
    if cmd == "progress":
        return messages(ctx, dict(d, type="progress"))
    if cmd == "message handled":
        msg = ctx.row("messages", needed(d, "message_id"))
        require(ctx.actor in msg["to"], "仅实际收件者可标记处理")
        msg["handled_by"] = sorted(set(msg["handled_by"]) | {ctx.actor})
        return msg
    if cmd == "release":
        c = ctx.row("claims", needed(d, "claim_id"))
        require(c["participant_id"] == ctx.actor and c["status"] == "active", "只能释放自己的有效认领", "INVALID_CLAIM")
        reason = needed(d, "reason")
        if any(e["claim_id"] == c["claim_id"] and e["status"] == "submitted" and e["batch_id"]
               and ctx.row("batches", e["batch_id"])["state"] == "discussing" and not e.get("discussion_done")
               for e in ctx.rows("executions")):
            return ctx.confirm("skip_confirmation", "保留已提交初审，是否结束该认领尚未完成的联合讨论？",
                               dict(op="release_discussion", claim_id=c["claim_id"], generation=c["generation"], reason=reason))
        c["reason"] = reason
        claims.release(ctx, c)
        return c
    if cmd == "skip":
        ex = ctx.row("executions", needed(d, "execution_id"))
        require(ex["status"] in ACTIVE, "只能跳过当前执行")
        return ctx.confirm("skip_confirmation", "是否跳过此次执行并保留审查人数条件？", dict(op="skip",
                           execution_id=ex["execution_id"], generation=ex["claim_generation"], reason=needed(d, "reason")))
    if cmd == "interaction cancel":
        i = ctx.row("interactions", needed(d, "interaction_id"))
        require(i["status"] == "waiting_for_user" and d.get("source") == "explicit_user_response", "需要针对待答问题的明确取消")
        i.update(status="cancelled", cancel_reason=needed(d, "user_evidence"), cancelled_by=ctx.actor)
        op = (i["action"] or {}).get("op")
        if op == "resolve":
            conflict = ctx.row("conflicts", i["action"]["conflict_id"])
            conflict.update(status="open", interaction_id=None, limit_reached=False)
        elif op == "approve_fix_design":
            workflow.cancel_fix_design(ctx)
        elif op in ("deliver", "fix_scope", "approve_design"):
            s["phase"] = "design_revision" if s["phase"] == "design_approval" or s["mode"] == "design" else "report"
            if s["phase"] == "design_revision":
                s["implementation"] = None
        return i
    if cmd.startswith("conflict "):
        return interactions.conflict(ctx, d, cmd == "conflict open")
    if cmd == "change request":
        require(s["lifecycle"] in ("active", "paused"), "已结束 Task 需先重开", "BLOCKED")
        editorial = d.get("change_type") == "editorial"
        if editorial:
            require(not s["pending_change_id"] and s["design_version"] and
                    set(s.get("evaluating_drafts", {})) == {"design/current.md"} and
                    not any(k in d for k in ("scope", "excludes", "baseline")), "排版变更必须仅涉及现有设计工作稿")
        change = workflow.change(ctx, needed(d, "reason"))
        if editorial:
            change.update(change_type="editorial", draft_sha256=s["evaluating_drafts"]["design/current.md"])
        elif change.get("change_type") == "editorial":
            change["change_type"] = "material"
        from .artifacts import relative
        for name in ("scope", "excludes"):
            if name in d:
                require(isinstance(d[name], list), f"{name} 应为相对路径数组")
                for path in d[name]:
                    relative(path)
                change.setdefault("source_selection", {})[name] = d[name]
        if "baseline" in d:
            change.setdefault("source_selection", {})["baseline"] = needed(d, "baseline")
        return change
    if cmd == "advance":
        ctx.active()
        if not s["entry_confirmed"]:
            entries = [i for i in ctx.rows("interactions") if (i["action"] or {}).get("op") == "entry"]
            if entries and entries[-1]["status"] == "cancelled":
                previous = entries[-1]
                prompt = ctx.confirm("workflow_choice", previous["question"], previous["action"], "phase")
                prompt["options"] = previous["options"]
        return {"phase": s["phase"]}
    if cmd in ("close", "pause", "reopen"):
        reason = needed(d, "reason")
        a = dict(op=cmd, reason=reason)
        if cmd == "reopen":
            require(s["lifecycle"] in ("closed", "completed"), "只能重开已结束 Task")
            a.update(goal=enum(d.get("goal"), ("review", "implement", "fix", "change")), roles=d.get("roles", workflow.code_roles(ctx)),
                     restore=d.get("restore", []))
        else:
            require(s["lifecycle"] not in ("closed", "completed"), "Task 已结束")
            if cmd == "pause" and enum(d.get("scope"), ("task", "participant")) == "participant":
                a.update(op="pause_participant", participant=ctx.actor)
        return ctx.confirm(cmd + "_confirmation", f"请确认 {cmd} 的原因、范围和在途执行。", a)
    if cmd == "resume":
        require(s["lifecycle"] not in ("closed", "completed") and not s["stop_action"], "Task 需要重开或等待停止", "BLOCKED")
        if enum(d.get("scope"), ("task", "participant")) == "task":
            require(d.get("user_evidence"), "恢复整个 Task 需要明确用户引导")
            s["lifecycle"] = "active"
        else:
            ctx.row("participants", ctx.actor)["status"] = "waiting"
        if s["lifecycle"] == "active":
            for i in list(ctx.rows("interactions")):
                if i.get("apply_on_resume") and i["status"] == "answered":
                    if s.get("invalidated"):
                        i["status"] = "superseded"
                    else:
                        interactions.apply(ctx, i, i["answer"], ctx.row("decisions", i["decision_id"]))
                    i["apply_on_resume"] = False
        if s["lifecycle"] == "active":
            for ex in ctx.rows("executions"):
                owner = ctx.row("participants", ex["participant_id"])
                if ex["status"] == "paused" and owner["status"] != "paused":
                    ex["status"] = "running"
        for bid in s["active_batches"]:
            for c in ctx.claims():
                claims.enroll(ctx, ctx.row("batches", bid), c)
        return {"phase": s["phase"], "claims": ctx.claims(ctx.actor)}
    if cmd in ("config set", "review configure"):
        a = dict(op="config", key="expected_count" if cmd == "review configure" else needed(d, "key"),
                 value=d["value"], role=d.get("role"), batch_id=d.get("batch_id"))
        if a["key"] == "expected_count":
            interactions.validate_review_count(ctx, a)
        return ctx.confirm("configuration_change", "请确认配置变更及对现有审查或轮数的影响。", a)
    if cmd == "review extra":
        require(s["lifecycle"] == "active", "需先重开或恢复", "BLOCKED")
        return ctx.confirm("workflow_choice", "请确认追加独立审查的范围和职责。", dict(op="extra", roles=d["roles"], reason=needed(d, "reason")))
    if cmd == "snapshot capture":
        ctx.active()
        require(not s["active_executions"] and not implementation.owners(s) and not s["active_batches"] and
                not (s["phase"] == "implementation" and s.get("implementation")) and s["phase"] not in
                ("report", "delivery_approval", "fix_approval", "fix"), "当前输入已绑定，需通过补审重新捕获", "BLOCKED")
        return {"snapshot_id": capture(ctx)}
    if cmd in ("skill bind", "skill reject"):
        roles = d.get("roles", [])
        phases = d.get("phases", [])
        require(isinstance(roles, list) and set(roles) <= set(ROLES) and isinstance(phases, list)
                and set(phases) <= set(PHASE_ROLE) | {"code_review", "design_review", "design_approval", "fix_approval", "delivery_approval"},
                "无效 Skill 角色或阶段")
        accepted = cmd == "skill bind"
        require(not accepted or roles and phases and d.get("compatible") is True and not d.get("conflicts"),
                "Skill 冲突或作用域不明确，请完整拒绝或提问")
        record = ctx.add("bindings", "SK", "binding_id", skill=needed(d, "skill"), source=enum(d.get("source"), ("user", "agent")),
                       scope=enum(d.get("scope"), ("once", "stage", "task")), roles=roles, phases=phases,
                       reason=needed(d, "reason"), sha256=d.get("sha256"), origin=needed(d, "origin"),
                       status="accepted" if accepted else "rejected_conflict", requested_by=ctx.actor,
                       bound_revision=s["revision"], conflicts=d.get("conflicts", []))
        if record["scope"] == "stage" and s["phase"] in phases:
            record["stage_instance"] = [s["phase"], s.get("phase_revision", 1)]
        return record
    if cmd == "skill use":
        binding = ctx.row("bindings", needed(d, "binding_id"))
        ex = ctx.execution(d)
        require(binding["status"] == "accepted" and not binding.get("consumed") and ex["role"] in binding["roles"]
                and ex["phase"] in binding["phases"], "Skill 与执行范围不符", "BLOCKED")
        if binding["scope"] == "stage":
            stage = [ex["phase"], ctx.s.get("phase_revision", 1)]
            require(binding.get("stage_instance", stage) == stage, "该阶段绑定已结束", "BLOCKED")
            binding["stage_instance"] = stage
        binding.setdefault("executions", []).append(ex["execution_id"])
        if binding["scope"] == "once":
            binding["consumed"] = True
        return binding
    if cmd == "recover":
        return {"recovered_revision": s["revision"]}
    raise ValueError(f"未知命令 {cmd}")
