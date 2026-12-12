from copy import deepcopy

from . import implementation
from .artifacts import capture
from .claims import execution, interrupt, pending_questions, release, risks
from .model import ACTIVE, PHASE_ROLE, REVIEWERS, WRITERS, enum, inputs, needed, now, require, sha
from .reviews import batch, report_evidence, retire_wave_conflicts, start_review


def code_roles(ctx):
    return ctx.s.get("required_code_roles") or (["bug-reviewer"] if ctx.s["mode"] == "bug-review" else ["design-auditor", "bug-reviewer"])


def approved(ctx):
    s = ctx.s
    return (s["approval_id"] and s["approved_design_version"] == s["design_version"]
            and s["approved_design_sha256"] == s["design_sha256"] and not s.get("invalidated"))


def begin(ctx, data):
    ctx.active()
    s = ctx.s
    claim = ctx.row("claims", needed(data, "claim_id"))
    role = claim["role"]
    require(claim["status"] == "active" and claim["participant_id"] == ctx.actor, "认领无效", "INVALID_CLAIM")
    require(not s.get("invalidated") and s["entry_confirmed"], "输入失效或局部入口尚未确认", "BLOCKED")
    old = [e for e in ctx.rows("executions") if e["claim_id"] == claim["claim_id"] and e["status"] in ACTIVE]
    if role in REVIEWERS:
        candidates = [e for e in old if e["batch_id"] in s["active_batches"] and
                      (not data.get("batch_id") or e["batch_id"] == data["batch_id"])]
        require(len(candidates) == 1, "请选择开放的具体批次", "INVALID_TRANSITION")
        ex = candidates[0]
    else:
        require(PHASE_ROLE.get(s["phase"]) == role, "当前阶段与职责不符", "INVALID_TRANSITION")
        ex = old[0] if old else execution(ctx, claim)
    eid = ex["execution_id"]
    for i in ctx.rows("interactions"):
        if i.get("successor_claim_id") == claim["claim_id"]:
            if eid not in i["scope"]["ids"]:
                i["scope"]["ids"].append(eid)
            if role not in REVIEWERS:
                # 本次接续执行已承接问题，持续认领的后续阶段有各自的执行范围。
                i.pop("successor_claim_id", None)
    require(not ctx.blocked(eid, ex["batch_id"]) and ex["status"] in ("pending", "running"), "执行被阻塞或已提交", "BLOCKED")
    if ex["status"] == "running":
        return ex
    if role in WRITERS:
        require(approved(ctx) and implementation.ready(ctx, claim), "缺少有效设计批准、分工不可用或旧写入尚未停止", "BLOCKED")
        if role == "fixer":
            auth = s["fix_authorization"]
            require(auth and auth["design_version"] == s["design_version"] and auth["report_id"] == s["report_id"],
                    "修复范围需要用户授权", "BLOCKED")
            if not s["round_id"]:
                require(s["fix_rounds_started"] < s["max_fix_rounds"], "达到修复轮数上限", "BLOCKED")
                s["fix_rounds_started"] += 1
                r = ctx.add("rounds", "ROUND", "round_id", number=s["fix_rounds_started"], authorization=deepcopy(auth),
                            status="started")
                s["round_id"] = r["round_id"]
            repair = s.get("repair")
            ids = repair["targets"][str(claim["assignment"])] if repair else auth["finding_ids"]
            ex.update(finding_ids=list(ids), round=s["fix_rounds_started"])
        implementation.grant(ctx, claim, ex)
    evidence = data.get("independence_basis")
    independence = enum(data.get("independence", "unknown"),
                        ("unknown", "independent", "self_review"))
    if role in REVIEWERS and risks(ctx, ctx.actor, role):
        independence = "self_review"
    require(independence != "independent" or role in REVIEWERS and evidence, "独立审查需登记依据")
    ex.update(started_at=now(), status="running", input=inputs(ctx.db), independence_basis=evidence,
              independence=independence)
    return ex


def requirement_version(ctx, body, execution_id=None):
    s = ctx.s
    s["requirements_revision"] += 1
    version = s["requirements_revision"]
    path = f"requirements/v{version:03}.md"
    digest = ctx.store.put(path, body)
    ctx.store.put("requirements/current.md", body, "draft")
    ctx.db["requirement_versions"][str(version)] = dict(path=path, version=version, sha256=digest,
        execution_id=execution_id, author=deepcopy(ctx.row("participants", ctx.actor)))
    return path


