"""按需运行的本机只读 HTTP 服务。"""
import errno
import json
import re
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

from . import dashboard
from .artifacts import project_root
from .model import Error, require
from .service import result

STATIC = Path(__file__).with_name("static")
ASSETS = {
    "/": ("index.html", "text/html"),
    **{f"/{name}.js": (f"{name}.js", "text/javascript")
       for name in ("ui", "project", "flow", "views", "inspector", "app")},
    **{f"/{name}.css": (f"{name}.css", "text/css") for name in ("style", "workspace", "flow")},
    "/tea.svg": ("tea.svg", "image/svg+xml"), "/logo.svg": ("logo.svg", "image/svg+xml"),
}


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        # 自动刷新不记录访问日志，避免将任务路径写入终端。
        pass

    def reply(self, status, data, mime="application/json"):
        if mime == "application/json":
            data = json.dumps(data, ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header("Content-Type", mime + "; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Cross-Origin-Resource-Policy", "same-origin")
        self.send_header("Content-Security-Policy", "default-src 'self'; frame-ancestors 'none'; base-uri 'none'; object-src 'none'")
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        port = self.server.server_port
        hosts = {f"127.0.0.1:{port}", f"localhost:{port}"}
        if port == 80:
            hosts.update(("127.0.0.1", "localhost"))
        if self.headers.get("Host") not in hosts:
            return self.reply(403, {"message": "请使用启动时显示的本机地址"})
        root = self.server.root
        try:
            path = urlsplit(self.path).path
            if path in ASSETS:
                name, mime = ASSETS[path]
                return self.reply(200, (STATIC / name).read_bytes(), mime)
            if path == "/api/tasks":
                data = dashboard.overview(root)
            elif match := re.fullmatch(r"/api/tasks/([a-zA-Z0-9][a-zA-Z0-9_-]{0,119})", path):
                data = dashboard.snapshot(root, match[1], detail=True)
            else:
                return self.reply(404, {"message": "页面不存在"})
        except Error as exc:
            status = {"TASK_NOT_FOUND": 404, "LOCK_BUSY": 503, "INVALID_ARGUMENT": 400}.get(exc.code, 409)
            return self.reply(status, {"code": exc.code, "message": str(exc)})
        except (OSError, ValueError, KeyError, TypeError, AttributeError, RuntimeError):
            return self.reply(500, {"message": "读取失败，请检查项目文件和权限"})
        self.reply(200, data)


def bind(root, port):
    require(1 <= port <= 65535, "端口须在 1 到 65535 之间")
    # 直接尝试绑定，避免检查端口和实际监听之间出现竞争。
    for candidate in range(port, 65536):
        try:
            server = ThreadingHTTPServer(("127.0.0.1", candidate), Handler)
        except OSError as exc:
            if exc.errno != errno.EADDRINUSE:
                raise
            continue
        server.root = root
        return server
    raise Error("PORT_UNAVAILABLE", f"从 {port} 到 65535 没有空闲端口")


def serve(project, port, as_json=False):
    root = project_root(project)
    require(root.is_dir(), "项目路径必须是目录")
    with bind(root, port) as server:
        url = f"http://127.0.0.1:{server.server_port}/"
        if as_json:
            print(json.dumps(result(None, None, dict(url=url, project=str(root))), ensure_ascii=False), flush=True)
        else:
            print(f"Tea Flow 只读看板 · {root}\n{url}  按 Ctrl+C 停止", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
    return 0
