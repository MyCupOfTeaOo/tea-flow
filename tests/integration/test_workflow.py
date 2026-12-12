import json
import subprocess
import sys
from pathlib import Path

import pytest
import tea_flow

from tea_flow.model import Error
from tests.integration.test_storage import parallel
from tests.support import Task, finding


def test_T24(task):
    t = task
    t.design_gate()
    t.claim("implementer")
    with pytest.raises(Error):
        t.begin("implementer")
    first = t.s["pending_interactions"][0]
    t.answer(option="reject")
    assert t.s["phase"] == "design_revision" and not t.s["approval_id"]
    t.run("design submit", t.people["designer"], execution_id=t.begin("designer"), body="同品类数量相加。")
    t.answer()
    assert t.s["approval_id"] != first and t.s["approved_design_sha256"] == t.load("design/versions/index.json")["1"]["sha256"]


def test_T25(task):
    t = task
    t.design()
    for n in "AB":
        t.claim("design-reviewer", n)
    exs = [t.review(n, [finding()]) for n in "AB"]
    t.finish_reviews(*exs)
    eid = t.begin("designer")
    args = dict(execution_id=eid, body="对空品类也记录零库存。", change_type="material", reason="新增业务约束")
    with pytest.raises(Error):
        t.run("design submit", t.people["designer"], **args)
    t.run("design submit", t.people["designer"], **args,
          dispositions={e["findings"][0]: dict(status="accepted", reason="新版已包含") for e in exs})
    assert t.s["design_version"] == 2 and t.s["phase"] == "design_review"
    assert t.s["active_batches"] != [exs[0]["batch_id"]]
    assert t.run("monitor")["batches"][-1]["submitted"] == 0


def test_T26(direct):
    t = direct
    t.claim("bug-reviewer")
    b = t.s["active_batches"][0]
    t.answer(t.run("review configure", t.people["operator"], batch_id=b, value=3)["interaction_id"])
    ex = t.review("bug-reviewer")
    assert t.run("monitor")["batches"][0]["missing"] == 2
    with pytest.raises(Error):
        t.done(ex)
    with pytest.raises(Error, match="至少"):
        t.run("review configure", t.people["operator"], batch_id=b, value=0)
    t.answer(t.run("review configure", t.people["operator"], batch_id=b, value=1)["interaction_id"])
    assert t.s["gate"] == "awaiting_host"
    t.claim("reporter")
    t.done(ex)
    assert t.s["gate"] == "awaiting_conclusion"
    t.conclude()
    assert t.s["phase"] == "report"


def test_T27(direct):
    t = direct
    t.claim("reporter")
    a = t.claim("bug-reviewer", "A")
    b = t.join("B")
    eid = t.begin("A", independence="independent", independence_basis="独立测试会话")
    ret = parallel(t, [(a, "review submit", dict(execution_id=eid, body="独立 A")),
                       (b, "claim", dict(role="bug-reviewer", scope="once"))])
    assert all(isinstance(r, dict) for r in ret)
    batch = t.run("monitor")["batches"][0]
    assert (batch["claimed"], batch["submitted"], batch["state"]) in ((2, 1, "collecting"), (1, 1, "discussing"))


def test_T28(task):
    t = task
    t.implement()
    t.claim("bug-reviewer")
    bug = t.review("bug-reviewer")
    assert t.run("monitor")["batches"][-1]["state"] == "collecting"
    t.claim("reporter")
    with pytest.raises(Error):
        t.begin("reporter")
    t.claim("design-auditor")
    audit = t.review("design-auditor")
    t.done(bug)
    assert t.s["phase"] == "code_review"
    t.done(audit)
    assert t.s["gate"] == "awaiting_conclusion"
    t.conclude()
    assert t.s["phase"] == "report"


def test_T29(direct):
    t = direct
    t.claim("reporter")
    for name in "AB":
        t.claim("bug-reviewer", name)
    a = t.review("A")
    assert t.run("message list", t.people["B"], type="review_result") == []
    assert "审阅了" not in json.dumps(t.run("monitor"), ensure_ascii=False)
    with pytest.raises(Error):
        t.run("message append", t.people["A"], type="discussion", body="泄露发现")
    b = t.review("B")
    assert a["result_artifact"] != b["result_artifact"]
    assert len(t.run("message list", t.people["B"], type="review_result")) == 2


