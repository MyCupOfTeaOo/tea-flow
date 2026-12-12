"""经公开命令重现跨批次、争议和交付的边界，保留真实文件与事件。"""
import subprocess

import pytest

from tea_flow.artifacts import manifest
from tea_flow.model import Error
from tea_flow.monitor import markdown
from tea_flow.store import Store
from tests.support import Task, finding


def db(t):
    return Store(t.path).db


def confirm(t, command, person, **data):
    return t.answer(t.run(command, person, **data)["interaction_id"])


def report_with(t, findings):
    for role in ("design-auditor", "bug-reviewer"):
        t.claim(role)
    a = t.review("design-auditor", findings)
    b = t.review("bug-reviewer")
    t.finish_reviews(a, b)
    t.report(a["findings"])
    return a["findings"]


@pytest.mark.parametrize("scope", ["participant", "task"])
def test_T44_resume_running_reviewer(direct, scope):
    t = direct
    reviewer = t.claim("bug-reviewer")
    eid = t.begin("bug-reviewer")
    question = t.run("interaction create", reviewer, scope="execution", ids=[eid], question="空输入？")
    confirm(t, "pause", reviewer, scope=scope, reason="暂离")
    t.run("stop ack", reviewer, execution_id=eid, reason="工作已停", writes_stopped=True)
    t.run("resume", reviewer, scope=scope, user_evidence="继续审查")
    assert t.run("next", reviewer)["kind"] == "waiting"
    t.run("interaction answer", reviewer, interaction_id=question["interaction_id"], source="explicit_user_response",
          user_evidence="空值返回零", answer={"text": "返回零"})
    assert t.begin("bug-reviewer") == eid
    t.finish_reviews(t.review("bug-reviewer"))
    assert t.s["phase"] == "report"


@pytest.mark.parametrize("action", ["release", "skip", "force-claim"])
def test_T31_invalid_submission_leaves_only_historical_evidence(direct, action):
    t = direct
    a, b = [t.claim("bug-reviewer", n) for n in "AB"]
    x = t.review("A", [finding()])
    fid = x["findings"][0]
    if action == "release":
        t.run(action, a, claim_id=t.claims["A"], reason="退出")
    elif action == "skip":
        confirm(t, action, a, execution_id=x["execution_id"], reason="跳过")
    else:
        c = t.join("C")
        confirm(t, action, c, claim_id=t.claims["A"], generation=1)
        t.claims["C"] = next(k for k, v in db(t)["claims"].items() if v["participant_id"] == c)
        replacement = t.review("C")
    other = t.review("B")
    t.finish_reviews(other, *([replacement] if action == "force-claim" else []))
    assert db(t)["findings"][fid]["status"] == "stale"
    assert (t.path / x["result_artifact"]).is_file()
    t.report([])
    assert t.s["phase"] == "delivery_approval"


def test_T39_historical_scopes(task):
    t = task
    t.implement()
    ids = report_with(t, [finding(scope="unrelated_existing"), finding(scope="exposed_existing"),
                          finding(category="design_gap")])
    action = db(t)["interactions"][t.s["pending_interactions"][0]]["action"]
    assert action["optional"] == ids[1:2] and action["design_changes"] == ids[2:] and action["candidates"] == []
    with pytest.raises(Error):
        t.answer(finding_ids=ids[2:], defer={})
    t.answer(finding_ids=[], defer={ids[2]: "另行评估设计"})
    assert [db(t)["findings"][fid]["status"] for fid in ids] == ["reported_only", "reported_only", "deferred_by_user"]


def test_T39_report_only_can_pass(task):
    task.implement()
    report_with(task, [finding(scope="unrelated_existing")])
    assert task.s["phase"] == "delivery_approval"
    task.answer()
    assert next(iter(db(task)["deliveries"].values()))["status"] == "verified_pass"


def test_T40_partial_authorization(task):
    t = task
    t.implement()
    ids = report_with(t, [finding(title="库存范围"), finding(title="分类顺序")])
    t.answer(finding_ids=ids, defer={})
    t.fix(ids)
    t.wave(fixes=[dict(finding_id=f, outcome=o, evidence="新快照的独立检查") for f, o in zip(ids, ("resolved", "unresolved"))])
    assert t.run("monitor")["phases"]["fix"] == "pending"
    t.report(ids)
    assert t.s["phase"] == "fix" and t.s["fix_authorization"]["finding_ids"] == ids[1:]
    assert db(t)["findings"][ids[1]]["status"] == "accepted_for_fix"
    t.fix(ids[1:])


