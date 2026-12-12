import pytest

from tea_flow.model import Error
from tea_flow.monitor import markdown
from tests.integration.test_storage import parallel
from tests.support import Task, finding


DESIGN = "同品类数量相加。"
PLAN = [dict(name="接口", paths=["api", "tests/api.py"]), dict(name="页面", paths=["web"])]


def finalize(t, plan=PLAN):
    t.design()
    t.claim("design-reviewer")
    t.finish_reviews(t.review("design-reviewer"))
    return t.run("design submit", t.people["designer"], execution_id=t.begin("designer"),
                 body=DESIGN, implementation_plan=plan)


def start_pair(t):
    finalize(t)
    t.answer()
    t.claim("implementer", "A", assignment=1)
    t.claim("implementer", "B", assignment=2)
    return t.begin("A"), t.begin("B")


def result(eid, *paths):
    return dict(execution_id=eid, body="完成分工并验证。", paths=list(paths), writes_stopped=True,
                tests=[dict(command="验证库存", status="passed", evidence="固定业务证据输入")])


def test_final_designer_controls_plan(tmp_path):
    t = Task(tmp_path / "project", scope=["src"], excludes=["src/build/"])
    t.requirements()
    initial = t.people["designer"]
    eid = t.begin("designer")
    with pytest.raises(Error, match="最终设计"):
        t.run("design submit", initial, execution_id=eid, body=DESIGN, implementation_plan=PLAN)
    t.run("design submit", initial, execution_id=eid, body=DESIGN)
    reviewer = t.claim("design-reviewer")
    t.finish_reviews(t.review("design-reviewer"))
    t.run("release", initial, claim_id=t.claims["designer"], reason="交接设计完善")
    designer = t.claim("designer", "定稿者")
    eid = t.begin("定稿者")
    args = dict(execution_id=eid, body=DESIGN)
    with pytest.raises(Error, match="失效"):
        t.run("design submit", reviewer, **args, implementation_plan=PLAN)
    (t.root / "src").mkdir()
    (t.root / "src/alias").symlink_to(t.root / "src/api")
    for path in ("src/api", "src/api/v1", "src", "src/./api/", "src/../src", ".git", "/tmp", "web", "src/build",
                 "src/alias", "src/*", "", None):
        with pytest.raises(Error):
            t.run("design submit", designer, **args, implementation_plan=[
                dict(name="接口", paths=["src/api"]), dict(name="其他", paths=[path])])
    for plan in (None, {}, [], PLAN[:1], [dict(name="接口", paths=[]), PLAN[1]]):
        with pytest.raises(Error):
            t.run("design submit", designer, **args, implementation_plan=plan)
    assert t.s["protocol_version"] == 4
    plan = [dict(name="接口", paths=["src/api"]), dict(name="接口说明", paths=["src/api-doc"])]
    t.run("design submit", designer, **args, implementation_plan=plan)
    approval = t.run("monitor")["pending"][0]
    assert approval["action"]["designer_execution_id"] == eid
    assert approval["action"]["implementation_plan"] == plan
    assert t.s["protocol_version"] == t.load("task.json")["protocol_version"] == 4
    assert t.s["design_version"] == 1
    t.answer(option="reject")
    assert not t.s["implementation"]
    t.run("design submit", designer, execution_id=t.begin("定稿者"), body=DESIGN)
    t.answer()
    t.claim("implementer")
    with pytest.raises(Error):
        t.claim("implementer", "多余会话")
    assert t.begin("implementer") == t.s["write_owner_execution_id"]


