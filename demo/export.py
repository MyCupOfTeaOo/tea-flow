"""把隔离的演示项目和看板静态资源打包为一个离线 HTML 文件。"""
import base64
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "src"))
from tea_flow import dashboard
from tea_flow.demo import demo_project
from tea_flow.web import STATIC


def export():
    # 只允许导出新生成的示例，不能传入项目路径或正在运行的服务地址。
    with demo_project() as root:
        overview = dashboard.overview(root)
        if overview["errors"]:
            raise ValueError(overview["errors"])
        views = {"/api/tasks": overview}
        for task in overview["tasks"]:
            key = task["task_id"]
            views["/api/tasks/" + key] = dashboard.snapshot(root, key, detail=True)

    data = json.dumps(views, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")
    html = (STATIC / "index.html").read_text(encoding="utf8")
    for name in ("style", "flow"):
        css = (STATIC / f"{name}.css").read_text(encoding="utf8")
        html = html.replace(f'<link rel="stylesheet" href="/{name}.css">', f"<style>{css}</style>")
    for name in ("logo", "tea"):
        svg = base64.b64encode((STATIC / f"{name}.svg").read_bytes()).decode("ascii")
        html = html.replace(f"/{name}.svg", "data:image/svg+xml;base64," + svg)

    # 仅在这一份离线页面的脚本作用域内，从快照响应原有的只读请求。
    scripts = [f"const views = {data}",
               "const fetch = async url => new Response(JSON.stringify(views[url]), {status: views[url] ? 200 : 404})"]
    for name in ("flow", "app"):
        html = html.replace(f'  <script src="/{name}.js" defer></script>\n', "")
        scripts.append((STATIC / f"{name}.js").read_text(encoding="utf8"))
    html = html.replace("<body>", "<body data-offline>")
    html = html.replace("本机只读 · 每 10 秒刷新 · 成员状态以最后登记为准", "离线演示 · 所有成员、任务和测试结果均为模拟数据")
    html = html.replace('<span id="sync"', '<span class="meta">离线演示</span><span style="display:none" id="sync"')
    html = html.replace('<button class="icon" id="refresh"', '<button style="display:none" id="refresh"')
    script = ";\n".join(scripts)
    return html.replace("</body>", f'<script type="module">{script}</script>\n</body>')


if __name__ == "__main__":
    (HERE / "index.html").write_text(export(), encoding="utf8")