def test_T30(direct):
    t = direct
    t.claim("bug-reviewer", "A", "once")
    a = t.review("A")
    assert t.load("claims.json")[a["claim_id"]]["status"] == "active"
    q = t.run("interaction create", t.people["A"], scope="execution", ids=[a["execution_id"]], question="范围确认", options=[{"id":"ok"}])
    with pytest.raises(Error):
        t.done(a)
    t.answer(q["interaction_id"], option="ok")
    t.finish_reviews(a)
    assert t.load("claims.json")[a["claim_id"]]["status"] == "released"
    t.claim("bug-reviewer", "B", "once")
    assert t.run("next", t.people["B"])["kind"] == "waiting"


def test_T31(direct):
    t = direct
    a, b = [t.claim("bug-reviewer", n) for n in "AB"]
    t.answer(t.run("review configure", a, batch_id=t.s["active_batches"][0], value=2)["interaction_id"])
    e = t.review("A")
    old = t.begin("B")
    t.answer(t.run("skip", b, execution_id=old, reason="本轮取消")["interaction_id"])
    assert t.run("monitor")["batches"][0]["expected"] == 2
    t.claim("bug-reviewer", "C")
    c = t.review("C")
    t.finish_reviews(e, c)
    assert t.load("executions.json")[old]["status"] == "skipped" and t.s["phase"] == "report"


def test_T32(direct):
    t = direct
    t.claim("reporter")
    a, b = [t.claim("bug-reviewer", n) for n in "AB"]
    x, y = t.review("A"), t.review("B")
    mids = [t.run("message append", p, type="disagreement", body=note)["message_id"] for p, note in [(a,"应当返回零"),(b,"应保留空值")]]
    c = t.run("conflict open", a, subject="空库存语义", parties=[a,b], source_ids=[x["execution_id"]], message_ids=mids)
    for idx in range(3):
        for p in (a,b):
            m = t.run("message append", p, type="discussion", body=f"第 {idx+1} 轮核对证据")["message_id"]
            c = t.run("conflict update", p, conflict_id=c["conflict_id"], action="round", message_ids=[m])
    assert c["discussion_round"] == 3 and len(c["message_ids"]) == 8
    with pytest.raises(Error):
        t.done(x)
    t.run("interaction answer", b, interaction_id=c["interaction_id"], source="explicit_user_response",
          user_evidence="按零处理", answer={"text":"按零处理"})
    t.finish_reviews(x, y)
    assert t.load(f"conflicts/{c['conflict_id']}.json")["status"] == "resolved" and t.s["phase"] == "report"


def test_T33(task):
    t = task
    t.implement(test_status="failed")
    assert t.s["write_owner_execution_id"] is None and t.s["limitations"][0]["test"]["status"] == "failed"
    ex = next(e for e in t.load("executions.json").values() if e["role"] == "implementer")
    assert ex["base_snapshot_id"] != ex["output_snapshot_id"]
    assert "failed" in (t.path / "implementation" / ex["execution_id"] / "tests.md").read_text()


def test_T34(tmp_path):
    # 使用临时上游的提交生成 tracked 文件；全程无需暂存用户工作区。
    bare = tmp_path / "seed.git"
    subprocess.run(["git","init","--bare","-q",str(bare)], check=True)
    subprocess.run(["git","-C",str(bare),"fast-import","--quiet"], check=True,
                   input=b"blob\nmark :1\ndata 1\na\ncommit refs/heads/master\ncommitter QA <qa@local> 1 +0000\ndata 4\nseed\nM 100644 :1 tracked\n\ndone\n")
    root = tmp_path / "work"
    subprocess.run(["git","clone","-q","-b","master",str(bare),str(root)],check=True)
    t = Task(root, mode="bug-review", scope=["tracked"])
    t.direct()
    p = t.people["operator"]
    assert t.run("snapshot verify", p)["matches"]
    (t.path / "local-notes").write_text("仅 Task 内")
    assert t.run("snapshot verify", p)["matches"]
    (root / "tracked").unlink()
    (root / "new.py").write_text("业务改动")
    assert not t.run("snapshot verify", p)["matches"]
    t.claim("bug-reviewer")
    with pytest.raises(Error) as e:
        t.begin("bug-reviewer")
    assert e.value.code == "INPUT_CHANGED" and t.s["gate"] == "invalidated_input"


def test_T35(task):
    t = task
    t.design_gate()
    t.answer()
    p = t.claim("implementer")
    eid = t.begin("implementer")
    (t.root / "stock.py").write_text("# 保留在途工作")
    cr = t.run("change request", t.people["designer"], reason="加入区域汇总")
    assert cr["affected_executions"] == [eid] and cr["stop_requests"][0]["identity"]["participant_id"] == p
    with pytest.raises(Error):
        t.begin("designer")
    t.run("stop ack", p, execution_id=eid, reason="在途写入结束", writes_stopped=True)
    assert t.s["phase"] == "requirements" and not t.s["approval_id"]
    assert (t.root / "stock.py").read_text() == "# 保留在途工作"
    with pytest.raises(Error):
        t.run("execution submit", p, execution_id=eid, body="陈旧结果")


