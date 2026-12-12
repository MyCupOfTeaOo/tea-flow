import json
import re
import uuid
from contextlib import contextmanager
from pathlib import Path

from . import implementation, monitor
from .actions import dispatch
from .artifacts import manifest, project_root
from .context import Context
from .model import Error, encoded, initial, needed, now, require, sha
from .reviews import reconcile
from .store import Store, lock, safe, task_dir
from .workflow import settle_stop

QUERIES = ("status", "monitor", "next", "message list", "snapshot verify", "operation show")
CAPTURE = ("stop ack", "finding add", "finding amend", "begin", "review submit", "review discussion-done", "review conclude", "execution submit", "snapshot capture", "snapshot verify",
           "report submit", "interaction answer", "advance", "resume", "next")


def list_tasks(root):
    base = safe(root, ".tea-flow")
    result = []
    if base.is_dir():
        for folder in sorted(base.iterdir()):
            path = task_dir(root, folder.name)
            if not path.is_dir():
                continue
            try:
                with lock(path):
                    store = Store(path)
                    result.append(dict(store.db["task"], lifecycle=store.db["state"]["lifecycle"], phase=store.db["state"]["phase"]))
            except Error as exc:
                result.append(dict(task_id=folder.name, error=exc.code, diagnostic=str(exc)))
    return result


def require_session(root, task, identity):
    sid = identity.get("session_id")
    if not sid:
        return
    for t in list_tasks(root):
        if t["task_id"] == task:
            continue
        require("error" not in t, "其他 Task 无法读取，暂不能核对会话绑定", t.get("error", "BLOCKED"))
        path = task_dir(root, t["task_id"])
        with lock(path):
            participants = Store(path).db["participants"]
        require(not any(p["session_id"] == sid and p["platform"] == identity.get("platform") for p in participants.values()),
                "该原生会话已绑定另一独立需求，请恢复原 Task", "CLAIM_CONFLICT")


def drift(ctx):
    s = ctx.s
    observed = {}
    for name in ("design/current.md", "requirements/current.md"):
        e = ctx.db["files"].get(name)
        p = safe(ctx.store.path, name)
        if e and p.is_file():
            digest = sha(p.read_bytes())
            if digest != e["hash"] and digest != s.get("evaluating_drafts", {}).get(name):
                observed[name] = digest
    if observed:
        return {"kind": "draft", "observed": observed}
    snap = s["snapshot_id"]
    if (snap and ctx.manifest and s["phase"] in ("code_review", "report", "fix_approval", "delivery_approval", "fix")
            and not implementation.owners(s) and not (s["phase"] == "fix" and (s.get("repair") or {}).get("base_snapshot_id")) and
            ctx.manifest["manifest_sha256"] != ctx.row("snapshots", snap)["manifest_sha256"]):
        return {"kind": "source", "snapshot_id": snap, "observed": ctx.manifest["manifest_sha256"]}
    return None


def visible_messages(ctx):
    """未绑定参与者的只读视图只能看到公开消息，初审封口前隔离审查内容。"""
    collecting = any(ctx.row("batches", bid)["state"] == "collecting" for bid in ctx.s["active_batches"])
    for m in ctx.rows("messages"):
        if (m["to"] and ctx.actor not in m["to"] and m["participant_id"] != ctx.actor or
                collecting and ctx.actor != m["participant_id"] and m["type"] in ("review_result", "report", "disagreement", "discussion")):
            continue
        yield m


def read(ctx, cmd, d):
    if cmd in ("monitor", "status"):
        return monitor.view(ctx)
    if cmd == "next":
        return monitor.next_work(ctx)
    if cmd == "operation show":
        op = needed(d, "id")
        require(op in ctx.store.ops, "没有该操作")
        _, result, revision = ctx.store.ops[op]
        return dict(operation_id=op, revision=revision, result=result)
    if cmd == "snapshot verify":
        sid = d.get("snapshot_id") or ctx.s["snapshot_id"]
        snap = ctx.row("snapshots", sid)
        return dict(snapshot_id=sid, matches=snap["manifest_sha256"] == ctx.manifest["manifest_sha256"],
                    actual=ctx.manifest["manifest_sha256"])
    rows = []
    for m in visible_messages(ctx):
        if (d.get("type") and m["type"] != d["type"] or d.get("to") and d["to"] not in m["to"]
                or int(m["message_id"].split("-")[1]) <= d.get("after", 0)):
            continue
        rows.append(dict(m, body=ctx.store.blob(m["body_sha256"]).decode()))
    return rows


