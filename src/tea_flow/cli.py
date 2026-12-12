"""Tea Flow 命令行，所有文本均作为数据处理。"""
import argparse
import json
import sys
from pathlib import Path

from . import PROTOCOL
from .model import Error, require
from .monitor import markdown
from .service import execute

# 每个叶命令的简单字段可直接传参，列表和嵌套对象通过 --input 提交。
COMMANDS = {
    "open": ("创建独立 Task", "title mode max_fix_rounds max_discussion_rounds", "requirements scope excludes baseline identity review_expected_counts design"),
    "list": ("列出本项目 Task", "", ""), "monitor": ("只读查看 Task 或列表", "", ""),
    "status": ("读取一致状态", "", ""), "next": ("查本人就绪执行、消息和停止要求", "", ""),
    "join": ("登记或恢复会话", "", "identity new_session_confirmed identity_sources"),
    "identity update": ("更新登记身份", "", "identity identity_sources"),
    "claim": ("认领职责，实施与修复分工编号从 1 开始", "role scope target assignment", ""), "force-claim": ("请求接管指定认领", "claim_id generation", ""),
    "release": ("释放本人认领", "claim_id reason", ""), "skip": ("申请跳过指定执行", "execution_id reason", ""),
    "begin": ("开始或恢复一次执行", "claim_id batch_id independence independence_basis", ""),
    "progress": ("追加执行进度", "execution_id", "body"),
    "message append": ("发送消息或阻塞性澄清", "type role execution_id interaction_id", "body to reply_to blocking"),
    "message list": ("查看可见消息，after 为消息序号", "after type to", ""),
    "message handled": ("显式标记消息已处理", "message_id", ""),
    "interaction create": ("先登记问题和阻塞范围", "kind scope question", "ids options recommendation context_refs"),
    "interaction answer": ("登记用户明确原话与选项", "interaction_id source user_evidence", "answer"),
    "interaction cancel": ("按用户决定取消问题", "interaction_id source user_evidence", ""),
    "interaction dedupe": ("整理等价问题", "primary duplicate reason", ""),
    "design submit": ("提交候选设计或完善稿，定稿时可按路径划分多人实施", "execution_id change_type reason", "body dispositions implementation_plan"),
    "execution submit": ("提交需求、实施或修复及证据", "execution_id", "body paths writes_stopped tests fixes external_paths external_assessment verified_manifest"),
    "execution fail": ("登记失败原因并保留执行记录", "execution_id reason", "writes_stopped"),
    "review configure": ("申请调整角色或批次期待人数", "role batch_id value", ""),
    "review extra": ("申请添加稳定检查点审查", "reason", "roles"),
    "review submit": ("提交独立报告与结构化发现", "execution_id", "body findings verifications"),
    "review discussion-done": ("记录联合讨论完成", "execution_id", "body"),
    "review conclude": ("由主持人提交本轮讨论结论", "claim_id batch_id", "body"),
    "conflict open": ("发起有证据的实质争议", "subject", "source_ids parties message_ids"),
    "conflict update": ("登记各方立场、完整回合或请求裁决", "conflict_id action", "message_ids options"),
    "finding add": ("联合讨论中补充发现", "execution_id reason", "title scenario actual expected impact suggestion verification evidence severity category scope uncertainties"),
    "finding amend": ("联合讨论中修订本人发现", "execution_id finding_id reason severity category scope", "evidence"),
    "finding merge": ("保留重复来源并合并证据", "primary duplicate reason", ""),
    "finding update": ("登记撤回、重开或剩余风险", "finding_id status reason", ""),
    "report submit": ("提交版本化去重报告和修复分工", "execution_id", "body finding_ids resolutions fix_assignments"),
    "snapshot capture": ("在稳定点登记内容清单", "", ""), "snapshot verify": ("只读核对当前源码", "snapshot_id", ""),
    "change request": ("登记变更并展示停止对象", "reason change_type", "scope excludes baseline"), "stop ack": ("确认执行已停止", "execution_id reason", "writes_stopped"),
    "advance": ("按当前前置条件尝试推进", "", ""), "pause": ("申请参与者或 Task 暂停", "scope reason", ""),
    "resume": ("核对状态并恢复", "scope user_evidence", ""), "close": ("申请关闭", "reason", ""),
    "reopen": ("申请同需求重开", "goal reason", "roles restore"),
    "config set": ("申请调整配置", "key value role batch_id", ""),
    "skill bind": ("登记已审阅的兼容 Skill", "skill origin scope source reason sha256", "roles phases compatible conflicts"),
    "skill reject": ("登记冲突 Skill 及原因", "skill origin scope source reason sha256", "roles phases conflicts"),
    "skill use": ("校验绑定与执行范围并登记使用", "binding_id execution_id", ""),
    "operation show": ("按操作 ID 找回结果", "id", ""), "recover": ("从权威日志核验并恢复投影", "", "repair_tail"),
}


