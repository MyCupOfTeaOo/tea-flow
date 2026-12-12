"""用独立演示服务更新文档截图。仅生成截图时需要 Playwright 和 Chromium。"""
import os
import sys
from pathlib import Path
from threading import Thread

from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from tea_flow.demo import demo_project
from tea_flow.web import bind

OUTPUT = ROOT / "docs" / "assets" / "demo"


def gallery(browser, url):
    page = browser.new_page(locale="zh-CN", timezone_id="Asia/Shanghai", color_scheme="light")
    page.set_default_timeout(5000)
    tasks = page.request.get(url + "api/tasks").json()["tasks"]
    ids = {task["title"]: task["task_id"] for task in tasks}
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.on("console", lambda message: errors.append(message.text) if message.type == "error" else None)

    def shot(name, tab, task=None, *, actions=(), height=960, width=1440, light=False, full=False):
        route = f"task/{ids[task]}/{tab}" if task else tab
        page.set_viewport_size(dict(width=width, height=height))
        page.goto(f"{url}?image={name}#/{route}")
        expect(page.locator("#sync")).to_contain_text("已同步")
        expect(page.locator("#alerts")).to_be_empty()
        if page.locator("html.dark").is_visible() == light:
            page.locator("#theme").click()
        if task:
            expect(page.locator(".task-menu h1")).to_have_text(task)
            expect(page.locator(".view-switch a")).to_have_count(6)
        for selector in actions:
            page.locator(selector).first.click()
        page.mouse.move(0, 0)
        page.evaluate("document.fonts.ready")
        page.evaluate("window.scrollTo(0, 0)")
        overflow = page.evaluate("""() => {
            const boxes = document.querySelectorAll('html,body,.workspace-bar,.stage-area,.ins-content,.work-list,.reading-area,.console-body,.canvas-bar,.project-body');
            return Array.from(boxes).filter(el => el.scrollWidth > el.clientWidth + 1).map(el => el.className || el.tagName);
        }""")
        if errors or overflow:
            raise RuntimeError(f"截图页面异常 {name} {errors} {overflow}")
        page.screenshot(path=OUTPUT / f"{name}.png", full_page=full, animations="disabled")

    ports = "看板端口自动递增"
    parallel = "按会话筛选执行记录"
    early = "流程图展示提前认领"
    shot("graph", "graph", parallel, actions=(".graph-card.active .node-main",))
    shot("light", "graph", parallel, light=True, actions=(".graph-card.attention .node-main",))
    shot("stage", "graph/stage/implementation", parallel)
    shot("timeline", "timeline/execution/EXEC-000007", parallel)
    shot("execution", "timeline/execution/EXEC-000007?mode=list", parallel, light=True)
    shot("agents", "agents", ports, actions=('.person-row:has-text("协议实现") .row-main',))
    shot("questions", "questions/question/INT-000002", ports)
    shot("findings", "findings", ports, actions=(".finding-row .row-main",), light=True)
    shot("activity", "graph", parallel, actions=('.console-row:has-text("通知") .row-main',))
    shot("report", "artifacts", ports, height=1000)
    shot("source", "artifacts", ports, light=True, actions=("#raw",))
    shot("reading", "artifacts", ports, light=True, actions=('.reader-tools [aria-label="专注阅读"]',))
    shot("design", "artifacts", early, actions=('.files a:has-text("设计文档 v2")',))
    shot("evidence", "artifacts", ports, light=True, actions=('.files a:has-text("修复结果")',))
    shot("verification", "artifacts", ports, actions=('.files a:has-text("复核证据")',))

    shot("overview", "overview", light=True, full=True)
    shot("dark", "overview", full=True)
    shot("executions", "executions", height=1060, light=True)
    shot("pending", "pending", height=620, light=True)
    shot("reports", "reports", light=True, full=True)

    shot("claims", "graph?mode=map", early, actions=(".claims-menu summary", '.claim-card:has-text("报告人")'))
    shot("vacancy", "graph/stage/implementation?mode=map", "报告原文复制", light=True)
    shot("parallel", "graph/execution/EXEC-000007?mode=map", parallel, height=1020, light=True)
    shot("dependency", "graph?mode=map", "任务锁释放检查", actions=(".graph-card.blocked .node-main",))
    shot("collect", "graph/stage/code_review?mode=map", "独立审查可见范围", light=True)
    shot("discussion", "graph/host/design_review?mode=map", "审查报告目录")
    shot("repair", "graph/execution/EXEC-000010?mode=map", ports, height=1000)
    shot("trace", "graph/stage/code_review?mode=trace", ports, height=1120, light=True)
    shot("retry", "graph/execution/EXEC-000002?mode=trace", "命令行帮助示例", height=900)
    shot("complete", "graph?mode=map", "会话恢复指南", height=880, light=True)

    mobile = dict(width=390, height=844)
    shot("mobile", "graph", parallel, **mobile)
    shot("mobile-flow", "graph?mode=map", early, light=True, **mobile,
         actions=(".claims-menu summary", '.claim-card:has-text("看板开发")'))
    shot("mobile-questions", "questions", ports, light=True, **mobile)
    shot("mobile-reader", "artifacts", ports, actions=('.reader-tools [aria-label="专注阅读"]',), **mobile)
    page.close()


if __name__ == "__main__":
    OUTPUT.mkdir(parents=True, exist_ok=True)
    # 自己绑定端口，绝不截取碰巧在默认端口运行的其他项目。
    with demo_project() as root, bind(root, 3000) as server, sync_playwright() as playwright:
        Thread(target=server.serve_forever, daemon=True).start()
        try:
            with playwright.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH")) as browser:
                gallery(browser, f"http://127.0.0.1:{server.server_port}/")
        finally:
            server.shutdown()
