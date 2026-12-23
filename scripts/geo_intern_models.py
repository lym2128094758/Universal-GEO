"""Read-only catalogue probe. No inference calls are available from this command."""

import argparse
import json

from geo.infrastructure.llm.adapter import ModelError
from geo.infrastructure.llm.inkstone import list_models


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--confirmed-no-charge", action="store_true")
    args = parser.parse_args()
    try:
        models = list_models(confirmed_no_charge=args.confirmed_no_charge)
    except ModelError as exc:
        raise SystemExit(exc.code) from None
    except ValueError:
        raise SystemExit("ERR_INTERN_ENDPOINT_NOT_ALLOWED") from None
    print(json.dumps({"account_model_ids": models}, ensure_ascii=False))


if __name__ == "__main__":
    main()
