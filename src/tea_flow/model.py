import hashlib
import json
from datetime import datetime, timezone

from . import PROTOCOL

REVIEW_MINIMUM = {"design-reviewer": 2, "design-auditor": 1, "bug-reviewer": 1}
REVIEWERS = tuple(REVIEW_MINIMUM)
REVIEW_HOSTS = {"design_review": "designer", "code_review": "reporter"}
WRITERS = ("implementer", "fixer")
ROLES = ("designer", *REVIEWERS, *WRITERS, "reporter")
PHASE_ROLE = {"requirements": "designer", "design": "designer", "design_revision": "designer",
              "implementation": "implementer", "report": "reporter", "fix": "fixer"}
IDENTITY = ("platform", "agent_name", "model", "reasoning_effort", "account_nickname",
            "session_id", "session_title")
ACTIVE = ("pending", "running", "waiting_for_user", "waiting_for_dependency", "submitted", "stop_requested", "paused")
TABLES = ("task state participants claims executions interactions decisions messages batches waves findings "
          "reports conflicts changes snapshots versions requirement_versions files bindings deliveries rounds extras").split()


class Error(Exception):
    def __init__(self, code, message, **details):
        super().__init__(message)
        self.code = code
        self.details = details


def require(condition, message, code="INVALID_ARGUMENT", **details):
    if not condition:
        raise Error(code, message, **details)


def needed(data, key):
    value = data.get(key)
    require(isinstance(value, str) and value.strip(), f"需要非空字段 {key}")
    return value


def enum(value, choices):
    require(value in choices, f"{value!r} 必须属于 {list(choices)}")
    return value


def get(table, key):
    require(isinstance(key, str) and key in table, f"引用不存在 {key!r}")
    return table[key]


def now():
    return datetime.now(timezone.utc).isoformat(timespec="microseconds").replace("+00:00", "Z")


def encoded(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def sha(data):
    return hashlib.sha256(data).hexdigest()


def ident(table, prefix):
    return f"{prefix}-{len(table) + 1:06d}"


def inputs(db):
    return {k: db["state"].get(k) for k in ("requirements_revision", "design_version", "design_sha256", "snapshot_id")}


def check_review_count(role, value, batch_minimum=0):
    enum(role, REVIEWERS)
    minimum = max(REVIEW_MINIMUM[role], batch_minimum)
    require(type(value) is int and value >= minimum, f"{role} 至少需要 {minimum} 名独立审查者")


def upgrade_protocol(db):
    # 只更新任务级默认值，已创建批次保留原来的人数下限和主持规则。
    db["task"]["protocol_version"] = db["state"]["protocol_version"] = PROTOCOL
    db["task"]["config"]["review_min_completed"] = REVIEW_MINIMUM.copy()


def initial(task, project, data):
    db = {name: {} for name in TABLES}
    mode = enum(data.get("mode", "full"), ("full", "design", "implement", "review", "bug-review"))
    from .artifacts import relative
    for field in ("scope", "excludes"):
        paths = data.get(field, [])
        require(isinstance(paths, list), f"{field} 必须是相对路径数组")
        for path in paths:
            relative(path)
    counts = data.get("review_expected_counts", {})
    require(isinstance(counts, dict), "审查人数须按职责指定")
    for role, value in counts.items():
        check_review_count(role, value)
    config = dict(review_recommended_count=3, review_min_completed=REVIEW_MINIMUM, review_expected_counts=counts,
                  max_fix_rounds=data.get("max_fix_rounds", 5), max_discussion_rounds=data.get("max_discussion_rounds", 3),
                  wait_strategy="agent_managed", heartbeat_enabled=False)
    for key in ("max_fix_rounds", "max_discussion_rounds"):
        require(type(config[key]) is int and config[key] >= int(key == "max_discussion_rounds"), f"{key} 超出范围")
    db["task"] = dict(protocol_version=PROTOCOL, task_id=task, project_root=str(project), entry_mode=mode,
                      title=needed(data, "title"), created_at=now(), config=config, scope=data.get("scope", []),
                      excludes=data.get("excludes", []), baseline=data.get("baseline"))
    db["state"] = dict(protocol_version=PROTOCOL, task_id=task, revision=0, last_event_seq=0, lifecycle="active",
                       phase="requirements", gate=None, requirements_revision=0, design_version=0, design_sha256=None,
                       approval_id=None, approved_design_version=None, approved_design_sha256=None, snapshot_id=None,
                       current_wave_id=None, active_batches=[], last_batches=[], active_executions=[], pending_interactions=[],
                       pending_change_id=None, write_owner_execution_id=None, fix_rounds_started=0, fix_rounds_completed=0,
                       max_fix_rounds=config["max_fix_rounds"], report_id=None, fix_authorization=None, mode=mode,
                       stop_action=None, round_id=None, limitations=[], entry_confirmed=mode in ("design", "full"))
    return db
