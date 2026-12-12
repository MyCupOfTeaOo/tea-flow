import pytest

from tea_flow.model import Error
from tests.support import Task, finding


@pytest.mark.parametrize("version", [1, 2, 3])
def test_legacy_task_upgrades_at_new_review(tmp_path, monkeypatch, version):
    from tea_flow import model

    with monkeypatch.context() as old:
        old.setattr(model, "PROTOCOL", version)
        old.setattr(model, "REVIEW_MINIMUM", 2 if version == 3 else 1)
        t = Task(tmp_path / "old")
    assert t.run("monitor")["task"]["protocol_version"] == version
    t.design()
    summary = t.run("monitor")
    assert summary["task"]["protocol_version"] == t.s["protocol_version"] == 4
    assert summary["batches"][0]["minimum"] == summary["batches"][0]["missing"] == 2


def test_explicit_minimums_apply_to_initial_review_and_recheck(tmp_path):
    counts = {"design-reviewer": 2, "design-auditor": 1, "bug-reviewer": 1}
    t = Task(tmp_path / "project", review_expected_counts=counts)
    t.implement()
    assert t.run("monitor")["task"]["config"]["review_min_completed"] == counts
    chair = t.claim("reporter")
    with pytest.raises(Error, match="至少需要 1"):
        t.run("review configure", chair, role="design-auditor", value=0)
    t.answer(t.run("config set", chair, key="expected_count", role="design-auditor", value=1)["interaction_id"])
    t.claim("design-auditor")
    t.claim("bug-reviewer")
    audit = t.review("design-auditor", [finding()])
    bug = t.review("bug-reviewer")
    t.done(audit)
    t.done(bug)
    t.conclude()
    t.report(audit["findings"])
    t.answer(finding_ids=audit["findings"])
    t.fix(audit["findings"])
    review = t.run("monitor")
    assert [b["minimum"] for b in review["batches"][-2:]] == [1, 1]
    recheck = t.review("design-auditor", verifications=[
        dict(finding_id=audit["findings"][0], outcome="resolved", evidence="复核通过")])
    bug = t.review("bug-reviewer")
    t.done(recheck)
    t.done(bug)
    assert t.s["gate"] == "awaiting_conclusion"
    t.conclude()
    assert t.s["phase"] == "report"


def test_design_needs_independent_reviews_and_designer_conclusion(task, tmp_path):
    with pytest.raises(Error, match="至少"):
        Task(tmp_path / "invalid", review_expected_counts={"design-reviewer": 1})
    t = task
    t.design()
    designer = t.people["designer"]
    batch, = t.s["active_batches"]
    with pytest.raises(Error, match="至少需要 2"):
        t.run("review configure", designer, batch_id=batch, value=1)
    with pytest.raises(Error, match="至少需要 2"):
        t.run("config set", designer, key="expected_count", role="design-reviewer", value=1)
    a = t.claim("design-reviewer", "A")
    b = t.claim("design-reviewer", "B")
    first = t.review("A")
    uncertain = t.run("review submit", b, execution_id=t.begin("B"), body="已接触他人意见")
    summary = t.run("monitor")["batches"][0]
    assert (summary["independent"], summary["missing"], summary["state"]) == (1, 1, "collecting")
    t.claim("design-reviewer", "C")
    second = t.review("C")
    assert t.run("next", designer)["discussion"]["discussing"]
    with pytest.raises(Error, match="成员"):
        t.conclude()
    for ex in (first, uncertain, second):
        t.done(ex)
    assert t.s["phase"] == "design_review" and t.s["gate"] == "awaiting_conclusion"
    with pytest.raises(Error, match="主持人"):
        t.run("review conclude", a, claim_id=t.claims["A"], batch_id=batch, body="越权结论")
    with pytest.raises(Error, match="批次"):
        t.run("review conclude", designer, claim_id=t.claims["designer"], batch_id="B-000099", body="过期结论")
    result = t.conclude()
    assert t.s["phase"] == "design_revision" and result["participant_id"] == designer
    assert result["message_id"] in (t.path / f"design/reviews/{batch}/discussion.md").read_text()


