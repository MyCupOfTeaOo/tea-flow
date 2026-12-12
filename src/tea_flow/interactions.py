from copy import deepcopy

from . import claims, implementation, workflow
from .model import ACTIVE, PHASE_ROLE, REVIEW_HOSTS, REVIEWERS, check_review_count, encoded, enum, inputs, needed, now, require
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
    originals = [primary, *(ctx.row("interactions", key) for key in primary["duplicates"])]
    primary["proposers"] = list(dict.fromkeys(q["created_by"] for q in originals))
    primary["blocked_scopes"] = [q["scope"] for q in originals]
    primary["context_refs"] = list(dict.fromkeys(ref for q in originals for ref in q["context_refs"]))
    return primary


def config_value(ctx, a):
    cfg = ctx.db["task"]["config"]
    if a["key"] != "expected_count":
        return cfg[a["key"]]
    if a.get("batch_id"):
        return ctx.row("batches", a["batch_id"])["expected_count"]
    return cfg["review_expected_counts"].get(a.get("role"))


def validate_review_count(ctx, action):
    if action.get("batch_id"):
        batch = ctx.row("batches", action["batch_id"])
        check_review_count(batch["role"], action["value"], batch["min_completed"])
    else:
        check_review_count(action.get("role"), action["value"])


def config(ctx, a, *, restoring=False, batch_counts=None):
    key = enum(a["key"], ("max_fix_rounds", "max_discussion_rounds", "expected_count"))
    value = a["value"]
    require((restoring and key == "expected_count" and value is None) or
            type(value) is int and value >= (0 if key == "max_fix_rounds" else 1), "配置值超出范围")
    cfg = ctx.db["task"]["config"]
    if key == "expected_count":
        if not restoring:
            validate_review_count(ctx, a)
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
                    if restoring:
                        require(b[key] == a["applied_value"], "批次已被单独调整，请按当前批次重新配置", "INPUT_CHANGED")
                    b[key] = (batch_counts or {}).get(bid, value)
    else:
        cfg[key] = value
        if key == "max_fix_rounds":
            ctx.s[key] = value
        else:
            for c in ctx.rows("conflicts"):
                if c["status"] == "disputed" and c.get("limit_reached") and value > c["discussion_round"]:
                    ctx.row("interactions", c["interaction_id"])["status"] = "superseded"
                    c.update(status="open", interaction_id=None, limit_reached=False)
                if c["status"] == "open":
                    c[key] = value