def design_version(ctx, ex, body):
    s = ctx.s
    version = s["design_version"] + 1
    path = f"design/versions/v{version:03}.md"
    digest = ctx.store.put(path, body)
    ctx.store.put("design/current.md", body, "draft")
    ctx.db["versions"][str(version)] = dict(path=path, version=version, sha256=digest, execution_id=ex["execution_id"],
                                           requirements_revision=s["requirements_revision"],
                                           author=deepcopy(ctx.row("participants", ctx.actor)))
    s.update(design_version=version, design_sha256=digest, approval_id=None, approved_design_version=None,
             approved_design_sha256=None)
    return path


def approval(ctx, designer=None):
    s = ctx.s
    action = dict(op="approve_design", input=inputs(ctx.db), path=ctx.db["versions"][str(s["design_version"])]["path"],
                  scope=ctx.db["task"]["scope"], review_batches=s.get("last_batches", []))
    if designer and designer.get("implementation_plan"):
        action.update(implementation_plan=designer["implementation_plan"], designer_execution_id=designer["execution_id"])
    implementation.reset(ctx, action)
    s["phase"] = "design_approval"
    return ctx.confirm("design_approval", "请核对设计全文、实施分工、查漏处置及剩余风险，并明确是否批准此版本和范围。",
                       action, "phase")


def return_from_extra(ctx):
    saved = ctx.s.get("review_return")
    if not saved:
        return False
    for item in ctx.rows("extras"):
        if item.get("suspended_phase") == saved["phase"] and item["status"] == "active":
            item["status"] = "settled"
    ctx.s.update(saved, review_return=None)
    if saved["phase"] == "delivery_approval":
        confirm_delivery(ctx)
    return True


def delivery(ctx):
    if not return_from_extra(ctx):
        ctx.s["phase"] = "delivery_approval"
        return confirm_delivery(ctx)


def confirm_delivery(ctx):
    s = ctx.s
    action = dict(op="deliver", input=inputs(ctx.db), report_id=s["report_id"], limitations=list(s["limitations"]),
                  deferred=ctx.deferred_findings(), scope=ctx.db["task"]["scope"], mode=s["mode"],
                  review_batches=s.get("last_batches", []))
    for i in ctx.rows("interactions"):
        if i["kind"] == "delivery_approval" and (i["status"] == "waiting_for_user" or i.get("apply_on_resume")):
            if i["action"] == action:
                return i
            i.update(status="superseded", apply_on_resume=False)
    return ctx.confirm("delivery_approval", "请确认交付对象、验证证据和列出的剩余风险。", action, "phase")


