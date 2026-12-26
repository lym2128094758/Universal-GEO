"""Check a reversible Studio migration in a disposable database only."""

import json
from argparse import ArgumentParser
from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import text

from scripts.run_pipeline099 import ROOT, offline_database

STABLE = "0026_studio"
PREVIOUS = "0025_pilot002_query"


def migration_check():
    with offline_database() as engine:
        cfg = Config(str(ROOT / "alembic.ini"))
        with engine.begin() as connection:
            connection.execute(
                text("CREATE TABLE public.preview_control (marker integer NOT NULL)")
            )
            connection.execute(text("INSERT INTO public.preview_control VALUES (120)"))

        def read():
            with engine.connect() as connection:
                assert (
                    connection.execute(
                        text("SELECT marker FROM public.preview_control")
                    ).scalar_one()
                    == 120
                )
                return connection.execute(
                    text("SELECT version_num FROM alembic_version")
                ).scalar_one()

        initial = read()
        command.downgrade(cfg, PREVIOUS)
        reverted = read()
        command.upgrade(cfg, STABLE)
        reapplied = read()
        if [initial, reverted, reapplied] != [STABLE, PREVIOUS, STABLE]:
            raise RuntimeError("unexpected preview migration sequence")
        return {"versions": [initial, reverted, reapplied], "control_roundtrip": True}


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("receipt", type=Path)
    args = parser.parse_args()
    result = migration_check()
    with args.receipt.open("x", encoding="utf8") as handle:
        handle.write(json.dumps(result, indent=2) + "\n")


if __name__ == "__main__":
    main()
