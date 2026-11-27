import json

from .model import ACTIVE, PHASE_ROLE, REVIEWERS


def view(ctx):
    s = ctx.s
    batches = []
    for b in ctx.rows("batches"):
        members = [ctx.row("executions", eid) for eid in b["members"]]
        submitted = [e for e in members if e["status"] in ("submitted", "completed")]
        active = [e for e in members if e["status"] in (*ACTIVE, "completed")]
        batches.append(dict(batch_id=b["batch_id"], role=b["role"], state=b["state"], recommended=b["recommended_count"],
                            expected=b["expected_count"], claimed=len(active), submitted=len(submitted),
                            discussing=sum(not e.get("discussion_done") for e in submitted) if b["state"] == "discussing" else 0,
                            failed=sum(e["status"] == "failed" for e in members),
                            completed=sum(e["status"] == "completed" for e in submitted),
                            discussion_cancelled=sum(bool(e.get("discussion_cancelled")) for e in submitted),
                            cancelled=sum(e["status"] in ("cancelled", "skipped", "stopped", "stale") for e in members),
                            missing=max(0, (b["expected_count"] or 1) - len(active))))
    people = []
    stopping = []
    for p in ctx.rows("participants"):
        pid = p["participant_id"]
        work = [{k: e.get(k) for k in ("execution_id", "claim_id", "role", "phase", "status", "batch_id", "progress", "dependencies")}
                for e in ctx.rows("executions") if e["participant_id"] == pid]
        people.append(dict(p, claims=[c for c in ctx.rows("claims") if c["participant_id"] == pid], executions=work))
        for e in work:
            if e["status"] == "stop_requested":
                stopping.append(dict(identity=p, execution=e, prompt=f"请到该会话停止 {e['execution_id']}，确认在途命令结束后登记 stop ack。"))
    phases = ["requirements", "design", "design_review", "design_revision", "design_approval", "implementation",
              "code_review", "report", "fix_approval", "fix", "delivery_approval", "done"]
    complete = {e["phase"] for e in ctx.rows("executions") if e["status"] == "completed"}
    complete.update(i["phase"] for i in ctx.rows("interactions") if i["kind"] in
                    ("design_approval", "delivery_approval", "fix_scope_approval") and
                    i["status"] == "answered" and i["answer"].get("option_id") == "approve")
    # 后续审查轮的未执行阶段不能借用前一轮的完成标记。
    if s["phase"] in phases and s["lifecycle"] in ("active", "paused"):
        complete.difference_update(phases[phases.index(s["phase"]) + 1:])
    outside = set()
    if s["mode"] == "design":
        outside = {"implementation", "code_review", "report", "fix_approval", "fix"}
    elif s["mode"] in ("review", "bug-review"):
        outside = set(phases[:6])
    stage_status = {ph: "current" if ph == s["phase"] else "completed" if ph in complete else
                    "outside_scope" if ph in outside else "pending" for ph in phases}
    return dict(task=ctx.db["task"], state=s, participants=people, batches=batches,
                phases=stage_status,
                dependencies=[dict(execution_id=e["execution_id"], messages=e["dependencies"]) for e in ctx.rows("executions")
                              if e["status"] in ACTIVE and e["dependencies"]],
                remaining_findings=[{k: f[k] for k in ("finding_id", "status", "scope", "title")}
                                    for f in ctx.code_findings() if f["status"] not in
                                    ("closed_verified", "reported_only") and
                                    not any(ctx.row("batches", b)["state"] == "collecting" for b in s["active_batches"])],
                pending=[i for i in ctx.rows("interactions") if i["status"] == "waiting_for_user"],
                duplicates={i["interaction_id"]: i["duplicate_of"] for i in ctx.rows("interactions") if i["duplicate_of"]},
                stop_requests=stopping, missing_role=PHASE_ROLE.get(s["phase"]) if s["gate"] == "awaiting_claim" else None,
                deliveries=list(ctx.rows("deliveries")), risks=s["limitations"],
                note="身份、执行与时间均为最后登记状态。")