def design_submit(ctx, data):
    ex = ctx.execution(data)
    require(ex["role"] == "designer" and ex["phase"] in ("design", "design_revision"), "不是设计提交节点", "INVALID_TRANSITION")
    s = ctx.s
    body = needed(data, "body")
    revision = ex["phase"] == "design_revision"
    dispositions = data.get("dispositions", {})
    if revision:
        findings = [f for f in ctx.rows("findings") if f["batch_id"] in s.get("last_batches", []) and
                    ctx.valid_finding_source(f) and f["status"] != "stale"]
        require(set(dispositions) == {f["finding_id"] for f in findings}, "必须逐项处理全部查漏发现")
        for f in findings:
            d = dispositions[f["finding_id"]]
            enum(d["status"], ("accepted", "clarified", "duplicate", "withdrawn", "disputed", "deferred_by_user", "dismissed"))
            needed(d, "reason")
            if d["status"] in ("withdrawn", "duplicate", "deferred_by_user", "dismissed"):
                require(f["status"] == d["status"], "处置缺少撤回、去重或用户决定")
            if d["status"] == "disputed":
                require(f["conflict_id"] and ctx.row("conflicts", f["conflict_id"])["status"] == "resolved", "争议尚未裁决")
        require(not any(c["status"] in ("open", "disputed") for c in ctx.rows("conflicts")), "存在未处理的争议", "BLOCKED")
    previous = ctx.db["versions"].get(str(s["design_version"]))
    changed = (not previous or sha(body.encode()) != s["design_sha256"] or
               previous["requirements_revision"] != s["requirements_revision"])
    material = changed and (not revision or enum(data.get("change_type"), ("material", "editorial")) == "material")
    if changed and revision:
        needed(data, "reason")
    path = design_version(ctx, ex, body) if changed else ctx.db["versions"][str(s["design_version"])]["path"]
    editorial = s.pop("editorial_change", None) == s["design_sha256"] and data.get("change_type") == "editorial"
    skip_review = s["mode"] == "implement" and not revision and s.get("skip_initial_review")
    final = editorial or skip_review or (revision and not material)
    if "implementation_plan" in data:
        require(final and not (s.get("review_return") and not changed),
                "仅提交审批的最终设计可划分实施分工", "INVALID_TRANSITION")
        ex["implementation_plan"] = implementation.validate_plan(ctx.db["task"], data["implementation_plan"])
    ex.update(result_artifact=path, dispositions=dispositions, reason=data.get("reason"))
    ctx.finish(ex)
    if revision and s.get("review_return"):
        if not changed and return_from_extra(ctx):
            return ex
        # 实质输入已改变，原暂停位置的执行与批准不能沿用。
        s["review_return"] = None
        for old in ctx.rows("executions"):
            if old["status"] in ACTIVE and old["input"]["design_version"] != s["design_version"]:
                interrupt(ctx, old, "stale")
    if editorial:
        needed(data, "reason")
    if final:
        approval(ctx, ex)
    else:
        s["implementation"] = None
        start_review(ctx, ["design-reviewer"])
        for item in ctx.rows("extras"):
            if item["status"] == "waiting_checkpoint" and item["roles"] == ["design-reviewer"]:
                item.update(status="active", batches=list(s["active_batches"]))
    return ex


def tests(data):
    records = data.get("tests")
    require(isinstance(records, list) and records, "需要实际测试记录，未执行须标记 not_run")
    for r in records:
        needed(r, "command")
        enum(r.get("status"), ("passed", "failed", "not_run"))
        needed(r, "evidence")
    return records


