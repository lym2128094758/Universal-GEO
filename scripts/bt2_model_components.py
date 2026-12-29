"""Optional local model test of proposing evidence slots for component rendering."""

import json
import os
import sys
from pathlib import Path

from geo.build_strategy import fingerprint
from geo.studio.bt2_assembly import assemble
from geo.studio.bt2_components import diagnostics
from geo.studio.engine_v3_guard import spans
from geo.studio.fix001_eligibility import Scope
from scripts.bt2_components import DOCS
from scripts.core002_generate import cached
from scripts.engine_v2_width import write
from scripts.rd2_audit225 import read
from scripts.rd4_models441 import serial


def main(out, prior):
    pins = read(prior / "protocols/RD4-P1/model_manifest.json")

    def execute(name, client):
        if name != "qwen25_15b":
            return
        rows = []
        seen = set()
        for case, source, qs in DOCS:
            _, _, spec = diagnostics(source, qs, case, spans(source))
            for rec in spec:
                kind = rec["component"]
                if kind in seen:
                    continue
                seen.add(kind)
                a, b = rec["ranges"][0]
                quote = source[a:b]
                message = (
                    "任务是从原文逐字选出指定组件的证据。不得改写或增加任何内容。严格输出 JSON 对象，唯一字段为 text。原文证据："
                    + quote
                )
                response = cached(out, client, pins[name], "geo", message, 256, kind)
                answer = {}
                try:
                    answer = json.loads(response["raw"])
                except (ValueError, TypeError):
                    pass
                accept = (
                    isinstance(answer, dict)
                    and set(answer) == {"text"}
                    and answer["text"] == quote
                    and response["finish"] == "stop"
                )
                verdict = (
                    assemble(
                        source,
                        qs,
                        [rec["id"]],
                        Scope(fingerprint(source), True, True, True),
                        spans(source),
                    )
                    if accept
                    else None
                )
                rows.append(
                    {
                        "component": kind,
                        "case": case,
                        "exact_model_evidence": int(accept),
                        "replayed": int(bool(verdict and verdict["restored"])),
                        "l3": int(
                            bool(verdict and verdict["qualification"]["recommend"])
                        ),
                        "tokens": response["usage"]["total_tokens"],
                        "seconds": response["elapsed"],
                        "cache": int(response["hit"]),
                    }
                )
        assert len(seen) == 12
        write(out / "model-components.csv", rows)
        print(rows)

    serial(prior, Path(os.environ["GEO_MVP_SMALL_MODEL"]), execute)


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]))