@pytest.mark.parametrize("ruling", ["unresolved", "resolved", "dismissed"])
def test_T40_rediscovery_requires_current_user_ruling(task, ruling):
    t = task
    t.implement()
    ids = report_with(t, [finding()])
    fid = ids[0]
    t.answer(finding_ids=ids, defer={})
    t.fix(ids)
    a = t.review("design-auditor", verifications=[dict(finding_id=fid, outcome="resolved", evidence="原用例通过")])
    b = t.review("bug-reviewer", [finding(title="另一输入仍可触发")])
    t.finish_reviews(a, b)
    reporter = t.people["reporter"]
    t.run("finding merge", reporter, primary=fid, duplicate=b["findings"][0], reason="独立复现同一根因")
    with pytest.raises(Error, match="相反证据"):
        t.report(ids)
    people = [ex["participant_id"] for ex in (a, b)]
    mids = [t.run("message append", p, type="disagreement", body="独立复核依据")["message_id"] for p in people]
    cf = t.run("conflict open", reporter, subject="是否已修复", source_ids=[fid], parties=people, message_ids=mids)
    escalated = t.run("conflict update", reporter, conflict_id=cf["conflict_id"], action="escalate", message_ids=mids)
    t.run("interaction answer", reporter, interaction_id=escalated["interaction_id"], source="explicit_user_response",
          user_evidence="核对后裁决", answer=dict(text="以新用例为准", finding_outcomes={fid: ruling}))
    t.report([] if ruling == "dismissed" else ids)
    assert db(t)["findings"][fid]["status"] == {
        "unresolved":"accepted_for_fix", "resolved":"closed_verified", "dismissed":"dismissed"}[ruling]
    assert t.s["phase"] == ("fix" if ruling == "unresolved" else "delivery_approval")


def test_T32_discussion_amendments_and_successor(direct):
    t = direct
    t.claim("reporter")
    a, b = [t.claim("bug-reviewer", n) for n in "AB"]
    x, y = t.review("A"), t.review("B")
    t.done(y)
    f = t.run("finding add", a, execution_id=x["execution_id"], reason="讨论时发现边界", **finding())
    assert not db(t)["executions"][y["execution_id"]]["discussion_done"]
    t.run("finding amend", a, execution_id=x["execution_id"], finding_id=f["finding_id"], severity="P1",
          evidence=["补充测试"], reason="复现频率高")
    f = db(t)["findings"][f["finding_id"]]
    assert f["severity"] == "P1" and f["evidence"][-1] == "补充测试" and len(f["source_message_ids"]) == 2
    mids = [t.run("message append", p, type="discussion", body="复核")["message_id"] for p in (a,b)]
    confirm(t, "config set", a, key="max_discussion_rounds", value=1)
    c = t.run("conflict open", a, parties=[a,b], subject="边界", source_ids=[f["finding_id"]], message_ids=mids)
    cid = c["conflict_id"]
    for p, mid in zip((a,b), mids):
        c = t.run("conflict update", p, conflict_id=cid, action="round", message_ids=[mid])
    assert c["status"] == "disputed"
    confirm(t, "config set", a, key="max_discussion_rounds", value=3)
    assert db(t)["interactions"][c["interaction_id"]]["status"] == "superseded"
    z = t.join("C")
    confirm(t, "force-claim", z, claim_id=t.claims["A"], generation=1)
    mid = t.run("message append", z, type="discussion", body="接管后复核")["message_id"]
    c = t.run("conflict update", z, conflict_id=cid, action="round", message_ids=[mid])
    assert c["status"] == "open" and c["contributions"] == [a] and c["representatives"][a] == z


@pytest.mark.parametrize("phase", ["code_review", "report", "delivery_approval"])
def test_T42_extra_needs_design_and_preserves_completed_batches(direct, phase):
    t = direct
    p = t.claim("bug-reviewer")
    if phase != "code_review":
        x = t.review("bug-reviewer")
        t.finish_reviews(x)
        if phase == "delivery_approval":
            t.report()
    q = t.run("review extra", p, roles=["design-auditor"], reason="核对设计")
    with pytest.raises(Error, match="设计"):
        t.answer(q["interaction_id"])
    t.answer(q["interaction_id"], option="reject")
    if phase == "code_review":
        return
    old = t.load("executions.json")[x["execution_id"]]
    batch = db(t)["batches"][x["batch_id"]]
    confirm(t, "review extra", p, roles=["bug-reviewer"], reason="额外独立复查")
    assert x["batch_id"] not in t.s["active_batches"]
    t.finish_reviews(t.review("bug-reviewer"))
    assert t.load("executions.json")[x["execution_id"]] == old and db(t)["batches"][x["batch_id"]] == batch


