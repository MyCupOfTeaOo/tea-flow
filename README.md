# Tea Flow

Tea Flow 让多个独立研发会话在同一工作区完成需求、设计、实施、审查、修复和交付。每个会话通过通用 Skill 承担职责，通过短生命周期 CLI 读写 `.tea-flow/<task-id>/`。同一平台、模型和账号的多个会话可以承担全部职责。

## 运行环境

使用 Python 3.10+、Git 和支持 `flock`、原子替换的同一本地 Linux 文件系统。所有会话使用同一绝对项目路径。非 Git 项目显式指定绝对路径，捕获快照时还需给出源码范围、排除项和基线说明。运行时只使用 Python 标准库。

在本仓库根目录运行以下命令，在独立虚拟环境安装标准 Python 包。

```bash
tea_source=$(pwd -P)
tea_env=$(mktemp -d)
python3 -m venv "$tea_env"
. "$tea_env/bin/activate"
python -m pip install "$tea_source"
tea-flow --help
```

用户通过各自平台的原生方式加载所需的 `skills/tea-flow-*` 目录。每个入口可单独复制，安装 wheel 后可从虚拟环境的 `share/tea-flow/skills/` 取得。入口使用 `tea-flow reference common`、`tea-flow reference roles` 和 `tea-flow reference protocol` 读取随 CLI 发行的参考资料。所有会话需能执行同一版本的 CLI。业务仓库是否忽略 `.tea-flow/` 由操作者自行配置。

## 试运行

以下命令在新建的临时 Git 项目创建一个 Task，登记一个演示参与者并认领 Designer。实际会话使用自身可靠的描述信息；不清楚的字段可省略。

```bash
tea_demo=$(mktemp -d)
git -C "$tea_demo" init -q
printf '%s\n' '按品类汇总库存数量。' > "$tea_demo/requirement.txt"
task_id=$(tea-flow --project "$tea_demo" --json open --title '库存汇总' \
  --requirements-file "$tea_demo/requirement.txt" | python -c 'import json,sys; print(json.load(sys.stdin)["task_id"])')
printf '%s\n' '{"identity":{"agent_name":"本地演示"},"new_session_confirmed":true}' |
  tea-flow --project "$tea_demo" --task "$task_id" --json join --input -
tea-flow --project "$tea_demo" --task "$task_id" --participant P-000001 claim --role designer --scope persistent
tea-flow --project "$tea_demo" --task "$task_id" --participant P-000001 next
tea-flow --project "$tea_demo" --task "$task_id" monitor
```

参与者 ID 在当前示例的新 Task 内由工具分配。实际操作请使用返回的 ID。Monitor 可在未加入的会话运行。开始修改业务代码之前，必须取得已审批设计对应的实施或修复执行。

## 使用与验收

- 按角色推进、选择局部入口、处理异常和使用其他 Skill，见[使用说明](docs/usage.md)。
- 文件分类、命令参数、错误、幂等及恢复规则，见[协议合同](docs/protocol.md)。
- D01–D25、M0–M6 和 T/L 场景定义，见[正式实施规格](docs/tea-flow-implementation-spec.md)。
- 本地测试证据、实现范围及限制，见[实施状态](docs/implementation-status.md)。
- 真实会话的准备、操作、预期结果及证据采集，见[人工验收指南](docs/local-validation.md)。
- 使用同一模型的多个 Codex CLI 会话完成的实测、发现的问题与复测结果，见[真实会话验收记录](docs/live-validation-results.md)。

从源码运行自动化测试：

```bash
python -m pip install -e '.[test]'
python -m pytest tests/unit tests/integration
```
