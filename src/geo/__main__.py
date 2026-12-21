"""Print local package metadata for the WP01 smoke check."""

import json
from importlib.metadata import version
from platform import python_version


def main() -> None:
    print(
        json.dumps(
            {
                "project": "universal-geo",
                "version": version("universal-geo"),
                "python": python_version(),
            }
        )
    )


if __name__ == "__main__":
    main()