def check_view(ctx, mismatch):
    if mismatch:
        ctx.s["invalidated"] = mismatch
        ctx.s["gate"] = "invalidated_input"
    projection = safe(ctx.store.path, "state.json")
    try:
        lag = json.loads(projection.read_bytes()).get("revision") != ctx.store.seq
    except (OSError, ValueError, AttributeError):
        lag = True
    if lag:
        ctx.store.warnings.append("投影滞后，显示权威事件视图")


def result(task, revision, value, warnings=()):
    if isinstance(value, dict) and "error" in value:
        raise Error(value["error"], value["message"], **{k: v for k, v in value.items() if k not in ("error", "message")},
                    revision=revision)
    return dict(ok=True, task_id=task, revision=revision, result=value, warnings=list(warnings))


def replay(store, task, op, fingerprint, cmd):
    original, value, revision = store.ops[op]
    require(original == fingerprint, "操作 ID 已用于不同内容")
    if cmd not in QUERIES:
        for digest in store.references:
            store.blob(digest)
        store.project()
    return result(task, revision, value, store.warnings)


def scan_request(db, cmd, data):
    s = db["state"]
    if (s["stop_action"] or {}).get("op") == "reassess_review" or cmd.startswith("snapshot "):
        return True, None
    work = implementation.current(s)
    if work and s["phase"] in ("implementation", "fix") and s["lifecycle"] in ("active", "paused"):
        if cmd == "execution submit":
            ex = db["executions"].get(data.get("execution_id"), {})
            return True, None if implementation.last_part(work) else ex.get("write_paths")
        # 第一位实施者建立共同基线，其余会话开工或查询时不读取在途改动。
        return (cmd == "begin" or s["phase"] == "fix") and not work["base_snapshot_id"], None
    need = (s["phase"] in ("implementation", "code_review", "report", "fix", "fix_approval")
            or s["phase"] == "delivery_approval" and s["mode"] != "design"
            or cmd == "interaction answer" and db["interactions"].get(data.get("interaction_id"), {}).get("kind")
            in ("workflow_choice", "reopen_confirmation"))
    return need, None


@contextmanager
def transaction(path, cmd, data, op):
    with lock(path):
        store = Store(path, repair_tail=cmd == "recover" and data.get("repair_tail") is True)
        if cmd not in CAPTURE or op in store.ops:
            yield store, None
            return
        need, paths = scan_request(store.db, cmd, data)
        if not need:
            yield store, None
            return
        before = store.db["state"]
        meta = store.db["task"]
    # 清单在锁外扫描。并发提交可能把局部提交变为最后一份，此时补采稳定的全量清单。
    while True:
        prepared = manifest(meta, write_paths=paths)
        with lock(path):
            store = Store(path)
            s = store.db["state"]
            if op not in store.ops:
                require(all(s.get(k) == before.get(k) for k in ("phase", "phase_revision", "design_version", "write_owner_execution_id")),
                        "计算清单期间输入发生变化，请重新读取", "INPUT_CHANGED")
                work = implementation.current(s)
                if cmd == "begin" and s["phase"] in ("implementation", "fix") and work and work["base_snapshot_id"]:
                    # 另一位实施者已先取得许可，只使用其写入前捕获的基线。
                    prepared = None
                else:
                    require(s["snapshot_id"] == before["snapshot_id"], "计算清单期间快照已改变", "INPUT_CHANGED")
                if paths and work and implementation.last_part(work):
                    paths = None
                    continue
            yield store, prepared
            return