def test_T43_late_design_approval(tmp_path):
    t = Task(tmp_path/"review", mode="review", scope=["stock.py"], design="设计约束")
    t.direct()
    ids = report_with(t, [finding()])
    report = t.s["report_id"]
    t.answer(finding_ids=ids, defer={})
    assert t.s["phase"] == "fix_approval" and not t.s["approval_id"] and t.s["report_id"] == report
    i = db(t)["interactions"][t.s["pending_interactions"][0]]
    assert i["kind"] == "design_approval" and i["action"]["input"]["design_sha256"] == t.s["design_sha256"]
    t.claim("fixer")
    with pytest.raises(Error):
        t.begin("fixer")
    t.answer()
    t.fix(ids)
    assert t.s["phase"] == "code_review" and t.s["approval_id"] == i["interaction_id"]


def test_T36_change_preserves_delivered_dispositions(task):
    t = task
    t.implement()
    ids = report_with(t, [finding(title="修复项"), finding(title="延期项")])
    t.answer(finding_ids=ids[:1], defer={ids[1]: "接受风险"})
    t.fix(ids[:1])
    t.wave(fixes=[dict(finding_id=ids[0], outcome="resolved", evidence="边界复核通过")])
    report = t.report(ids)
    t.answer()
    before = db(t)
    historical = (t.path / report["path"]).read_bytes()
    confirm(t, "reopen", t.people["reporter"], goal="change", reason="新增分类规则",
            restore=[t.claims[role] for role in ("design-auditor", "bug-reviewer", "reporter")])
    after = db(t)
    assert t.s["phase"] == "requirements" and t.s["current_wave_id"] is None
    assert after["deliveries"] == before["deliveries"] and after["findings"] == before["findings"]
    assert after["waves"][report["wave_id"]]["status"] == "settled"
    assert (t.path / report["path"]).read_bytes() == historical
    t.implement()
    t.wave()
    t.report([])
    assert not db(t)["interactions"][t.s["pending_interactions"][0]]["action"]["deferred"]


def test_T36_change_invalidates_active_wave_and_its_findings(direct):
    t = direct
    a, b = [t.claim("bug-reviewer", n) for n in ("A", "B")]
    result = t.review("A", [finding()])
    eid = t.begin("B")
    wid = t.s["current_wave_id"]
    t.run("change request", a, reason="改变范围")
    t.run("stop ack", b, execution_id=eid, writes_stopped=True, reason="已停止")
    current = db(t)
    assert current["waves"][wid]["status"] == "stale"
    assert current["batches"][result["batch_id"]]["state"] == "stale"
    assert current["findings"][result["findings"][0]]["status"] == "stale"


@pytest.mark.parametrize("same_draft", [True, False])
def test_T36_editorial_binds_exact_external_draft(task, same_draft):
    t = task
    t.design_gate()
    t.answer()
    who = t.people["designer"]
    original = dict(t.s)
    file = t.path / "design/current.md"
    formatted = file.read_text() + "\n"
    file.write_text(formatted)
    t.run("change request", who, reason="调整段间空行", change_type="editorial")
    assert t.s["phase"] == "design" and t.s["approval_id"] is None
    body = formatted if same_draft else formatted + "负数按零处理。"
    t.run("design submit", who, execution_id=t.begin("designer"), body=body, change_type="editorial", reason="排版复核")
    assert t.s["requirements_revision"] == original["requirements_revision"]
    assert t.s["design_version"] == original["design_version"] + 1
    assert t.s["phase"] == ("design_approval" if same_draft else "design_review")
    if same_draft:
        t.answer()
        assert t.s["approval_id"] != original["approval_id"]


