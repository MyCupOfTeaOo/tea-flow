import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from tea_flow import PROTOCOL
from tea_flow.model import Error
from tea_flow.service import execute

ROOT = Path(__file__).resolve().parents[2]


def test_T46(tmp_path, task):
    home = Path(os.environ["HOME"])
    env = dict(HOME=str(home), PATH=os.environ["PATH"], PYTHONPATH=str(ROOT / "src"), LANG="C.UTF-8")
    for cmd in (["--help"], ["--project",str(task.root),"--json","list"]):
        proc = subprocess.run([sys.executable,"-m","tea_flow",*cmd],env=env,cwd=tmp_path,text=True,capture_output=True,check=True)
        assert "global-init" not in proc.stdout and "install-agent" not in proc.stdout
    assert json.loads(proc.stdout)["result"][0]["protocol_version"] == PROTOCOL
    assert list(home.iterdir()) == [] and not list(task.root.rglob("AGENTS.md"))
    entries = list((ROOT / "skills").glob("*/SKILL.md"))
    assert len(entries) == 13
    for f in entries:
        assert f"name: {f.parent.name}\n" in f.read_text()
        isolated = tmp_path / "standalone" / f.parent.name
        shutil.copytree(f.parent, isolated)
        names = re.findall(r"tea-flow reference (\w+)", (isolated / "SKILL.md").read_text())
        assert set(names) == {"common", "roles", "protocol"}
        for name in names:
            proc = subprocess.run([sys.executable, "-m", "tea_flow", "reference", name], env=env,
                                  cwd=isolated, text=True, capture_output=True, check=True)
            assert proc.stdout == (ROOT / "references" / (name + ".md")).read_text()


def test_T47(task):
    p = task.claim("designer")
    eid = task.begin("designer")
    spec = dict(skill="需求访谈", origin="本地 SKILL.md", scope="once", source="user", roles=["designer"],
                phases=["requirements"], reason="只辅助提问，遵守先登记阻塞")
    b = task.run("skill bind", p, compatible=True, **spec)
    task.run("skill use", p, binding_id=b["binding_id"], execution_id=eid)
    with pytest.raises(Error):
        task.run("skill use", p, binding_id=b["binding_id"], execution_id=eid)
    spec.update(source="agent", phases=["implementation"], roles=["implementer"])
    other = task.run("skill bind", p, compatible=True, **spec)
    with pytest.raises(Error):
        task.run("skill use", p, binding_id=other["binding_id"], execution_id=eid)
    spec.update(skill="其他流程", reason="要求跳过设计审批", conflicts=["直接写代码"])
    with pytest.raises(Error):
        task.run("skill bind", p, compatible=True, **spec)
    bad = task.run("skill reject", p, **spec)
    assert task.load("skills.json")["bindings"][-1] == bad and bad["status"] == "rejected_conflict"


def test_T48(task,tmp_path):
    p = task.join("检查")
    with pytest.raises(Error):
        execute(task.root,"../outside",p,"monitor")
    with pytest.raises(Error):
        task.run("message append",p,body="无效引用",reply_to=["MSG-0"])
    src = task.path / "task.json"
    meta = task.load("task.json")
    src.write_text(json.dumps(dict(meta,protocol_version=17)))
    with pytest.raises(Error) as err:
        task.run("advance",p)
    assert err.value.code == "UNSUPPORTED_PROTOCOL"
    src.write_text(json.dumps(meta))
    outside = tmp_path / "private"
    outside.mkdir()
    (task.path / "communication").symlink_to(outside, target_is_directory=True)
    with pytest.raises(Error):
        task.run("message append",p,body="路径逃逸")
    assert not list(outside.iterdir())
    with pytest.raises(Error):
        task.run("review submit",p,execution_id="EXEC-999999",body="未授权")
    content = next((task.path / ".internal/content").iterdir())
    content.unlink()
    before = (task.path / "events.jsonl").read_bytes()
    with pytest.raises(Error) as err:
        task.run("advance",p)
    assert err.value.code == "STORE_CORRUPTED" and before == (task.path / "events.jsonl").read_bytes()


def test_T49():
    roles = (ROOT / "references/roles.md").read_text()
    common = (ROOT / "references/common.md").read_text()
    for word in ("designer","design-reviewer","implementer","design-auditor","bug-reviewer","reporter","fixer",
                 "参数","函数名称","过度防御","过度设计","必要注释","未验证","证据","主 ID","根因"):
        assert word in roles
    for word in ("先登记 Interaction","超时","自主","不得投票","稳定","next","原生","完整拒绝"):
        assert word in common + roles or (word == "自主" and "自行选择" in common)