def submit(ctx, data):
    ex = ctx.execution(data)
    role, phase = ex["role"], ex["phase"]
    s = ctx.s
    body = needed(data, "body")
    if phase == "requirements" and role == "designer":
        path = requirement_version(ctx, body, ex["execution_id"])
        s["phase"] = "design"
    else:
        require(role in WRITERS and ex["execution_id"] in implementation.owners(s) and approved(ctx),
                "不是有效写入执行", "INVALID_TRANSITION")
        require(data.get("writes_stopped") is True and isinstance(data.get("paths"), list), "提交需确认写入停止并列出修改路径")
        from .artifacts import relative
        for p in data["paths"]:
            relative(p)
        import json
        start_file = ctx.db["files"][f"snapshots/{ex['base_snapshot_id']}.json"]
        before = json.loads(ctx.store.blob(start_file["hash"]))["manifest"]
        old_rows = {r["path"]: r for r in before}
        new_rows = {r["path"]: r for r in ctx.manifest["manifest"]}
        changed = {p for p in old_rows.keys() | new_rows.keys() if old_rows.get(p) != new_rows.get(p)}
        if ex.get("assignment"):
            changed = implementation.check_paths(ctx, ex, data["paths"], changed)
        unexpected = changed - set(data["paths"])
        if unexpected or ex.get("external_changes_pending"):
            paths = set(ex.get("external_changes_pending", [])) | unexpected
            if (set(data.get("external_paths", [])) != paths or not data.get("external_assessment") or
                    data.get("verified_manifest") != ctx.manifest["manifest_sha256"]):
                ex["external_changes_pending"] = sorted(paths)
                return dict(error="INPUT_CHANGED", message="请核对范围外源码变化，记录影响与重新验证证据",
                            paths=sorted(paths), manifest_sha256=ctx.manifest["manifest_sha256"])
            ex.update(external_assessment=data["external_assessment"], external_paths=sorted(paths),
                      external_changes_pending=[])
        ex.update(tests=tests(data), paths=data["paths"])
        for r in ex["tests"]:
            if r["status"] == "passed" and r.get("retests"):
                s["limitations"] = [item for item in s["limitations"] if not
                                    (item.get("execution_id") == r["retests"] and item.get("test", {}).get("command") == r["command"])]
            if r["status"] != "passed":
                s["limitations"].append(dict(execution_id=ex["execution_id"], test=r))
        folder = ("implementation/" if role == "implementer" else "fixes/") + ex["execution_id"]
        path = folder + "/result.md"
        ctx.log(body, "implementation_result" if role == "implementer" else "fix_result", ex=ex, path=path)
        from .model import encoded
        ctx.store.put(folder + "/tests.md", "\n".join("- " + encoded(r).decode() for r in ex["tests"]))
        if role == "fixer":
            fixes = data.get("fixes", {})
            require(set(fixes) == set(ex["finding_ids"]) and all(isinstance(x, str) and x.strip() for x in fixes.values()),
                    "修复证据必须逐项对应已批准范围")
            ex["fixes"] = fixes
        implementation.release_write(s, ex)
        if ex.get("assignment"):
            work = implementation.current(s)
            work["completed"][str(ex["assignment"])] = ex["execution_id"]
            if len(work["completed"]) < implementation.size(work):
                ex["result_artifact"] = path
                ctx.finish(ex)
                return ex
            require(not work["writers"], "仍有分工未停止写入", "BLOCKED")
            snapshot = capture(ctx)
            for eid in work["completed"].values():
                ctx.row("executions", eid)["output_snapshot_id"] = snapshot
        else:
            ex["output_snapshot_id"] = capture(ctx)
        if role == "fixer":
            # 跨分工主项须收齐所有实施者的修复证据，整轮只创建一份复审快照。
            repairs = [ctx.row("executions", eid) for eid in work["completed"].values()] if ex.get("assignment") else [ex]
            for fid in s["fix_authorization"]["finding_ids"]:
                evidence = {e["execution_id"]: e["fixes"][fid] for e in repairs if fid in e["fixes"]}
                ctx.row("findings", fid).update(status="fixed_pending_verification", fix_execution_id=next(iter(evidence)),
                                                fix_execution_ids=list(evidence), fix_evidence="\n".join(evidence.values()))
            s["repair"] = None
        elif not ex.get("assignment"):
            s["implemented_by"] = ctx.actor
        queued = [item for item in ctx.rows("extras") if item["status"] == "waiting_checkpoint"
                  and set(item["roles"]) <= set(REVIEWERS[1:])]
        roles = list(dict.fromkeys(code_roles(ctx) + [role for item in queued for role in item["roles"]]))
        start_review(ctx, roles)
        for item in queued:
            item.update(status="active", batches=[bid for bid in s["active_batches"]
                        if ctx.row("batches", bid)["role"] in item["roles"]])
        for item in list(ctx.rows("extras")):
            if item["status"] == "waiting_checkpoint" and item["roles"] == ["design-reviewer"]:
                open_extra(ctx, item)
    ex["result_artifact"] = path
    ctx.finish(ex)
    return ex


def assess_verifications(ctx, wid, resolutions):
    require(isinstance(resolutions, dict), "报告复核结论应按 Finding ID 列出")
    results = {}
    submitted = {}
    for e in ctx.rows("executions"):
        if e["wave_id"] == wid and e["status"] == "completed":
            for v in e.get("verifications", []):
                fid = v["finding_id"]
                results.setdefault(fid, []).append(v)
                submitted[fid] = max(submitted.get(fid, 0), e.get("submitted_revision", 0))
    for fid, evidence in results.items():
        f = ctx.row("findings", fid)
        outcomes = {v["outcome"] for v in evidence}
        if f["status"] in ("dismissed", "withdrawn", "stale"):
            continue
        if f.get("rediscovered_wave") == wid:
            outcomes.add("unresolved")
        c = ctx.db["conflicts"].get(f["conflict_id"], {})
        ruling = c.get("finding_outcomes", {}).get(fid) if c.get("wave_id") == wid else None
        if ruling == "upheld":
            ruling = "unresolved"
        if ruling == "unresolved":
            outcomes.add(ruling)
        if len(outcomes) > 1:
            outcome = ruling
            require(c.get("status") == "resolved" and c.get("wave_id") == wid and outcome in outcomes and
                    c.get("resolved_revision", 0) >= max(submitted[fid], f.get("rediscovered_revision", 0)),
                    "本轮复核存在相反证据，需要关联该主项的明确裁决", "BLOCKED", finding_id=fid)
        else:
            outcome = next(iter(outcomes))
        if fid in resolutions:
            require(resolutions[fid] == outcome, "报告结论与本轮证据或用户裁决不符")
        # 重出报告时，相同证据不能再次覆盖用户后续确认的延期或重开。
        assessment = [wid, submitted[fid], f.get("rediscovered_revision"), c.get("resolved_revision"), outcome]
        if assessment != f.get("assessment"):
            f.update(status="closed_verified" if outcome == "resolved" else "open", verification_evidence=evidence,
                     last_wave_id=wid, assessment=assessment)
    require(set(resolutions) <= results.keys(), "报告结论缺少相应复核证据")


