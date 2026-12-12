"""把隔离的演示项目和看板静态资源打包为一个离线 HTML 文件。"""
import base64
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "src"))
from tea_flow import dashboard
from tea_flow.demo import demo_project
from tea_flow.web import ASSETS, STATIC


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
    # 离线版按入口模板的原有顺序内联服务白名单中的资源。
    def asset(match):
        return (STATIC / ASSETS[match[1]][0]).read_text(encoding="utf8")

    html = (STATIC / "index.html").read_text(encoding="utf8")
    html = re.sub(r'<link rel="stylesheet" href="(/\w+\.css)">', lambda m: f"<style>{asset(m)}</style>", html)
    for name in ("logo", "tea"):
        svg = base64.b64encode((STATIC / f"{name}.svg").read_bytes()).decode("ascii")
        html = html.replace(f"/{name}.svg", "data:image/svg+xml;base64," + svg)

    # 仅在这一份离线页面的脚本作用域内，从快照响应原有的只读请求。
    scripts = [f"const views = {data}",
               "const fetch = async url => new Response(JSON.stringify(views[url]), {status: views[url] ? 200 : 404})"]

    def inline(match):
        scripts.append(asset(match))
        return ""

    html = re.sub(r'  <script src="(/\w+\.js)" defer></script>\n', inline, html)
    html = html.replace("<body>", "<body data-offline>")
    script = ";\n".join(scripts)
    return html.replace("</body>", f'<script type="module">{script}</script>\n</body>')


if __name__ == "__main__":
    (HERE / "index.html").write_text(export(), encoding="utf8")
