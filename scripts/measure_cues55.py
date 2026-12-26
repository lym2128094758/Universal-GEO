"""Time deterministic multi-query diagnostics over paired synthetic articles."""

import argparse
import json
from hashlib import sha256
from pathlib import Path
from time import perf_counter

from geo.studio.review2 import local_reward

TOPICS = (
    "自习室预约",
    "图书馆借阅",
    "课程报名",
    "证件补办",
    "团队登记",
    "校区参观",
    "设备领用",
    "停车登记",
    "资料阅览",
    "押金退还",
    "远程申请",
    "安全检查",
)


def fixture(length):
    lines = []
    n = 0
    chars = 0
    while chars < length:
        topic = TOPICS[n % len(TOPICS)]
        line = f"{topic}记录第{n}项须在工作日提交。"
        chars += len(line)
        lines.append(line)
        n += 1
    before = "".join(lines)[:length]
    after = "".join(lines[1:] + lines[:1])[:length]
    return before, after


def digest(value):
    return sha256(
        json.dumps(value, ensure_ascii=False, sort_keys=True).encode()
    ).hexdigest()


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("output", type=Path)
    args = cli.parse_args()
    rows = []
    for length in (500, 2000, 5000, 10000, 30000, 100000):
        before, after = fixture(length)
        for q in (1, 12):
            queries = list(TOPICS[: q - 1]) + ["无关外部问题"]
            started = perf_counter()
            reward = local_reward(before, after, queries)
            elapsed = round(1000 * (perf_counter() - started), 3)
            record = {
                "length": length,
                "queries": q,
                "ms": elapsed,
                "input_sha256": digest([before, after, queries]),
                "result_sha256": digest(reward),
            }
            rows.append(record)
            print(length, q, elapsed, flush=True)
    with args.output.open("x", encoding="utf8") as stream:
        json.dump(rows, stream, indent=2)


if __name__ == "__main__":
    main()
