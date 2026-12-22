"""Run a one-shot or persistent review scan against an explicitly local database."""

import argparse
import json
from datetime import UTC, datetime
from functools import partial
from pathlib import Path
from threading import Event
from uuid import UUID

from geo.application.lifecycle_scheduler import run_scheduler, tick
from geo.infrastructure.db.session import create_db_engine, database_url


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tenant", type=UUID, required=True)
    parser.add_argument("--platform", required=True)
    parser.add_argument("--model", required=True)
    parser.add_argument("--interval", type=float, default=60)
    parser.add_argument("--loop", action="store_true")
    parser.add_argument("--pause-file", type=Path)
    options = parser.parse_args()
    url = database_url()
    if url.host not in {"127.0.0.1", "::1", "localhost"}:
        parser.error("The isolated scan runner requires a loopback database.")
    engine = create_db_engine(url)
    try:
        scan = partial(tick, engine, options.tenant, options.platform, options.model)
        stop = Event()
        run_scheduler(
            scan,
            lambda: datetime.now(UTC),
            lambda: options.pause_file is not None and options.pause_file.is_file(),
            stop.wait if options.loop else lambda _: True,
            lambda info: print(json.dumps(info), flush=True),
            interval=options.interval,
        )
    except KeyboardInterrupt:
        pass
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()
