"""Supplemental full drafts, separate from the common-model six-arm panel."""

import os
import sys
from pathlib import Path

from geo.studio.bt5_gateway import atomic
from geo.studio.bt5_language import analyze, propose
from scripts.bt5_articles import execute
from scripts.bt5_evaluate import model_row
from scripts.rd2_audit225 import read
from scripts.rd4_models441 import serial


def run(root):
    prior = root.parent / "GEO-AUTONOMOUS-RD-004"
    folder = next(root.glob("14_*")) / "generation"
    ver = read(prior / "protocols/RD4-P1/model_manifest.json")["qwen3_8b"]

    def work(name, client):
        if name != "qwen3_8b":
            return
        for doc in read(folder / "panel.json"):
            k = doc["id"]
            if k.startswith("S") and not k.endswith("0"):
                continue
            if k.startswith("S"):
                proposals = [
                    propose(client, name, ver, doc["text"], q, folder / "cache")[
                        "response"
                    ]["parsed"]
                    or {}
                    for q in doc["questions"]
                ]
            else:
                dev = int(k[1:]) <= 48
                panel = next(root.glob("05_*")) / ("dev" if dev else "history")
                proposals = [
                    model_row(
                        panel, name if dev else "qwen25_15b", k, j, doc["text"], q
                    )[0]
                    for j, q in enumerate(doc["questions"])
                ]
            graph = analyze(doc["text"], doc["questions"], proposals=proposals)
            x = execute(doc, "E", graph, client, name, ver, folder / "cache")
            x["arm"] = "STRONG"
            atomic(folder / (k + "-STRONG.json"), x)
            print(k, x["complete"], len(x["text"] or ""), x["reason"], flush=True)
            if any(r["status"] == "unavailable" for r in x["receipts"]):
                raise RuntimeError("model unavailable")

    serial(prior, Path(os.environ["GEO_MVP_SMALL_MODEL"]), work)


if __name__ == "__main__":
    run(Path(sys.argv[1]))