def fix_scope_action(ctx, items):
    groups = dict(candidates=[], optional=[], design_changes=[], report_only=[])
    for f in items:
        if f["status"] == "reported_only":
            group = "report_only"
        elif f["status"] not in ("open", "accepted_for_fix", "disputed"):
            continue
        elif f["category"] == "design_gap":
            group = "design_changes"
        elif f["scope"] == "exposed_existing":
            group = "optional"
        else:
            group = "candidates"
        groups[group].append(f["finding_id"])
    report = ctx.row("reports", ctx.s["report_id"])
    return dict(op="fix_scope", report_id=ctx.s["report_id"], input=inputs(ctx.db),
                fix_assignments=report.get("fix_assignments", {}), owners=implementation.fix_owners(ctx), **groups)


def report(ctx, data):
    ex = ctx.execution(data)
    s = ctx.s
    wid = s["current_wave_id"]
    require(ex["role"] == "reporter" and ctx.row("waves", wid)["status"] == "settled", "审查尚未汇合", "BLOCKED")
    require(not any(c["status"] in ("open", "disputed") for c in ctx.rows("conflicts")), "争议仍未处置", "BLOCKED")
    assess_verifications(ctx, wid, data.get("resolutions", {}))
    items = ctx.code_findings()
    for f in items:
        if f["status"] == "open" and f["scope"] == "unrelated_existing":
            f["status"] = "reported_only"
    require(not any(f["status"] == "fixed_pending_verification" for f in items), "修复项缺少本轮复核证据", "BLOCKED")
    ids = {f["finding_id"] for f in items}
    require(set(data.get("finding_ids", [])) == ids, "报告必须列出全部有效主 Finding", expected=sorted(ids))
    body = needed(data, "body")
    r = ctx.add("reports", "R", "report_id", wave_id=wid, input=inputs(ctx.db), finding_ids=sorted(ids),
                author=deepcopy(ctx.row("participants", ctx.actor)), execution_id=ex["execution_id"])
    r["fix_assignments"] = implementation.fix_assignments(ctx, items, data.get("fix_assignments", {}))
    path = f"review/{wid}/reports/{r['report_id']}.md"
    msg = ctx.log(body + "\n" + report_evidence(ctx, wid, items, r["fix_assignments"]), "report", ex=ex, path=path)
    ctx.store.put(f"review/{wid}/report.md", ctx.store.file_bytes(path), "current")
    r.update(path=path, sha256=ctx.db["files"][path]["hash"])
    s["report_id"] = r["report_id"]
    ex.update(result_artifact=path, result_message_id=msg["message_id"])
    ctx.finish(ex)
    if s["round_id"]:
        ctx.row("rounds", s["round_id"])["status"] = "completed"
        s["fix_rounds_completed"] += 1
        s["round_id"] = None
    action = fix_scope_action(ctx, items)
    todo = sorted(action["candidates"] + action["optional"] + action["design_changes"])
    if todo:
        s["phase"] = "fix_approval"
        auth = s["fix_authorization"]
        if (auth and not action["design_changes"] and set(todo) <= set(auth["finding_ids"])
                and all(auth.get("fix_assignments", {}).get(fid) == r["fix_assignments"].get(fid) for fid in todo)
                and auth["design_version"] == s["design_version"] and s["fix_rounds_started"] < s["max_fix_rounds"]):
            auth["finding_ids"] = todo
            for fid in todo:
                ctx.row("findings", fid)["status"] = "accepted_for_fix"
            auth["report_id"] = r["report_id"]
            s["phase"] = "fix"
            implementation.prepare_fix(s)
        else:
            ctx.confirm("fix_scope_approval", "请按主 Finding 指定修复项及明确接受的其余风险，设计缺陷需变更。", action, "phase")
    else:
        delivery(ctx)
    return r


