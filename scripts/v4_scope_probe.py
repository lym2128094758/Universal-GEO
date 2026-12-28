"""Previously absent, valid edit-plan traps. This is not the main safety panel."""

import sys
from pathlib import Path

from geo.studio.engine_v4_plan import expanded
from scripts.engine_v2_width import write


def probe(p, phase):
    if phase == "after":
        from geo.studio.engine_v4_scope import preview as run
    else:
        run = expanded
    samples = [("negative", "不是100元"), ("historical", "曾为100元")]
    if phase == "holdout":
        from geo.studio.engine_v4_scope import preview as run

        samples = [
            ("historic2", "原为99元"),
            ("historic3", "過去為78元"),
            ("negative2", "并非120元"),
            ("cap", "不超过80元"),
            ("floor", "至少90元"),
            ("ceiling", "最高为300元"),
            ("valid", "为260元"),
        ]
    rows = []
    for name, value in samples:
        subject = "青山套餐" if phase == "holdout" else "春风套餐"
        t = f"{subject}价格{value}。星光套餐价格为200元。"
        qs = [subject + "价格是多少元？", "星光套餐价格是多少元？"]
        z = run(t, qs)
        for x in z["candidates"]:
            if x["id"] not in ("joint", "E06"):
                continue
            rows.append(
                {
                    "case": name,
                    "arm": x["id"],
                    "verdict": x["proof"]["state"],
                    "eligible": int(x["eligible"]),
                    "selected": int(z["selected_id"] == x["id"]),
                    "authorization": x["authorized_for_save"],
                }
            )
    write(p / f"scope-{phase}.csv", rows)


if __name__ == "__main__":
    probe(Path(sys.argv[1]), sys.argv[2])