def apply(ctx, i, answer, decision):
    a = i["action"]
    if not a:
        return
    s, op = ctx.s, a["op"]
    positive = answer.get("option_id") == "approve"
    if op == "approve_fix_design":
        require(s["phase"] == "fix_approval" and inputs(ctx.db) == a["input"] and a["report_id"] == s["report_id"]
                and not s.get("invalidated") and s["fix_authorization"] == a["authorization"], "补批对象已改变", "INPUT_CHANGED")
        ctx.active()
        require(not ctx.blocked(), "存在其他待答依赖", "BLOCKED")
        if positive:
            s.update(approval_id=i["interaction_id"], approved_design_version=s["design_version"],
                     approved_design_sha256=s["design_sha256"], phase="fix")
        else:
            workflow.cancel_fix_design(ctx)
        return
    if op in ("approve_design", "deliver", "fix_scope"):
        phase = {"approve_design": "design_approval", "deliver": "delivery_approval", "fix_scope": "fix_approval"}[op]
        require(s["phase"] == phase and inputs(ctx.db) == a["input"] and not s.get("invalidated"),
                "审批对象已过期", "INPUT_CHANGED")
        if op == "approve_design":
            # 即使设计正文未变，另一次定稿也可能重新划分实施范围。
            work = s.get("implementation") or {}
            require(a.get("designer_execution_id") == work.get("designer_execution_id") and
                    a.get("implementation_plan") == work.get("plan"), "实施分工已变化，请核对当前审批", "INPUT_CHANGED")
        ctx.active()
        require(not ctx.blocked() and not any(c["status"] in ("open", "disputed") for c in ctx.rows("conflicts")),
                "存在未解决的依赖", "BLOCKED")
        if not positive:
            s["phase"] = "design_revision" if op == "approve_design" or s["mode"] == "design" else "report"
            if s["phase"] == "design_revision":
                s["implementation"] = None
            return
    if op == "entry" and answer.get("option_id") == "bug_only":
        s["mode"] = "bug-review"
        positive = True
    if op == "resolve":
        c = ctx.row("conflicts", a["conflict_id"])
        require(c["status"] == "disputed" and c["interaction_id"] == i["interaction_id"], "裁决已过期", "INPUT_CHANGED")
        findings = [ctx.row("findings", fid) for fid in c["source_ids"] if fid in ctx.db["findings"]]
        outcomes = answer.get("finding_outcomes", {})
        require(isinstance(outcomes, dict) and set(outcomes) == {f["finding_id"] for f in findings},
                "请逐项登记用户对争议 Finding 的裁决")
        for f in findings:
            outcome = enum(outcomes[f["finding_id"]], ("upheld", "dismissed", "resolved", "unresolved"))
            require(f["status"] == "disputed" and f["conflict_id"] == c["conflict_id"], "发现已发生变化")
            if outcome == "resolved":
                require(f.get("fix_execution_id") and any(e["wave_id"] == c["wave_id"] and
                        e["status"] in ("submitted", "completed") and any(v["finding_id"] == f["finding_id"] and
                        v["outcome"] == "resolved" for v in e.get("verifications", [])) for e in ctx.rows("executions")),
                        "验证通过须有本轮审查者提交的修复复核证据")
            f.update(status="dismissed" if outcome == "dismissed" else "open", decision_id=decision["decision_id"])
        c.update(status="resolved", decision_id=decision["decision_id"], finding_outcomes=deepcopy(outcomes),
                 resolved_revision=s["revision"] + 1)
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
        if a["deferred"] != ctx.deferred_findings() or a["limitations"] != s["limitations"]:
            # 兼容升级前已发出的交付单，以及暂停期间已回答、尚待应用的批准。
            i.update(status="superseded", apply_on_resume=False)
            fresh = workflow.confirm_delivery(ctx)
            return dict(error="INPUT_CHANGED", message="交付限制已变化，请确认最新交付单", interaction_id=fresh["interaction_id"])
        require(not any(q["status"] == "waiting_for_user" for q in ctx.rows("interactions")), "请先处理剩余交互", "BLOCKED")
        require(a["report_id"] == s["report_id"] and not implementation.owners(s), "交付对象已改变")
        if s["mode"] != "design":
            report = ctx.row("reports", s["report_id"])
            require(report["input"] == inputs(ctx.db) and not any(
                f["wave_id"] and f["status"] in ("open", "disputed", "accepted_for_fix", "fixed_pending_verification")
                for f in ctx.code_findings()), "交付仍有未处置的问题或报告输入已改变", "BLOCKED")
        require(s["mode"] in ("review", "bug-review") or workflow.approved(ctx), "缺少有效设计批准", "BLOCKED")
        ctx.add("deliveries", "DEL", "delivery_id", **a, decision_id=decision["decision_id"],
                status="accepted_with_limitations" if a["limitations"] or a["deferred"] else "verified_pass")
        s.update(phase="done", lifecycle="completed")
        for c in ctx.claims():
            c["status"] = "finished"
    elif op == "fix_scope":
        require(a["report_id"] == s["report_id"], "报告已变更")
        fix, defer = answer.get("finding_ids", []), answer.get("defer", {})
        required = set(a["candidates"])
        optional = set(a.get("optional", []))
        design_changes = set(a.get("design_changes", []))
        require(isinstance(fix, list) and len(set(fix)) == len(fix) and isinstance(defer, dict) and
                set(fix).isdisjoint(defer) and set(fix) <= required | optional and
                required | design_changes <= set(fix) | set(defer) and
                set(defer) <= required | design_changes | optional | set(a.get("report_only", [])),
                "请明确列出修复范围，并逐项说明接受的剩余风险")
        for fid in optional - set(fix) - set(defer):
            ctx.row("findings", fid).update(status="reported_only", decision_id=decision["decision_id"])
        for fid, reason in defer.items():
            require(isinstance(reason, str) and reason.strip(), "延期必须记录风险")
            ctx.row("findings", fid).update(status="deferred_by_user", risk=reason, decision_id=decision["decision_id"])
        for fid in fix:
            f = ctx.row("findings", fid)
            require(f["status"] in ("open", "accepted_for_fix") and not f["duplicate_of"] and f["category"] != "design_gap", "设计缺陷须变更，仅可修复有效主项")
            f["status"] = "accepted_for_fix"
        if fix:
            require(workflow.approved(ctx) or s["mode"] == "review" and s["design_version"], "修复需要有效设计", "BLOCKED")
            require(s["fix_rounds_started"] < s["max_fix_rounds"], "达到修复轮数上限，请调整配置或范围", "BLOCKED")
            s.update(fix_authorization=dict(report_id=s["report_id"], finding_ids=fix, design_version=s["design_version"],
                                            fix_assignments={fid: a["fix_assignments"][fid] for fid in fix if fid in a.get("fix_assignments", {})},
                                            decision_id=decision["decision_id"]), phase="fix")
            implementation.prepare_fix(s)
            if not workflow.approved(ctx):
                s["phase"] = "fix_approval"
                ctx.confirm("design_approval", "请批准此导入设计作为已选修复项的写入基线。", dict(
                    op="approve_fix_design", input=inputs(ctx.db), report_id=s["report_id"],
                    path=ctx.db["versions"][str(s["design_version"])]["path"],
                    authorization=deepcopy(s["fix_authorization"])), "phase")
        else:
            s["fix_authorization"] = None
            workflow.delivery(ctx)
    elif op == "join_unknown":
        joined = claims.identity(ctx, dict(a, new_session_confirmed=True))
        decision["participant_id"] = joined["participant_id"]
        if not ctx.actor:
            ctx.actor = joined["participant_id"]
            decision["recorded_by"] = ctx.actor
    elif op in ("reopen_finding", "defer"):
        f = ctx.row("findings", a["finding_id"])
        batches = s["active_batches"] + s.get("last_batches", [])
        current = (f in ctx.code_findings() and s["phase"] in ("code_review", "report") if f["wave_id"] else
                   ctx.valid_finding_source(f) and f["batch_id"] in batches and s["phase"] in ("design_review", "design_revision"))
        require(current and i["input"] == inputs(ctx.db) and f["status"] == a.get("prior", f["status"]),
                "发现或处置依据已改变，请重新核对", "INPUT_CHANGED")
        if op == "reopen_finding":
            f.update(status="open", decision_id=decision["decision_id"], disposition_reason=a["reason"])
        else:
            f.update(status="deferred_by_user", risk=a["reason"], decision_id=decision["decision_id"])
    elif op == "claim":
        if a.get("substitute_for"):
            require(a["report_id"] == s["report_id"], "报告已变更，请重新确认代修", "INPUT_CHANGED")
        claims.claim_role(ctx, a["data"], a["participant"], approved=a["risks"], substitute_for=a.get("substitute_for"))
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
        decision["previous_value"] = config_value(ctx, a)
        if a["key"] == "expected_count" and not a.get("batch_id"):
            decision["previous_batch_counts"] = {b["batch_id"]: b["expected_count"] for b in ctx.rows("batches")
                                                 if b["role"] == a["role"] and b["state"] == "collecting"}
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
                workflow.requirement_version(ctx, body)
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
            require(c["scope"] == "persistent" and c["status"] in ("finished", "closed"), "认领不符合恢复条件")
            others = ctx.claims(role=c["role"])
            if c["role"] in ("implementer", "fixer"):
                require(all(old["participant_id"] != c["participant_id"] and old.get("assignment", 1) != c.get("assignment", 1)
                            for old in others), "实施者或分工重复")
            else:
                require(c["role"] in REVIEWERS or not others, "认领不符合恢复条件")
            c.update(status="active", generation=c["generation"] + 1)
        if a["goal"] == "implement":
            require(workflow.approved(ctx), "需重新设计审批", "BLOCKED")
            implementation.reset(ctx, ctx.row("interactions", s["approval_id"])["action"])
            s.update(phase="implementation", mode="full", required_code_roles=None, current_wave_id=None,
                     active_batches=[], report_id=None, fix_authorization=None, round_id=None, review_return=None)
        elif a["goal"] == "change":
            workflow.change(ctx, a["reason"])
        elif a["goal"] == "fix":
            auth = s["fix_authorization"]
            require(workflow.approved(ctx) and auth and auth["report_id"] == s["report_id"],
                    "无有效修复授权，请先重开审查并确认范围", "BLOCKED")
            baseline = ctx.row("snapshots", s["snapshot_id"])
            require(ctx.manifest["manifest_sha256"] == baseline["manifest_sha256"], "源码已变化，需先补审", "INPUT_CHANGED")
            s["phase"] = "fix"
            implementation.prepare_fix(s)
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
                    workflow.invalidate_review(ctx)
                from .artifacts import capture
                capture(ctx)
                s.update(mode="bug-review" if roles == ["bug-reviewer"] else "review", required_code_roles=roles)
            start_review(ctx, roles)
    elif op == "revise":
        revise(ctx, i, decision)


