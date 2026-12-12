"""固定 inode 的短事务锁。完整事件是提交点，其余公开文件均可重放。"""
import copy
import fcntl
import json
import os
import re
import tempfile
import time
from contextlib import contextmanager
from pathlib import Path

from . import PROTOCOL
from .model import Error, TABLES, encoded, now, require, sha


def safe(root, relative):
    p = Path(relative)
    require(not p.is_absolute() and p.parts and ".." not in p.parts, "路径必须在指定目录内")
    dest = root / p
    require(dest.resolve() == dest, f"协议路径含符号链接 {p}")
    return dest


def task_dir(project, task):
    require(isinstance(task, str) and re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_-]{0,119}", task), "无效 Task ID")
    return safe(project, f".tea-flow/{task}")


def sync_dir(path):
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def atomic(dest, content):
    dest.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=dest.parent, delete=False) as tmp:
        try:
            tmp.write(content)
            tmp.flush()
            os.fsync(tmp.fileno())
            os.replace(tmp.name, dest)
            sync_dir(dest.parent)
        finally:
            Path(tmp.name).unlink(missing_ok=True)


@contextmanager
def lock(path, create=False, timeout=1.5):
    filename = safe(path, "locks/task.lock")
    require(create or filename.is_file(), "Task 不存在或初始化未完成", "TASK_NOT_FOUND")
    if create:
        filename.parent.mkdir(exist_ok=True)
    with filename.open("a+b" if create else "rb") as handle:
        deadline = time.monotonic() + timeout
        while True:
            try:
                fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
                break
            except BlockingIOError:
                require(time.monotonic() < deadline, "Task 正忙，请稍后复用操作 ID", "LOCK_BUSY")
                time.sleep(.02)
        yield


