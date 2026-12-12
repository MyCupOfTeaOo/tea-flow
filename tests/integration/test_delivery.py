import json
from pathlib import Path

import pytest

from tea_flow.model import Error
from tests.support import Task, finding


def duplicate_report(t, with_history=False):
    t.implement()
    inputs = [finding()]
    if with_history:
        inputs.append(finding(title="历史报表边界", scope="unrelated_existing"))
    exs = t.wave(inputs)
    reporter = t.claim("reporter")
    primary, duplicate = exs[0]["findings"][0], exs[1]["findings"][0]
    t.run("finding merge", reporter, primary=primary, duplicate=duplicate, reason="相同触发条件和根因，主记录证据更充分")
    ids = [primary]
    if with_history:
        ids.append(exs[0]["findings"][1])
        t.run("finding merge", reporter, primary=ids[1], duplicate=exs[1]["findings"][1], reason="同一历史边界")
    t.report(ids)
    return ids, duplicate


def test_T38(task):
    t = task
    t.implement()
    exs = t.wave([finding()])
    p = t.claim("reporter")
    ids = [x["findings"][0] for x in exs]
    messages = [t.run("message append", x["participant_id"], type="disagreement", body="不同根因判断")["message_id"] for x in exs]
    c = t.run("conflict open", exs[0]["participant_id"], parties=[x["participant_id"] for x in exs],
              subject="是否同一根因", source_ids=ids, message_ids=messages)
    with pytest.raises(Error):
        t.run("finding merge", p, primary=ids[0], duplicate=ids[1], reason="尚有争议")
    t.run("conflict update", exs[0]["participant_id"], conflict_id=c["conflict_id"], action="withdraw", message_ids=[messages[0]])
    for fid in ids:
        t.run("finding update", p, finding_id=fid, status="open", reason="核对证据后解除争议")
    main = t.run("finding merge", p, primary=ids[0], duplicate=ids[1], reason="同一根因，保留两处证据")
    assert main["merged_from"] == [ids[1]]
    index = t.load(f"review/{t.s['current_wave_id']}/findings.json")
    assert index[ids[1]]["duplicate_of"] == ids[0] and index[ids[1]]["evidence"]
    assert all((t.path / x["result_artifact"]).exists() for x in exs)
    with pytest.raises(Error):
        t.run("finding merge", p, primary=ids[1], duplicate=ids[0], reason="环")


def test_T39(task):
    t = task
    ids, duplicate = duplicate_report(t, with_history=True)
    with pytest.raises(Error):
        t.answer(finding_ids=[duplicate], defer={ids[1]:"历史问题另行处理"})
    p = t.claim_fixer()
    with pytest.raises(Error):
        t.begin("fixer")
    t.answer(finding_ids=[ids[0]], defer={ids[1]:"接受历史风险"})
    eid = t.begin("fixer")
    assert t.load("executions.json")[eid]["finding_ids"] == [ids[0]]
    with pytest.raises(Error):
        t.run("execution submit", p, execution_id=eid, body="扩大范围", fixes={f:"已修复" for f in ids}, writes_stopped=True,
              paths=[], tests=[{"command":"检查","status":"passed","evidence":"0"}])


def test_T40(task):
    t = task
    ids, _ = duplicate_report(t)
    t.answer(finding_ids=ids)
    t.fix(ids)
    path = "review/W-000001/findings.json"
    assert t.load(path)[ids[0]]["status"] == "fixed_pending_verification"
    t.wave(fixes=[dict(finding_id=ids[0], evidence="空输入复核成功", outcome="resolved")])
    t.report(ids)
    assert t.load(path)[ids[0]]["status"] == "closed_verified"
    assert t.s["phase"] == "delivery_approval" and t.s["fix_rounds_completed"] == 1


