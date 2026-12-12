"""可选的 Chromium 工作台验收。只使用临时演示项目与固定输入。"""
import os
from contextlib import contextmanager
from pathlib import Path
from threading import Thread

import pytest

from tea_flow.demo import demo_project
from tea_flow.web import bind
from tests.integration.test_review_regressions import report_with
from tests.support import finding

playwright = pytest.importorskip("playwright.sync_api")
expect = playwright.expect
ROOT = Path(__file__).resolve().parents[2]
PARALLEL = "按会话筛选执行记录"
PORTS = "看板端口自动递增"
EARLY = "流程图展示提前认领"


@pytest.fixture(scope="module")
def browser():
    with playwright.sync_playwright() as pw:
        path = os.getenv("CHROMIUM_PATH")
        if not path and not Path(pw.chromium.executable_path).is_file():
            pytest.skip("需要 Chromium 或 CHROMIUM_PATH")
        with pw.chromium.launch(executable_path=path) as instance:
            yield instance


@contextmanager
def project_server(root):
    with bind(root, 3000) as server:
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            yield f"http://127.0.0.1:{server.server_port}/"
        finally:
            server.shutdown()
            thread.join()


@pytest.fixture(scope="module")
def demo():
    with demo_project() as root, project_server(root) as url:
        yield url


@pytest.fixture
def page(browser):
    with browser.new_page(locale="zh-CN", timezone_id="Asia/Shanghai", viewport={"width": 1440, "height": 900}) as page:
        page.set_default_timeout(4000)
        errors = []
        page.on("pageerror", lambda e: errors.append(e.stack))
        page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
        yield page
        assert not errors


@pytest.fixture(scope="module")
def ids(browser, demo):
    with browser.new_page() as page:
        tasks = page.request.get(demo + "api/tasks").json()["tasks"]
        return {t["title"]: t["task_id"] for t in tasks}


def visit(page, url, route=""):
    page.goto(url + "#/" + route)
    expect(page.locator("#sync")).to_contain_text("离线演示" if url.startswith("file:") else "已同步")
    expect(page.locator("#alerts")).to_be_empty()


def tab(page, name):
    page.locator(".view-switch a").filter(has_text=name).click()
    expect(page.locator(".view-switch [aria-current]")).to_contain_text(name)


def project_page(page, name):
    page.locator("#navigation a").filter(has_text=name).click()
    expect(page.locator(".project-title h1")).to_contain_text(name)


def inspector(page, title, text):
    expect(page.locator(".ins-head")).to_contain_text(title)
    expect(page.locator(".ins-content")).to_contain_text(text)
    expect(page.locator(".context-panel")).to_be_visible()


def check_size(page):
    assert not page.evaluate("""() => {
        const boxes = document.querySelectorAll('html,body,.workspace-bar,.stage-area,.ins-content,.work-list,.reader-tools,.reading-area,.dock-head,.console-body,.canvas-bar,.project-body');
        return Array.from(boxes).filter(el => el.scrollWidth > el.clientWidth + 1).map(el => el.className || el.tagName);
    }""")
    if page.locator(".workspace").count():
        assert page.evaluate("document.documentElement.scrollHeight <= innerHeight")


