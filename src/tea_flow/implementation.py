"""设计定稿时确定分工，每份分工独立认领、写入和提交。"""
from pathlib import Path

from .artifacts import capture, covers, excluded, relative
from .model import encoded, needed, require, sha, upgrade_protocol


def check_root(task, path):
    target = Path(task["project_root"]) / path
    require(target.resolve() == target, f"分工路径不能经过符号链接 {path}", "INPUT_CHANGED")


def validate_plan(task, plan):
    require(isinstance(plan, list) and len(plan) >= 2, "多人实施需要至少两份分工，单人实施请省略 implementation_plan")
    assigned = []
    result = []
    for part in plan:
        require(isinstance(part, dict) and isinstance(part.get("paths"), list) and part["paths"], "每份分工都需要写入路径")
        name = needed(part, "name")
        paths = []
        for value in part["paths"]:
            require(isinstance(value, str) and value.strip() and not any(c in value for c in "*?[\0"),
                    "分工路径须为具体的项目相对文件或目录")
            path = relative(value)
            require(path.parts, "分工路径不能是项目根目录")
            check_root(task, path)
            require(not task["scope"] or covers(task["scope"], path), f"分工路径超出 Task 范围 {path}")
            require(not excluded(task, str(path)) and not excluded(task, str(path) + "/"), f"分工路径已排除 {path}")
            for other in assigned:
                require(not path.is_relative_to(other) and not other.is_relative_to(path),
                        f"实施分工路径重叠 {other} 和 {path}")
            paths.append(path)
        assigned.extend(paths)
        result.append(dict(name=name, paths=[str(path) for path in paths]))
    return result


def reset(ctx, action):
    """每次新定稿或重开实施均使用新进度，旧执行只留作历史证据。"""
    require(not owners(ctx.s), "旧写入尚未停止", "BLOCKED")
    ctx.s.update(implemented_by=None, repair=None)
    plan = action.get("implementation_plan")
    if plan:
        upgrade_protocol(ctx.db)
        ctx.s["implementation"] = dict(plan=plan, designer_execution_id=action["designer_execution_id"],
                                       base_snapshot_id=None, writers={}, completed={})
    else:
        ctx.s["implementation"] = None


def current(state):
    return state.get("repair" if state["phase"] == "fix" else "implementation")


def fix_owners(ctx):
    work = ctx.s.get("implementation")
    if work:
        if len(work["completed"]) != len(work["plan"]):
            return {}
        return {key: ctx.row("executions", eid)["participant_id"] for key, eid in work["completed"].items()}
    return {"1": ctx.s["implemented_by"]} if ctx.s.get("implemented_by") else {}


def fix_assignments(ctx, items, proposed):
    """从主项及合并来源的路径确定原分工，证据不足时由 Reporter 补充。"""
    work = ctx.s.get("implementation")
    require(isinstance(proposed, dict), "fix_assignments 应按主 Finding ID 指定分工编号数组")
    routes = {}
    for item in items:
        if item["status"] != "open" or item["category"] == "design_gap":
            continue
        fid = item["finding_id"]
        if not work or len(work["completed"]) != len(work["plan"]):
            routes[fid] = [1]
            continue
        matched = set()
        for f in [item, *(ctx.row("findings", key) for key in item["merged_from"])]:
            for evidence in f["evidence"]:
                if isinstance(evidence, dict) and isinstance(evidence.get("path"), str) and evidence["path"]:
                    path = Path(evidence["path"])
                    if path.is_absolute() or ".." in path.parts:
                        continue
                    matched.update(n for n, part in enumerate(work["plan"], 1) if covers(part["paths"], path))
        if not matched and fid not in proposed and item["scope"] == "exposed_existing":
            # 仅列报的历史问题可能没有本次实施者，不能为了出报告猜测责任人。
            routes[fid] = []
            continue
        numbers = proposed.get(fid, sorted(matched))
        require(isinstance(numbers, list) and numbers and
                all(type(n) is int and str(n) in work["completed"] for n in numbers)
                and len(set(numbers)) == len(numbers) and matched <= set(numbers),
                f"请由 Reporter 核对 {fid} 对应的实施分工并提供 fix_assignments")
        routes[fid] = sorted(numbers)
    require(not proposed or work and set(proposed) <= routes.keys(), "只能为多人实施的待修复主项指定分工")
    return routes


def prepare_fix(state):
    """修复仅选中获批问题对应的原分工，使用独立进度，不改变实施记录。"""
    work, auth = state.get("implementation"), state["fix_authorization"]
    state["repair"] = None
    if not work or len(work["completed"]) != len(work["plan"]) or not auth.get("fix_assignments"):
        return
    targets = {}
    for fid in auth["finding_ids"]:
        require(auth["fix_assignments"].get(fid), f"{fid} 尚无修复分工，请先退回报告明确范围", "BLOCKED")
        for number in auth["fix_assignments"][fid]:
            targets.setdefault(str(number), []).append(fid)
    state["repair"] = dict(plan=work["plan"], designer_execution_id=work["designer_execution_id"],
                           targets=targets, writers={}, completed={}, base_snapshot_id=None)