def revise(ctx, confirmation, decision):
    request = confirmation["action"]
    prior = ctx.row("interactions", request["prior"])
    previous = ctx.row("decisions", request["prior_decision"])
    require(prior["decision_id"] == previous["decision_id"] and prior["status"] == "answered", "原决定已失效", "INPUT_CHANGED")
    require(ctx.s["lifecycle"] in ("active", "paused"), "先重开已结束的 Task", "BLOCKED")
    proposed = request["proposed"]
    action = prior["action"] or {}
    op = action.get("op")
    reason = "变更决定 " + prior["interaction_id"] + "：" + decision["user_evidence"]
    decision.update(supersedes=previous["decision_id"], interaction_id=prior["interaction_id"],
                    confirmed_by=confirmation["interaction_id"], answer=deepcopy(proposed))
    if op == "config" and previous["answer"].get("option_id") == "approve" and proposed.get("option_id") == "reject":
        require("previous_value" in previous and config_value(ctx, action) == action["value"],
                "配置已改变或缺少旧值，请使用 config set 明确指定目标值", "INPUT_CHANGED")
        config(ctx, dict(action, value=previous["previous_value"], applied_value=action["value"]), restoring=True,
               batch_counts=previous.get("previous_batch_counts", {}))
    elif not op:
        # 仍在处理原节点时直接采用新答案。只有已使用旧答案的下游需要重新验证。
        ex = ctx.db["executions"].get(prior["execution_id"])
        consumed = prior["phase"] != ctx.s["phase"] or ex and ex["status"] in ("submitted", "completed")
        if consumed and prior["scope"]["kind"] != "operation":
            if prior["phase"] in ("requirements", "design", "design_review", "design_revision", "design_approval"):
                workflow.change(ctx, reason)
            elif ctx.s["current_wave_id"]:
                workflow.reassess(ctx, reason)
    elif op in ("approve_design", "approve_fix_design") and proposed.get("option_id") == "reject":
        s = ctx.s
        require(s["approval_id"] == prior["interaction_id"], "已有更新的设计批准", "INPUT_CHANGED")
        s.update(approval_id=None, approved_design_version=None, approved_design_sha256=None)
        if op == "approve_fix_design":
            if s["phase"] == "fix" and not implementation.owners(s) and s["report_id"] == action["report_id"]:
                workflow.cancel_fix_design(ctx)
            else:
                workflow.reassess(ctx, reason)
        elif s["phase"] in ("implementation", "delivery_approval") and not implementation.owners(s) and not s["current_wave_id"]:
            workflow.retire_approvals(ctx)
            s.update(phase="design_revision", implementation=None)
        else:
            workflow.change(ctx, reason)
    elif op == "entry" and prior["answer"].get("option_id") != "reject":
        workflow.change(ctx, reason)
    elif op == "fix_scope" and prior["answer"].get("option_id") == "reject":
        s = ctx.s
        items = ctx.code_findings()
        report = ctx.row("reports", action["report_id"])
        require(s["phase"] == "report" and s["current_wave_id"] == report["wave_id"] and
                not implementation.owners(s) and not s.get("invalidated") and
                workflow.fix_scope_action(ctx, items) == action and
                sorted(f["finding_id"] for f in items) == report["finding_ids"],
                "报告、输入或候选处置已变化，请按当前报告确认修复范围", "INPUT_CHANGED")
        require(not ctx.blocked(), "报告仍有待答依赖", "BLOCKED")
        for ex in ctx.rows("executions"):
            if ex["wave_id"] == report["wave_id"] and ex["phase"] == "report" and ex["status"] in ACTIVE:
                require(not ctx.blocked(ex["execution_id"]) and not ex["dependencies"], "报告仍有待答依赖", "BLOCKED")
                claims.interrupt(ctx, ex, "stale")
        s["phase"] = "fix_approval"
        apply(ctx, prior, proposed, decision)
    elif op == "fix_scope" and ctx.s["current_wave_id"]:
        if (ctx.s["phase"] in ("fix", "fix_approval", "delivery_approval") and
                not implementation.owners(ctx.s) and inputs(ctx.db) == action["input"] and
                ctx.s["report_id"] == action["report_id"]):
            for fid in set(action.get("optional", [])) | set(prior["answer"].get("finding_ids", [])) | set(prior["answer"].get("defer", {})):
                f = ctx.row("findings", fid)
                f["status"] = "reported_only" if f["scope"] == "unrelated_existing" else "open"
            workflow.retire_approvals(ctx)
            ctx.s.update(phase="fix_approval", fix_authorization=None)
            apply(ctx, prior, proposed, decision)
        else:
            workflow.reassess(ctx, reason)
    elif op == "resolve":
        c = ctx.row("conflicts", action["conflict_id"])
        require(c["status"] == "resolved" and c["decision_id"] == previous["decision_id"] and
                (not c["wave_id"] or c["wave_id"] == ctx.s["current_wave_id"]) and
                prior["input"] == inputs(ctx.db) and not ctx.s.get("invalidated") and not implementation.owners(ctx.s),
                "裁决输入已变化，需重新审查当前证据", "INPUT_CHANGED")
        c["status"] = "disputed"
        for fid in c["source_ids"]:
            if fid in ctx.db["findings"]:
                ctx.row("findings", fid)["status"] = "disputed"
        apply(ctx, prior, proposed, decision)
        if not c["wave_id"] and ctx.s["current_wave_id"]:
            # 实施后追加的设计查漏已有代码依赖，沿变更流程使下游输入失效。
            workflow.retire_approvals(ctx)
            workflow.change(ctx, reason)
        elif not c["wave_id"] and ctx.s["phase"] in ("design_approval", "delivery_approval", "implementation"):
            workflow.retire_approvals(ctx)
            batches = [ctx.row("findings", fid)["batch_id"] for fid in c["source_ids"] if fid in ctx.db["findings"]]
            ctx.s.update(phase="design_revision", approval_id=None, approved_design_version=None, approved_design_sha256=None,
                         implementation=None,
                         last_batches=list(dict.fromkeys(ctx.s.get("last_batches", []) + batches)))
        elif c["wave_id"] and ctx.s["phase"] in ("fix_approval", "delivery_approval", "fix"):
            workflow.retire_approvals(ctx)
            ctx.s.update(phase="report", fix_authorization=None)
    elif prior["answer"].get("option_id") == "reject":
        # 原操作未执行；按当前输入和资格重新校验。
        apply(ctx, prior, proposed, decision)
    elif op == "defer" and proposed.get("option_id") == "reject":
        f = ctx.row("findings", action["finding_id"])
        require(ctx.s["phase"] == "report" and f in ctx.code_findings() and f.get("decision_id") == previous["decision_id"],
                "请先返回报告阶段重新评估该问题", "BLOCKED")
        f.update(status="open", decision_id=decision["decision_id"])
    elif op in ("pause", "pause_participant") and proposed.get("option_id") == "reject":
        from .actions import dispatch
        require(not ctx.s["stop_action"] and (op == "pause" or action["participant"] == ctx.actor),
                "请等待停止回执或由原参与者恢复", "BLOCKED")
        dispatch(ctx, "resume", dict(scope="task" if op == "pause" else "participant", user_evidence=reason))
    else:
        # 已执行的接管、写入或交付无法通过替换旧答案撤销，应走当前对象的逆向操作。
        require(False, "该操作已生效，请按当前对象使用接管、恢复、重开或补审操作", "INVALID_TRANSITION")
    prior.update(answer=deepcopy(proposed), decision_id=decision["decision_id"])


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
    result = None
    if ctx.s["lifecycle"] == "paused" and i["action"] and i["action"]["op"] in ("approve_design", "approve_fix_design", "deliver", "fix_scope", "extra"):
        i["apply_on_resume"] = True
    else:
        result = apply(ctx, i, ans, decision)
    ctx.store.put("decisions/decisions.jsonl", encoded(decision) + b"\n", "append")
    return result or decision


