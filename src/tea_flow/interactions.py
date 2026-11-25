from copy import deepcopy

from . import claims, workflow
from .model import ACTIVE, PHASE_ROLE, REVIEWERS, encoded, enum, inputs, needed, now, require
from .reviews import start_review


def refs(ctx, ids, tables):
    require(isinstance(ids, list) and all(any(isinstance(key, str) and key in ctx.db[t] for t in tables) for key in ids),
            "引用了不存在的对象")
    return ids


def create(ctx, d):
    kind = enum(d.get("kind", "design_question"), ("design_question", "clarification", "workflow_choice", "skill_conflict"))
    scope = enum(d.get("scope", "phase"), ("phase", "execution", "batch", "wave", "task", "operation"))
    ids = d.get("ids", [ctx.s["phase"]] if scope == "phase" else [ctx.s["task_id"]] if scope == "task" else [])
    require(ids, "明确阻塞范围")
    if scope in ("execution", "batch", "wave"):
        refs(ctx, ids, [{"execution": "executions", "batch": "batches", "wave": "waves"}[scope]])
    elif scope in ("phase", "task"):
        require(ids == [ctx.s["phase" if scope == "phase" else "task_id"]], "范围与当前任务不符")
    require(d.get("default_answer") is None, "不允许默认答案")
    options = d.get("options", [])
    require(isinstance(options, list) and len({needed(o, "id") for o in options}) == len(options), "选项必须有唯一 ID")
    return ctx.question(kind, needed(d, "question"), scope, ids, options=options, recommendation=d.get("recommendation"),
                        refs=refs(ctx, d.get("context_refs", []), ("messages", "decisions", "findings", "executions")))


def dedupe(ctx, d):
    primary = ctx.row("interactions", needed(d, "primary"))
    other = ctx.row("interactions", needed(d, "duplicate"))
    if not ctx.claims(ctx.actor, "reporter"):
        require(ctx.s["phase"] in ("requirements", "design", "design_review", "design_revision"), "需要 Reporter", "INVALID_CLAIM")
        ctx.role("designer")
    require(primary != other and not any(i["duplicate_of"] == other["interaction_id"] for i in ctx.rows("interactions"))
            and all(i["status"] in ("waiting_for_user", "answered") and not i["action"] for i in (primary, other))
            and primary["kind"] == other["kind"] and primary["input"] == other["input"] and primary["options"] == other["options"],
            "不能合并非等价问题、控制操作或重复链")
    require(not other["answer"] or primary["answer"] == other["answer"], "选择已答问题为主记录；不同决定需用户裁决")
    other.update(status="duplicate", duplicate_of=primary["interaction_id"], equivalence_basis=needed(d, "reason"))
    primary.setdefault("duplicates", []).append(other["interaction_id"])
    return primary


def config(ctx, a):
    key = enum(a["key"], ("max_fix_rounds", "max_discussion_rounds", "expected_count"))
    value = a["value"]
    require(type(value) is int and value >= (0 if key == "max_fix_rounds" else 1), "配置值超出范围")
    cfg = ctx.db["task"]["config"]
    if key == "expected_count":
        if a.get("batch_id"):
            b = ctx.row("batches", a["batch_id"])
            require(b["state"] == "collecting", "只可调整开放批次")
            b[key] = value
        else:
            role = enum(a.get("role"), REVIEWERS)
            cfg["review_expected_counts"][role] = value
            for bid in ctx.s["active_batches"]:
                b = ctx.row("batches", bid)
                if b["role"] == role and b["state"] == "collecting":
                    b[key] = value
    else:
        cfg[key] = value
        if key == "max_fix_rounds":
            ctx.s[key] = value
        else:
            for c in ctx.rows("conflicts"):
                if c["status"] == "open":
                    c[key] = value


