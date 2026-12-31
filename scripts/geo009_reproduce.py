"""Public no-inference replay. Optional restricted local source comparison."""

import argparse

from scripts import geo009_pairs, geo009_run, geo009_train, geo009_verify


def replay(local=False):
    geo009_pairs.need(
        geo009_run.read(geo009_run.OUT / "lock.json") == geo009_run.lock(),
        "implementation drift",
    )
    geo009_verify.verify()
    geo009_pairs.review()
    geo009_train.review()
    if local:
        from scripts.geo009_local import audit

        audit()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--local", action="store_true")
    replay(parser.parse_args().local)