def test_T38_design_dedup_and_attribution(task):
    t = task
    t.design()
    reporter = t.claim("reporter")
    a = t.claim("design-reviewer", "A", "once")
    t.claim("design-reviewer", "B")
    eid = t.begin("A", independence_basis="读过他人的结论")
    assert db(t)["executions"][eid]["independence"] == "unknown"
    x = t.run("review submit", a, execution_id=eid, body="依据见设计", findings=[finding()])
    y = t.review("B", [finding()])
    assert y["independence"] == "independent"
    peers = t.companions()
    msg = t.run("message append", a, type="discussion", execution_id=eid, body="两份证据来自相同边界")
    t.finish_reviews(x, y, *peers)
    batch = db(t)["batches"][x["batch_id"]]
    assert msg["path"] == f"design/reviews/{x['batch_id']}/discussion.md"
    assert msg["message_id"] in batch["discussion_refs"]
    assert len(batch["discussion_refs"]) == 5
    designer = t.people["designer"]
    direct = t.run("message append", designer, to=[reporter], role="designer", body="完成需求澄清")
    assert direct["role"] == "designer" and direct["execution_id"] is None
    with pytest.raises(Error):
        t.run("message append", designer, role="reporter", to=[reporter], body="错误身份")
    req = t.load("requirements/versions.json")["1"]
    assert req["author"]["participant_id"] == designer and db(t)["executions"][req["execution_id"]]["role"] == "designer"
    main, dup = x["findings"][0], y["findings"][0]
    merged = t.run("finding merge", reporter, primary=main, duplicate=dup, reason="复核相同缺陷")
    assert merged["merged_from"] == [dup]


def test_T30_invalid_design_finding_is_excluded(task):
    t = task
    t.design()
    a = t.claim("design-reviewer", "A")
    t.claim("design-reviewer", "B")
    ex = t.review("A", [finding()])
    t.run("release", a, claim_id=ex["claim_id"], reason="放弃此次初稿")
    t.finish_reviews(t.review("B"))
    t.run("design submit", t.people["designer"], execution_id=t.begin("designer"), body="同品类数量相加。", dispositions={})
    assert db(t)["findings"][ex["findings"][0]]["status"] == "stale" and t.s["phase"] == "design_approval"


def test_T20_dedupe_projects_all_dependencies(direct):
    t = direct
    reporter = t.claim("reporter")
    qs = []
    for name in ("A", "B"):
        p = t.claim("bug-reviewer", name)
        eid = t.begin(name)
        m = t.run("message append", p, to=[reporter], body="需要明确使用的单位")
        qs.append(t.run("interaction create", p, question="计量单位？", scope="execution",
                        ids=[eid], context_refs=[m["message_id"]]))
    primary = t.run("interaction dedupe", reporter, primary=qs[0]["interaction_id"],
                    duplicate=qs[1]["interaction_id"], reason="相同输入、单位及约束")
    assert primary["proposers"] == [q["created_by"] for q in qs]
    assert primary["blocked_scopes"] == [q["scope"] for q in qs]
    assert primary["context_refs"] == [q["context_refs"][0] for q in qs]
    rendered = markdown(t.run("monitor"))
    assert all(q["interaction_id"] in rendered and q["context_refs"][0] in rendered for q in qs)


def test_T19_revise_configuration_recomputes_only_affected_state(direct):
    t = direct
    p = t.people["operator"]
    bid = t.s["active_batches"][0]
    confirm(t, "review configure", p, batch_id=bid, value=2)
    q = t.run("review configure", p, role="bug-reviewer", value=3)["interaction_id"]
    first = t.answer(q)
    wid = t.s["current_wave_id"]
    with pytest.raises(Error) as err:
        t.answer(q, option="reject")
    assert err.value.code == "CONFLICTING_ANSWER"
    t.answer(err.value.details["interaction_id"])
    after = db(t)
    assert t.s["phase"] == "code_review" and t.s["current_wave_id"] == wid
    assert after["batches"][bid]["expected_count"] == 2
    assert after["task"]["config"]["review_expected_counts"].get("bug-reviewer") is None
    latest = after["decisions"][after["interactions"][q]["decision_id"]]
    assert latest["supersedes"] == first["decision_id"] and latest["answer"]["option_id"] == "reject"


def test_T39_reopen_deferred_after_rejected_delivery(task):
    t = task
    t.implement()
    ids = report_with(t, [finding()])
    t.answer(finding_ids=[], defer={ids[0]: "原计划延期"})
    t.answer(option="reject")
    i = t.run("finding update", t.people["reporter"], finding_id=ids[0], status="open", reason="用户要解决")
    assert db(t)["findings"][ids[0]]["status"] == "deferred_by_user"
    t.answer(i["interaction_id"])
    t.report(ids)
    t.answer(finding_ids=ids, defer={})
    assert t.s["phase"] == "fix" and db(t)["findings"][ids[0]]["status"] == "accepted_for_fix"