class Store:
    def __init__(self, path, initialize=False, repair_tail=False, *, on_replay=None):
        self.path = path
        self.db = {name: {} for name in TABLES}
        self.ops = {}
        self.pending = {}
        self.warnings = []
        self.file_chunks = {}
        self.appended = {}
        self.previous_files = {}
        self.file_seq = {}
        self.seq = 0
        self.updated_at = None
        self.checksum = None
        journal = safe(path, "events.jsonl")
        require(initialize or journal.exists(), "初始化中断，缺少初始事件", "STORE_CORRUPTED")
        raw = journal.read_bytes() if journal.exists() else b""
        torn = None
        if raw and not raw.endswith(b"\n"):
            pos = raw.rfind(b"\n") + 1
            require(repair_tail, "日志尾部不完整，检查后运行 recover 并指定 repair_tail", "STORE_CORRUPTED")
            # 完整 JSON 但缺换行仍可能是完整提交，不擅自截除。
            try:
                json.loads(raw[pos:])
            except (ValueError, UnicodeError):
                torn = raw[pos:]
                raw = raw[:pos]
            else:
                raise Error("STORE_CORRUPTED", "末行可解析但缺少终止符，请先人工核对完整记录")
        self.references = set()
        for line in raw.splitlines():
            try:
                event = json.loads(line)
                checksum = event.pop("checksum")
                require(sha(encoded(event)) == checksum and event["previous"] == self.checksum
                        and event["seq"] == self.seq + 1, "事件哈希或序号损坏", "STORE_CORRUPTED")
                for table, values in event["changes"].items():
                    if table == "files":
                        for name, entry in values.items():
                            self.previous_files[name] = self.db["files"].get(name)
                            if "chunk" in entry:
                                digest = entry["chunk"]
                                self.file_chunks.setdefault(name, []).append(digest)
                            else:
                                digest = entry["hash"]
                                self.file_chunks[name] = [digest]
                            self.references.add(digest)
                            self.file_seq[name] = event["seq"]
                    self.db[table].update(values)
                self.seq += 1
                self.updated_at = event.get("at")
                self.checksum = checksum
                self.ops[event["operation_id"]] = (event["request_hash"], event["result"], self.seq)
            except (KeyError, ValueError, TypeError, AttributeError) as exc:
                raise Error("STORE_CORRUPTED", f"损坏的事件 {self.seq + 1}") from exc
            # 只读历史视图复用同一份已校验的事件和当时的状态，无需再次读取日志。
            if on_replay is not None:
                on_replay(event, self.db)
        require(initialize or self.seq, "缺少完整初始事件", "STORE_CORRUPTED")
        if self.seq:
            self.check_version(self.db["task"])
            meta = safe(path, "task.json")
            if meta.exists():
                try:
                    self.check_version(json.loads(meta.read_bytes()))
                except (ValueError, AttributeError, UnicodeError):
                    self.warnings.append("task.json 投影损坏")
        if torn is not None:
            for digest in self.references:
                self.blob(digest)
            atomic(safe(path, ".internal/tail-" + sha(torn)), torn)
            with journal.open("r+b") as handle:
                handle.truncate(len(raw))
                os.fsync(handle.fileno())
        self.before = copy.deepcopy(self.db)

    @staticmethod
    def check_version(meta):
        if isinstance(meta, dict) and "protocol_version" in meta:
            require(meta["protocol_version"] in (1, 2, 3, PROTOCOL), "不支持的协议版本", "UNSUPPORTED_PROTOCOL")

    def blob(self, digest):
        if digest in self.pending:
            return self.pending[digest]
        path = safe(self.path, ".internal/content/" + digest)
        require(path.is_file(), f"缺少内容 {digest}", "STORE_CORRUPTED")
        data = path.read_bytes()
        require(sha(data) == digest, f"内容哈希损坏 {digest}", "STORE_CORRUPTED")
        return data

    def file_bytes(self, name):
        entry = self.db["files"][name]
        if "chunk" not in entry:
            return self.blob(entry["hash"])
        parts = [self.blob(digest) for digest in self.file_chunks.get(name, [])]
        if name in self.appended:
            parts.append(self.appended[name])
        data = b"".join(parts)
        require(sha(data) == entry["hash"], f"追加文件哈希不符 {name}", "STORE_CORRUPTED")
        return data

    def put(self, name, body, mode="immutable"):
        safe(self.path, name)
        data = body.encode() if isinstance(body, str) else body
        old = self.db["files"].get(name)
        require(not old or mode != "immutable", f"不可覆盖已有产物 {name}", "ARTIFACT_INVALID")
        if mode == "append":
            # 事件只引用本事务增加的内容。公开文件仍由完整内容哈希校验并原子替换。
            digest = sha((self.file_bytes(name) if old else b"") + data)
            chunk = self.appended.get(name, b"") + data
            self.appended[name] = chunk
            chunk_hash = sha(chunk)
            self.pending[chunk_hash] = chunk
            entry = {"hash": digest, "chunk": chunk_hash, "mode": mode}
        else:
            digest = sha(data)
            self.pending[digest] = data
            entry = {"hash": digest, "mode": mode}
        if mode == "draft":
            observed = self.db["state"].get("evaluating_drafts", {}).pop(name, None)
            if observed:
                entry["base_hash"] = observed
        self.db["files"][name] = entry
        return digest

    def projections(self):
        db = self.db
        for name in ("task", "participants", "claims", "executions"):
            yield name + ".json", db[name]
        yield "skills.json", {"bindings": list(db["bindings"].values())}
        for table in ("interactions", "changes", "conflicts"):
            for key, row in db[table].items():
                yield f"{table}/{key}.json", row
        if db.get("requirement_versions"):
            yield "requirements/versions.json", db["requirement_versions"]
        if db["versions"]:
            yield "design/versions/index.json", db["versions"]
        for wid in db["waves"]:
            yield f"review/{wid}/findings.json", {k: v for k, v in db["findings"].items() if v["wave_id"] == wid}
        yield "state.json", db["state"]

    def project(self, latest=False):
        # 仅在状态标记确实滞后时，才把旧工作稿视为待重放的投影。
        marker = safe(self.path, "state.json")
        try:
            projected_seq = json.loads(marker.read_bytes()).get("revision")
        except (OSError, ValueError, AttributeError):
            projected_seq = None
        for name, entry in self.db["files"].items():
            path = safe(self.path, name)
            current = path.read_bytes() if path.exists() else None
            if current is not None and sha(current) == entry["hash"]:
                continue
            data = self.file_bytes(name)
            old = self.before["files"].get(name) if latest else self.previous_files.get(name)
            replacing = old != entry if latest else isinstance(projected_seq, int) and projected_seq < self.file_seq[name]
            expected = (entry.get("base_hash") or (old and old["hash"])) if replacing else entry["hash"]
            if current is not None and sha(current) != expected:
                if entry["mode"] == "draft":
                    self.warnings.append(f"保留外部工作稿 {name}")
                    continue
                # 滞后投影和人工改写均保留原始内容，再重建权威版本。
                backup = safe(self.path, ".internal/conflicts/" + sha(current))
                if not backup.exists():
                    atomic(backup, current)
                self.warnings.append(f"已另存 {name} 到 {backup.relative_to(self.path)}")
            atomic(path, data)
        for name, value in self.projections():
            dest = safe(self.path, name)
            content = json.dumps(value, ensure_ascii=False, indent=2).encode() + b"\n"
            if not dest.exists() or dest.read_bytes() != content:
                atomic(dest, content)

    def commit(self, actor, command, op, fingerprint, result):
        db = self.db
        revision = self.seq + 1
        db["state"].update(revision=revision, last_event_seq=revision)
        changes = {}
        for table, rows in db.items():
            changed = {k: v for k, v in rows.items() if k not in self.before[table] or self.before[table][k] != v}
            if changed:
                changes[table] = changed
        for name, _ in self.projections():
            safe(self.path, name)
        for digest, data in self.pending.items():
            dest = safe(self.path, ".internal/content/" + digest)
            if not dest.exists():
                atomic(dest, data)
        event = dict(seq=revision, previous=self.checksum, kind=command, actor=actor, at=now(), operation_id=op,
                     request_hash=fingerprint, changes=changes, result=result)
        self.updated_at = event["at"]
        event["checksum"] = sha(encoded(event))
        with safe(self.path, "events.jsonl").open("ab") as handle:
            handle.write(encoded(event) + b"\n")
            handle.flush()
            os.fsync(handle.fileno())
        sync_dir(self.path)
        self.project(latest=True)
        return revision