def apply(ctx, i, answer, decision):
    a = i["action"]
    if not a:
        return
    s, op = ctx.s, a["op"]
    positive = answer.get("option_id") == "approve"
    if op in ("approve_design", "deliver", "fix_scope"):
        phase = {"approve_design": "design_approval", "deliver": "delivery_approval", "fix_scope": "fix_approval"}[op]
        require(s["phase"] == phase and inputs(ctx.db) == a["input"] and not s.get("invalidated"),
                "审批对象已过期", "INPUT_CHANGED")
        ctx.active()
        require(not ctx.blocked() and not any(c["status"] in ("open", "disputed") for c in ctx.rows("conflicts")),
                "存在未解决的依赖", "BLOCKED")
        if not positive:
            s["phase"] = "design_revision" if op == "approve_design" or s["mode"] == "design" else "report"
            return
    if op == "entry" and answer.get("option_id") == "bug_only":
        s["mode"] = "bug-review"
        positive = True
    if op == "resolve":
        c = ctx.row("conflicts", a["conflict_id"])
        c.update(status="resolved", decision_id=decision["decision_id"])
        return
    if not positive:
        if op == "entry":
            ctx.confirm("workflow_choice", "原路径已拒绝，请明确新的局部路径或关闭 Task。", a, "phase")["options"] = i["options"]
        return
    if op == "approve_design":
        s.update(approval_id=i["interaction_id"], approved_design_version=s["design_version"],
                 approved_design_sha256=s["design_sha256"], phase="implementation")
        if s["mode"] == "design":
            workflow.delivery(ctx)
    elif op == "deliver":
        require(not any(q["status"] == "waiting_for_user" for q in ctx.rows("interactions")), "请先处理剩余交互", "BLOCKED")
        require(a["report_id"] == s["report_id"] and not s["write_owner_execution_id"], "交付对象已改变")
        if s["mode"] != "design":
            report = ctx.row("reports", s["report_id"])
            require(report["input"] == inputs(ctx.db) and not any(
                f["wave_id"] and f["status"] in ("open", "disputed", "accepted_for_fix", "fixed_pending_verification")
                for f in ctx.rows("findings")), "交付仍有未处置的问题或报告输入已改变", "BLOCKED")
        require(s["mode"] in ("review", "bug-review") or workflow.approved(ctx), "缺少有效设计批准", "BLOCKED")
        ctx.add("deliveries", "DEL", "delivery_id", **a, decision_id=decision["decision_id"],
                status="accepted_with_limitations" if a["limitations"] or a["deferred"] else "verified_pass")
        s.update(phase="done", lifecycle="completed")
        for c in ctx.claims():
            c["status"] = "finished"
    elif op == "fix_scope":
        require(a["report_id"] == s["report_id"], "报告已变更")
        fix, defer = answer.get("finding_ids", []), answer.get("defer", {})
        require(isinstance(fix, list) and len(set(fix)) == len(fix) and isinstance(defer, dict) and
                set(fix).isdisjoint(defer) and set(fix) | set(defer) == set(a["candidates"]),
                "请明确列出修复范围，并逐项说明接受的剩余风险")
        for fid, reason in defer.items():
            require(isinstance(reason, str) and reason.strip(), "延期必须记录风险")
            ctx.row("findings", fid).update(status="deferred_by_user", risk=reason, decision_id=decision["decision_id"])
        for fid in fix:
            f = ctx.row("findings", fid)
            require(f["status"] == "open" and not f["duplicate_of"] and f["category"] != "design_gap", "设计缺陷须变更，仅可修复有效主项")
            f["status"] = "accepted_for_fix"
        if fix:
            require(workflow.approved(ctx), "修复需要有效设计，先登记 Change", "BLOCKED")
            require(s["fix_rounds_started"] < s["max_fix_rounds"], "达到修复轮数上限，请调整配置或范围", "BLOCKED")
            s.update(fix_authorization=dict(report_id=s["report_id"], finding_ids=fix, design_version=s["design_version"],
                                            decision_id=decision["decision_id"]), phase="fix")
        else:
            workflow.delivery(ctx)
    elif op == "join_unknown":
        joined = claims.identity(ctx, dict(a, new_session_confirmed=True))
        decision["participant_id"] = joined["participant_id"]
        if not ctx.actor:
            ctx.actor = joined["participant_id"]
            decision["recorded_by"] = ctx.actor
    elif op == "defer":
        ctx.row("findings", a["finding_id"]).update(status="deferred_by_user", risk=a["reason"], decision_id=decision["decision_id"])
    elif op == "claim":
        claims.claim_role(ctx, a["data"], a["participant"], approved=a["risks"])
    elif op == "force":
        claims.replace(ctx, a)
    elif op == "release_discussion":
        claim = ctx.row("claims", a["claim_id"])
        require(claim["status"] == "active" and claim["generation"] == a["generation"], "待释放认领已变化", "INVALID_CLAIM")
        claim["reason"] = a["reason"]
        claims.release(ctx, claim)
    elif op == "skip":
        ex = ctx.row("executions", a["execution_id"])
        require(ex["status"] in ACTIVE and ex["claim_generation"] == a["generation"], "待跳过的执行已改变", "STALE_EXECUTION")
        if ex["status"] == "submitted" and ctx.row("batches", ex["batch_id"])["state"] == "discussing":
            ex.update(discussion_done=True, discussion_cancelled=decision["decision_id"])
        else:
            claims.interrupt(ctx, ex, "skipped")
            c = ctx.row("claims", ex["claim_id"])
            if c["scope"] == "once":
                c["status"] = "released"
        ex["skip_reason"] = a["reason"]
    elif op in ("close", "pause", "pause_participant"):
        workflow.stop(ctx, op, a["reason"], a.get("participant"))
    elif op == "stop_ack":
        workflow.stop_ack(ctx, a, manual=True)
    elif op == "config":
        config(ctx, a)
    elif op == "extra":
        workflow.extra(ctx, a["roles"])
    elif op == "entry":
        require(not s["entry_confirmed"], "入口已确认")
        mode = s["mode"]
        s["entry_confirmed"] = True
        if mode == "implement":
            s["skip_initial_review"] = answer.get("skip_review") is True
            if a.get("design"):
                body = ctx.store.blob(ctx.db["files"]["requirements/initial.md"]["hash"])
                s["requirements_revision"] = 1
                ctx.store.put("requirements/v001.md", body)
                workflow.design_version(ctx, {"execution_id": None}, a["design"])
                if s["skip_initial_review"]:
                    workflow.approval(ctx)
                else:
                    start_review(ctx, ["design-reviewer"])
        else:
            require(ctx.db["task"]["scope"], "直接审查需明确变更范围")
            if mode == "review":
                design = a.get("design") or needed(answer, "design")
                workflow.design_version(ctx, {"execution_id": None}, design)
                if answer.get("approved_design_sha256"):
                    require(answer["approved_design_sha256"] == s["design_sha256"], "批准哈希与导入约束不符", "INPUT_CHANGED")
                    s.update(approval_id=i["interaction_id"], approved_design_version=s["design_version"],
                             approved_design_sha256=s["design_sha256"])
            from .artifacts import capture
            capture(ctx)
            start_review(ctx, workflow.code_roles(ctx))
    elif op == "reopen":
        require(s["lifecycle"] in ("completed", "closed"), "Task 尚未结束")
        s.update(lifecycle="active", entry_confirmed=True)
        for cid in a["restore"]:
            c = ctx.row("claims", cid)
            require(c["scope"] == "persistent" and c["status"] in ("finished", "closed") and
                    (c["role"] in REVIEWERS or not ctx.claims(role=c["role"])), "认领不符合恢复条件")
            c.update(status="active", generation=c["generation"] + 1)
        if a["goal"] == "implement":
            require(workflow.approved(ctx), "需重新设计审批", "BLOCKED")
            s.update(phase="implementation", mode="full", required_code_roles=None)
        elif a["goal"] == "change":
            workflow.change(ctx, a["reason"])
        elif a["goal"] == "fix":
            auth = s["fix_authorization"]
            require(workflow.approved(ctx) and auth and auth["report_id"] == s["report_id"],
                    "无有效修复授权，请先重开审查并确认范围", "BLOCKED")
            baseline = ctx.row("snapshots", s["snapshot_id"])
            require(ctx.manifest["manifest_sha256"] == baseline["manifest_sha256"], "源码已变化，需先补审", "INPUT_CHANGED")
            s["phase"] = "fix"
        else:
            roles = a["roles"]
            design = roles == ["design-reviewer"]
            require(roles and len(set(roles)) == len(roles) and (design or set(roles) <= set(REVIEWERS[1:])), "明确重开审查的职责")
            require(not s.get("invalidated") or s["invalidated"]["kind"] != "draft", "先登记设计变更并重新审批", "INPUT_CHANGED")
            require(not (design or "design-auditor" in roles) or s["design_version"], "缺少设计依据")
            if s["round_id"]:
                ctx.row("rounds", s["round_id"])["status"] = "interrupted"
            s.update(fix_authorization=None, round_id=None, report_id=None, review_return=None, invalidated=None)
            if design:
                s["mode"] = "design"
            else:
                old = ctx.db["snapshots"].get(s["snapshot_id"])
                if old and old["manifest_sha256"] != ctx.manifest["manifest_sha256"]:
                    for f in ctx.rows("findings"):
                        if f["wave_id"] and f["status"] not in ("duplicate", "withdrawn"):
                            f["status"] = "stale"
                from .artifacts import capture
                capture(ctx)
                s.update(mode="bug-review" if roles == ["bug-reviewer"] else "review", required_code_roles=roles)
            start_review(ctx, roles)
    elif op == "revise":
        prior = ctx.row("interactions", a["prior"])
        require(prior.get("decision_id") == a["prior_decision"], "原决定已变更")
        prior.update(status="superseded", superseded_by=decision["decision_id"])
        decision.update(supersedes=a["prior_decision"], revised_answer=a["proposed"])
        require(s["lifecycle"] in ("active", "paused"), "变更已结束 Task 的决定需先重开", "BLOCKED")
        workflow.change(ctx, "变更已登记决定 " + prior["interaction_id"] + " " + decision["user_evidence"])


