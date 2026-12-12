"""使用真实本机端口和固定协作输入验证只读看板。"""
import errno
import json
import os
import select
import signal
import socket
import subprocess
import sys
import tempfile
from contextlib import closing, contextmanager
from http.client import HTTPConnection
from pathlib import Path

import pytest

from tea_flow import dashboard, web
from tea_flow.cli import main, parser
from tea_flow.model import Error
from tea_flow.service import execute
from tests.integration.test_parallel_implementation import finalize
from tests.support import finding


@contextmanager
def occupied_pair():
    # 由操作系统挑选起始端口，避免占用开发者的 3000 或其他在用服务。
    for _ in range(20):
        with socket.socket() as first, socket.socket() as second, socket.socket() as probe:
            first.bind(("127.0.0.1", 0))
            port = first.getsockname()[1]
            if port > 65533:
                continue
            try:
                second.bind(("127.0.0.1", port + 1))
                probe.bind(("127.0.0.1", port + 2))
            except OSError:
                continue
            probe.close()
            first.listen()
            second.listen()
            yield port
            return
    pytest.fail("未找到三个连续的本机端口")


def request(port, path, method="GET", **headers):
    with closing(HTTPConnection("127.0.0.1", port, timeout=5)) as conn:
        conn.request(method, path, headers=headers)
        response = conn.getresponse()
        return response.status, response.headers, response.read()