def test_T23_monitor_failed_and_stop_identity(direct):
    t = direct
    p = t.claim("bug-reviewer")
    t.run("identity update", p, identity=dict(session_title="审查窗口", reasoning_effort="medium"))
    ex = t.begin("bug-reviewer")
    t.run("execution fail", p, execution_id=ex, reason="不能完成独立检查")
    new = t.begin("bug-reviewer")
    confirm(t, "pause", p, scope="participant", reason="等待操作者")
    summary = t.run("monitor")
    assert summary["batches"][0]["failed"] == 1 and summary["batches"][0]["expected"] is None
    rendered = markdown(summary)
    assert "要求 未设置" in rendered and "失败 1" in rendered
    stop = next(line for line in rendered.splitlines() if "请到该会话停止" in line)
    assert all(s in stop for s in (new, "same-model", "审查窗口", "medium", p))


def test_T14_append_storage_and_recovery(direct):
    t = direct
    p = t.people["operator"]
    for i in range(12):
        t.run("message append", p, body="等长的正文 " + str(i).zfill(2))
    store = Store(t.path)
    name = "communication/messages.md"
    chunks = store.file_chunks[name]
    expected = (t.path / name).read_bytes()
    assert len(chunks) == len(set(chunks)) == 12
    assert sum((t.path / ".internal/content" / digest).stat().st_size for digest in chunks) == len(expected)
    assert store.file_bytes(name) == expected
    (t.path / name).unlink()
    t.run("recover")
    assert (t.path / name).read_bytes() == expected


@pytest.mark.parametrize("use_git", [True, False])
def test_T34_excluded_directory(tmp_path, use_git):
    root = tmp_path / "work"
    (root / "build/deep").mkdir(parents=True)
    (root / "build/deep/out").write_text("输出")
    (root / "builder").write_text("保留")
    if use_git:
        subprocess.run(["git", "init", "-q", str(root)], check=True)
    result = manifest(dict(project_root=str(root), scope=["."], excludes=["build/"], baseline="测试基线"))
    assert [r["path"] for r in result["manifest"]] == ["builder"]


@pytest.mark.parametrize("choice", ["reject", "cancel"])
def test_T43_late_approval_can_be_declined(tmp_path, choice):
    t = Task(tmp_path/"review", mode="review", scope=["stock.py"], design="已有设计")
    t.direct()
    ids = report_with(t, [finding()])
    t.answer(finding_ids=ids, defer={})
    iid = t.s["pending_interactions"][0]
    if choice == "reject":
        t.answer(iid, option="reject")
    else:
        t.run("interaction cancel", t.people["reporter"], interaction_id=iid,
              source="explicit_user_response", user_evidence="取消本次写入批准")
    assert t.s["phase"] == "report" and t.s["fix_authorization"] is None
    assert db(t)["findings"][ids[0]]["status"] == "open"


def test_T19_fix_scope_revision_can_include_optional_without_repeating_review(task):
    t = task
    t.implement()
    ids = report_with(t, [finding(), finding(scope="exposed_existing")])
    iid = t.s["pending_interactions"][0]
    wid = t.s["current_wave_id"]
    t.answer(iid, finding_ids=ids[:1], defer={})
    with pytest.raises(Error) as conflict:
        t.answer(iid, finding_ids=ids, defer={})
    t.answer(conflict.value.details["interaction_id"])
    assert t.s["current_wave_id"] == wid and t.s["fix_authorization"]["finding_ids"] == ids
    assert all(db(t)["findings"][fid]["status"] == "accepted_for_fix" for fid in ids)


def test_T40_rejected_delivery_preserves_scope_on_reissued_report(task):
    t = task
    t.implement()
    ids = report_with(t, [finding()])
    t.answer(finding_ids=ids, defer={})
    t.fix(ids)
    t.wave(fixes=[dict(finding_id=ids[0], outcome="unresolved", evidence="新输入仍报错")])
    confirm(t, "config set", t.people["reporter"], key="max_fix_rounds", value=1)
    t.report(ids)
    t.answer(finding_ids=[], defer={ids[0]: "用户接受残留问题"})
    t.answer(option="reject")
    t.report(ids)
    assert db(t)["findings"][ids[0]]["status"] == "deferred_by_user"
    assert t.s["phase"] == "delivery_approval"


