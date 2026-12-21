"""Compose entry point for migration or integration tests."""

import argparse
import os
import subprocess
import sys

from sqlalchemy.engine import URL


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "command", nargs="?", choices=("migrate", "test"), default="migrate"
    )
    command = parser.parse_args().command
    variable = (
        "GEO_DATABASE_URL" if command == "migrate" else "GEO_TEST_ADMIN_DATABASE_URL"
    )
    env = os.environ.copy()
    if not env.get(variable):
        settings = (
            "POSTGRES_USER",
            "POSTGRES_PASSWORD",
            "POSTGRES_HOST",
            "POSTGRES_DB",
        )
        if any(not env.get(key) for key in settings):
            parser.error(
                f"Set {variable} or the Compose PostgreSQL connection variables."
            )
        env[variable] = URL.create(
            "postgresql+psycopg",
            username=env["POSTGRES_USER"],
            password=env["POSTGRES_PASSWORD"],
            host=env["POSTGRES_HOST"],
            database=env["POSTGRES_DB"],
        ).render_as_string(hide_password=False)
    if command == "migrate":
        args = ["alembic", "upgrade", "head"]
    else:
        args = ["pytest", "-q", "-p", "no:cacheprovider"]
    raise SystemExit(
        subprocess.run([sys.executable, "-m", *args], env=env, check=False).returncode
    )


if __name__ == "__main__":
    main()
