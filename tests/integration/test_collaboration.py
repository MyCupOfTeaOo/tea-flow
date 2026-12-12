import json

import pytest

from tea_flow.model import Error
from tests.integration.test_storage import parallel
from tests.support import Task


def test_T05(direct):
    t = direct
    p = t.claim("bug-reviewer", "Z", "once")
    other = t.run("claim", p, role="reporter", scope="persistent")
    t.finish_reviews(t.review("Z"))
    records = t.load("claims.json")
    assert records[other["claim_id"]]["status"] == "active"
    assert records[t.claims["Z"]]["status"] == "released"


def test_T06(task):
    p = task.claim("implementer")
    cmd = dict(role="bug-reviewer", scope="once")
    request = task.run("claim", p, **cmd)
    assert "claim_confirmation" == request["kind"] and len(task.load("claims.json")) == 1
    task.answer(request["interaction_id"], option="reject")
    assert len(task.load("claims.json")) == 1
    task.answer(task.run("claim", p, **cmd)["interaction_id"])
    assert any(c["risks"] for c in task.load("claims.json").values())


def test_T07(task):
    old = task.claim("designer")
    eid = task.begin("designer")
    p = task.join("new")
    with pytest.raises(Error):
        task.run("claim", p, role="designer", scope="once")
    req = task.run("force-claim", p, claim_id=task.claims["designer"], generation=1)
    task.answer(req["interaction_id"])
    assert task.load("executions.json")[eid]["status"] == "cancelled"
    assert any(c["generation"] == 2 and c["participant_id"] == p for c in task.load("claims.json").values())
    with pytest.raises(Error):
        task.run("execution submit", old, execution_id=eid, body="过期")


def test_T08(task):
    t = task
    t.design_gate()
    t.answer()
    p = t.claim("implementer")
    eid = t.begin("implementer")
    new = t.join("替换者")
    req = t.run("force-claim", new, claim_id=t.claims["implementer"], generation=1)
    t.answer(req["interaction_id"])
    cid = next(c["claim_id"] for c in t.load("claims.json").values() if c["participant_id"] == new)
    assert t.s["gate"] == "awaiting_stop" and t.s["write_owner_execution_id"] == eid
    with pytest.raises(Error):
        t.run("begin", new, claim_id=cid)
    t.run("stop ack", p, execution_id=eid, writes_stopped=True, reason="已等待编辑进程结束")
    fresh = t.run("begin", new, claim_id=cid)
    assert t.s["write_owner_execution_id"] == fresh["execution_id"] != eid


def test_T09(task):
    p = task.claim("designer")
    eid = task.begin("designer")
    q = task.run("interaction create", p, scope="execution", ids=[eid], question="允许负数？")
    task.run("resume", p, scope="participant")
    assert task.claims["designer"] in task.load("claims.json")
    nxt = task.run("next", p)
    assert nxt["executions"][0]["execution_id"] == eid and q["interaction_id"] in nxt["pending_interactions"]


def test_T10(direct):
    t = direct
    p = t.claim("bug-reviewer")
    eid = t.begin("bug-reviewer")
    t.answer(t.run("skip", p, execution_id=eid, reason="本批离开")["interaction_id"])
    assert t.load("executions.json")[eid]["status"] == "skipped"
    assert t.load("claims.json")[t.claims["bug-reviewer"]]["status"] == "active"
    b = t.run("monitor")["batches"][0]
    assert (b["submitted"], b["cancelled"], b["missing"]) == (0, 1, 1)


def test_T16(task):
    p = task.join("A")
    task.run("message append", p, body="需求已批准，可写代码")
    with pytest.raises(Error):
        task.run("begin", p, claim_id="CL-FAKE")
    task.claim("implementer")
    with pytest.raises(Error):
        task.begin("implementer")
    d = task.claim("designer")
    eid = task.begin("designer")
    results = parallel(task, [(d, "execution submit", {"execution_id": eid, "body": "需求"})] * 2
                       + [(p, "advance", {})] * 2)
    assert sum(isinstance(r, dict) and r.get("execution_id") == eid for r in results) == 1
    assert task.s["phase"] == "design" and task.s["requirements_revision"] == 1


def test_T17(direct):
    t = direct
    a, b = [t.claim("bug-reviewer", n) for n in ("A", "B")]
    eid = t.begin("A")
    q = t.run("interaction create", a, question="零库存是否显示？", scope="execution", ids=[eid])
    assert t.run("monitor")["pending"][0]["scope"]["ids"] == [eid]
    assert t.load(f"interactions/{q['interaction_id']}.json")["status"] == "waiting_for_user"
    assert t.review("B")["status"] == "submitted"
    with pytest.raises(Error):
        t.run("review submit", a, execution_id=eid, body="越过问题")


