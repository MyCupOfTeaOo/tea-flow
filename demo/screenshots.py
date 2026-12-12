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
    tasks = page.request.get(url + "api/tasks").json()
    ids = {task["title"]: task["task_id"] for task in tasks["tasks"]}
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))

    def shot(name, tab="", task=None, *, click=None, height=960, width=1360, full=False):
        route = f"task/{ids[task]}/{tab}" if task else tab
        page.set_viewport_size(dict(width=width, height=height))
        page.goto(f"{url}?image={name}#/{route}")
        expect(page.locator("#sync")).to_contain_text("已同步")
        expect(page.locator("#alerts")).to_be_empty()
        if click:
            page.locator(click).first.click()
            page.mouse.move(0, 0)
        page.evaluate("window.scrollTo(0, 0)")
        if errors or page.evaluate("document.documentElement.scrollWidth > innerWidth"):
            raise RuntimeError(f"截图页面异常 {name} {errors}")
        page.screenshot(path=OUTPUT / f"{name}.png", full_page=full, animations="disabled")

    ports = "看板端口自动递增"
    parallel = "按会话筛选执行记录"
    early = "流程图展示提前认领"
    shot("graph", "graph", parallel, width=1440, height=900)
    # 同一任务内切换视图，核对并行分工的选择与检查器保持一致。
    page.locator(".graph-card.attention").first.click()
    expect(page.locator(".question-link")).to_be_visible()
    page.locator('.view-switch [href$="/timeline"]').click()
    expect(page.locator('.time-row[aria-pressed="true"]')).to_contain_text("看板开发")
    page.locator('.view-switch [href$="/agents"]').click()
    expect(page.locator('.person-row[aria-pressed="true"]')).to_contain_text("看板开发")
    page.locator('[data-dock="logs"]').click()
    page.locator("#stream-filter").fill("demo-parallel-ui")
    expect(page.locator(".console-row")).to_have_count(1)
    shot("timeline", "timeline", parallel)
    shot("agents", "agents", parallel)
    shot("dark", "overview", full=True)
    shot("light", "graph", parallel, click="#theme", width=1440, height=900)
    shot("overview", "overview", full=True)
    shot("executions", "executions", height=1040)
    shot("pending", "pending", height=700)
    shot("reports", "reports", full=True)
    shot("progress", "overview", parallel, full=True)
    shot("members", "overview", ports, click='.member summary:has-text("修复者")', full=True)
    shot("execution", "executions", parallel, click='.execution summary:has-text("看板开发")', full=True)
    shot("activity", "activity", parallel, height=1040)
    shot("questions", "questions", ports, full=True)
    shot("report", "reports", ports, height=1100, full=True)
    shot("source", "reports", ports, click="#raw", height=1100, full=True)
    shot("findings", "findings", ports, click=".member summary", full=True)
    shot("design", "docs", early, full=True)
    shot("evidence", "docs", ports, full=True)
    shot("claims", "flow/implementation", early, height=1200, full=True)
    shot("vacancy", "flow", "报告原文复制", height=1090, full=True)
    shot("parallel", "flow", parallel, click=".flow-blocked button", height=1210, full=True)
    shot("dependency", "flow", "任务锁释放检查", click=".flow-blocked button", full=True)
    shot("collect", "flow", "独立审查可见范围", full=True)
    shot("discussion", "flow", "审查报告目录", full=True)
    shot("repair", "flow", ports, click='.flow-node:has-text("问题修复")', height=1120, full=True)
    shot("trace", "flow/trace", ports, height=1110)
    shot("retry", "flow/trace", "命令行帮助示例", full=True)
    shot("complete", "flow", "会话恢复指南", height=820, full=True)
    shot("mobile", "graph", parallel, width=390, height=844)
    shot("mobile-flow", "flow/implementation", early, width=390, height=844, full=True)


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