@pytest.mark.parametrize("offline", [False, True], ids=["http", "offline"])
def test_cross_view_routes_and_history(page, demo, ids, offline):
    url = (ROOT / "demo/index.html").as_uri() if offline else demo
    requests = []
    page.on("request", lambda r: requests.append((r.method, r.url)))
    visit(page, url)
    expect(page.locator(".task-menu h1")).to_have_text(PARALLEL)
    project_page(page, "项目总览")
    page.locator("#search").fill("会话筛选")
    page.locator(".task-grid.row").click()
    expect(page.locator(".view-switch [aria-current]")).to_have_text("Graph")
    page.locator(".graph-card.attention").click()
    inspector(page, "执行详情", "执行列表筛选")
    expect(page.locator(".graph-card.picked")).to_contain_text("看板开发")
    page.locator('[data-dock="logs"]').click()
    page.locator("#stream-filter").fill("demo-parallel-ui")
    expect(page.locator(".console-row")).to_have_count(1)
    tab(page, "Timeline")
    expect(page.locator(".time-row[aria-current]")).to_contain_text("看板开发")
    tab(page, "Agent")
    expect(page.locator(".person-row[aria-current]")).to_contain_text("看板开发")
    expect(page.locator("#stream-filter")).to_have_value("demo-parallel-ui")
    tab(page, "Graph")
    page.locator(".graph-card.attention .node-question").click()
    inspector(page, "用户交互", "末几位搜索")
    expect(page.locator(".question-row[aria-current]")).to_contain_text("INT-000002")
    page.locator('.ins-content a[href*="/timeline/execution/"]').click()
    inspector(page, "执行详情", "EXEC-000007")
    page.go_back()
    inspector(page, "用户交互", "INT-000002")
    page.go_forward()
    inspector(page, "执行详情", "EXEC-000007")
    page.reload()
    inspector(page, "执行详情", "EXEC-000007")
    project_page(page, "待确认")
    page.locator(".entry").filter(has_text="末几位搜索").click()
    inspector(page, "用户交互", "INT-000002")
    project_page(page, "执行情况")
    page.locator("#search").fill("demo-ports-core")
    expect(page.locator(".execution-grid.row")).to_have_count(2)
    page.locator(".execution-grid.row").filter(has_text="修复者").click()
    inspector(page, "执行详情", "问题修复")
    assert "/task/" + ids[PORTS] + "/timeline/execution/" in page.url
    tab(page, "Agent")
    inspector(page, "Agent 详情", "demo-ports-core")
    expect(page.locator('.ins-content a[href*="/agents/claim/"]')).to_have_count(2)
    expect(page.locator('.ins-content a[href*="/timeline/execution/"]')).to_have_count(2)
    page.locator('.ins-content a[href*="/agents/claim/"]').filter(has_text="实施者").click()
    inspector(page, "认领详情", "EXEC-000006")
    expect(page.locator(".ins-content")).not_to_contain_text("EXEC-000010")
    page.locator(".task-menu summary").click()
    page.locator("#task-filter").fill("命令行")
    page.locator(".choices a:visible").click()
    expect(page.locator(".task-menu h1")).to_have_text("命令行帮助示例")
    expect(page.locator(".ins-content")).not_to_contain_text("demo-ports-core")
    expect(page.locator("#stream-filter")).to_have_value("")
    project_page(page, "报告中心")
    page.locator("#search").fill("R-000002")
    page.locator(".entry").click()
    expect(page.locator(".prose")).to_contain_text("端口选择复审")
    page.locator("#raw").click()
    expect(page.locator("#source")).to_contain_text("**首轮")
    page.get_by_label("专注阅读", exact=True).first.click()
    expect(page.locator(".console")).not_to_be_visible()
    expect(page.locator("#source")).to_be_visible()
    page.keyboard.press("Escape")
    expect(page.locator(".console")).to_be_visible()
    check_size(page)
    assert all(method == "GET" for method, _ in requests)
    if offline:
        assert all(path.startswith("file:") for _, path in requests)
        expect(page.locator("#refresh")).to_be_hidden()


