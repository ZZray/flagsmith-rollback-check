import argparse
from contextlib import closing
import json
from pathlib import Path

from flagsmith import Flagsmith
from flagsmith.exceptions import FlagsmithClientError
from flagsmith.offline_handlers import LocalFileHandler


def inspect_document(path: Path, flag: str) -> dict:
    with closing(Flagsmith(offline_mode=True, offline_handler=LocalFileHandler(path))) as client:
        flags = client.get_environment_flags()
        return {"enabled": flags.is_feature_enabled(flag), "value": flags.get_feature_value(flag)}


def main() -> int:
    parser = argparse.ArgumentParser(description="Verify offline Flagsmith rollout and rollback snapshots.")
    parser.add_argument("baseline", type=Path)
    parser.add_argument("rollout", type=Path)
    parser.add_argument("rollback", type=Path)
    parser.add_argument("--flag", required=True)
    parser.add_argument("--value", required=True)
    args = parser.parse_args()

    try:
        states = {
            label: inspect_document(path, args.flag)
            for label, path in (("baseline", args.baseline), ("rollout", args.rollout), ("rollback", args.rollback))
        }
    except (OSError, ValueError, KeyError, TypeError, FlagsmithClientError) as error:
        print(json.dumps({"verified": False, "reason": type(error).__name__}))
        return 2

    verified = (
        states["baseline"]["enabled"] is False
        and states["rollout"] == {"enabled": True, "value": args.value}
        and states["rollback"] == states["baseline"]
    )
    print(json.dumps({"verified": verified, "flag": args.flag, "states": states}, indent=2))
    return 0 if verified else 1


if __name__ == "__main__":
    raise SystemExit(main())