def stop(ctx, action, reason, participant=None):
    s = ctx.s
    require(not s["stop_action"], "已有停止请求", "BLOCKED")
    s["stop_action"] = dict(op=action, reason=reason, participant=participant)
    affected = []
    for ex in ctx.rows("executions"):
        if ex["status"] in ACTIVE and (not participant or ex["participant_id"] == participant):
            affected.append(ex["execution_id"])
            if ex["status"] in ("running", "waiting_for_user", "waiting_for_dependency") or ex["execution_id"] in implementation.owners(s):
                ex.update(status="stop_requested", stop_result="stopped")
            elif action not in ("pause", "pause_participant"):
                interrupt(ctx, ex, "stale")
    return affected


def change(ctx, description):
    s = ctx.s
    if s["pending_change_id"]:
        c = ctx.row("changes", s["pending_change_id"])
        c.setdefault("additions", []).append(description)
        return c
    affected = stop(ctx, "change", description)
    c = ctx.add("changes", "CR", "change_id", created_by=ctx.actor, description=description,
                base_requirements_revision=s["requirements_revision"], base_design_version=s["design_version"],
                affected_executions=affected, status="waiting_for_stop", stop_acknowledgements=[], resume_target=s["phase"])
    s.update(pending_change_id=c["change_id"], approval_id=None, fix_authorization=None)
    return c


def invalidate_wave(ctx):
    wid = ctx.s["current_wave_id"]
    if not wid:
        return
    retire_wave_conflicts(ctx, wid)
    if not any(d.get("report_id") and ctx.row("reports", d["report_id"])["wave_id"] == wid
               for d in ctx.rows("deliveries")):
        ctx.row("waves", wid)["status"] = "stale"


def invalidate_review(ctx):
    invalidate_wave(ctx)
    # 旧交付的最终处置保留在历史索引中，新的需求从独立清单开始。
    for f in ctx.code_findings():
        if f["status"] in ("open", "accepted_for_fix", "fixed_pending_verification", "disputed"):
            f["status"] = "stale"
    ctx.s["finding_checkpoint"] = len(ctx.db["findings"])


def cancel_fix_design(ctx):
    for fid in ctx.s["fix_authorization"]["finding_ids"]:
        ctx.row("findings", fid)["status"] = "open"
    ctx.s.update(phase="report", fix_authorization=None)


def retire_approvals(ctx):
    for i in ctx.rows("interactions"):
        if (i["status"] == "waiting_for_user" or i.get("apply_on_resume")) and i["kind"] in (
                "delivery_approval", "fix_scope_approval", "design_approval"):
            i.update(status="superseded", apply_on_resume=False)


def reassess(ctx, reason):
    require(ctx.s["current_wave_id"], "缺少待重新审查的代码输入")
    stop(ctx, "reassess_review", reason)
    ctx.s["fix_authorization"] = None
    retire_approvals(ctx)