def test_T34_advance_replays_input_changed(direct):
    t = direct
    (t.root / "stock.py").write_text("用户修改")
    args = [sys.executable, "-m", "tea_flow", "--project", str(t.root), "--task", t.task, "--participant", t.people["operator"],
            "--operation-id", "advance-after-edit", "--json", "advance"]
    before = t.s["revision"]
    for _ in range(2):
        proc = subprocess.run(args, cwd=Path(tea_flow.__file__).resolve().parents[1], text=True, capture_output=True)
        assert proc.returncode != 0 and proc.stdout == ""
        error = json.loads(proc.stderr)
        assert error["code"] == "INPUT_CHANGED" and error["revision"] == before + 1
    assert t.s["phase"] == "code_review" and t.s["gate"] == "invalidated_input"
    assert t.s["revision"] == before + 1


def test_T36(task):
    t = task
    t.design_gate()
    t.answer()
    new = "用户修改了库存语义。"
    (t.path / "design/current.md").write_text(new)
    t.run("recover")
    t.claim("implementer")
    with pytest.raises(Error):
        t.begin("implementer")
    assert (t.path / "design/current.md").read_text() == new and (t.path / "design/versions/v001.md").read_text() != new
    t.run("change request", t.people["designer"], reason="评估用户修改")
    assert not t.s["approval_id"] and t.s["phase"] == "requirements"
    eid = t.begin("designer")
    t.run("execution submit", t.people["designer"], execution_id=eid, body="更新需求")
    t.run("design submit", t.people["designer"], execution_id=t.begin("designer"), body=new)
    assert (t.path / "design/versions/v002.md").read_text() == new


def test_T37(direct):
    t = direct
    p = t.claim("bug-reviewer")
    eid = t.begin("bug-reviewer")
    old = t.s["snapshot_id"]
    (t.root / "stock.py").write_text("用户源码")
    with pytest.raises(Error, match="源码已改变"):
        t.run("review submit", p, execution_id=eid, body="旧版结果")
    t.answer(t.run("review extra", p, roles=["bug-reviewer"], reason="重新核验用户改动")["interaction_id"])
    assert t.s["snapshot_id"] != old and t.load("executions.json")[eid]["status"] == "stale"
    assert t.review("bug-reviewer")["input"]["snapshot_id"] == t.s["snapshot_id"]
    assert (t.root / "stock.py").read_text() == "用户源码"


def test_T37_external_during_fix(task):
    from tests.integration.test_delivery import duplicate_report
    t = task
    ids, _ = duplicate_report(t)
    t.answer(finding_ids=ids)
    p = t.claim_fixer()
    eid = t.begin("fixer")
    (t.root / "user.txt").write_text("人工补充")
    payload = dict(execution_id=eid, body="汇总修复记录", writes_stopped=True, paths=[], fixes={ids[0]:"修复证据"},
                   tests=[dict(command="回归", status="passed", evidence="固定验证输入")])
    with pytest.raises(Error) as error:
        t.run("execution submit", p, **payload)
    assert t.load("executions.json")[eid]["external_changes_pending"] == ["user.txt"]
    digest = error.value.details["manifest_sha256"]
    t.run("execution submit", p, **payload, external_paths=["user.txt"], verified_manifest=digest,
          external_assessment="核对人工补充为独立说明，已重新验证汇总用例")
    assert t.s["phase"] == "code_review" and (t.root / "user.txt").read_text() == "人工补充"


def test_T42_preserves_original_phase(task):
    t = task
    t.requirements()
    actor = t.people["designer"]
    original = t.begin("designer")
    t.answer(t.run("review extra", actor, roles=["bug-reviewer"], reason="先检查已有汇总实现")["interaction_id"])
    t.claim("bug-reviewer")
    t.finish_reviews(t.review("bug-reviewer"))
    t.report()
    assert t.s["phase"] == "design" and t.begin("designer") == original
    assert t.s["lifecycle"] == "active"


def test_T43_missing_design_uses_explicit_choice(tmp_path):
    t = Task(tmp_path / "work", mode="review", scope=["stock.py"])
    t.join("A")
    with pytest.raises(Error):
        t.answer()
    assert t.s["phase"] == "requirements" and not t.s["entry_confirmed"]
    t.answer(option="bug_only")
    assert t.s["mode"] == "bug-review" and len(t.s["active_batches"]) == 1