def execute(project, task, actor, cmd, data=None, operation_id=None):
    d = data if data is not None else {}
    require(isinstance(d, dict), "命令输入应为 JSON 对象")
    root = project_root(project)
    op = operation_id or str(uuid.uuid4())
    fingerprint = sha(encoded([cmd, actor, d]))
    if cmd == "list" or cmd == "monitor" and not task:
        return result(None, None, list_tasks(root))
    if cmd == "open":
        require(not task and not actor, "已绑定 Task 的会话不能另开独立需求", "CLAIM_CONFLICT")
        needed(d, "title")
        needed(d, "requirements")
        suffix = str(uuid.uuid5(uuid.NAMESPACE_URL, op))[:12]
        # 带操作 ID 的重试总是落到同一目录，包括标题被意外改变的重试。
        task = "task-" + suffix
        metadata = initial(task, root, d)
        path = task_dir(root, task)
        require_session(root, task, d.get("identity", {}))
        path.parent.mkdir(exist_ok=True)
        try:
            path.mkdir()
            fresh = True
        except FileExistsError:
            fresh = False
        with lock(path, create=fresh):
            store = Store(path, initialize=fresh)
            if not fresh:
                require(op in store.ops and store.ops[op][0] == fingerprint, "Task 已存在或操作 ID 内容冲突")
                return replay(store, task, op, fingerprint, cmd)
            store.db = metadata
            ctx = Context(store, None)
            store.put("requirements/initial.md", d["requirements"])
            store.put("requirements/current.md", d["requirements"], "draft")
            if "identity" in d:
                person = dispatch(ctx, "join", d)
                ctx.actor = person.get("participant_id")
            store.db["task"]["created_by"] = ctx.actor
            if not ctx.s["entry_confirmed"]:
                entry = ctx.confirm("workflow_choice", "请确认局部入口及审查范围。导入设计时推荐先查漏；跳过查漏须明确选择。",
                            dict(op="entry", mode=ctx.s["mode"], design=d.get("design"), scope=store.db["task"]["scope"]), "phase")
                if ctx.s["mode"] == "review":
                    entry["options"].append({"id": "bug_only", "label": "仅 Bug Review"})
                    entry["question"] += " 缺少设计可在回答中补充 design，或明确选择仅 Bug Review。"
            ctx.refresh()
            value = dict(task_id=task, directory=str(path), participant_id=ctx.actor, pending_interactions=ctx.s["pending_interactions"])
            return result(task, store.commit(ctx.actor, cmd, op, fingerprint, value), value)
    path = task_dir(root, task)
    if cmd in ("join", "identity update"):
        require_session(root, task, d.get("identity", {}))
    with transaction(path, cmd, d, op) as (store, prepared):
        ctx = Context(store, actor, prepared)
        s = ctx.s
        require(store.db["task"]["project_root"] == str(root), "项目绝对路径与 Task 不同", "INPUT_CHANGED")
        if op in store.ops:
            return replay(store, task, op, fingerprint, cmd)
        if cmd not in ("join", "monitor", "status", "recover"):
            bootstrap = (cmd == "interaction answer" and not actor and
                         (ctx.row("interactions", d.get("interaction_id")).get("action") or {}).get("op") == "join_unknown")
            if not bootstrap:
                ctx.row("participants", actor)
        mismatch = drift(ctx)
        if cmd in QUERIES:
            check_view(ctx, mismatch)
            return result(task, store.seq, read(ctx, cmd, d), store.warnings)
        if s["lifecycle"] in ("completed", "closed"):
            require(cmd in ("recover", "join", "identity update", "reopen", "interaction answer", "interaction cancel",
                            "message append", "message handled"), "Task 已结束，需要显式重开", "BLOCKED")
            if cmd == "interaction answer":
                require(ctx.row("interactions", d["interaction_id"])["kind"] in ("reopen_confirmation", "decision_revision") or
                        ctx.row("interactions", d["interaction_id"])["status"] == "answered", "过期操作不能在已结束 Task 生效", "BLOCKED")
        for digest in store.references:
            store.blob(digest)
        store.project()
        if mismatch:
            s["invalidated"] = mismatch
        if (s.get("invalidated") and cmd in ("finding add", "finding amend", "begin", "execution submit", "design submit", "review submit",
                "review discussion-done", "review conclude", "report submit", "advance") or mismatch and cmd == "interaction answer"
                and (ctx.row("interactions", d["interaction_id"]).get("action") or {}).get("op") in ("deliver", "fix_scope", "approve_design", "approve_fix_design")):
            value = {"error": "INPUT_CHANGED", "message": "工作稿或源码已改变，请保留修改，登记 Change 或重新捕获补审。", "input": s["invalidated"]}
        else:
            if cmd == "change request" and s.get("invalidated", {}) and s["invalidated"]["kind"] == "draft":
                s["evaluating_drafts"] = dict(s["invalidated"]["observed"])
            value = dispatch(ctx, cmd, d)
            if cmd == "join" and "participant_id" in value:
                ctx.actor = value["participant_id"]
            settle_stop(ctx)
            reconcile(ctx)
        if actor:
            ctx.row("participants", actor)["updated_at"] = now()
        if s["phase"] != store.before["state"]["phase"] or s["current_wave_id"] != store.before["state"]["current_wave_id"]:
            s["phase_revision"] = store.seq + 1
        ctx.refresh()
        if cmd == "advance" and "error" not in value:
            value = dict(phase=s["phase"], gate=s["gate"])
        if s["gate"] == "awaiting_stop" and isinstance(value, dict):
            value = dict(value, stop_requests=monitor.view(ctx)["stop_requests"])
        revision = store.commit(ctx.actor, cmd, op, fingerprint, value)
        return result(task, revision, value, store.warnings)