def next_work(ctx):
    pid, s = ctx.actor, ctx.s
    p = ctx.row("participants", pid)
    own = ctx.claims(pid)
    exs = [e for e in ctx.rows("executions") if e["participant_id"] == pid and e["status"] in ACTIVE]
    ready = []
    if (s["lifecycle"] == "active" and p["status"] != "paused" and (not s["stop_action"] or s["stop_action"].get("participant") not in (None, pid)) and s["entry_confirmed"]
            and not s.get("invalidated") and not ctx.blocked()):
        for c in own:
            if ctx.blocked(claim_id=c["claim_id"]):
                continue
            if c["role"] == PHASE_ROLE.get(s["phase"]) and not any(e["status"] == "stop_requested" for e in exs):
                if c["role"] not in ("implementer", "fixer") or not s["write_owner_execution_id"] or any(
                        e["execution_id"] == s["write_owner_execution_id"] for e in exs):
                    if not any(e["claim_id"] == c["claim_id"] and e["status"].startswith("waiting") for e in exs):
                        ready.append(c["claim_id"])
            for e in exs:
                if e["claim_id"] == c["claim_id"] and e["batch_id"] in s["active_batches"] and not ctx.blocked(e["execution_id"], e["batch_id"]):
                    if e["status"] in ("pending", "running") or (e["status"] == "submitted" and not e.get("discussion_done")
                            and all(ctx.row("batches", b)["state"] == "discussing" for b in s["active_batches"])):
                        ready.append(e["execution_id"])
    return dict(kind="ready" if ready else "waiting", reason=s["gate"] or s["phase"], lifecycle=s["lifecycle"],
                ready_executions=ready, executions=exs, pending_messages=[m["message_id"] for m in ctx.rows("messages")
                if pid in m["to"] and pid not in m["handled_by"]], pending_interactions=s["pending_interactions"],
                decisions=[d["decision_id"] for d in ctx.rows("decisions")], stop_requests=[e["execution_id"] for e in exs
                if e["status"] == "stop_requested"], skills=[b for b in ctx.rows("bindings") if b["status"] == "accepted"
                and s["phase"] in b["phases"] and any(c["role"] in b["roles"] for c in own) and not b.get("consumed")
                and (not b.get("stage_instance") or b["stage_instance"] == [s["phase"], s.get("phase_revision", 1)])])


def markdown(v):
    if "task" not in v or "participants" not in v:
        return json.dumps(v, ensure_ascii=False, indent=2)
    s, task = v["state"], v["task"]
    lines = [f"# {task['title']} · {s['task_id']}", "", f"{s['lifecycle']} · {s['mode']} · {s['phase']} · {s['gate'] or '可推进'}",
             f"设计 v{s['design_version']} · 审批 {s['approval_id']} · 快照 {s['snapshot_id']} · 修复 {s['fix_rounds_started']}/{s['max_fix_rounds']}",
             "", v["note"], ""]
    lines.extend(["范围 " + (", ".join(task["scope"]) or "依需求及批准设计"), "",
                  "阶段 · " + " → ".join(f"{key} ({value})" for key, value in v["phases"].items() if value != "outside_scope"),
                  "", "## 审查人数", ""])
    for b in v["batches"]:
        lines.append(f"- {b['batch_id']} {b['role']} · {b['state']} · 推荐 {b['recommended']} / 要求 {b['expected'] if b['expected'] is not None else '未设置（最低有效结果 1）'} / "
                     f"认领 {b['claimed']} / 提交 {b['submitted']} / 讨论中 {b['discussing']} / 完成 {b['completed']} / "
                     f"失败 {b['failed']} / 取消 {b['cancelled']} / 取消讨论 {b['discussion_cancelled']} / 缺 {b['missing']}")
    lines.extend(["", "## 参与者", ""])
    for p in v["participants"]:
        identity = " / ".join(str(p[k] or "unknown") for k in
                              ("platform", "agent_name", "model", "reasoning_effort", "account_nickname", "session_id", "session_title"))
        lines.append(f"- {p['participant_id']} · {identity} · {p['status']} · {p['updated_at']}")
        for c in p["claims"]:
            lines.append(f"  - {c['claim_id']} {c['role']} ({c['scope']}, {c['target']}) · {c['status']}")
        for e in p["executions"]:
            lines.append(f"  - {e['execution_id']} {e['phase']} · {e['status']}")
    if v["missing_role"]:
        lines.extend(["", "缺少负责人：" + v["missing_role"]])
    if v["pending"]:
        lines.extend(["", "## 待答问题", ""])
        for i in v["pending"]:
            lines.append(f"- {i['interaction_id']} · {i['created_by']} · {i['scope']} · {i['question']}")
            if i.get("proposers"):
                lines.append(f"  合并问题 {i['duplicates']} · 提出者 {i['proposers']} · 阻塞节点 {i['blocked_scopes']} · 上下文 {i['context_refs']}")
    if v["duplicates"]:
        lines.append("重复问题关联 " + json.dumps(v["duplicates"], ensure_ascii=False))
    for r in v["stop_requests"]:
        person = r["identity"]
        identity = " / ".join(str(person[k] or "unknown") for k in
                              ("agent_name", "platform", "model", "reasoning_effort", "account_nickname", "session_title", "session_id"))
        lines.append(f"- {person['participant_id']} · {identity} · {r['prompt']}")
    for key, label in (("dependencies", "待回复的定向消息"), ("deliveries", "已确认交付"), ("risks", "验证限制"),
                       ("remaining_findings", "剩余问题")):
        if v[key]:
            lines.extend(["", f"## {label}", "", *["- " + json.dumps(x, ensure_ascii=False) for x in v[key]]])
    return "\n".join(lines)