def size(work):
    return len(work["targets"]) if "targets" in work else len(work["plan"])


def owners(state):
    single = state["write_owner_execution_id"]
    if single:
        return (single,)
    work = current(state)
    return tuple(work["writers"].values()) if work else ()


def release_write(state, ex):
    if state["write_owner_execution_id"] == ex["execution_id"]:
        state["write_owner_execution_id"] = None
    elif ex.get("assignment") and current(state):
        writers = current(state)["writers"]
        key = str(ex["assignment"])
        if writers.get(key) == ex["execution_id"]:
            del writers[key]


def available(ctx, role="implementer"):
    work = ctx.s.get("repair" if role == "fixer" else "implementation")
    # 未定稿前只允许原来的一个预认领，定稿后该会话负责第一份分工。
    count = len(work["plan"]) if work else 1
    taken = {c.get("assignment", 1) for c in ctx.claims(role=role)}
    return [n for n in range(1, count + 1) if n not in taken and
            (not work or str(n) not in work["completed"] and ("targets" not in work or str(n) in work["targets"]))]


def select(ctx, participant, number, role):
    work = ctx.s.get("repair" if role == "fixer" else "implementation")
    if role == "fixer" and ctx.s["protocol_version"] >= 3 and ctx.s["mode"] in ("full", "implement", "design"):
        require(ctx.s["report_id"] and (not ctx.s.get("implementation") or work),
                "请先核对报告及获批的修复分工", "BLOCKED")
    free = available(ctx, role)
    if role == "fixer" and number is None:
        number = next((int(i) for i, pid in fix_owners(ctx).items() if pid == participant), None)
    if work:
        require(all(ctx.row("executions", eid)["participant_id"] != participant for eid in work["writers"].values()),
                "请先确认原实施写入已停止", "BLOCKED")
        require(all(ctx.row("executions", eid)["participant_id"] != participant for eid in work["completed"].values()),
                "同一参与者不能完成多份实施分工", "CLAIM_CONFLICT")
    require(free and (number is None or number in free), "该实施分工不存在、已完成或已被认领", "CLAIM_CONFLICT")
    return number or free[0]


def ready(ctx, claim):
    state = ctx.s
    if claim["role"] == "fixer":
        owner = fix_owners(ctx).get(str(claim.get("assignment", 1)))
        if owner and owner not in (claim["participant_id"], claim.get("substitute_for")):
            return False
    work = current(state)
    if work:
        number = claim.get("assignment", 1)
        key = str(number)
        return (number <= len(work["plan"]) and key not in work["completed"] and key not in work["writers"]
                and ("targets" not in work or key in work["targets"]))
    return not owners(state) and claim.get("assignment", 1) == 1


def grant(ctx, claim, ex):
    work = current(ctx.s)
    if work:
        number = claim.get("assignment", 1)
        paths = work["plan"][number - 1]["paths"]
        for path in paths:
            check_root(ctx.db["task"], path)
        if not work["base_snapshot_id"]:
            work["base_snapshot_id"] = capture(ctx)
        ex.update(assignment=number, write_paths=paths,
                  designer_execution_id=work["designer_execution_id"], base_snapshot_id=work["base_snapshot_id"])
        work["writers"][str(number)] = ex["execution_id"]
    else:
        ex["base_snapshot_id"] = capture(ctx)
        ctx.s["write_owner_execution_id"] = ex["execution_id"]


def last_part(work):
    return len(work["completed"]) + 1 == size(work)


def scope_digest(rows, paths):
    return sha(encoded([row for row in rows if covers(paths, row["path"])]))


def check_paths(ctx, ex, paths, changed):
    """先提交的实施者只核对本人的路径，最后一人还须核对整体及已完成分工的内容。"""
    work = current(ctx.s)
    own = ex["write_paths"]
    for path in own:
        check_root(ctx.db["task"], path)
    for path in paths:
        require(covers(own, path) and not excluded(ctx.db["task"], path), f"路径不属于本人的实施分工 {path}")
        check_root(ctx.db["task"], Path(path).parent)
    rows = ctx.manifest["manifest"]
    ex["output_paths_sha256"] = scope_digest(rows, own)
    if not last_part(work):
        return {path for path in changed if covers(own, path)}
    for eid in work["completed"].values():
        peer = ctx.row("executions", eid)
        require(scope_digest(rows, peer["write_paths"]) == peer["output_paths_sha256"],
                f"已完成的分工 {peer['assignment']} 在提交后发生变化，请登记 Change 重新核对", "INPUT_CHANGED")
        changed = {path for path in changed if not covers(peer["write_paths"], path)}
    return changed