def test_T41(task):
    t = task
    ids, _ = duplicate_report(t)
    t.answer(finding_ids=ids)
    assert t.s["fix_rounds_started"] == 0
    for n in range(1,6):
        t.fix(ids)
        t.run("recover")
        assert t.s["fix_rounds_started"] == n
        t.wave(fixes=[dict(finding_id=ids[0], evidence="空输入仍失败", outcome="unresolved")])
        t.report(ids)
    assert t.s["gate"] == "limit_reached" and t.s["fix_rounds_completed"] == 5
    with pytest.raises(Error):
        t.answer(finding_ids=ids)
    t.answer(t.run("config set", t.people["reporter"], key="max_fix_rounds", value=8)["interaction_id"])
    t.answer(finding_ids=ids)
    t.begin("fixer")
    assert t.s["fix_rounds_started"] == 6 and t.s["max_fix_rounds"] == 8


def test_T42(task):
    t = task
    t.design_gate()
    t.answer()
    p = t.claim("implementer")
    e = t.begin("implementer")
    t.answer(t.run("review extra", p, roles=["bug-reviewer"], reason="在完成检查点补审")["interaction_id"])
    assert t.s["write_owner_execution_id"] == e and not t.s["active_batches"]
    t.run("execution submit", p, execution_id=e, writes_stopped=True, paths=[], body="检查点", tests=[
        dict(command="验收", status="not_run", evidence="条件未准备")])
    t.claim("bug-reviewer")
    t.claim("design-auditor")
    exs = [t.review(n) for n in ("bug-reviewer","design-auditor")]
    exs += t.companions()
    previous = t.s["active_batches"]
    t.answer(t.run("review extra", p, roles=["bug-reviewer"], reason="增加独立复查")["interaction_id"])
    assert len(t.s["active_batches"]) == 3 and t.s["active_batches"][:2] == previous
    with pytest.raises(Error):
        t.done(exs[0])
    latest = t.s["active_batches"][-1]
    added = t.run("begin", t.people["bug-reviewer"], claim_id=t.claims["bug-reviewer"], batch_id=latest)
    extra = t.run("review submit", t.people["bug-reviewer"], execution_id=added["execution_id"], body="补充验证")
    t.finish_reviews(*exs, extra)
    assert t.s["phase"] == "report" and t.s["fix_rounds_started"] == 0


def test_T43(tmp_path):
    t = Task(tmp_path / "design", mode="design")
    t.design_gate()
    t.answer()
    assert t.s["phase"] == "delivery_approval"
    t.answer()
    d = t.people["designer"]
    t.answer(t.run("reopen", d, goal="implement", reason="实施同一需求", restore=[t.claims["designer"]])["interaction_id"])
    t.claim("implementer")
    assert t.begin("implementer") == t.s["write_owner_execution_id"]
    t = Task(tmp_path / "import", mode="implement", scope=["stock.py"])
    p = t.claim("designer")
    with pytest.raises(Error):
        t.begin("designer")
    t.answer(skip_review=True)
    eid = t.begin("designer")
    t.run("execution submit", p, execution_id=eid, body="导入需求")
    t.run("design submit", p, execution_id=t.begin("designer"), body="外部设计")
    assert t.s["phase"] == "design_approval" and not t.s["approval_id"]
    t = Task(tmp_path / "audit", mode="review", scope=["stock.py"], design="业务约束")
    t.direct()
    assert {b["role"] for b in t.run("monitor")["batches"]} == {"design-auditor","bug-reviewer"}


def test_T44(direct):
    t = direct
    p = t.claim("bug-reviewer")
    t.answer(t.run("pause", p, scope="task", reason="等待安排")["interaction_id"])
    with pytest.raises(Error):
        t.begin("bug-reviewer")
    t.run("resume", p, scope="task", user_evidence="恢复同一需求")
    t.finish_reviews(t.review("bug-reviewer"))
    t.report()
    t.answer()
    assert t.s["lifecycle"] == "completed" and t.run("next", p)["kind"] == "waiting"
    first = t.run("monitor")["deliveries"]
    t.answer(t.run("reopen", p, goal="review", reason="补审库存", roles=["bug-reviewer"], restore=[t.claims["bug-reviewer"]])["interaction_id"])
    assert t.run("monitor")["deliveries"] == first
    t.answer(t.run("close", p, reason="操作者终止补审")["interaction_id"])
    assert t.s["lifecycle"] == "closed" and t.run("monitor")["deliveries"] == first