def test_graph_semantics_and_legacy_links(page, demo, ids):
    visit(page, demo, f"task/{ids[EARLY]}/flow/implementation")
    inspector(page, "阶段记录", "进入次数")
    expect(page.locator(".ins-content")).to_contain_text("认领与身份关联")
    expect(page.locator(".graph-card.reserved")).to_have_count(6)
    page.locator(".claims-menu summary").click()
    expect(page.locator(".claim-card")).to_have_count(5)
    page.locator(".claim-card").filter(has_text="报告人").click()
    inspector(page, "认领详情", "demo-claims-reporter")
    expect(page.locator(".graph-card.same-person")).to_have_count(2)
    expect(page.locator(".graph-card.picked")).to_have_count(1)
    page.locator(".canvas-bar a").filter(has_text="当前阶段").click()
    page.locator(".canvas-bar a").filter(has_text="全流程").click()
    page.locator(".canvas-bar a").filter(has_text="按次展开").click()
    expect(page.locator(".graph-card.reserved")).to_have_count(0)
    expect(page.locator(".layer-label").last).to_contain_text("设计审批")
    for title, tab_name, selector, text in [
        ("报告原文复制", "flow", ".ins-content", "无人认领"),
        ("任务锁释放检查", "graph", ".graph-card.blocked", "等待澄清"),
        ("独立审查可见范围", "findings", ".work-list", "暂不可见"),
        ("审查报告目录", "flow", ".graph-surface", "联合讨论中"),
        (PORTS, "flow/trace", ".topology", "第 2 次"),
        ("命令行帮助示例", "flow/trace", ".topology", "重试"),
        ("会话恢复指南", "overview", ".ins-content", "已交付"),
        (PARALLEL, "executions/EXEC-000007", ".run-row[aria-current]", "看板开发"),
        (PORTS, "activity/MSG-000011", ".ins-content", "确认一项 P2 缺陷"),
        (PORTS, "reports/MSG-000019", ".prose", "端口选择复审"),
        (EARLY, "docs/versions-1", ".reader-tools", "设计文档 v1"),
        (PORTS, "questions/INT-000002", ".ins-content", "批准"),
    ]:
        visit(page, demo, f"task/{ids[title]}/{tab_name}")
        expect(page.locator(selector)).to_contain_text(text)
        expect(page.locator(".view-switch a")).to_have_count(6)
        check_size(page)
    visit(page, demo, "task/" + ids["任务锁释放检查"] + "/graph")
    page.locator(".graph-card.blocked .node-main").click()
    inspector(page, "执行详情", "等待 1 条定向澄清回复")
    expect(page.locator("body")).not_to_contain_text("请确认是否需要覆盖等待锁期间")
    page.locator(".graph-card.blocked .node-agent").click()
    inspector(page, "Agent 详情", "demo-dependency-bug-reviewer")
    visit(page, demo, "task/" + ids["会话恢复指南"] + "/flow")
    expect(page.locator(".topology")).not_to_contain_text("开发实施")
    expect(page.locator(".topology")).not_to_contain_text("代码审查")


def test_findings_repairs_and_evidence(page, demo, ids):
    visit(page, demo, f"task/{ids[PORTS]}/findings")
    page.locator("#severity").select_option("P2")
    page.locator("#finding-status").select_option("closed_verified")
    page.locator(".finding-row.item-row").click()
    inspector(page, "审查发现", "端口上限被占用时越界")
    page.get_by_label("展开到中央工作区").click()
    expect(page.locator(".record-body")).to_contain_text("65535 被占用后直接返回端口耗尽提示")
    page.locator(".record-body .object-link").filter(has_text="修复结果").click()
    expect(page.locator(".prose")).to_contain_text("限制候选端口范围")
    expect(page.locator(".paper")).to_contain_text("端口上限回归用例")
    page.locator(".ins-content .object-link").filter(has_text="复核证据").click()
    expect(page.locator(".paper")).to_contain_text("65535 被占用后直接返回端口耗尽提示")
    page.locator(".paper .object-link").filter(has_text="来源").click()
    expect(page.locator(".prose")).to_contain_text("上限场景复核通过")
    tab(page, "Findings")
    expect(page.locator("#severity")).to_have_value("P2")
    expect(page.locator(".finding-row[aria-current]")).to_contain_text("F-000001")
    page.get_by_label("展开到中央工作区").click()
    expect(page.locator(".record-body")).to_be_visible()
    page.keyboard.press("Escape")
    page.get_by_label("展开到中央工作区").click()
    expect(page.locator(".record-body")).to_be_visible()


def install_snapshot(page, url, tid):
    endpoint = url + "api/tasks/" + tid
    data = page.request.get(endpoint).json()
    page.clock.install()
    page.route(endpoint, lambda route: route.fulfill(json=data))

    def poll():
        data["revision"] += 1
        with page.expect_response(endpoint):
            page.clock.fast_forward(10_100)
        expect(page.locator("#refresh")).not_to_have_class("icon busy")
        expect(page.locator("#alerts")).to_be_empty()

    return data, poll