def test_web_cli_and_http(tmp_path):
    assert parser().parse_args(["web"]).port == 3000
    root = tmp_path / "演示项目"
    root.mkdir()
    env = dict(os.environ, PYTHONPATH=str(Path(__file__).resolve().parents[2] / "src"))
    with occupied_pair() as start:
        cmd = [sys.executable, "-m", "tea_flow", "--project", str(root), "--json", "web", "--port", str(start)]
        proc = subprocess.Popen(cmd, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        try:
            assert select.select([proc.stdout], [], [], 10)[0]
            port = start + 2
            assert json.loads(proc.stdout.readline())["result"]["url"] == f"http://127.0.0.1:{port}/"
            for path in web.ASSETS:
                status, headers, body = request(port, path)
                assert status == 200 and body
                assert "default-src 'self'" in headers["Content-Security-Policy"]
            assert json.loads(request(port, "/api/tasks")[2]) == dict(project=root.name, tasks=[], errors=[])
            assert not (root / ".tea-flow").exists()
            task = execute(root, None, None, "open", dict(title="临时任务", requirements="演示正文"))["task_id"]
            assert json.loads(request(port, "/api/tasks")[2])["tasks"][0]["task_id"] == task
            code, headers, body = request(port, "/api/tasks/" + task)
            assert code == 200 and json.loads(body)["documents"][0]["body"] == "演示正文"
            assert headers["Cache-Control"] == "no-store" and "Access-Control-Allow-Origin" not in headers
            for path in ("/api/tasks/missing", "/.tea-flow/" + task + "/events.jsonl", "/api/tasks/../x",
                         "/api/tasks/%2e%2e%2f", "/app.js/../../cli.py"):
                assert request(port, path)[0] == 404
            assert request(port, "/", Host="outside.example")[0] == 403
            assert request(port, "/api/tasks", method="POST")[0] == 501
        finally:
            proc.send_signal(signal.SIGINT)
            proc.communicate(timeout=5)
        assert proc.returncode == 0


def test_web_demo_is_isolated_and_removes_temporary_project(task, monkeypatch, capsys):
    monkeypatch.chdir(task.root)
    existing = set((task.root / ".tea-flow").iterdir())
    projects = []

    def inspect(root, port, as_json):
        projects.append(root)
        assert root.name == "tea-flow（演示）" and port == 3123 and as_json
        overview = dashboard.overview(root)
        assert not overview["errors"] and task.task not in str(overview)
        assert {t["mode"] for t in overview["tasks"]} == {"full", "design", "implement", "review", "bug-review"}
        details = [dashboard.snapshot(root, t["task_id"], detail=True) for t in overview["tasks"]]
        assert all(p["session_id"].startswith("demo-") for t in details for p in t["people"])
        assert any(t["phase"] == "design_approval" and t["claim_preview"]["by_phase"]["implementation"]
                   for t in details)
        assert any(t["missing_role"] == "implementer" for t in details)
        assert any(t["phase_entries"].get("code_review") == 2 and t["fix_rounds_completed"] for t in details)
        assert any(t["lifecycle"] == "completed" for t in details)
        return 0

    monkeypatch.setattr(web, "serve", inspect)
    assert main(["--json", "web", "--demo", "--port", "3123"]) == 0
    assert len(projects) == 1 and not projects[0].exists()
    assert main(["--project", str(task.root), "web", "--demo"]) == 2
    assert "--project" in capsys.readouterr().err
    # 模拟把 TMPDIR 设在业务 Git 仓库中，不能把演示数据写回该仓库。
    monkeypatch.setattr(tempfile, "tempdir", str(task.root))
    assert main(["web", "--demo"]) == 2
    assert "TMPDIR" in capsys.readouterr().err
    assert len(projects) == 1 and set((task.root / ".tea-flow").iterdir()) == existing


def test_offline_demo_contains_current_assets_and_isolated_tasks():
    demo = Path(__file__).resolve().parents[2] / "demo" / "index.html"
    html = demo.read_text(encoding="utf8")
    assert '<body data-offline>' in html and '<script src=' not in html and '<link rel="stylesheet"' not in html
    for name, mime in web.ASSETS.values():
        if mime in ("text/css", "text/javascript"):
            assert (web.STATIC / name).read_text(encoding="utf8") in html, f"请重新导出离线演示，缺少最新的 {name}"
    snapshots, _ = json.JSONDecoder().raw_decode(html.split("const views = ", 1)[1])
    summary = snapshots.pop("/api/tasks")
    assert summary["project"] == "tea-flow（演示）" and not summary["errors"]
    assert set(snapshots) == {"/api/tasks/" + t["task_id"] for t in summary["tasks"]}
    for task in snapshots.values():
        assert all(p["session_id"].startswith("demo-") for p in task["people"])
        if task["collecting"]:
            assert not task["findings"]
            assert not any(m["type"] in ("review_result", "report", "discussion", "disagreement") for m in task["activity"])


def test_web_only_retries_address_conflicts(monkeypatch, tmp_path):
    def fail(addr, handler):
        raise OSError(errno.EACCES, "无权监听")

    monkeypatch.setattr(web, "ThreadingHTTPServer", fail)
    with pytest.raises(OSError) as exc:
        web.bind(tmp_path, 3000)
    assert exc.value.errno == errno.EACCES
    for port in (0, 65536):
        with pytest.raises(Error):
            web.bind(tmp_path, port)


def test_web_read_only_and_isolation(task):
    t = task
    actor = t.claim("designer")
    q = t.run("interaction create", actor, question="库存为零时如何处理？")
    t.answer(q["interaction_id"], text="保留该品类")
    t.run("interaction create", actor, question="库存为负数时如何处理？")
    (t.path / "state.json").write_text("{}")
    (t.path / "requirements/initial.md").write_text("被篡改的公开投影")
    broken = t.root / ".tea-flow" / "broken"
    broken.mkdir()
    (t.root / ".tea-flow" / "linked").symlink_to(t.path)
    files = {p: p.read_bytes() for p in t.path.rglob("*") if p.is_file()}
    summary = dashboard.overview(t.root)
    assert {item["task_id"] for item in summary["errors"]} == {"broken", "linked"}
    [row] = summary["tasks"]
    assert row["lifecycle"] == "active" and len(row["pending"]) == 1
    assert row["pending"][0]["question"] == "库存为负数时如何处理？"
    detail = dashboard.snapshot(t.root, t.task, detail=True)
    assert detail["warnings"] and detail["interactions"][0]["answer"]["text"] == "保留该品类"
    assert detail["documents"][0]["body"] == "按品类汇总库存"
    assert {p: p.read_bytes() for p in t.path.rglob("*") if p.is_file()} == files


def test_web_review_visibility_and_reports(task):
    t = task
    t.implement()
    auditor = t.claim("design-auditor")
    reviewer = t.claim("bug-reviewer")
    t.claim("reporter")
    t.run("message append", auditor, to=[reviewer], body="私信内容")
    t.run("message append", auditor, body="公开进展")
    audit = t.review("design-auditor", [finding(title="初审发现")])
    before = dashboard.snapshot(t.root, t.task, detail=True)
    assert before["collecting"] and not before["findings"]
    assert "初审发现" not in str(before) and "私信内容" not in str(before)
    assert "公开进展" in str(before) and "session_id" not in str(before["activity"])
    assert not dashboard.overview(t.root)["tasks"][0]["reports"]
    bug = t.review("bug-reviewer")
    t.finish_reviews(audit, bug)
    published = t.report(audit["findings"])
    after = dashboard.snapshot(t.root, t.task, detail=True)
    assert not after["collecting"] and after["findings"][0]["title"] == "初审发现"
    assert "私信内容" not in str(after)
    messages = [m for m in after["activity"] if m["type"] == "report"]
    assert messages[0]["report_id"] == published["report_id"]
    assert "汇总独立审查范围" in messages[0]["body"] and "初审发现" in messages[0]["body"]
    assert len(dashboard.overview(t.root)["tasks"][0]["reports"]) == 5
    assert any(m.get("tests") for m in after["activity"])
    assert len(after["batches"]) == 3 and after["phase"] == "fix_approval"


def test_web_tracks_each_execution_and_keeps_private_progress_hidden(task):
    t = task
    designer = t.claim("designer")
    reviewer = t.join("reviewer")
    first = t.begin("designer")
    t.run("execution fail", designer, execution_id=first, reason="缺少验证样例")
    second = t.begin("designer")
    t.run("progress", designer, execution_id=second, body="核对输入范围")
    t.run("message append", designer, execution_id=second, type="progress", to=[reviewer], body="私有进度")
    request = t.run("message append", designer, execution_id=second, type="clarification_request",
                    to=[reviewer], blocking=True, body="私有澄清")

    [summary] = dashboard.overview(t.root)["tasks"]
    entries = summary["people"][0]["executions"]
    assert [(e["execution_id"], e["status"]) for e in entries] == [
        (first, "failed"), (second, "waiting_for_dependency")]
    assert entries[0]["started_at"] and entries[0]["finished_at"] and not entries[1]["finished_at"]
    view = dashboard.snapshot(t.root, t.task, detail=True)
    assert view["active_executions"] == [second]
    failed, waiting = view["people"][0]["executions"]
    assert failed["failure"] == "缺少验证样例" and waiting["dependency_count"] == 1
    assert waiting["claim_id"] == t.claims["designer"]
    [wait] = waiting["waits"]
    assert wait == {"status": "waiting_for_dependency", "start": view["updated_at"]}
    assert "核对输入范围" in str(view) and "私有" not in str(view)
    assert any(m["type"] == "failed" and m["execution_id"] == first for m in view["activity"])

    t.run("message append", reviewer, type="clarification_response", to=[designer],
          reply_to=[request["message_id"]], body="私有答复")
    t.run("execution submit", designer, execution_id=second, body="确认输入范围")
    after = dashboard.snapshot(t.root, t.task, detail=True)
    submitted = after["people"][0]["executions"][1]
    assert submitted["status"] == "completed" and submitted["dependency_count"] == 0
    [finished] = submitted["waits"]
    assert finished["start"] == wait["start"] <= finished["end"] <= submitted["finished_at"]
    assert submitted["document_id"] == after["documents"][1]["id"]
    assert not after["active_executions"] and "私有" not in str(after)
    assert after["phase_entries"]["requirements"] == 1 and after["execution_starts"]["requirements"] == 2
    assert after["visits"][0]["executions"] == [first, second]


def test_web_flow_separates_approval_rejection_and_parallel_work(task):
    t = task
    t.design_gate()
    t.answer(option="reject")
    t.run("design submit", t.people["designer"], execution_id=t.begin("designer"), body="同品类数量相加。",
          implementation_plan=[dict(name="接口", paths=["api"]), dict(name="页面", paths=["web"])])
    t.answer()
    for n in (1, 2):
        t.claim("implementer", f"实施{n}", assignment=n)
        t.begin(f"实施{n}")
    d = dashboard.snapshot(t.root, t.task, detail=True)
    assert d["phase_entries"]["design_approval"] == d["phase_entries"]["design_revision"] == 2
    assert d["phase_entries"]["implementation"] == 1 and d["execution_starts"]["implementation"] == 2
    assert d["phase_entries"]["design_review"] == 1 and d["execution_starts"]["design_review"] == 2
    approvals = [v for v in d["visits"] if v["phase"] == "design_approval"]
    assert [v["number"] for v in approvals] == [1, 2]
    assert [v["interactions"] for v in approvals] == [[q["interaction_id"]] for q in d["interactions"]]
    assert d["visits"][-1]["executions"] == d["active_executions"]


def test_web_flow_review_after_fix(task):
    t = task
    t.implement()
    t.claim("design-auditor")
    t.claim("bug-reviewer")
    t.claim("reporter")
    audit = t.review("design-auditor")
    review = t.review("bug-reviewer", [finding()])
    t.finish_reviews(audit, review)
    ids = review["findings"]
    t.report(ids)
    t.answer(finding_ids=ids)
    t.fix(ids)
    d = dashboard.snapshot(t.root, t.task, detail=True)
    for view in (d, dashboard.overview(t.root)["tasks"][0]):
        [owner] = [p for p in view["people"] if p["session_id"] == "implementer"]
        assert owner["participant_id"] == t.people["fixer"] == t.people["implementer"]
        assert [e["role"] for e in owner["executions"]] == ["implementer", "fixer"]
    assert d["phase_entries"]["code_review"] == 2 and d["execution_starts"]["code_review"] == 2
    assert len(d["visits"][-1]["executions"]) == 2 and d["collecting"]
    assert "空库存的结果" not in str(d)
    assert "逐项修复记录" not in str(d)
    assert all("verifications" not in e for p in d["people"] for e in p["executions"])
    t.wave(fixes=[dict(finding_id=ids[0], evidence="空库存复核通过", outcome="resolved")])
    t.report(ids)
    d = dashboard.snapshot(t.root, t.task, detail=True)
    assert d["phase_entries"]["report"] == 2 and d["execution_starts"]["code_review"] == 4
    assert [v["phase"] for v in d["visits"][-7:]] == [
        "code_review", "report", "fix_approval", "fix", "code_review", "report", "delivery_approval"]
    first, second = [v for v in d["visits"] if v["phase"] == "code_review"]
    assert first["wave_id"] != second["wave_id"] and len(first["batches"]) == len(second["batches"]) == 2
    assert not set(first["executions"]).intersection(second["executions"])
    fix = next(m for m in d["activity"] if m["type"] == "fix_result")
    assert fix["fixes"] == {ids[0]: "逐项修复记录"}
    [verification] = [m for m in d["activity"] if m.get("verifications")]
    assert verification["wave_id"] == second["wave_id"]
    assert verification["verifications"] == [dict(finding_id=ids[0], outcome="resolved", evidence="空库存复核通过")]
    assert all(m["finding_ids"] == ids for m in d["activity"] if m["type"] == "report")


def test_web_flow_returns_to_same_execution_after_extra_review(task):
    t = task
    t.requirements()
    ex = t.begin("designer")
    t.answer(t.run("review extra", t.people["designer"], roles=["bug-reviewer"], reason="先检查当前实现")["interaction_id"])
    t.claim("bug-reviewer")
    t.finish_reviews(t.review("bug-reviewer"))
    t.report()
    d = dashboard.snapshot(t.root, t.task, detail=True)
    assert d["phase_entries"]["design"] == 2 and d["execution_starts"]["design"] == 1
    assert d["visits"][-1]["executions"] == [ex]


def test_web_identity_at_begin_and_at_report_submission(direct):
    t = direct
    p = t.claim("bug-reviewer")
    t.run("identity update", p, identity=dict(agent_name="独立审查", model="模型甲", reasoning_effort="high"))
    ex = t.begin("bug-reviewer", independence="independent", independence_basis="独立输入")
    t.run("identity update", p, identity=dict(model="模型乙", reasoning_effort="medium"))
    t.claim("reporter")
    t.run("review submit", p, execution_id=ex, body="独立审查记录")
    t.run("identity update", p, identity=dict(model="模型丙", reasoning_effort=None))
    d = dashboard.snapshot(t.root, t.task, detail=True)
    assert [v["phase"] for v in d["visits"]] == ["entry", "code_review"]
    for task_view in (d, dashboard.overview(t.root)["tasks"][0]):
        member = next(person for person in task_view["people"] if person["participant_id"] == p)
        assert member["model"] == "模型丙" and member["reasoning_effort"] is None
        started = member["executions"][0]["agent"]
        assert started["agent_name"] == "独立审查" and started["model"] == "模型甲"
        assert started["reasoning_effort"] == "high" and "session_id" not in started
        assert member["session_id"] == "bug-reviewer"
        assert "account_nickname" not in str(task_view) and "session_title" not in str(task_view)
    msg = next(m for m in d["activity"] if m["type"] == "review_result")
    assert msg["model"] == "模型乙" and msg["reasoning_effort"] == "medium"


def test_web_session_id_can_be_registered_after_begin(task):
    t = task
    pid = t.run("join", identity=dict(platform="模拟", agent_name="测试设计者"), new_session_confirmed=True)["participant_id"]
    t.people["designer"] = pid
    t.claim("designer")
    t.begin("designer")
    [person] = dashboard.snapshot(t.root, t.task, detail=True)["people"]
    assert person["session_id"] is None
    sid = '本机会话-"测试"-12345678901234567890'
    t.run("identity update", pid, identity=dict(session_id=sid))
    [updated] = dashboard.snapshot(t.root, t.task, detail=True)["people"]
    assert updated["session_id"] == sid and updated["participant_id"] == pid
    assert updated["executions"] == person["executions"]


def test_web_claim_before_execution_and_single_use_designer(task):
    t = task
    designer = t.claim("designer", scope="once")
    t.claim("design-reviewer", "查漏甲", "once")
    implementer = t.claim("implementer")
    t.claim("reporter")
    before = dashboard.snapshot(t.root, t.task, detail=True)
    slots = before["claim_preview"]["by_phase"]
    assert slots["requirements"] == [t.claims["designer"]]
    assert "design" not in slots and "design_revision" not in slots
    assert slots["design_review"] == [t.claims["查漏甲"]]
    assert slots["implementation"] == [t.claims["implementer"]]
    assert slots["report"] == slots["code_review"] == [t.claims["reporter"]]
    assert not before["execution_starts"] and not before["active_executions"]
    t.run("release", implementer, claim_id=t.claims["implementer"], reason="调整分工")
    t.run("execution submit", designer, execution_id=t.begin("designer"), body="汇总需求")
    after = dashboard.snapshot(t.root, t.task, detail=True)
    assert "implementation" not in after["claim_preview"]["by_phase"]
    assert "design" not in after["claim_preview"]["by_phase"]


def test_web_claims_for_later_batches_do_not_fill_active_slots(task):
    t = task
    t.claim("design-reviewer", "指定批次", "once", target="B-000002")
    t.design()
    t.claim("design-reviewer", "下一批", "once", target="next")
    t.claim("design-reviewer", "当前批", "once")
    d = dashboard.snapshot(t.root, t.task, detail=True)
    assert set(d["claim_preview"]["later"]) == {t.claims["指定批次"], t.claims["下一批"]}
    assert "design_review" not in d["claim_preview"]["by_phase"]
    assert d["batches"][0]["missing"] == 1 and len(d["active_executions"]) == 1
    assert "design_review" not in d["execution_starts"]
    t.finish_reviews(t.review("当前批"))
    t.run("design submit", t.people["designer"], execution_id=t.begin("designer"),
          body="按品类和仓库汇总。", change_type="material", reason="增加仓库维度")
    new = dashboard.snapshot(t.root, t.task, detail=True)
    assert not new["claim_preview"]["later"]
    assert new["batches"][-1]["missing"] == 0 and len(new["active_executions"]) == 2
    assert new["execution_starts"]["design_review"] == 2


def test_web_parallel_block_and_future_review_claims(task):
    t = task
    owner = t.claim("implementer", "接口")
    finalize(t)
    t.claim("implementer", "页面", assignment=2)
    t.claim("design-auditor")
    t.claim("bug-reviewer", scope="once", target="next")
    t.claim("reporter")
    t.run("identity update", owner, identity=dict(agent_name="接口开发", model="模型甲", reasoning_effort="high"))
    first = dashboard.snapshot(t.root, t.task, detail=True)
    writers = [t.claims["接口"], t.claims["页面"]]
    assert first["claim_preview"]["by_phase"]["implementation"] == writers
    [member] = [p for p in first["people"] if any(c["claim_id"] == writers[0] for c in p["claims"])]
    assert member["participant_id"] == owner and member["session_id"] == "接口"
    assert member["platform"] == "same" and member["agent_name"] == "接口开发"
    assert member["model"] == "模型甲" and member["reasoning_effort"] == "high"
    assert not member["executions"]
    assert "implementation" not in first["phase_entries"] and "implementation" not in first["execution_starts"]
    t.answer()
    api, ui = t.begin("接口"), t.begin("页面")
    q = t.run("interaction create", t.people["接口"], scope="execution", ids=[api], question="如何处理尾差？")
    d = dashboard.snapshot(t.root, t.task, detail=True)
    slots = d["claim_preview"]["by_phase"]
    assert "implementation" not in slots
    assert set(slots["code_review"]) == {t.claims[r] for r in ("design-auditor", "bug-reviewer", "reporter")}
    assert slots["report"] == [t.claims["reporter"]]
    assert d["gate"] == "awaiting_user" and d["active_executions"] == [api, ui]
    states = {e["execution_id"]: e["status"] for p in d["people"] for e in p["executions"]}
    assert states[api] == "waiting_for_user" and states[ui] == "running"
    waits = {e["execution_id"]: e["waits"] for p in d["people"] for e in p["executions"]}
    assert waits[api][0]["status"] == "waiting_for_user" and not waits[ui]
    assert "code_review" not in d["phase_entries"] and "code_review" not in d["execution_starts"]
    t.answer(q["interaction_id"], text="按原单分摊。")
    resumed = dashboard.snapshot(t.root, t.task, detail=True)
    assert all(e["status"] == "running" for p in resumed["people"] for e in p["executions"]
               if e["execution_id"] in (api, ui))
    assert resumed["execution_starts"] == d["execution_starts"]
    [answered] = [i for i in resumed["interactions"] if i["interaction_id"] == q["interaction_id"]]
    assert answered["decisions"][0]["answer"]["text"] == "按原单分摊。"
    assert "user_evidence" not in str(answered)


def test_web_waiting_for_implementer_has_no_execution(task):
    t = task
    t.design_gate()
    t.answer()
    t.claim("reporter")
    d = dashboard.snapshot(t.root, t.task, detail=True)
    assert d["phase"] == "implementation" and d["gate"] == "awaiting_claim"
    assert d["missing_role"] == "implementer" and not d["active_executions"]
    assert not d["visits"][-1]["executions"] and "implementation" not in d["execution_starts"]
    assert d["claim_preview"]["by_phase"]["report"] == [t.claims["reporter"]]
    t.claim("implementer")
    claimed = dashboard.snapshot(t.root, t.task, detail=True)
    assert not claimed["missing_role"] and not claimed["active_executions"]
    assert claimed["claim_preview"]["by_phase"]["implementation"] == [t.claims["implementer"]]
    eid = t.begin("implementer")
    started = dashboard.snapshot(t.root, t.task, detail=True)
    assert started["active_executions"] == [eid] and started["execution_starts"]["implementation"] == 1
    assert "implementation" not in started["claim_preview"]["by_phase"]
