import fnmatch
import os
import stat
import subprocess
from pathlib import Path

from .model import encoded, ident, now, require, sha


def git(root, *args):
    result = subprocess.run(["git", "-C", str(root), *args], capture_output=True)
    return result.stdout.rstrip(b"\n") if result.returncode == 0 else None


def project_root(project):
    path = Path(project or ".").resolve(strict=True)
    root = git(path, "rev-parse", "--show-toplevel")
    require(root is not None or (project and Path(project).is_absolute()), "非 Git 项目须显式指定绝对项目路径")
    return Path(os.fsdecode(root)).resolve() if root else path


def relative(name):
    path = Path(name)
    require(isinstance(name, str) and name and not path.is_absolute() and ".." not in path.parts,
            "源码范围必须为项目相对路径")
    require(not set(path.parts) & {".tea-flow", ".git"}, "源码范围包含内部目录")
    return path


def covers(paths, name):
    target = Path(name)
    return any(target.is_relative_to(path) for path in paths)


def excluded(task, name):
    return any(fnmatch.fnmatchcase(name, x + "*" if x.endswith("/") else x) for x in task["excludes"])


def manifest(task, *, write_paths=None):
    root = Path(task["project_root"])
    scope, excludes = task["scope"], task["excludes"]
    for name in (*scope, *excludes):
        relative(name)
    paths = git(root, "ls-files", "--cached", "--others", "--exclude-standard", "-z")
    if paths is not None:
        names = set(os.fsdecode(n) for n in paths.split(b"\0") if n)
    else:
        require(scope and task["baseline"], "非 Git 快照需要 scope、baseline 及明确排除列表")
        names = set()
        for item in scope:
            path = root / relative(item)
            require(path == root or path.parent.resolve().is_relative_to(root), "范围的上级目录越界")
            if path.is_dir() and not path.is_symlink():
                for folder, dirs, files in os.walk(path):
                    dirs[:] = [d for d in dirs if d not in (".git", ".tea-flow")]
                    for child in files + [d for d in dirs if (Path(folder) / d).is_symlink()]:
                        names.add((Path(folder) / child).relative_to(root).as_posix())
            else:
                names.add(item)
    rows = []
    for name in sorted(names):
        if write_paths and not covers(write_paths, name):
            continue
        if set(Path(name).parts) & {".git", ".tea-flow"} or excluded(task, name):
            continue
        path = root / relative(name)
        require(path.parent.resolve() == path.parent, "源码路径上级出现符号链接", "INPUT_CHANGED")
        if not os.path.lexists(path):
            rows.append(dict(path=name, kind="deleted"))
            continue
        mode = path.lstat().st_mode
        if stat.S_ISLNK(mode):
            rows.append(dict(path=name, kind="symlink", target=os.readlink(path)))
        else:
            require(stat.S_ISREG(mode), f"请明确排除无法读取的非普通文件 {name}", "ARTIFACT_INVALID")
            import hashlib
            digest = hashlib.sha256()
            with path.open("rb") as handle:
                for chunk in iter(lambda: handle.read(1048576), b""):
                    digest.update(chunk)
            rows.append(dict(path=name, kind="file", mode=f"{stat.S_IMODE(mode):04o}", sha256=digest.hexdigest()))
    head = git(root, "rev-parse", "--verify", "HEAD")
    return dict(project_root=str(root), git_head=head.decode() if head else None, scope=scope,
                excludes=[".git/", ".tea-flow/", *excludes], manifest_sha256=sha(encoded(rows)), manifest=rows)


def capture(ctx):
    require(ctx.manifest is not None, "缺少锁外采集的清单", "ARTIFACT_INVALID")
    key = ident(ctx.db["snapshots"], "SNAP")
    doc = dict(ctx.manifest, snapshot_id=key, base_snapshot_id=ctx.s["snapshot_id"] or ctx.db["task"]["baseline"],
               design_version=ctx.s["design_version"], created_at=now())
    path = f"snapshots/{key}.json"
    ctx.store.put(path, encoded(doc))
    ctx.db["snapshots"][key] = {k: v for k, v in doc.items() if k != "manifest"}
    ctx.s["snapshot_id"] = key
    return key
