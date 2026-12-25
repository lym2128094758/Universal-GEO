"""Local differential snapshots over two existing Studio backups, never overwrite."""

import argparse
import json
from pathlib import Path
from uuid import uuid4

from geo.studio import dr2, increment13


def operate(root: Path, action: str, parent: str, member: str, pin: str | None = None):
    if not all(dr2.ID.fullmatch(k) for k in (parent, member)):
        raise ValueError("请使用快照清单中的完整编号")
    base = dr2.under(root, "recovery/backup/" + parent)
    target = dr2.under(root, "recovery/differential")
    if action == "create":
        current = dr2.under(root, "recovery/backup/" + member)
        return increment13.create_delta(base, current, target)
    if not pin or action not in ("check", "materialize", "drill"):
        raise ValueError("须提供创建时独立保留的 SHA-256")
    delta = dr2.under(target, member)
    if action == "check":
        return increment13.verify_delta(base, delta, expected_sha256=pin)
    run = uuid4().hex
    isolated = dr2.under(root, "recovery/delta-drills/" + run)
    recovered = increment13.restore_delta(
        base, delta, dr2.under(isolated, "recovery/backup"), expected_sha256=pin
    )
    recovered["run_id"] = run
    if action == "drill":
        result = dr2.restore(recovered["target_id"], root=increment13.checked_root(isolated))
        if not (
            result["verified"] == "MATCH"
            and result["temporary_database_removed"]
            and not result["source_database_modified"]
        ):
            raise ValueError("独立临时库复核失败")
        recovered.update(database_restored=True, drill=result)
    return recovered


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["create", "check", "materialize", "drill"])
    parser.add_argument("parent", help="完整父快照编号")
    parser.add_argument(
        "member", help="create 接收完整目标快照编号，其余命令接收差异编号"
    )
    parser.add_argument("--sha256", help="创建时独立记录的差异包摘要")
    args = parser.parse_args()
    print(
        json.dumps(
            operate(dr2.ROOT, args.action, args.parent, args.member, args.sha256),
            ensure_ascii=False,
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
