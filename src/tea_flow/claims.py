from . import implementation
from .model import ACTIVE, IDENTITY, REVIEW_HOSTS, REVIEWERS, ROLES, WRITERS, enum, inputs, needed, now, require


def identity(ctx, data, update=False):
    fields = data.get("identity", {})
    require(isinstance(fields, dict) and set(fields) <= set(IDENTITY), "身份文件只能包含身份描述字段")
    require(all(v is None or isinstance(v, str) and v.strip() for v in fields.values()), "身份字段必须为文本或 null")
    if update:
        p = ctx.row("participants", ctx.actor)
        session_id = fields.get("session_id", p["session_id"])
        platform = fields.get("platform", p["platform"])
        require(not session_id or not any(other["participant_id"] != ctx.actor and other["session_id"] == session_id
                and other["platform"] == platform for other in ctx.rows("participants")),
                "原生会话已登记，使用其原 participant ID 恢复", "CLAIM_CONFLICT")
        for key in ("session_id", "platform"):
            require(not p[key] or fields.get(key, p[key]) == p[key], "不得改写已绑定会话身份")
        p.update(fields, identity_revision=p["identity_revision"] + 1, updated_at=now())
    else:
        if not fields.get("session_id") and data.get("new_session_confirmed") is not True:
            return ctx.confirm("claim_confirmation", "会话 ID 未知，请确认是新的独立会话，或拒绝并使用已有 participant ID 恢复。",
                               dict(op="join_unknown", identity=fields, identity_sources=data.get("identity_sources", {})))
        for p in ctx.rows("participants"):
            if fields.get("session_id") and fields["session_id"] == p["session_id"] and fields.get("platform") == p["platform"]:
                return {"participant_id": p["participant_id"], "restored": True}
        p = ctx.add("participants", "P", "participant_id", **{k: fields.get(k) for k in IDENTITY},
                    identity_sources={}, status="waiting", identity_revision=1, joined_at=now(), updated_at=now())
    for key in IDENTITY:
        if not update or key in fields:
            p["identity_sources"][key] = enum(data.get("identity_sources", {}).get(key, "user"), ("user", "native")) if p[key] else "unknown"
    return {"participant_id": p["participant_id"], "identity_revision": p["identity_revision"]}


def risks(ctx, participant, role):
    others = {c["role"] for c in ctx.rows("claims") if c["participant_id"] == participant}
    pairs = [("designer", "design-reviewer"), *((w, r) for w in WRITERS for r in REVIEWERS[1:])]
    return sorted({"/".join(pair) for pair in pairs if role in pair and set(pair) <= others | {role}})


def execution(ctx, claim, batch=None):
    return ctx.add("executions", "EXEC", "execution_id", claim_id=claim["claim_id"], claim_generation=claim["generation"],
                   participant_id=claim["participant_id"], role=claim["role"], phase=ctx.s["phase"],
                   batch_id=batch and batch["batch_id"], wave_id=ctx.s["current_wave_id"], input=inputs(ctx.db),
                   status="pending", round=ctx.s["fix_rounds_started"], started_at=None, finished_at=None,
                   result_artifact=None, result_message_id=None, independence="unknown", dependencies=[])


def enroll(ctx, batch, claim):
    if batch["state"] != "collecting" or claim["role"] != batch["role"]:
        return
    target = claim["target"]
    if target not in ("next", "current", batch["batch_id"]):
        return
    if claim.get("after_batch") == batch["batch_id"]:
        return
    if any(ctx.row("executions", eid)["participant_id"] == claim["participant_id"] and
           ctx.row("executions", eid)["status"] not in ("cancelled", "stale", "skipped", "failed", "stopped") for eid in batch["members"]):
        return
    if claim["scope"] == "once":
        claim["target"] = batch["batch_id"]
    ex = execution(ctx, claim, batch)
    previous = [ctx.row("executions", eid) for eid in batch["members"]]
    ex["retry_of"] = next((e["execution_id"] for e in reversed(previous) if e["claim_id"] == claim["claim_id"]), None)
    if ex["retry_of"]:
        for q in pending_questions(ctx, claim["claim_id"], {ex["retry_of"]}):
            q["successor_claim_id"] = claim["claim_id"]
    batch["members"].append(ex["execution_id"])