def test_T19_revise_approval_before_write_keeps_design(task):
    t = task
    t.design_gate()
    iid = t.s["pending_interactions"][0]
    version = t.s["design_version"]
    t.answer(iid)
    with pytest.raises(Error) as conflict:
        t.answer(iid, option="reject")
    t.answer(conflict.value.details["interaction_id"])
    assert t.s["phase"] == "design_revision" and t.s["design_version"] == version and t.s["approval_id"] is None
    assert db(t)["batches"][t.s["last_batches"][0]]["state"] == "settled"


def test_T21_unrelated_takeover_preserves_party(direct):
    t = direct
    a, b = [t.claim("bug-reviewer", name) for name in ("A", "B")]
    reporter = t.run("claim", a, role="reporter", scope="persistent")
    x, y = t.review("A", [finding()]), t.review("B")
    t.companions()
    msgs = [t.run("message append", p, type="discussion", execution_id=e["execution_id"], body="初稿依据")
            for p, e in ((a, x), (b, y))]
    c = t.run("conflict open", a, parties=[a, b], source_ids=x["findings"],
              message_ids=[m["message_id"] for m in msgs], subject="范围影响")
    z = t.join("C")
    confirm(t, "force-claim", z, claim_id=reporter["claim_id"], generation=1)
    cid = c["conflict_id"]
    assert db(t)["conflicts"][cid].get("representatives", {}).get(a, a) == a
    c = t.run("conflict update", a, conflict_id=cid, action="round", message_ids=[msgs[0]["message_id"]])
    assert c["contributions"] == [a]


def request_revision(t, iid, **answer):
    with pytest.raises(Error) as conflict:
        t.answer(iid, **answer)
    assert conflict.value.code == "CONFLICTING_ANSWER"
    return conflict.value.details["interaction_id"]


def revise_answer(t, iid, **answer):
    return t.answer(request_revision(t, iid, **answer))


def defer_design_finding(t):
    t.claim("design-reviewer")
    ex = t.review("design-reviewer", [finding(category="design_gap")])
    fid, = ex["findings"]
    t.finish_reviews(ex)
    designer = t.people["designer"]
    confirm(t, "finding update", designer, finding_id=fid, status="deferred_by_user", reason="本期接受设计边界")
    t.run("design submit", designer, execution_id=t.begin("designer"), body="同品类数量相加。",
          dispositions={fid: dict(status="deferred_by_user", reason="用户同意延期")})
    return fid


@pytest.mark.parametrize("mode", ["design", "full"])
def test_T45_delivery_includes_design_risk_across_code_reassessment(tmp_path, mode):
    t = Task(tmp_path / "project", mode=mode)
    t.design()
    fid = defer_design_finding(t)
    t.answer()
    if mode == "full":
        p = t.claim("implementer")
        t.run("execution submit", p, execution_id=t.begin("implementer"), body="完成实施", writes_stopped=True,
              paths=[], tests=[dict(command="库存样例", status="passed", evidence="结果符合设计")])
        question = t.run("interaction create", p, scope="phase", question="复核哪些样例？")
        t.answer(question["interaction_id"], text="空库存")
        t.wave()
        t.report()
        revise_answer(t, question["interaction_id"], text="空库存及多品类")
        assert t.s["finding_checkpoint"] >= 1
        t.wave()
        t.report()
    iid, = t.s["pending_interactions"]
    assert db(t)["interactions"][iid]["action"]["deferred"] == [fid]
    t.answer(iid)
    delivery, = db(t)["deliveries"].values()
    assert delivery["deferred"] == [fid] and delivery["status"] == "accepted_with_limitations"
    if mode == "design":
        confirm(t, "reopen", t.people["designer"], goal="change", reason="新需求", restore=[])
        t.design_gate()
        t.answer()
        t.answer()
        assert list(db(t)["deliveries"].values())[-1]["status"] == "verified_pass"


def test_T42_design_extra_refreshes_pending_delivery(task):
    t = task
    t.implement()
    t.wave()
    report = t.report()
    old, = t.s["pending_interactions"]
    confirm(t, "review extra", t.people["designer"], roles=["design-reviewer"], reason="补查设计边界")
    fid = defer_design_finding(t)
    new, = t.s["pending_interactions"]
    interactions = db(t)["interactions"]
    assert interactions[old]["status"] == "superseded"
    assert interactions[new]["action"]["report_id"] == report["report_id"]
    assert interactions[new]["action"]["deferred"] == [fid]
    with pytest.raises(Error):
        t.answer(old)
    t.answer(new)
    assert next(iter(db(t)["deliveries"].values()))["status"] == "accepted_with_limitations"