def test_live_refresh_filters_canvas_and_panels(page, demo, ids):
    tid = ids[PARALLEL]
    data, poll = install_snapshot(page, demo, tid)
    visit(page, demo, f"task/{tid}/graph")
    page.locator(".graph-card.attention").click()
    shell = page.locator(".workspace").element_handle()
    page.locator('[data-scale="in"]').click(click_count=4)
    viewport = page.locator(".canvas-scroll")
    bounds = viewport.bounding_box()
    x, y = bounds["x"] + bounds["width"] - 15, bounds["y"] + 12
    page.mouse.move(x, y)
    page.mouse.down()
    page.mouse.move(x - 230, y - 80, steps=10)
    page.mouse.up()

    def camera():
        return viewport.evaluate("el=>[el.scrollLeft,el.scrollTop,el.querySelector('svg').width.baseVal.value]")

    before = camera()
    assert before[0] > 0
    page.locator("#stream-filter").fill("进度")
    page.locator("#stream-filter").evaluate("el=>el.setSelectionRange(1,1)")
    data["activity"].insert(0, dict(data["activity"][1], message_id="MSG-TEST", body="公开进度更新"))
    poll()
    expect(page.locator(".console-body")).to_contain_text("公开进度更新")
    assert shell.evaluate("el=>el.isConnected")
    expect(page.locator("#stream-filter")).to_be_focused()
    assert page.locator("#stream-filter").evaluate("el=>el.selectionStart") == 1
    inspector(page, "执行详情", "EXEC-000007")
    assert camera() == before
    tab(page, "Timeline")
    page.locator("#execution-filter").fill("demo-parallel")
    page.locator("#execution-status").select_option("waiting")
    expect(page.locator(".time-row.item-row")).to_have_count(1)
    page.locator("#execution-filter").focus()
    data["activity"][0]["body"] = "补充进度"
    poll()
    expect(page.locator("#execution-filter")).to_be_focused()
    expect(page.locator("#execution-status")).to_have_value("waiting")
    tab(page, "Graph")
    assert camera() == before
    width = page.locator(".context-panel").bounding_box()["width"]
    height = page.locator(".console").bounding_box()["height"]
    page.get_by_role("separator", name="检查器宽度").press("ArrowLeft")
    handle = page.get_by_role("separator", name="活动面板高度").bounding_box()
    page.mouse.move(handle["x"] + 40, handle["y"] + 4)
    page.mouse.down()
    page.mouse.move(handle["x"] + 40, handle["y"] - 50, steps=5)
    page.mouse.up()
    assert page.locator(".context-panel").bounding_box()["width"] > width
    assert page.locator(".console").bounding_box()["height"] > height
    page.get_by_label("收起活动面板").click()
    page.get_by_label("关闭检查器").click()
    tab(page, "Timeline")
    expect(page.locator(".context-panel")).to_be_hidden()
    expect(page.locator(".console-body")).to_be_hidden()
    expect(page.locator("#execution-filter")).to_have_value("demo-parallel")
    page.get_by_label("切换检查器").click()
    page.get_by_label("展开活动面板").click()
    expect(page.locator("#stream-filter")).to_have_value("进度")
    assert page.locator(".console").bounding_box()["height"] > height
    check_size(page)