def test_distinct_implementers_and_stable_checkpoint(task):
    t = task
    a = t.claim("implementer", "A", "once")
    final = finalize(t)
    assert t.s["implementation"]["designer_execution_id"] == final["execution_id"]
    with pytest.raises(Error):
        t.begin("A")
    t.answer()
    assert t.s["gate"] == "awaiting_claim"
    v = t.run("monitor")
    assert v["missing_role"] == "implementer" and v["implementation"]["missing"] == 1
    assert "需要 2 人 · 缺 1 人" in markdown(v)
    with pytest.raises(Error):
        t.run("claim", a, role="implementer", scope="once", assignment=2)
    first = t.begin("A")
    assert t.run("next", a)["executions"][0]["write_paths"] == PLAN[0]["paths"]
    base = t.s["snapshot_id"]
    (t.root / "api").mkdir()
    (t.root / "api/stock.py").write_text("接口")
    t.run("execution submit", a, **result(first, "api/stock.py"))
    assert t.s["phase"] == "implementation" and not t.s["active_batches"] and t.s["snapshot_id"] == base
    assert t.run("next", a)["kind"] == "waiting"
    assert t.load("claims.json")[t.claims["A"]]["status"] == "released"
    with pytest.raises(Error):
        t.claim("implementer", "A", assignment=2)
    with pytest.raises(Error):
        t.run("snapshot capture", a)
    t.answer(t.run("review extra", a, roles=["bug-reviewer"], reason="完成后补审")["interaction_id"])
    assert not t.s["active_batches"]
    b = t.claim("implementer", "B")
    second = t.begin("B")
    assert t.load("executions.json")[second]["base_snapshot_id"] == base
    t.run("execution submit", b, **result(second))
    assert t.s["phase"] == "code_review" and t.s["snapshot_id"] != base
    assert {e["output_snapshot_id"] for e in t.load("executions.json").values()
            if e["role"] == "implementer"} == {t.s["snapshot_id"]}
    assert len(t.s["active_batches"]) == 2
    t.wave()
    t.report()
    t.answer()
    assert t.s["lifecycle"] == "completed"


def test_concurrent_begin_and_submit(task):
    t = task
    plan = PLAN + [dict(name="文档", paths=["docs"])]
    finalize(t, plan)
    t.answer()
    people = [t.join(name) for name in "ABCD"]
    claims = parallel(t, [(p, "claim", dict(role="implementer", scope="persistent")) for p in people])
    assert claims.count("CLAIM_CONFLICT") == 1
    chosen = [c for c in claims if isinstance(c, dict)]
    assert {c["assignment"] for c in chosen} == {1, 2, 3}
    begun = parallel(t, [(c["participant_id"], "begin", dict(claim_id=c["claim_id"])) for c in chosen])
    assert all(isinstance(ex, dict) for ex in begun), begun
    assert {ex["base_snapshot_id"] for ex in begun} == {t.s["snapshot_id"]}
    assert set(t.s["implementation"]["writers"].values()) == {ex["execution_id"] for ex in begun}
    commands = []
    for ex in begun:
        path = ex["write_paths"][0] + "/stock"
        (t.root / path).parent.mkdir()
        (t.root / path).write_text("库存")
        commands.append((ex["participant_id"], "execution submit", result(ex["execution_id"], path)))
    submitted = parallel(t, commands)
    assert all(isinstance(ex, dict) and ex["status"] == "completed" for ex in submitted), submitted
    assert t.s["phase"] == "code_review" and not t.s["implementation"]["writers"]
    assert len(list((t.path / "snapshots").glob("*.json"))) == 2
    assert {row["path"] for row in t.load(f"snapshots/{t.s['snapshot_id']}.json")["manifest"]} == {
        "api/stock", "web/stock", "docs/stock"}
    assert len(t.s["active_batches"]) == 2
    assert all(t.run("next", c["participant_id"])["kind"] == "waiting" for c in chosen)


def test_part_boundaries_and_drift(task):
    t = task
    first, second = start_pair(t)
    a, b = t.people["A"], t.people["B"]
    (t.root / "api").write_text("接口")
    (t.root / "web").write_text("前端")
    for path in ("web", "api2", "api/../web"):
        with pytest.raises(Error):
            t.run("execution submit", a, **result(first, path))
    with pytest.raises(Error) as error:
        t.run("execution submit", a, **result(first))
    assert error.value.details["paths"] == ["api"]
    t.run("execution submit", a, **result(first, "api"), external_paths=["api"], external_assessment="已核对变更",
          verified_manifest=error.value.details["manifest_sha256"])
    with pytest.raises(Error):
        t.begin("A")
    assert t.run("next", a)["kind"] == "waiting"
    (t.root / "api").write_text("提交后发生外部变化")
    with pytest.raises(Error, match="已完成的分工"):
        t.run("execution submit", b, **result(second, "web"))
    assert t.s["phase"] == "implementation"
    (t.root / "api").write_text("接口")
    (t.root / "other").write_text("人工改动")
    with pytest.raises(Error) as error:
        t.run("execution submit", b, **result(second, "web"))
    assert error.value.details["paths"] == ["other"]
    t.run("execution submit", b, **result(second, "web"), external_paths=["other"], external_assessment="保留人工改动",
          verified_manifest=error.value.details["manifest_sha256"])
    assert t.s["phase"] == "code_review"


