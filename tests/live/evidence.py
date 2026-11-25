"""只读索引 L01–L12 留痕；真实会话行为由操作者判定。"""
import argparse
import json
from pathlib import Path

from tea_flow.artifacts import project_root
from tea_flow.store import Store, lock, task_dir


def evidence(project, task):
    path = task_dir(project_root(project), task)
    with lock(path):
        store = Store(path)
        db = store.db
        for digest in store.references:
            store.blob(digest)
        return dict(task_id=task, revision=store.seq, directory=str(path), protocol_version=db["task"]["protocol_version"],
                    participants=list(db["participants"]), claims=list(db["claims"]), executions=list(db["executions"]),
                    batches=list(db["batches"]), interactions=list(db["interactions"]), conflicts=list(db["conflicts"]),
                    decisions=list(db["decisions"]), changes=list(db["changes"]), snapshots=list(db["snapshots"]),
                    reports=[r["path"] for r in db["reports"].values()], skills=list(db["bindings"]), deliveries=db["deliveries"],
                    rounds=db["rounds"], status="pending_live",
                    note="请将原生会话观察、明确用户答案及本索引的对应 ID 一起填入人工验收记录。")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", type=Path, required=True)
    parser.add_argument("--task", required=True)
    args = parser.parse_args()
    print(json.dumps(evidence(args.project, args.task), ensure_ascii=False, indent=2))