def answer(ctx, d):
    i = ctx.row("interactions", needed(d, "interaction_id"))
    if i["duplicate_of"]:
        i = ctx.row("interactions", i["duplicate_of"])
    require(d.get("source") == "explicit_user_response" and needed(d, "user_evidence"), "需要明确用户原话", "CONFIRMATION_REQUIRED")
    ans = d.get("answer")
    require(isinstance(ans, dict), "需要结构化明确回答", "CONFIRMATION_REQUIRED")
    if i["options"]:
        enum(ans.get("option_id"), [o["id"] for o in i["options"]])
    else:
        needed(ans, "text")
    if i["status"] == "answered":
        if ans == i["answer"]:
            return ctx.row("decisions", i["decision_id"])
        follow = ctx.confirm("decision_revision", "是否变更此前的明确决定？请核对原决定与新提议。",
                             dict(op="revise", prior=i["interaction_id"], prior_decision=i["decision_id"], proposed=ans))
        return {"error": "CONFLICTING_ANSWER", "message": "答案不同，请确认是否变更原决定", "interaction_id": follow["interaction_id"]}
    require(i["status"] == "waiting_for_user", "该交互已失效", "INPUT_CHANGED")
    decision = ctx.add("decisions", "DEC", "decision_id", interaction_id=i["interaction_id"], answer=deepcopy(ans),
                       recorded_by=ctx.actor, source=d["source"], user_evidence=d["user_evidence"], input=i["input"],
                       timestamp=now(), supersedes=None)
    i.update(status="answered", decision_id=decision["decision_id"], answer=ans)
    if ctx.s["lifecycle"] == "paused" and i["action"] and i["action"]["op"] in ("approve_design", "deliver", "fix_scope", "extra"):
        i["apply_on_resume"] = True
    else:
        apply(ctx, i, ans, decision)
    ctx.store.put("decisions/decisions.jsonl", encoded(decision) + b"\n", "append")
    return decision