def test_code_reviews_need_two_distinct_reviewers_and_a_host(task):
    t = task
    t.implement()
    reporter = t.claim("reporter")
    auditor = t.claim("design-auditor")
    dual = t.run("claim", auditor, role="bug-reviewer", scope="once")
    audit = t.review("design-auditor")
    eid = t.run("begin", auditor, claim_id=dual["claim_id"], independence="independent",
                independence_basis="同一参与者额外核对缺陷")["execution_id"]
    extra = t.run("review submit", auditor, execution_id=eid, body="补充意见")
    batches = t.run("monitor")["batches"][-2:]
    assert [(b["minimum"], b["independent"], b["missing"]) for b in batches] == [(1, 1, 0), (1, 0, 1)]
    assert all(b["state"] == "collecting" for b in batches)
    t.claim("bug-reviewer")
    bug = t.review("bug-reviewer")
    for ex in (audit, extra, bug):
        t.done(ex)
    assert t.s["gate"] == "awaiting_conclusion"
    assert t.run("next", reporter)["discussion"]["can_conclude"]
    t.conclude()
    assert t.s["phase"] == "report"


def test_configured_two_per_role_still_requires_four_reviewers(tmp_path):
    t = Task(tmp_path / "project", review_expected_counts={"design-auditor": 2, "bug-reviewer": 2})
    t.implement()
    for name in ("A", "B"):
        t.claim("design-auditor", name)
    dual = t.run("claim", t.people["A"], role="bug-reviewer", scope="persistent")
    t.claim("bug-reviewer", "C")
    exs = [t.review(name) for name in ("A", "B", "C")]
    same = t.run("begin", t.people["A"], claim_id=dual["claim_id"], independence="independent",
                 independence_basis="同一参与者额外核对缺陷")
    exs.append(t.run("review submit", t.people["A"], execution_id=same["execution_id"], body="补充意见"))
    summary = t.run("monitor")
    assert summary["missing_role"] == "reporter"
    assert [b["independent"] for b in summary["batches"][-2:]] == [2, 1]
    t.claim("bug-reviewer", "D")
    exs.append(t.review("D"))
    assert t.s["gate"] == "awaiting_host"
    reporter = t.claim("reporter")
    for e in exs:
        t.done(e)
    assert t.run("next", reporter)["discussion"]["can_conclude"]
    with pytest.raises(Error):
        t.begin("reporter")
    new = t.join("新主持人")
    t.answer(t.run("force-claim", new, claim_id=t.claims["reporter"], generation=1)["interaction_id"])
    with pytest.raises(Error, match="主持人"):
        t.run("review conclude", reporter, claim_id=t.claims["reporter"], batch_id=t.s["active_batches"][-1], body="旧结论")
    conclusion = t.conclude()
    assert conclusion["participant_id"] == new and len(conclusion["batch_ids"]) == 2
    assert t.s["phase"] == "report"


def test_new_findings_and_disputes_block_host(direct):
    t = direct
    chair = t.claim("reporter")
    a, b = [t.claim("bug-reviewer", n) for n in ("A", "B")]
    first, second = t.review("A"), t.review("B")
    t.done(first)
    t.done(second)
    t.run("finding add", a, execution_id=first["execution_id"], reason="新证据", **finding())
    with pytest.raises(Error):
        t.conclude()
    t.done(first)
    t.done(second)
    messages = [t.run("message append", p, type="discussion", body="范围有争议")["message_id"] for p in (a, b)]
    conflict = t.run("conflict open", chair, parties=[a, b], subject="影响范围", message_ids=messages, source_ids=messages)
    with pytest.raises(Error):
        t.conclude()
    t.run("conflict update", chair, conflict_id=conflict["conflict_id"], action="withdraw", message_ids=messages)
    t.conclude()
    assert t.s["phase"] == "report"


def test_original_implementer_has_priority_and_replacement_needs_user(task):
    t = task
    t.implement()
    audit, _ = t.wave()
    assert not audit["findings"]
    t.report()
    assert t.s["phase"] == "delivery_approval"
    t.answer(t.run("review extra", t.people["reporter"], roles=["bug-reviewer"], reason="补查遗漏")["interaction_id"])
    review = t.review("bug-reviewer", [finding()])
    t.finish_reviews(review)
    t.report(review["findings"])
    t.answer(finding_ids=review["findings"])
    repair, = t.run("monitor")["repairs"]
    assert repair["original_participant_id"] == t.people["implementer"]
    backup = t.join("代修")
    req = t.run("claim", backup, role="fixer", scope="once")
    assert req["kind"] == "claim_confirmation" and "代修" in req["question"]
    assert not t.run("next", backup)["ready_executions"]
    t.answer(req["interaction_id"])
    claim, = t.run("next", backup)["ready_executions"]
    assert t.run("begin", backup, claim_id=claim)["finding_ids"] == review["findings"]