@pytest.mark.parametrize("paused", [False, True])
def test_T45_legacy_delivery_requires_confirmation_of_missing_risk(tmp_path, monkeypatch, paused):
    from tea_flow.context import Context
    t = Task(tmp_path / "project", mode="design")
    t.design()
    fid = defer_design_finding(t)
    with monkeypatch.context() as legacy:
        legacy.setattr(Context, "deferred_findings", lambda ctx: [])
        t.answer()
        old, = t.s["pending_interactions"]
        if paused:
            confirm(t, "pause", t.people["designer"], scope="task", reason="复核风险")
            t.answer(old)
    if paused:
        t.run("resume", t.people["designer"], scope="task", user_evidence="继续复核")
    else:
        with pytest.raises(Error) as error:
            t.answer(old)
        assert error.value.code == "INPUT_CHANGED"
    new, = t.s["pending_interactions"]
    assert db(t)["interactions"][old]["status"] == "superseded" and not db(t)["deliveries"]
    assert db(t)["interactions"][new]["action"]["deferred"] == [fid]
    t.answer(new)
    assert t.s["lifecycle"] == "completed"


def dispute_finding(t, ex, other, escalate=True):
    p = ex["participant_id"]
    mid = t.run("message append", p, type="disagreement", body="需核对边界依据")["message_id"]
    c = t.run("conflict open", p, parties=[p, other], source_ids=ex["findings"], message_ids=[mid], subject="边界有效性")
    if escalate:
        c = t.run("conflict update", p, conflict_id=c["conflict_id"], action="escalate", message_ids=[mid])
    return c


@pytest.mark.parametrize(("mode", "phase"), [
    ("design", "design_approval"), ("design", "delivery_approval"), ("full", "implementation")])
def test_T19_design_ruling_requires_new_disposition_and_approval(tmp_path, mode, phase):
    t = Task(tmp_path / "project", mode=mode)
    t.design()
    designer = t.people["designer"]
    t.claim("design-reviewer")
    ex = t.review("design-reviewer", [finding(category="design_gap")])
    fid, = ex["findings"]
    peers = t.companions()
    c = dispute_finding(t, ex, designer)
    t.answer(c["interaction_id"], text="驳回", finding_outcomes={fid: "dismissed"})
    t.finish_reviews(ex, *peers)
    t.run("design submit", designer, execution_id=t.begin("designer"), body="同品类数量相加。",
          dispositions={fid: dict(status="dismissed", reason="用户驳回")})
    original, = t.s["pending_interactions"]
    if phase != "design_approval":
        t.answer(original)
    assert t.s["phase"] == phase
    pending = t.s["pending_interactions"]
    revise_answer(t, c["interaction_id"], text="恢复设计问题", finding_outcomes={fid: "upheld"})
    assert t.s["phase"] == "design_revision" and not t.s["current_wave_id"]
    assert all(t.s[key] is None for key in ("approval_id", "approved_design_version", "approved_design_sha256"))
    assert all(db(t)["interactions"][iid]["status"] == "superseded" for iid in pending)
    assert db(t)["findings"][fid]["status"] == "open"
    t.run("design submit", designer, execution_id=t.begin("designer"), body="同品类数量相加。",
          dispositions={fid: dict(status="clarified", reason="按新裁决说明边界")})
    t.answer()
    assert t.s["approval_id"] != original and t.s["phase"] == ("delivery_approval" if mode == "design" else "implementation")


@pytest.mark.parametrize("escalate", [False, True])
def test_T37_source_extra_retires_old_conflict(direct, escalate):
    t = direct
    reviewer = t.claim("bug-reviewer")
    ex = t.review("bug-reviewer", [finding()])
    t.companions()
    c = dispute_finding(t, ex, t.people["operator"], escalate)
    (t.root / "stock.py").write_text("stock = 0\n")
    confirm(t, "review extra", reviewer, roles=["bug-reviewer"], reason="复核改后的源码")
    assert db(t)["conflicts"][c["conflict_id"]]["status"] == "superseded"
    if escalate:
        assert db(t)["interactions"][c["interaction_id"]]["status"] == "superseded"
    t.finish_reviews(t.review("bug-reviewer"))
    assert t.s["current_wave_id"] != ex["wave_id"] and t.s["phase"] == "report"
    t.report([])
    t.answer()