def test_reader_preserves_position_and_drops_hidden_records(page, demo, ids):
    tid = ids[PORTS]
    data, poll = install_snapshot(page, demo, tid)
    report = next(m for m in data["activity"] if m["type"] == "report")
    report["body"] += "\n\n" + "## 固定长文\n\n<script>throw Error('禁止执行')</script>\n" * 70
    visit(page, demo, f"task/{tid}/artifacts/artifact/{report['message_id']}")
    expect(page.locator(".prose")).to_contain_text("<script>")
    expect(page.locator(".prose script")).to_have_count(0)
    reader = page.locator(".reading-area")
    reader.evaluate("el=>el.scrollTop=365")
    page.locator("#raw").click()
    reader.evaluate("el=>el.scrollTop=580")
    source = page.locator("#source").element_handle()
    page.locator("#file-filter").fill("端口")
    data["activity"].insert(0, dict(type="notification", message_id="MSG-TEST", body="模拟新增协作事件",
                                    timestamp=data["updated_at"]))
    poll()
    expect(page.locator(".console-body")).to_contain_text("模拟新增协作事件")
    assert source.evaluate("el=>el.isConnected")
    expect(page.locator("#file-filter")).to_be_focused()
    assert reader.evaluate("el=>el.scrollTop") == 580
    tab(page, "Graph")
    tab(page, "Artifacts")
    expect(page.locator("#source")).to_be_visible()
    assert reader.evaluate("el=>el.scrollTop") == 580
    page.locator("#raw").click()
    assert reader.evaluate("el=>el.scrollTop") == 365
    # 模拟重新收集独立审查后的公开快照。旧文档和相关发现应从 DOM 与选中状态一起消失。
    data["activity"] = [m for m in data["activity"] if m["type"] not in ("report", "review_result", "discussion", "disagreement")]
    data["collecting"] = True
    data["findings"] = []
    poll()
    expect(page.locator(".reading-area")).to_contain_text("暂不可见")
    expect(page.locator("body")).not_to_contain_text("固定长文")
    assert report["message_id"] not in page.url
    tab(page, "Findings")
    expect(page.locator(".work-list")).to_contain_text("暂无公开审查发现")
    assert "65535 被占用后直接返回" not in page.content()


def test_events_history_search_and_theme(page, demo, ids):
    tid = ids[PARALLEL]
    visit(page, demo, f"task/{tid}/graph")
    page.locator("#event-kind").select_option("progress")
    page.locator("#stream-filter").fill("demo-parallel-ui")
    expect(page.locator(".console-row")).to_have_count(1)
    page.locator(".console-row .row-main").click()
    inspector(page, "协作事件", "完整 ID 已支持精确匹配")
    page.locator(".console-row .jump").click()
    inspector(page, "执行详情", "EXEC-000007")
    page.locator("#event-kind").select_option("question")
    page.locator(".console-row .row-main").click()
    inspector(page, "用户交互", "末几位搜索")
    page.locator("#theme").click()
    expect(page.locator("html")).not_to_have_class("dark")
    page.reload()
    inspector(page, "用户交互", "末几位搜索")
    expect(page.locator("html")).not_to_have_class("dark")
    expect(page.locator("#stream-filter")).to_have_value("demo-parallel-ui")
    expect(page.locator("#event-kind")).to_have_value("question")


@pytest.mark.parametrize("width,height", [(390, 844), (320, 568), (667, 375), (1024, 768)])
def test_responsive_controls(page, demo, ids, width, height):
    page.set_viewport_size({"width": width, "height": height})
    visit(page, demo, f"task/{ids[PARALLEL]}/graph")
    if height < 500:
        expect(page.locator(".console-body")).to_be_hidden()
        assert page.locator(".canvas-scroll").bounding_box()["height"] >= 140
        page.get_by_label("展开活动面板").click()
        expect(page.locator(".console-body")).to_be_visible()
        page.get_by_label("收起活动面板").click()
    page.locator(".graph-card.attention .node-main").click()
    inspector(page, "执行详情", "看板开发")
    check_size(page)
    page.get_by_label("关闭检查器").click()
    page.get_by_label("放大", exact=True).click()
    page.get_by_label("适应画布").click()
    page.get_by_label("定位当前阶段").click()
    for view in ["Timeline", "Agent", "Questions", "Findings", "Artifacts"]:
        tab(page, view)
        check_size(page)
    page.locator(".task-menu summary").click()
    page.locator(".choices a").filter(has_text=PORTS).click()
    expect(page.locator(".task-menu h1")).to_have_text(PORTS)
    if page.locator("#file-toggle").is_visible():
        page.locator("#file-toggle").click()
    page.locator(".files a").filter(has_text="设计文档 v1").click()
    expect(page.locator(".reader-tools")).to_contain_text("设计文档 v1")
    check_size(page)
    page.locator('.reader-tools [aria-label="专注阅读"]').click()
    assert page.locator(".reading-area").evaluate("el => innerHeight - el.getBoundingClientRect().bottom") <= 28
    page.get_by_label("退出专注阅读").click()
    for view in ["项目总览", "执行情况", "待确认", "报告中心"]:
        project_page(page, view)
        check_size(page)