def test_takeover_and_change_wait_for_writers(task):
    t = task
    first, second = start_pair(t)
    a, b = t.people["A"], t.people["B"]
    c = t.join("C")
    t.answer(t.run("force-claim", c, claim_id=t.claims["B"], generation=1)["interaction_id"])
    t.claim("implementer", "C")
    assert not t.run("next", c)["ready_executions"]
    with pytest.raises(Error):
        t.begin("C")
    assert t.begin("A") == first
    t.run("stop ack", b, execution_id=second, writes_stopped=True, reason="已停止")
    new = t.begin("C")
    assert t.load("executions.json")[new]["write_paths"] == PLAN[1]["paths"]
    with pytest.raises(Error):
        t.run("execution submit", b, **result(second))
    change = t.run("change request", a, reason="更新需求后重分工")
    assert set(change["affected_executions"]) == {first, new}
    t.run("stop ack", a, execution_id=first, writes_stopped=True, reason="接口已停止")
    assert t.s["gate"] == "awaiting_stop" and t.s["implementation"]["writers"] == {"2": new}
    t.run("stop ack", c, execution_id=new, writes_stopped=True, reason="页面已停止")
    assert t.s["phase"] == "requirements" and not t.s["implementation"]
    t.design_gate()
    t.answer()
    assert not t.run("next", c)["ready_executions"]
    with pytest.raises(Error):
        t.begin("C")
    assert t.begin("A") == t.s["write_owner_execution_id"]


def test_pause_resume_and_skip_do_not_bypass_plan(task):
    t = task
    first, second = start_pair(t)
    a, b = t.people["A"], t.people["B"]
    baseline = t.s["snapshot_id"]
    t.answer(t.run("pause", a, scope="participant", reason="稍后继续")["interaction_id"])
    t.run("stop ack", a, execution_id=first, writes_stopped=True, reason="暂停完成")
    t.run("execution submit", b, **result(second))
    assert not t.s["active_batches"] and not t.run("next", a)["ready_executions"]
    t.run("resume", a, scope="participant")
    resumed = t.begin("A")
    assert resumed != first and t.s["snapshot_id"] == baseline
    t.answer(t.run("skip", a, execution_id=resumed, reason="由新会话接手")["interaction_id"])
    t.run("stop ack", a, execution_id=resumed, writes_stopped=True, reason="已结束")
    t.run("release", a, claim_id=t.claims["A"], reason="释放该分工")
    assert t.s["gate"] == "awaiting_claim" and t.s["phase"] == "implementation"
    c = t.claim("implementer", "C")
    t.run("execution submit", c, **result(t.begin("C")))
    assert t.s["phase"] == "code_review"


def test_recheck_paths_on_grant(task):
    t = task
    finalize(t)
    t.answer()
    t.claim("implementer", "A")
    (t.root / "web").mkdir()
    (t.root / "api").symlink_to(t.root / "web")
    with pytest.raises(Error, match="符号链接"):
        t.begin("A")
    assert not t.s["implementation"]["writers"]