def test_T45(task):
    t = task
    ids, _ = duplicate_report(t)
    t.answer(finding_ids=ids)
    t.fix(ids)
    t.wave(fixes=[dict(finding_id=ids[0], evidence="已复核", outcome="resolved")])
    t.report(ids)
    t.answer()
    people = t.run("monitor")["participants"]
    assert len({(p["platform"],p["model"],p["account_nickname"]) for p in people}) == 1
    assert len({p["session_id"] for p in people}) == len({p["participant_id"] for p in people}) == 7
    assert t.people["fixer"] == t.people["implementer"]
    assert t.s["lifecycle"] == "completed"


def test_T50(tmp_path):
    t = Task(tmp_path / "work", cli=True, review_expected_counts={"design-reviewer":2})
    d = t.claim("designer")
    eid = t.begin("designer")
    q = t.run("interaction create", d, scope="execution", ids=[eid], question="空库存按零？", options=[{"id":"yes"}])
    t.answer(q["interaction_id"], option="yes")
    t.run("execution submit", d, execution_id=eid, body="空库存按零汇总")
    t.run("design submit", d, execution_id=t.begin("designer"), body="使用整数库存")
    for n in ("A","B"):
        t.claim("design-reviewer", n)
    t.finish_reviews(t.review("A"), t.review("B"))
    t.run("design submit", d, execution_id=t.begin("designer"), body="使用整数库存")
    t.answer()
    p = t.claim("implementer")
    eid = t.begin("implementer")
    (t.root / "stock.py").write_text("def total(xs):\n    return sum(xs) if xs else None\n")
    t.run("execution submit", p, execution_id=eid, writes_stopped=True, body="完成初版", paths=["stock.py"],
          tests=[dict(command="样例", status="passed", evidence="非空样例")])
    exs = t.wave([finding()])
    r = t.claim("reporter")
    ids = [x["findings"][0] for x in exs]
    t.run("finding merge", r, primary=ids[0], duplicate=ids[1], reason="空输入同一根因")
    t.report(ids[:1])
    t.answer(finding_ids=ids[:1])
    p = t.claim_fixer()
    eid = t.begin("fixer")
    (t.root / "stock.py").write_text("def total(xs):\n    return sum(xs)\n")
    import subprocess
    import sys
    cmd = "from stock import total; assert total([]) == 0"
    subprocess.run([sys.executable,"-B","-c",cmd],cwd=t.root,check=True)
    t.run("execution submit", p, execution_id=eid, body="空输入返回零", paths=["stock.py"], writes_stopped=True,
          fixes={ids[0]:"保留 sum 的空和"}, tests=[dict(command=cmd,status="passed",evidence="实际进程退出码 0")])
    t.wave(fixes=[dict(finding_id=ids[0], evidence="空输入返回 0", outcome="resolved")])
    t.report(ids[:1])
    t.answer()
    assert t.run("monitor")["deliveries"][-1]["status"] == "verified_pass"
    assert t.s["lifecycle"] == "completed"
    assert len((t.path / "decisions/decisions.jsonl").read_text().splitlines()) == 4


def test_T44_answer_while_paused(task):
    t = task
    t.design_gate()
    p = t.people["designer"]
    approve = t.s["pending_interactions"][0]
    t.answer(t.run("pause", p, scope="task", reason="人工检查")["interaction_id"])
    decision = t.answer(approve)
    assert t.s["phase"] == "design_approval" and t.load(f"interactions/{approve}.json")["apply_on_resume"]
    t.run("resume", p, scope="task", user_evidence="恢复开发")
    assert t.s["approval_id"] == decision["interaction_id"] and t.s["phase"] == "implementation"


def test_T44_reopen_design_review(task):
    t = task
    t.design_gate()
    t.answer()
    d = t.people["designer"]
    t.answer(t.run("close", d, reason="先结束本轮任务")["interaction_id"])
    t.answer(t.run("reopen", d, goal="review", reason="只复核设计", roles=["design-reviewer"],
                   restore=[t.claims["designer"], t.claims["design-reviewer"]])["interaction_id"])
    t.finish_reviews(t.review("design-reviewer"))
    t.run("design submit", d, execution_id=t.begin("designer"), body="同品类数量相加。")
    t.answer()
    t.answer()
    assert t.s["mode"] == "design" and t.s["lifecycle"] == "completed"