def test_repeated_repairs_and_collection_boundary(page, task):
    t = task
    t.implement()
    [fid] = report_with(t, [finding()])
    t.answer(finding_ids=[fid])
    t.fix([fid])
    t.wave(fixes=[dict(finding_id=fid, outcome="unresolved", evidence="首轮仍有空值")])
    t.report([fid])
    with project_server(t.root) as url:
        visit(page, url, f"task/{t.task}/graph")
        page.locator('.graph-card[data-phase="code_review"] .node-main').first.click()
        inspector(page, "阶段记录", "下一次待进入")
        expect(page.locator(".ins-content")).not_to_contain_text("B-000002")
        page.locator(".visit-picker a").first.click()
        inspector(page, "阶段记录", "历史阶段")
        expect(page.locator(".ins-content")).to_contain_text("B-000002")
        visit(page, url, f"task/{t.task}/findings/finding/{fid}")
        inspector(page, "审查发现", "首轮仍有空值")
        t.fix([fid])
        page.locator("#refresh").click()
        expect(page.locator(".work-list")).to_contain_text("暂不可见")
        expect(page.locator("body")).not_to_contain_text("首轮仍有空值")
        expect(page.locator("body")).not_to_contain_text("空库存的结果")
        assert fid not in page.url
        t.wave(fixes=[dict(finding_id=fid, outcome="resolved", evidence="第二轮返回零")])
        t.report([fid])
        page.locator("#refresh").click()
        page.locator(".finding-row.item-row").click()
        inspector(page, "审查发现", "第二轮返回零")
        expect(page.locator(".ins-content")).to_contain_text("首轮仍有空值")
        expect(page.locator(".ins-content .object-link").filter(has_text="修复结果")).to_have_count(2)
        tab(page, "Graph")
        page.locator(".canvas-bar a").filter(has_text="全流程").click()
        expect(page.locator(".topology")).to_contain_text("续修")
        page.locator(".canvas-bar a").filter(has_text="按次展开").click()
        expect(page.locator('.graph-card[data-phase="fix"]')).to_have_count(2)
        expect(page.locator(".layer-label").filter(has_text="代码审查")).to_have_count(3)
        page.locator('.graph-card[data-phase="fix"] .node-main').last.click()
        inspector(page, "执行详情", "第 2 轮")
        page.locator(".fields .object-link").filter(has_text="问题修复").click()
        page.locator(".visit-picker a").first.click()
        expect(page.locator(".visit-picker [aria-current]")).to_have_text("第 1 次")


def test_question_merges_and_pending_execution(page, task):
    t = task
    actor = t.claim("designer")
    ex = t.begin("designer")
    primary, other, cancelled = [
        t.run("interaction create", actor, question=q, scope="execution", ids=[ex])["interaction_id"]
        for q in ["按仓库拆分吗？", "是否拆分仓库？", "独立列出失效商品吗？"]
    ]
    t.run("interaction dedupe", actor, primary=primary, duplicate=other, reason="重复确认")
    t.answer(other, text="按仓库拆分")
    t.run("interaction cancel", actor, interaction_id=cancelled, source="explicit_user_response", user_evidence="撤销")
    with project_server(t.root) as url:
        visit(page, url, f"task/{t.task}/questions/{other}")
        inspector(page, "用户交互", "已合并")
        expect(page.locator(".list-tools")).to_contain_text("已答 1 轮")
        page.locator(".ins-content a").filter(has_text=primary).click()
        inspector(page, "用户交互", "按仓库拆分")
        page.locator("#question-status").select_option("cancelled")
        page.locator(".question-row").click()
        inspector(page, "用户交互", "已取消")
        t.run("execution submit", actor, execution_id=ex, body="按仓库归类")
        t.run("design submit", actor, execution_id=t.begin("designer"), body="核对库存")
        t.claim("design-reviewer", "预留", "once")
        project_page(page, "执行情况")
        page.locator("#search").fill("预留")
        page.locator(".execution-grid.row").click()
        inspector(page, "执行详情", "尚未开始")
        expect(page.locator(".run-row[aria-current]")).to_contain_text("待开始")
        expect(page.locator(".ins-content")).not_to_contain_text("执行跨度")