def test_reopen_parallel_and_fix_only_affected_assignment(task):
    t = task
    first, second = start_pair(t)
    a, b = t.people["A"], t.people["B"]
    t.run("execution submit", a, **result(first))
    t.run("execution fail", b, execution_id=second, writes_stopped=True, reason="等待换环境")
    assert not t.s["implementation"]["writers"] and len(t.s["implementation"]["completed"]) == 1
    t.run("execution submit", b, **result(t.begin("B")))
    t.claim("design-auditor")
    t.claim("bug-reviewer")
    audit = t.review("design-auditor")
    bug = t.review("bug-reviewer", [finding(evidence=[{"path": "web/stock.py"}])])
    t.finish_reviews(audit, bug)
    t.report(bug["findings"])
    t.answer(finding_ids=bug["findings"])
    assert t.claim_fixer("B") == b
    fixer = t.begin("fixer")
    assert t.s["repair"]["writers"] == {"2": fixer}
    with pytest.raises(Error):
        t.claim("fixer", "备用")
    t.fix(bug["findings"], paths=["web/stock.py"])
    t.wave(fixes=[dict(finding_id=bug["findings"][0], outcome="resolved", evidence="回归通过")])
    t.report(bug["findings"])
    t.answer()
    t.answer(t.run("reopen", a, reason="继续实施", goal="implement",
                   restore=[t.claims["A"], t.claims["B"]])["interaction_id"])
    assert t.run("monitor")["implementation"]["completed"] == 0
    assert t.begin("A") != first and t.begin("B") != second


def test_parallel_repairs_use_original_paths_and_one_round(task):
    t = task
    first, second = start_pair(t)
    a, b = t.people["A"], t.people["B"]
    t.run("execution submit", a, **result(first))
    t.run("execution submit", b, **result(second))
    t.claim("design-auditor")
    t.claim("bug-reviewer")
    audit = t.review("design-auditor", [finding(evidence=[{"path": "api/stock.py"}])])
    bug = t.review("bug-reviewer", [finding(evidence=[{"path": "web/app.js"}]), finding(evidence=["手工复现"])])
    t.finish_reviews(audit, bug)
    main, = audit["findings"]
    duplicate, web = bug["findings"]
    reporter = t.people["reporter"]
    t.run("finding merge", reporter, primary=main, duplicate=duplicate, reason="同一问题涉及接口和页面")
    with pytest.raises(Error, match="fix_assignments"):
        t.report([main, web])
    report = t.run("report submit", reporter, execution_id=t.begin("reporter"), finding_ids=[main, web],
                   fix_assignments={web: [2]}, body="明确手工复现的问题只涉及页面")
    content = (t.path / report["path"]).read_text()
    assert f"分工 1（{a}）、分工 2（{b}）" in content
    approval, = t.run("monitor")["pending"]
    assert approval["action"]["fix_assignments"] == {main: [1, 2], web: [2]}
    t.answer(finding_ids=[main, web])
    ca, cb = [t.run("claim", who, role="fixer", scope="persistent") for who in (a, b)]
    ea = t.run("begin", a, claim_id=ca["claim_id"])
    eb = t.run("begin", b, claim_id=cb["claim_id"])
    assert ea["finding_ids"] == [main] and eb["finding_ids"] == [main, web]
    assert ea["base_snapshot_id"] == eb["base_snapshot_id"]
    assert t.s["fix_rounds_started"] == 1
    with pytest.raises(Error, match="分工"):
        t.run("execution submit", a, **result(ea["execution_id"], "web/app.js"), fixes={main: "错误跨目录"})
    with pytest.raises(Error, match="已批准范围"):
        t.run("execution submit", a, **result(ea["execution_id"]), fixes={main: "范围过大", web: "额外改动"})
    (t.root / "api").mkdir()
    (t.root / "api/stock.py").write_text("接口修复")
    t.run("execution submit", a, **result(ea["execution_id"], "api/stock.py"), fixes={main: "接口证据"})
    assert t.s["phase"] == "fix" and not t.s["active_batches"] and not t.run("next", a)["ready_executions"]
    (t.root / "web").mkdir()
    (t.root / "web/app.js").write_text("页面修复")
    t.run("execution submit", b, **result(eb["execution_id"], "web/app.js"), fixes={main: "联调证据", web: "页面证据"})
    primary = t.load("review/W-000001/findings.json")[main]
    assert len(primary["fix_execution_ids"]) == 2 and primary["status"] == "fixed_pending_verification"
    assert t.s["phase"] == "code_review" and len(t.s["active_batches"]) == 2
    t.wave(fixes=[dict(finding_id=fid, outcome="resolved", evidence="修复已生效") for fid in (main, web)])
    t.report([main, web])
    assert t.s["fix_rounds_completed"] == 1 and t.s["phase"] == "delivery_approval"