def test_T37_source_extra_preserves_pending_verification(task):
    t = task
    t.implement()
    ids = report_with(t, [finding()])
    fid, = ids
    t.answer(finding_ids=ids)
    t.fix(ids)
    a = t.review("design-auditor")
    b = t.review("bug-reviewer")
    t.companions()
    p = a["participant_id"]
    mid = t.run("message append", p, type="disagreement", body="对复核结果有异议")["message_id"]
    c = t.run("conflict open", p, parties=[p, b["participant_id"]], source_ids=ids,
              message_ids=[mid], subject="是否已修复")
    (t.root / "stock.py").write_text("stock = 0\n")
    confirm(t, "review extra", p, roles=["bug-reviewer"], reason="基于新快照重新复核")
    assert db(t)["conflicts"][c["conflict_id"]]["status"] == "superseded"
    assert db(t)["findings"][fid]["status"] == "fixed_pending_verification"
    t.wave(fixes=[dict(finding_id=fid, outcome="resolved", evidence="新快照样例通过")])
    t.report(ids)
    assert db(t)["findings"][fid]["status"] == "closed_verified"


def test_T37_source_extra_invalidates_unstarted_fix(task):
    t = task
    t.implement()
    ids = report_with(t, [finding()])
    t.answer(finding_ids=ids)
    (t.root / "stock.py").write_text("stock = 0\n")
    confirm(t, "review extra", t.people["reporter"], roles=["bug-reviewer"], reason="核对外部改动")
    assert t.s["phase"] == "code_review" and t.s["fix_authorization"] is None
    assert db(t)["findings"][ids[0]]["status"] == "stale"
    t.wave()
    t.report([])
    assert t.s["fix_rounds_started"] == 0


@pytest.mark.parametrize(("role", "scope"), [
    ("designer", "task"), ("implementer", "participant"), ("fixer", "task"), ("reporter", "participant")])
def test_T44_exclusive_resume_preserves_execution_question(task, role, scope):
    t = task
    if role == "implementer":
        t.design_gate()
        t.answer()
    elif role in ("fixer", "reporter"):
        t.implement()
        if role == "fixer":
            ids = report_with(t, [finding()])
            t.answer(finding_ids=ids)
        else:
            t.wave()
    p = t.claim_fixer() if role == "fixer" else t.claim(role)
    eid = t.begin(role)
    q = t.run("interaction create", p, scope="execution", ids=[eid], question="边界值是多少？")
    confirm(t, "pause", p, scope=scope, reason="暂停")
    t.run("stop ack", p, execution_id=eid, reason="工作已停", writes_stopped=True)
    t.run("resume", p, scope=scope, user_evidence="恢复")
    assert t.run("next", p)["kind"] == "waiting"
    with pytest.raises(Error, match="阻塞"):
        t.begin(role)
    assert t.s["write_owner_execution_id"] is None
    t.answer(q["interaction_id"], text="边界为零")
    new = t.begin(role)
    assert new != eid and db(t)["interactions"][q["interaction_id"]]["scope"]["ids"] == [eid, new]
    if role in ("implementer", "fixer"):
        assert t.s["write_owner_execution_id"] == new


@pytest.mark.parametrize("changed", ["none", "finding", "report", "source"])
def test_T19_rejected_fix_scope_binds_current_report(task, changed):
    t = task
    t.implement()
    ids = report_with(t, [finding()])
    reporter = t.people["reporter"]
    iid, = t.s["pending_interactions"]
    wid, rid = t.s["current_wave_id"], t.s["report_id"]
    t.answer(iid, option="reject")
    if changed == "none":
        eid = t.begin("reporter")
        revise_answer(t, iid, finding_ids=ids)
        assert t.s["phase"] == "fix" and t.s["report_id"] == rid
        assert t.s["fix_authorization"]["finding_ids"] == ids
        assert db(t)["executions"][eid]["status"] == "stale"
    else:
        revision = request_revision(t, iid, finding_ids=ids)
        if changed == "finding":
            confirm(t, "finding update", reporter, finding_id=ids[0], status="deferred_by_user", reason="接受风险")
        elif changed == "report":
            t.report(ids)
        else:
            (t.root / "stock.py").write_text("stock = 0\n")
        with pytest.raises(Error) as error:
            t.answer(revision)
        assert error.value.code == "INPUT_CHANGED" and t.s["fix_authorization"] is None
    assert t.s["current_wave_id"] == wid and db(t)["waves"][wid]["status"] == "settled"