def test_copy_and_manual_selection(page, demo, ids):
    page.context.grant_permissions(["clipboard-read", "clipboard-write"], origin=demo)
    visit(page, demo, f"task/{ids[PORTS]}/artifacts/artifact/MSG-000019")
    expected = page.locator("#source").text_content()
    page.locator("#copy-source").click()
    expect(page.locator("#feedback")).to_have_text("已复制")
    assert page.evaluate("navigator.clipboard.readText()") == expected
    page.evaluate("Object.defineProperty(navigator, 'clipboard', {value: undefined})")
    page.locator("#copy-source").click()
    expect(page.locator("#source")).to_be_visible()
    assert page.evaluate("window.getSelection().toString()") == expected


def test_touch_pan_zoom_and_drawer(browser, demo, ids):
    with browser.new_page(viewport={"width": 390, "height": 844}, has_touch=True, is_mobile=True) as page:
        page.set_default_timeout(4000)
        visit(page, demo, f"task/{ids[PARALLEL]}/graph")
        chart = page.locator(".canvas-scroll")
        client = page.context.new_cdp_session(page)
        box = chart.bounding_box()

        def touch(action, *xs):
            client.send("Input.dispatchTouchEvent", {
                "type": "touch" + action,
                "touchPoints": [dict(x=x, y=box["y"] + 40, id=i) for i, x in enumerate(xs)],
            })

        left = chart.evaluate("el=>el.scrollLeft")
        touch("Start", 260)
        touch("Move", 160)
        touch("End")
        assert chart.evaluate("el=>el.scrollLeft") > left
        ratio = page.locator('[data-scale="reset"]').text_content()
        touch("Start", 150, 240)
        touch("Move", 90, 290)
        touch("End")
        expect(page.locator('[data-scale="reset"]')).not_to_have_text(ratio)
        page.get_by_label("定位当前阶段").tap()
        page.locator(".graph-card.attention .node-main").tap()
        inspector(page, "执行详情", "看板开发")
        page.locator(".ins-content .question-link").tap()
        inspector(page, "用户交互", "末几位搜索")
        page.get_by_label("关闭检查器").tap()
        expect(page.locator(".context-panel")).to_be_hidden()
        check_size(page)


def test_read_errors_recover_without_cross_task_data(page, demo, ids):
    visit(page, demo, f"task/{ids[PARALLEL]}/graph/execution/EXEC-000007")
    inspector(page, "执行详情", "执行列表筛选")
    url = demo + "api/tasks/" + ids[PORTS]
    # 模拟任务切换过程中读取到不完整的响应，下一次手动刷新恢复正常。
    page.route(url, lambda route: route.fulfill(status=200, body="读取中断"), times=1)
    page.locator(".task-menu summary").click()
    page.locator(".choices a").filter(has_text=PORTS).click()
    expect(page.locator("#sync")).to_contain_text("同步失败")
    expect(page.locator("body")).not_to_contain_text("demo-parallel-ui")
    page.locator("#refresh").click()
    expect(page.locator(".task-menu h1")).to_have_text(PORTS)
    expect(page.locator(".ins-head")).to_contain_text("任务概况")
    expect(page.locator("#alerts")).to_be_empty()
    project_page(page, "项目总览")
    page.locator("#search").fill("按会话")
    page.locator(".task-grid.row").click()
    expect(page.locator(".task-menu h1")).to_have_text(PARALLEL)
    project_page(page, "项目总览")
    expect(page.locator("#search")).to_have_value("按会话")
    page.locator(".filters a").filter(has_text="进行中").click()
    expect(page.locator("#search")).to_have_value("按会话")
    expect(page.locator(".task-grid.row")).to_have_count(1)


def test_empty_and_unavailable_links(page, tmp_path):
    with project_server(tmp_path) as url:
        visit(page, url)
        expect(page.locator("#results")).to_contain_text("还没有 Tea Flow 任务")
        assert not (tmp_path / ".tea-flow").exists()