def conflict(ctx, d, opening):
    require(not any(ctx.row("batches", bid)["state"] == "collecting" for bid in ctx.s["active_batches"]),
            "联合讨论需等待初审封口", "BLOCKED")
    mids = refs(ctx, d.get("message_ids", []), ("messages",))
    if opening:
        parties = refs(ctx, d.get("parties", []), ("participants",))
        require(len(set(parties)) >= 2 and ctx.actor in parties and mids, "争议需要相关各方及交流引用")
        c = ctx.add("conflicts", "CF", "conflict_id", subject=needed(d, "subject"), parties=parties, phase=ctx.s["phase"],
                    source_ids=refs(ctx, d.get("source_ids", []), ("findings", "executions", "messages")), message_ids=mids,
                    status="open", discussion_round=0, max_discussion_rounds=ctx.db["task"]["config"]["max_discussion_rounds"],
                    contributions=[], agreements=[], interaction_id=None, decision_id=None, created_by=ctx.actor)
        for fid in c["source_ids"]:
            if fid in ctx.db["findings"]:
                ctx.row("findings", fid).update(status="disputed", conflict_id=c["conflict_id"])
        return c
    c = ctx.row("conflicts", needed(d, "conflict_id"))
    require(ctx.actor in c["parties"] and c["status"] == "open", "当前参与者不能更新该争议")
    action = enum(d.get("action"), ("round", "agree", "withdraw", "escalate"))
    require(mids and all(ctx.row("messages", m)["participant_id"] == ctx.actor for m in mids), "需要本人显式交流记录")
    if action == "round":
        used = c.setdefault("round_messages", [])
        require(set(mids) - set(used), "新回合需要新的显式立场或确认无补充的消息")
        used.extend(mids)
        c["agreements"] = [p for p in c["agreements"] if p != ctx.actor]
    c["message_ids"] = list(dict.fromkeys(c["message_ids"] + mids))
    if action == "withdraw":
        require(c["created_by"] == ctx.actor, "仅提出者可撤回")
        c["status"] = "withdrawn"
    if action == "agree":
        c["agreements"] = sorted(set(c["agreements"]) | {ctx.actor})
        if set(c["agreements"]) == set(c["parties"]):
            c["status"] = "agreed"
    if action == "round":
        require(ctx.actor not in c["contributions"], "本方已登记本轮立场")
        c["contributions"].append(ctx.actor)
        if set(c["contributions"]) == set(c["parties"]):
            c["discussion_round"] += 1
            c["contributions"] = []
    if action == "escalate" or c["discussion_round"] >= c["max_discussion_rounds"]:
        options = d.get("options", [])
        i = ctx.question("conflict_resolution", c["subject"], "phase", [ctx.s["phase"]], options=options,
                         action=dict(op="resolve", conflict_id=c["conflict_id"]), refs=c["message_ids"],
                         parties=c["parties"], source_ids=c["source_ids"])
        c.update(status="disputed", interaction_id=i["interaction_id"])
    return c