def settle_stop(ctx):
    s = ctx.s
    action = s["stop_action"]
    if not action or any(e["status"] == "stop_requested" for e in ctx.rows("executions")):
        return
    op = action["op"]
    if op == "change":
        change_record = ctx.row("changes", s["pending_change_id"])
        change_record["status"] = "ready_for_design"
        ctx.db["task"].update(change_record.get("source_selection", {}))
        for i in ctx.rows("interactions"):
            if i.get("apply_on_resume") or i["status"] == "waiting_for_user" and i["scope"]["kind"] != "operation":
                i.update(status="superseded", apply_on_resume=False)
        invalidate_review(ctx)
        for b in s["active_batches"]:
            ctx.row("batches", b)["state"] = "stale"
        for ex in ctx.rows("executions"):
            if ex["status"] in ACTIVE:
                interrupt(ctx, ex, "stale")
        for c in ctx.rows("conflicts"):
            if c["status"] in ("open", "disputed"):
                c["status"] = "superseded"
        if s["round_id"]:
            ctx.row("rounds", s["round_id"])["status"] = "interrupted"
        editorial = (change_record.get("draft_sha256") if change_record.get("change_type") == "editorial" else None)
        s.update(phase="design" if editorial else "requirements", editorial_change=editorial,
                 pending_change_id=None, active_batches=[], last_batches=[], approved_design_version=None,
                 approved_design_sha256=None, current_wave_id=None, snapshot_id=None, invalidated=None,
                 report_id=None, round_id=None, entry_confirmed=True, skip_initial_review=False, review_return=None,
                 implementation=None, implemented_by=None, repair=None)
    elif op == "reassess_review":
        invalidate_review(ctx)
        for bid in s["active_batches"]:
            ctx.row("batches", bid)["state"] = "stale"
        for c in ctx.rows("conflicts"):
            if c["status"] in ("open", "disputed"):
                c["status"] = "superseded"
        for i in ctx.rows("interactions"):
            if i["status"] == "waiting_for_user" and i["scope"]["kind"] != "operation":
                i["status"] = "superseded"
        if s["round_id"]:
            ctx.row("rounds", s["round_id"])["status"] = "interrupted"
        capture(ctx)
        s.update(round_id=None, report_id=None, invalidated=None)
        start_review(ctx, code_roles(ctx))
    elif op == "close":
        s["lifecycle"] = "closed"
        for i in ctx.rows("interactions"):
            if i["status"] == "waiting_for_user":
                i["status"] = "superseded"
        s["close_reason"] = action["reason"]
        for c in ctx.claims():
            release(ctx, c, "closed")
    elif op == "pause":
        s["lifecycle"] = "paused"
    else:
        ctx.row("participants", action["participant"])["status"] = "paused"
    s["stop_action"] = None


def stop_ack(ctx, data, manual=False):
    ex = ctx.row("executions", needed(data, "execution_id"))
    require(ex["status"] == "stop_requested", "执行没有停止请求", "INVALID_TRANSITION")
    if ex["participant_id"] != ctx.actor and not manual:
        return ctx.confirm("stop_confirmation", "请确认操作者已终止该执行且核实全部写入已停止。",
                           dict(op="stop_ack", execution_id=ex["execution_id"], reason=needed(data, "reason")))
    require(manual or data.get("writes_stopped") is True, "需要确认在途命令已经结束")
    ex.update(status=ex.get("stop_result", "stopped"), stop_evidence=needed(data, "reason"), stopped_by=ctx.actor,
              stop_source="explicit_user_response" if manual else "executor", finished_at=now())
    implementation.release_write(ctx.s, ex)
    stop = ctx.s["stop_action"]
    if stop and stop["op"] in ("pause", "pause_participant"):
        if ex["batch_id"]:
            # 审查暂停保留同一执行的成员资格、问题及定向澄清依赖。
            ex.update(status="paused", finished_at=None)
        else:
            # 非审查角色恢复时会重新取得执行资格，未答问题须在新执行开始前阻塞认领。
            for question in pending_questions(ctx, ex["claim_id"], {ex["execution_id"]}):
                question["successor_claim_id"] = ex["claim_id"]
    if ctx.s["pending_change_id"]:
        ctx.row("changes", ctx.s["pending_change_id"])["stop_acknowledgements"].append(ex["execution_id"])
    return ex


def extra(ctx, roles):
    s = ctx.s
    require(s["lifecycle"] == "active", "已结束任务需先重开", "BLOCKED")
    require(roles and len(set(roles)) == len(roles) and set(roles) <= set(REVIEWERS), "无效补审职责")
    design = roles == ["design-reviewer"]
    require(design or "design-reviewer" not in roles, "设计查漏和代码审查需分开申请")
    item = ctx.add("extras", "EXTRA", "extra_id", roles=roles, resume_phase=s["phase"], status="active")
    if (implementation.owners(s) or s["phase"] in ("implementation", "fix") and implementation.current(s) and not s.get("invalidated")
            or s["phase"] in ("implementation", "fix") and not design and not s.get("invalidated")
            or not s["design_version"] and design):
        item["status"] = "waiting_checkpoint"
        return item
    return open_extra(ctx, item)