def claim_role(ctx, data, participant=None, approved=(), generation=1, substitute_for=None):
    ctx.active()
    p = participant or ctx.actor
    role = enum(needed(data, "role"), ROLES)
    if role == REVIEW_HOSTS.get(ctx.s["phase"]):
        require(not any(p in ctx.row("batches", bid).get("counted", []) for bid in ctx.s["active_batches"]),
                "已计入本轮独立审查的人不能接任主持人", "CLAIM_CONFLICT")
    scope = enum(needed(data, "scope"), ("once", "persistent"))
    number = data.get("assignment")
    if number is not None:
        require(role in WRITERS and type(number) is int and number >= 1, "只有实施者和修复者可指定从 1 开始的分工编号")
    target = data.get("target", "current")
    if target not in ("current", "next"):
        import re
        require(role in REVIEWERS and isinstance(target, str) and re.fullmatch(r"B-[0-9]{6}", target), "无效目标批次")
        existing = ctx.db["batches"].get(target)
        require(not existing or existing["role"] == role and existing["state"] == "collecting", "指定批次不接受认领")
    for c in ctx.claims(role=role):
        if c["participant_id"] == p:
            require(c["scope"] == scope and target in (c["target"], "current") and number in (None, c.get("assignment", 1)),
                    "已有同职责认领，不能重复认领其他分工", "CLAIM_CONFLICT")
            return c
        require(role in REVIEWERS or role in WRITERS, f"{role} 已由 {c['participant_id']} 认领", "CLAIM_CONFLICT")
    if role in WRITERS:
        number = implementation.select(ctx, p, number, role)
    risk = risks(ctx, p, role)
    known = set(ctx.row("participants", p).get("confirmed_risks", []))
    owner = implementation.fix_owners(ctx).get(str(number)) if role == "fixer" else None
    if substitute_for:
        require(substitute_for == owner, "原实施者已变更，请重新确认代修", "INPUT_CHANGED")
    handoff = generation == 1 and owner and p != owner and not substitute_for
    if handoff or set(risk) - known - set(approved):
        question = f"分工 {number} 原实施者为 {owner}，是否交给 {p} 代修？" if handoff else ""
        if risk:
            question += "同一会话可能自审，请确认职责组合 " + ", ".join(risk)
        action = dict(op="claim", participant=p, data=dict(data, assignment=number) if number else data, risks=risk)
        if handoff:
            action.update(substitute_for=owner, report_id=ctx.s["report_id"])
        return ctx.confirm("claim_confirmation", question, action)
    ctx.row("participants", p)["confirmed_risks"] = sorted(known | (set(approved) & set(risk)))
    claim = ctx.add("claims", "CL", "claim_id", participant_id=p, role=role, scope=scope, target=target,
                    status="active", generation=generation, created_at=now(), risks=risk)
    if number:
        claim["assignment"] = number
    if owner and owner != p:
        claim["substitute_for"] = owner
    for bid in ctx.s["active_batches"]:
        b = ctx.row("batches", bid)
        if target == "next" and b["role"] == role:
            claim["after_batch"] = bid
        enroll(ctx, b, claim)
    return claim


def interrupt(ctx, ex, status):
    if ex["status"] not in ACTIVE:
        return
    if ex["execution_id"] in implementation.owners(ctx.s):
        ex.update(status="stop_requested", stop_result=status)
    else:
        ex.update(status=status, finished_at=now())
        for fid in ex.get("findings", []):
            ctx.row("findings", fid)["status"] = "stale"


def release(ctx, claim, status="released"):
    claim["status"] = status
    for ex in ctx.rows("executions"):
        if ex["claim_id"] != claim["claim_id"] or ex["status"] not in ACTIVE:
            continue
        if ex["status"] == "submitted" and ex["batch_id"] and ctx.row("batches", ex["batch_id"])["state"] == "discussing":
            ex.update(discussion_done=True, discussion_cancelled=status)
        else:
            interrupt(ctx, ex, "cancelled")


def pending_questions(ctx, claim_id, execution_ids):
    for question in ctx.rows("interactions"):
        primary = ctx.row("interactions", question["duplicate_of"]) if question["duplicate_of"] else question
        if primary["status"] != "waiting_for_user" or question["scope"]["kind"] != "execution":
            continue
        if ctx.inherits_question(claim_id, question) or execution_ids.intersection(question["scope"]["ids"]):
            yield question


def force(ctx, data):
    ctx.active()
    c = ctx.row("claims", needed(data, "claim_id"))
    require(c["generation"] == data.get("generation") and c["status"] == "active" and c["participant_id"] != ctx.actor,
            "接管对象或 generation 已失效", "INVALID_CLAIM")
    require(not ctx.claims(ctx.actor, c["role"]), "接管者已有同职责有效认领", "CLAIM_CONFLICT")
    todo = [e["execution_id"] for e in ctx.rows("executions") if e["claim_id"] == c["claim_id"] and e["status"] in ACTIVE]
    return ctx.confirm("force_claim_confirmation", f"确认接管 {c['participant_id']} 的 {c['role']}？请核对在途执行、问题和自审风险。",
                       dict(op="force", claim_id=c["claim_id"], generation=c["generation"], participant=ctx.actor,
                            affected=todo, identity=dict(ctx.row("participants", c["participant_id"])),
                            interactions=[i["interaction_id"] for i in pending_questions(ctx, c["claim_id"], set(todo))],
                            risks=risks(ctx, ctx.actor, c["role"])))


def replace(ctx, action):
    c = ctx.row("claims", action["claim_id"])
    require(c["generation"] == action["generation"] and c["status"] == "active", "接管对象已改变", "INVALID_CLAIM")
    active_ids = {e["execution_id"] for e in ctx.rows("executions") if e["claim_id"] == c["claim_id"] and e["status"] in ACTIVE}
    questions = list(pending_questions(ctx, c["claim_id"], active_ids))
    release(ctx, c, "replaced")
    target = c["target"]
    if target in ctx.db["batches"] and ctx.row("batches", target)["state"] != "collecting":
        target = "current"
    new = claim_role(ctx, dict(role=c["role"], scope=c["scope"], target=target, assignment=c.get("assignment")), action["participant"],
                     approved=action["risks"], generation=c["generation"] + 1)
    require("claim_id" in new, "职责风险发生变化，请重新登记接管", "CONFIRMATION_REQUIRED")
    for question in questions:
        question["successor_claim_id"] = new["claim_id"]
    # 保留原始各方；替补代表被接管方发言，不能继承其已投出的同意。
    for conflict in ctx.rows("conflicts"):
        if conflict["status"] not in ("open", "disputed"):
            continue
        representatives = conflict.setdefault("representatives", {})
        for party in conflict["parties"]:
            if conflict.get("party_claims", {}).get(party) == c["claim_id"]:
                require(all(representatives.get(other, other) != action["participant"] for other in conflict["parties"]
                            if other != party), "争议双方须由不同参与者代表，请先裁决或选择其他接管者", "CLAIM_CONFLICT")
                conflict["party_claims"][party] = new["claim_id"]
                representatives[party] = action["participant"]
                for key in ("agreements", "contributions"):
                    conflict[key] = [p for p in conflict[key] if p != party]
    return new