def conflict(ctx, d, opening):
    require(not any(ctx.row("batches", bid)["state"] == "collecting" for bid in ctx.s["active_batches"]),
            "联合讨论需等待初审封口", "BLOCKED")
    mids = refs(ctx, d.get("message_ids", []), ("messages",))
    host_role = REVIEW_HOSTS.get(ctx.s["phase"], "designer" if ctx.s["phase"] == "design_revision" else "reporter")
    moderator = ctx.claims(ctx.actor, host_role)
    if opening:
        parties = refs(ctx, d.get("parties", []), ("participants",))
        require(len(set(parties)) == len(parties) >= 2 and (ctx.actor in parties or moderator) and mids, "争议需要相关各方及交流引用")
        c = ctx.add("conflicts", "CF", "conflict_id", subject=needed(d, "subject"), parties=parties, phase=ctx.s["phase"], wave_id=ctx.s["current_wave_id"],
                    source_ids=refs(ctx, d.get("source_ids", []), ("findings", "executions", "messages")), message_ids=mids,
                    status="open", discussion_round=0, max_discussion_rounds=ctx.db["task"]["config"]["max_discussion_rounds"],
                    contributions=[], agreements=[], interaction_id=None, decision_id=None, created_by=ctx.actor)
        # 按争议来源识别职责，接管其他职责不会同时接管发言资格。
        c["party_claims"] = {}
        sources = set(mids + c["source_ids"])
        for fid in sources.intersection(ctx.db["findings"]):
            sources.add(ctx.row("findings", fid)["source_execution_id"])
        for party in parties:
            roles = {m["role"] for m in ctx.rows("messages") if m["message_id"] in sources and m["participant_id"] == party and m["role"]}
            roles.update(e["role"] for e in ctx.rows("executions") if e["execution_id"] in sources and e["participant_id"] == party)
            candidates = [claim for claim in ctx.claims(party) if not roles or claim["role"] in roles]
            if len(candidates) == 1:
                c["party_claims"][party] = candidates[0]["claim_id"]
        for fid in c["source_ids"]:
            if fid in ctx.db["findings"]:
                f = ctx.row("findings", fid)
                require(ctx.valid_finding_source(f) and f["status"] in ("open", "fixed_pending_verification", "closed_verified")
                        and (f in ctx.code_findings() if f["wave_id"] else f["batch_id"] in
                             ctx.s["active_batches"] + ctx.s.get("last_batches", [])), "不能对历史或失效发现发起争议")
                c.setdefault("prior_status", {})[fid] = f["status"]
                f.update(status="disputed", conflict_id=c["conflict_id"])
        return c
    c = ctx.row("conflicts", needed(d, "conflict_id"))
    represented = [p for p in c["parties"] if c.get("representatives", {}).get(p, p) == ctx.actor]
    action = enum(d.get("action"), ("round", "agree", "withdraw", "escalate"))
    facilitating = (action in ("escalate", "withdraw") and moderator)
    require(c["status"] == "open" and (represented or facilitating), "当前参与者不能更新该争议")
    require(mids and (facilitating or all(ctx.row("messages", m)["participant_id"] == ctx.actor for m in mids)),
            "需要显式交流记录")
    if action == "round":
        used = c.setdefault("round_messages", [])
        require(set(mids) - set(used), "新回合需要新的显式立场或确认无补充的消息")
        used.extend(mids)
        c["agreements"] = [p for p in c["agreements"] if p not in represented]
    c["message_ids"] = list(dict.fromkeys(c["message_ids"] + mids))
    if action == "withdraw":
        require(c["created_by"] == ctx.actor, "仅提出者可撤回")
        c["status"] = "withdrawn"
    if action == "agree":
        c["agreements"] = sorted(set(c["agreements"]) | set(represented))
        if set(c["agreements"]) == set(c["parties"]):
            c["status"] = "agreed"
    if c["status"] in ("withdrawn", "agreed"):
        for fid, status in c.get("prior_status", {}).items():
            f = ctx.row("findings", fid)
            if f["status"] == "disputed" and f["conflict_id"] == c["conflict_id"]:
                f["status"] = status
    if action == "round":
        require(not set(represented).intersection(c["contributions"]), "本方已登记本轮立场")
        c["contributions"].extend(represented)
        if set(c["contributions"]) == set(c["parties"]):
            c["discussion_round"] += 1
            c["contributions"] = []
    if c["status"] == "open" and (action == "escalate" or c["discussion_round"] >= c["max_discussion_rounds"]):
        options = d.get("options", [])
        i = ctx.question("conflict_resolution", c["subject"], "phase", [ctx.s["phase"]], options=options,
                         action=dict(op="resolve", conflict_id=c["conflict_id"]), refs=c["message_ids"],
                         parties=c["parties"], source_ids=c["source_ids"])
        c.update(status="disputed", interaction_id=i["interaction_id"], limit_reached=action != "escalate")
    return c
