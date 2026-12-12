import json
from copy import deepcopy

from . import implementation
from .model import ACTIVE, IDENTITY, PHASE_ROLE, enum, get, ident, inputs, needed, now, require


class Context:
    def __init__(self, store, actor, manifest=None):
        self.store = store
        self.db = store.db
        self.s = self.db["state"]
        self.actor = actor
        self.manifest = manifest

    def rows(self, table):
        return self.db[table].values()

    def row(self, table, key):
        return get(self.db[table], key)

    def add(self, table, prefix, field, **values):
        key = ident(self.db[table], prefix)
        record = {field: key, **values}
        self.db[table][key] = record
        return record

    def claims(self, actor=None, role=None):
        return [c for c in self.rows("claims") if c["status"] == "active" and
                (actor is None or c["participant_id"] == actor) and (role is None or c["role"] == role)]

    def code_findings(self):
        # 变更前的索引继续解释旧报告，当前报告只处理本轮需求的主记录。
        floor = self.s.get("finding_checkpoint", 0)
        return [f for f in self.rows("findings") if f["wave_id"] and
                int(f["finding_id"].split("-")[1]) > floor and self.valid_finding_source(f) and f["status"] not in
                ("duplicate", "withdrawn", "stale", "dismissed")]

    def valid_finding_source(self, f):
        return self.row("executions", f["source_execution_id"])["status"] in ("submitted", "completed")

    def deferred_findings(self):
        # 代码重审会推进代码清单的检查点，设计延期决定随其所属需求继续有效。
        design = [f["finding_id"] for f in self.rows("findings")
                  if not f["wave_id"] and f["status"] == "deferred_by_user" and self.valid_finding_source(f)
                  and self.row("batches", f["batch_id"])["input"]["requirements_revision"] == self.s["requirements_revision"]]
        return sorted(design + [f["finding_id"] for f in self.code_findings() if f["status"] == "deferred_by_user"])

    def role(self, role):
        require(self.claims(self.actor, role), f"需要有效 {role} 认领", "INVALID_CLAIM")

    def active(self):
        stop = self.s["stop_action"]
        local_stop = stop and stop.get("participant") and stop["participant"] != self.actor
        require(self.s["lifecycle"] == "active" and (not stop or local_stop) and not self.s["pending_change_id"],
                "生命周期或停止屏障阻止执行", "BLOCKED")
        require(self.row("participants", self.actor)["status"] != "paused", "参与者已暂停", "BLOCKED")

    def inherits_question(self, claim_id, question):
        if question.get("successor_claim_id"):
            return question["successor_claim_id"] == claim_id
        if question["scope"]["kind"] != "execution":
            return False
        # 旧版暂停回执只保存了 stopped，按原执行的认领恢复其未答依赖。
        for eid in question["scope"]["ids"]:
            ex = self.row("executions", eid)
            if ex["claim_id"] == claim_id and not ex["batch_id"] and ex["status"] == "stopped" and ex["phase"] == self.s["phase"]:
                return True
        return False

    def blocked(self, execution=None, batch=None, wave=None, phase=None, claim_id=None):
        ids = {"execution": execution, "batch": batch, "wave": wave or self.s["current_wave_id"],
               "phase": phase or self.s["phase"], "task": self.s["task_id"]}
        if execution:
            claim_id = self.row("executions", execution)["claim_id"]
        for i in self.rows("interactions"):
            primary = self.row("interactions", i["duplicate_of"]) if i["duplicate_of"] else i
            # 接管时问题仍引用原执行，新执行首次 begin 之前也必须看到该依赖。
            if primary["status"] == "waiting_for_user" and (ids.get(i["scope"]["kind"]) in i["scope"]["ids"]
                    or claim_id is not None and self.inherits_question(claim_id, i)):
                return True
        return False

    def execution(self, data, statuses=("running",)):
        ex = self.row("executions", needed(data, "execution_id"))
        claim = self.row("claims", ex["claim_id"])
        require(ex["participant_id"] == self.actor and claim["status"] == "active" and
                claim["generation"] == ex["claim_generation"] and ex["status"] in statuses and
                ex["phase"] == self.s["phase"] and ex["input"] == inputs(self.db),
                "执行资格、状态或输入版本已失效，请重新读取 next", "STALE_EXECUTION")
        self.active()
        require(not self.blocked(ex["execution_id"], ex["batch_id"]), "执行正在等待答复", "BLOCKED")
        return ex

    def question(self, kind, question, scope, ids, *, options=None, action=None, refs=None, **meta):
        return self.add("interactions", "INT", "interaction_id", kind=kind, question=question,
                        created_by=self.actor, execution_id=ids[0] if scope == "execution" else None,
                        phase=self.s["phase"], scope=dict(kind=scope, ids=ids), input=inputs(self.db),
                        status="waiting_for_user", blocking=True, options=options or [], default_answer=None,
                        recommendation=meta.pop("recommendation", None), context_refs=refs or [],
                        duplicate_of=None, answer=None, created_at=now(), action=action, **meta)

    def confirm(self, kind, question, action, scope="operation", ids=None, refs=None):
        for row in self.rows("interactions"):
            if row["status"] == "waiting_for_user" and row["kind"] == kind and row["action"] == action:
                return row
        return self.question(kind, question, scope, ids or [self.s["phase"] if scope == "phase" else kind],
                             action=deepcopy(action), refs=refs, options=[{"id": "approve"}, {"id": "reject"}])

    def log(self, body, typ, *, ex=None, to=(), replies=(), interaction=None, blocking=False, path=None, role=None):
        who = self.row("participants", self.actor)
        header = {k: who[k] for k in (*IDENTITY, "identity_revision")}
        rec = self.add("messages", "MSG", "message_id", **header, task_id=self.s["task_id"], participant_id=self.actor,
                       phase=self.s["phase"], role=ex["role"] if ex else role, execution_id=ex and ex["execution_id"],
                       batch_id=ex and ex["batch_id"], design_version=self.s["design_version"],
                       snapshot_id=self.s["snapshot_id"], review_round=self.s["fix_rounds_started"], type=typ,
                       timestamp=now(), to=list(to), reply_to=list(replies), interaction_id=interaction, blocking=blocking)
        lines = [f"{k}: {json.dumps(v, ensure_ascii=False)}" for k, v in rec.items()]
        text = "## " + rec["message_id"] + "\n\n~~~yaml\n" + "\n".join(lines) + "\n~~~\n\n" + body + "\n\n"
        dest = path or "communication/messages.md"
        self.store.put(dest, text, "append")
        rec.update(body_sha256=self.store.put(".internal/messages/" + rec["message_id"] + ".md", body),
                   path=dest, handled_by=[])
        return rec

    def finish(self, ex, status="completed"):
        ex.update(status=status, finished_at=now())
        claim = self.row("claims", ex["claim_id"])
        if claim["scope"] == "once" and claim["status"] == "active":
            claim["status"] = "released"

    def refresh(self):
        s = self.s
        from .reviews import discussion_state
        discussion = discussion_state(self)
        pending = [i["interaction_id"] for i in self.rows("interactions") if i["status"] == "waiting_for_user"]
        active = [e for e in self.rows("executions") if e["status"] in ACTIVE]
        for ex in active:
            if ex["status"] in ("running", "waiting_for_user", "waiting_for_dependency"):
                if self.blocked(ex["execution_id"], ex["batch_id"]):
                    ex["status"] = "waiting_for_user"
                elif ex.get("dependencies"):
                    ex["status"] = "waiting_for_dependency"
                else:
                    ex["status"] = "running"
        s.update(active_executions=[e["execution_id"] for e in active], pending_interactions=pending)
        for p in self.rows("participants"):
            if p["status"] == "paused":
                continue
            own = [e["status"] for e in active if e["participant_id"] == p["participant_id"]]
            if s["lifecycle"] in ("completed", "closed"):
                p["status"] = "finished"
            elif "running" in own:
                p["status"] = "working"
            elif "waiting_for_user" in own:
                p["status"] = "waiting_for_user"
            else:
                p["status"] = "waiting" if self.claims(p["participant_id"]) else "released"
        if s["stop_action"] or any(e["status"] == "stop_requested" for e in active):
            s["gate"] = "awaiting_stop"
        elif s.get("invalidated"):
            s["gate"] = "invalidated_input"
        elif s["phase"] == "fix_approval" and s["fix_rounds_started"] >= s["max_fix_rounds"]:
            s["gate"] = "limit_reached"
        elif pending:
            s["gate"] = "awaiting_user"
        elif discussion and not discussion["participant_id"]:
            s["gate"] = "awaiting_host"
        elif discussion and discussion["can_conclude"]:
            s["gate"] = "awaiting_conclusion"
        elif s["active_batches"]:
            s["gate"] = "awaiting_reviewers"
        elif s["phase"] in ("implementation", "fix") and implementation.available(self, PHASE_ROLE[s["phase"]]):
            s["gate"] = "awaiting_claim"
        elif s["phase"] in PHASE_ROLE and not self.claims(role=PHASE_ROLE[s["phase"]]):
            s["gate"] = "awaiting_claim"
        else:
            s["gate"] = None