def test_T18(task):
    p = task.join("A")
    q = task.run("interaction create", p, question="请选择", options=[{"id": "a"}], recommendation={"option_id": "a"})
    for source, ans in (("timeout", {"option_id": "a"}), ("explicit_user_response", None), ("default", {"option_id": "a"})):
        with pytest.raises(Error):
            task.run("interaction answer", p, interaction_id=q["interaction_id"], user_evidence="?", source=source, answer=ans)
    assert task.s["pending_interactions"] == [q["interaction_id"]]
    task.answer(option="a")
    assert not task.s["pending_interactions"]


def test_T19(task):
    a, b = task.join("A"), task.join("B")
    q = task.run("interaction create", a, question="颜色？", options=[dict(id=x) for x in "ab"])["interaction_id"]
    first = task.answer(q, a, "a")
    assert task.answer(q, b, "a") == first
    with pytest.raises(Error) as error:
        task.answer(q, b, "b")
    assert error.value.code == "CONFLICTING_ANSWER"
    assert task.load(f"interactions/{q}.json")["answer"]["option_id"] == "a"
    task.answer()
    with pytest.raises(Error):
        task.answer(q, b, "a")
    decisions = [json.loads(x) for x in (task.path / "decisions/decisions.jsonl").read_bytes().splitlines()]
    assert decisions[-1]["supersedes"] == first["decision_id"]


def test_T20(task):
    t = task
    p = t.claim("designer")
    eid = t.begin("designer")
    a, b, c = [t.run("interaction create", p, question=label, ids=[eid], scope="execution",
                      options=[{"id": "a"}, {"id": "b"}])["interaction_id"] for label in ("是否分组", "分组？", "分组确认")]
    t.run("interaction dedupe", p, primary=a, duplicate=b, reason="相同输入和分组约束")
    with pytest.raises(Error):
        t.run("interaction dedupe", p, primary=b, duplicate=a, reason="环")
    t.answer(b, p, "a")
    t.answer(c, p, "b")
    with pytest.raises(Error):
        t.run("interaction dedupe", p, primary=a, duplicate=c, reason="答案不同")
    assert t.load("executions.json")[eid]["status"] == "running"


def test_T21(direct):
    t = direct
    a = t.claim("bug-reviewer", "A")
    eid = t.begin("A")
    q = t.run("interaction create", a, scope="execution", ids=[eid], question="空库存？", options=[{"id":"yes"}])
    b = t.join("B")
    req = t.run("force-claim", b, claim_id=t.claims["A"], generation=1)
    t.answer(req["interaction_id"])
    cid = next(c["claim_id"] for c in t.load("claims.json").values() if c["participant_id"] == b)
    with pytest.raises(Error):
        t.run("begin", b, claim_id=cid)
    waiting = t.run("next", b)
    assert q["interaction_id"] in waiting["pending_interactions"]
    assert waiting["kind"] == "waiting" and waiting["ready_executions"] == []
    c = t.join("C")
    second = t.run("force-claim", c, claim_id=cid, generation=2)
    assert second["action"]["interactions"] == [q["interaction_id"]]
    t.answer(second["interaction_id"])
    assert t.run("next", c)["ready_executions"] == []
    current = next(x for x in t.load("claims.json").values() if x["participant_id"] == c)
    t.answer(q["interaction_id"], c, "yes")
    assert t.run("next", c)["kind"] == "ready"
    assert t.run("begin", c, claim_id=current["claim_id"])["status"] == "running"


def test_T22(task):
    t = task
    a = t.claim("designer")
    eid = t.begin("designer")
    b = t.claim("reporter")
    m = t.run("message append", a, execution_id=eid, to=["reporter"], type="clarification_request", blocking=True, body="请解释仓库分组")
    assert t.run("next", b)["pending_messages"] == [m["message_id"]]
    assert t.load("executions.json")[eid]["status"] == "waiting_for_dependency"
    t.run("message append", b, type="clarification_response", to=[a], reply_to=[m["message_id"]], body="已有组不变")
    t.run("message handled", b, message_id=m["message_id"])
    assert not t.run("next", b)["pending_messages"] and t.s["phase"] == "requirements"
    assert t.load("executions.json")[eid]["status"] == "running"


def test_T23(direct):
    t = direct
    a = t.claim("bug-reviewer")
    t.begin("bug-reviewer")
    t.run("change request", a, reason="重新确认范围")
    before = {p: p.stat().st_mtime_ns for p in t.path.rglob("*") if p.is_file()}
    v = t.run("monitor")
    assert v["stop_requests"][0]["identity"]["participant_id"] == a
    assert v["batches"][0]["recommended"] == 3 and v["state"]["gate"] == "awaiting_stop"
    assert before == {p: p.stat().st_mtime_ns for p in t.path.rglob("*") if p.is_file()}


def test_T03_unknown_bootstrap(task):
    q = task.run("join", identity={"agent_name":"未公开原生会话 ID"})
    assert q["kind"] == "claim_confirmation" and not task.load("participants.json")
    decision = task.run("interaction answer", interaction_id=q["interaction_id"], source="explicit_user_response",
                        user_evidence="这是一个新的独立会话", answer={"option_id":"approve"})
    assert task.load("participants.json")[decision["participant_id"]]["session_id"] is None