def parser():
    p = argparse.ArgumentParser(prog="tea-flow", description=f"Tea Flow 本地共享文件协议 v{PROTOCOL}")
    for flag in ("project", "task", "participant", "operation-id"):
        p.add_argument("--" + flag)
    p.add_argument("--json", action="store_true", help="输出结构化 JSON")
    groups = {"": p.add_subparsers(required=True)}
    for cmd, (summary, simple, complex_fields) in COMMANDS.items():
        parts = cmd.split()
        group = parts[0] if len(parts) > 1 else ""
        if group not in groups:
            groups[group] = groups[""].add_parser(group).add_subparsers(required=True)
        node = groups[group].add_parser(parts[-1], help=summary, description=summary,
                    epilog="JSON 字段：" + (simple + " " + complex_fields).strip())
        node.set_defaults(command=cmd)
        node.add_argument("--input", help="完整参数 JSON 文件；- 表示 stdin")
        if "body" in complex_fields.split():
            node.add_argument("--file", help="Markdown 正文文件")
        if cmd == "open":
            node.add_argument("--requirements-file")
        if cmd in ("open", "join", "identity update"):
            node.add_argument("--identity-file")
        for field in simple.split():
            node.add_argument("--" + field.replace("_", "-"), type=int if field in (
                "max_fix_rounds", "max_discussion_rounds", "generation", "value", "after", "assignment") else str)
    ref = groups[""].add_parser("reference", help="读取随 CLI 安装的通用参考资料")
    ref.add_argument("name", choices=("common", "roles", "protocol"))
    ref.set_defaults(command="reference")
    web = groups[""].add_parser("web", help="启动本机只读项目看板",
                              description="在 127.0.0.1 启动只读项目看板，按 Ctrl+C 停止。")
    web.add_argument("--port", type=int, default=3000, help="起始端口，默认 3000，被占用时逐个递增")
    web.add_argument("--demo", action="store_true", help="在独立的临时项目中演示 Tea Flow 协作，不读取当前项目")
    web.set_defaults(command="web")
    return p


def reference(name):
    from importlib.metadata import distribution
    source = Path(__file__).resolve().parents[2] / "references" / (name + ".md")
    if source.is_file() and (source.parent.parent / "pyproject.toml").is_file():
        return source.read_text(encoding="utf8")
    dist = distribution("tea-flow")
    suffix = f"share/tea-flow/references/{name}.md"
    for item in dist.files or ():
        if item.as_posix().endswith("/" + suffix) or item.as_posix() == suffix:
            return Path(dist.locate_file(item)).read_text(encoding="utf8")
    raise OSError(f"当前发行包缺少参考资源 {name}")


def contents(path):
    return sys.stdin.read() if path == "-" else Path(path).read_text(encoding="utf8")


def main(argv=None):
    args = vars(parser().parse_args(argv))
    cmd = args.pop("command")
    project, task, participant, operation_id = [args.pop(k) for k in ("project", "task", "participant", "operation_id")]
    as_json = args.pop("json")
    try:
        if cmd == "web":
            from .web import serve
            require(not (task or participant or operation_id), "web 查看整个项目，仅接受 --project 和 --json 全局参数")
            if args["demo"]:
                from .demo import demo_project
                require(project is None, "--demo 使用临时项目，不能同时指定 --project")
                with demo_project() as root:
                    return serve(root, args["port"], as_json)
            return serve(project, args["port"], as_json)
        if cmd == "reference":
            body = reference(args["name"])
            print(json.dumps({"result": body}, ensure_ascii=False) if as_json else body, end="\n" if as_json else "")
            return 0
        inp = args.pop("input")
        d = json.loads(contents(inp)) if inp else {}
        require(isinstance(d, dict), "参数必须为 JSON 对象")
        for field, dest in (("file", "body"), ("requirements_file", "requirements"), ("identity_file", "identity")):
            path = args.pop(field, None)
            if path:
                d[dest] = json.loads(contents(path)) if dest == "identity" else contents(path)
        d.update({k: v for k, v in args.items() if v is not None})
        val = execute(project, task, participant, cmd, d, operation_id)
        print(json.dumps(val, ensure_ascii=False) if as_json else markdown(val["result"]))
        if not as_json:
            for warning in val["warnings"]:
                print(warning, file=sys.stderr)
        return 0
    except (Error, OSError, ValueError, TypeError, KeyError, AttributeError) as exc:
        details = dict(exc.details) if isinstance(exc, Error) else {}
        reply = dict(ok=False, task_id=task, revision=details.pop("revision", None),
                     code=exc.code if isinstance(exc, Error) else "INVALID_ARGUMENT", message=str(exc), details=details)
        print(json.dumps(reply, ensure_ascii=False), file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
