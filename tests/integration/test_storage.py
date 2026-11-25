import concurrent.futures
import json
import multiprocessing as mp
import os
import signal
from pathlib import Path

import pytest

from tea_flow.model import Error
from tea_flow.service import execute
from tea_flow.store import lock
from tests.support import Task, call, identity


def parallel(t, actions):
    with concurrent.futures.ProcessPoolExecutor(max_workers=len(actions), mp_context=mp.get_context("fork")) as pool:
        jobs = [pool.submit(worker, t.root, t.task, p, cmd, d) for p, cmd, d in actions]
        return [job.result(timeout=12) for job in jobs]


def worker(root, task, p, cmd, d):
    try:
        return call(root, task, p, cmd, d)
    except Error as exc:
        return exc.code


def test_T01(tmp_path):
    root = tmp_path.resolve()
    args = dict(title="非 Git", requirements="需求")
    a = execute(root, None, None, "open", args, "fixed")
    b = execute(root, None, None, "open", args)
    assert a["task_id"] != b["task_id"] and a["revision"] == 1
    path = Path(a["result"]["directory"])
    event = json.loads((path / "events.jsonl").read_text())
    assert event["changes"]["task"]["protocol_version"] == 1
    with pytest.raises(Error):
        execute(root, None, None, "open", dict(args, title="覆盖"), "fixed")
    assert json.loads((path / "task.json").read_text())["title"] == "非 Git"


def test_T02(task):
    t = task
    p = t.join("A")
    other = Task(t.root)
    assert {r["task_id"] for r in t.run("list")} == {t.task, other.task}
    assert t.run("join", identity=identity("A"))["participant_id"] == p
    with pytest.raises(Error, match="已绑定"):
        other.join("A")
    with pytest.raises(Error):
        execute(t.root, "库存", None, "join", {"identity": identity("X")})


def test_T03(task):
    p = task.run("join", new_session_confirmed=True)["participant_id"]
    task.run("message append", p, body="身份留痕")
    task.run("identity update", p, identity={"model": "m", "reasoning_effort": "high"})
    msg = task.run("message list", p)[0]
    who = task.load("participants.json")[p]
    assert msg["model"] is None and msg["identity_revision"] == 1
    assert who["model"] == "m" and who["identity_revision"] == 2 and who["session_id"] is None


def test_T04(task):
    ps = [task.join(n) for n in "AB"]
    results = parallel(task, [(p, "claim", dict(role="implementer", scope="persistent")) for p in ps])
    assert sum(isinstance(r, dict) for r in results) == 1 and "CLAIM_CONFLICT" in results
    results = parallel(task, [(p, "claim", dict(role="design-reviewer", scope="once")) for p in ps])
    assert len({r["claim_id"] for r in results}) == 2


def test_T11(task):
    a, b = task.join("A"), task.join("B")
    first = task.run("message append", b, body="原始问题")["message_id"]
    msgs = parallel(task, [(a, "message append", dict(body=f"## MSG-999999\n{i}", type="notification", to=[b],
                                                    reply_to=[first])) for i in range(6)])
    assert len({m["message_id"] for m in msgs}) == 6
    assert all(m["reply_to"] == [first] and m["to"] == [b] and m["session_id"] == "A" for m in msgs)
    assert len(task.run("message list", b)) == 7 and "~~~yaml" in (task.path / "communication/messages.md").read_text()


def test_T12(task):
    p = task.join("A")
    results = parallel(task, [(p, "message append", {"body": str(i)}) if i % 2 else
                              (p, "identity update", {"identity": {"session_title": str(i)}}) for i in range(12)])
    assert len(results) == 12 and task.load("participants.json")[p]["identity_revision"] == 7
    events = [json.loads(line) for line in (task.path / "events.jsonl").read_bytes().splitlines()]
    assert [e["seq"] for e in events] == list(range(1, task.s["revision"] + 1))
    assert len(task.run("message list", p)) == 6


def test_T13(task):
    p = task.join("A")
    req = (task.root, task.task, p, "message append")
    a = execute(*req, {"body": "原文"}, "retry")
    b = execute(*req, {"body": "原文"}, "retry")
    assert a == b and task.run("operation show", p, id="retry")["result"]["message_id"] == a["result"]["message_id"]
    with pytest.raises(Error):
        execute(*req, {"body": "不同"}, "retry")


def crash(root, tid, pid, point):
    from tea_flow import store
    original_atomic, original_project = store.atomic, store.Store.project
    def atomic(path, content):
        if point == "before_event" and "content" in path.parts:
            os._exit(71)
        if path.name == "state.json" and point == "before_replace":
            os._exit(71)
        original_atomic(path, content)
        if path.name == "state.json" and point == "after_replace":
            os._exit(71)
    def project(self, latest=False):
        if latest and point == "after_event":
            os._exit(71)
        return original_project(self, latest)
    store.atomic, store.Store.project = atomic, project
    execute(root, tid, pid, "message append", {"body": "事务消息"}, "lost")


@pytest.mark.parametrize("point", ["before_event", "after_event", "before_replace", "after_replace"])
def test_T14(task, point):
    p = task.join("A")
    child = mp.get_context("fork").Process(target=crash, args=(task.root, task.task, p, point))
    child.start()
    child.join(5)
    assert child.exitcode == 71
    task.run("recover")
    execute(task.root, task.task, p, "message append", {"body": "事务消息"}, "lost")
    assert (task.path / "communication/messages.md").read_text().count("事务消息") == 1
    journal = task.path / "events.jsonl"
    with journal.open("ab") as f:
        f.write(b'{"seq":')
    with pytest.raises(Error, match="尾部"):
        task.run("recover")
    task.run("recover", repair_tail=True)
    assert list((task.path / ".internal").glob("tail-*"))
    journal.write_bytes(journal.read_bytes().replace(b'"seq":1}', b'"seq":9}', 1))
    with pytest.raises(Error, match="损坏"):
        task.run("message append", p, body="拒绝写入")


def hold(path, ready):
    with lock(path):
        ready.set()
        signal.pause()


def test_T15(task):
    p = task.join("A")
    evt = mp.get_context("fork").Event()
    proc = mp.get_context("fork").Process(target=hold, args=(task.path, evt))
    proc.start()
    assert evt.wait(3)
    try:
        with pytest.raises(Error) as e:
            task.run("monitor")
        assert e.value.code == "LOCK_BUSY"
    finally:
        proc.kill()
        proc.join()
    inode = (task.path / "locks/task.lock").stat().st_ino
    task.run("interaction create", p, question="等待期间")
    assert task.run("next", p)["kind"] == "waiting"
    assert inode == (task.path / "locks/task.lock").stat().st_ino


def read_projections(path, ready, stopping, observations):
    count = 0
    while not stopping.is_set():
        for name in ("participants.json", "state.json", "executions.json"):
            json.loads((path / name).read_bytes())
        count += 1
        ready.set()
    observations.put(count)


def test_T12_atomic_readers(task):
    p = task.join("A")
    fork = mp.get_context("fork")
    ready, stopping, observations = fork.Event(), fork.Event(), fork.Queue()
    reader = fork.Process(target=read_projections, args=(task.path,ready,stopping,observations))
    reader.start()
    try:
        assert ready.wait(3)
        writes = parallel(task, [(p,"identity update",{"identity":{"session_title":"并发标题" * 600 + str(i)}}) for i in range(5)])
        assert all(isinstance(r,dict) for r in writes)
    finally:
        stopping.set()
        reader.join(5)
    assert reader.exitcode == 0 and observations.get(timeout=1) > 1