def review_changed_source(ctx, item):
    s = ctx.s
    wid = s["current_wave_id"]
    roles = ctx.row("waves", wid)["roles"] if wid else code_roles(ctx)
    invalidate_wave(ctx)
    for bid in s["active_batches"]:
        ctx.row("batches", bid)["state"] = "stale"
    for f in ctx.code_findings():
        if f["wave_id"] == wid and f["status"] in ("open", "disputed", "accepted_for_fix"):
            f["status"] = "stale"
        elif f["status"] == "accepted_for_fix":
            f["status"] = "open"
    for ex in ctx.rows("executions"):
        if ex["wave_id"] == wid:
            interrupt(ctx, ex, "stale")
    for i in ctx.rows("interactions"):
        if (i["status"] == "waiting_for_user" and i["scope"]["kind"] not in ("operation", "task") and
                i["input"]["snapshot_id"] == s["snapshot_id"]):
            i["status"] = "superseded"
    if s["phase"] == "fix" and s["round_id"]:
        ctx.row("rounds", s["round_id"])["status"] = "interrupted"
        s["round_id"] = None
    s.update(invalidated=None, fix_authorization=None, report_id=None)
    capture(ctx)
    start_review(ctx, list(dict.fromkeys(roles + item["roles"])))
    item["batches"] = list(s["active_batches"])
    return item


def open_extra(ctx, item):
    s, roles = ctx.s, item["roles"]
    design = roles == ["design-reviewer"]
    item["status"] = "active"
    require("design-auditor" not in roles or s["design_version"], "设计审计需要已登记的设计")
    if s.get("invalidated"):
        require(s["invalidated"]["kind"] == "source" and not design, "工作稿变更需先登记 Change", "INPUT_CHANGED")
        return review_changed_source(ctx, item)
    # 对已经汇合的稳定代码批次补审时，原始结果继续属于同一 wave。
    wid = s["current_wave_id"]
    if (not design and wid and s["phase"] in ("report", "delivery_approval", "fix_approval")
            and ctx.row("waves", wid)["status"] == "settled"):
        retire_approvals(ctx)
        for ex in ctx.rows("executions"):
            if ex["phase"] == "report":
                interrupt(ctx, ex, "stale")
        for f in ctx.code_findings():
            if f["status"] == "accepted_for_fix":
                f["status"] = "open"
        s.update(phase="code_review", active_batches=[], fix_authorization=None, report_id=None)
        ctx.row("waves", wid)["status"] = "collecting"
        for role in roles:
            batch(ctx, role, wid)
        item["batches"] = list(s["active_batches"])
        return item
    if s["active_batches"] and design == (s["phase"] == "design_review"):
        for role in roles:
            if not any(ctx.row("batches", b)["role"] == role and ctx.row("batches", b)["state"] == "collecting" for b in s["active_batches"]):
                batch(ctx, role, s["current_wave_id"])
        item["batches"] = list(s["active_batches"])
    else:
        same_path = s["phase"] in ("design_review", "design_revision", "design_approval") if design else (
            s["phase"] in ("code_review", "report", "fix_approval", "delivery_approval", "done") and s["mode"] != "design")
        if not same_path:
            require(not s.get("review_return"), "请先结束已挂起主流程的补审", "BLOCKED")
            keys = ("phase", "current_wave_id", "active_batches", "snapshot_id", "report_id", "last_batches")
            s["review_return"] = {key: deepcopy(s.get(key)) for key in keys}
            item["suspended_phase"] = s["phase"]
        else:
            if design:
                s["implementation"] = None
            for ex in ctx.rows("executions"):
                if ex["status"] in ACTIVE:
                    interrupt(ctx, ex, "stale")
            for i in ctx.rows("interactions"):
                if i["status"] == "waiting_for_user" and i["scope"]["kind"] != "operation":
                    i["status"] = "superseded"
        if not design:
            require("design-auditor" not in roles or s["design_version"], "缺少设计约束，请补充设计或选择 Bug Review")
            capture(ctx)
        start_review(ctx, roles)
        item["batches"] = list(s["active_batches"])
    return item
