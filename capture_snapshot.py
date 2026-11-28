"""Save a single feature from a Flagsmith environment without overwriting a snapshot."""

import argparse
import json
from pathlib import Path
import subprocess
import sys

# Read through the already authenticated CLI. Filter before writing any response.
FILTER = "{feature_states: [.feature_states[] | select(.feature.name == $name)]}"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("environment", help="Environment name, not an API key")
    parser.add_argument("flag")
    parser.add_argument("snapshot", type=Path)
    parser.add_argument("--project", required=True, type=int)
    parser.add_argument("--cli", default="flagsmith")
    args = parser.parse_args()

    if args.snapshot.exists():
        print("That snapshot already exists. Choose a new path.", file=sys.stderr)
        return 2
    jq = FILTER.replace("$name", json.dumps(args.flag))
    try:
        result = subprocess.run(
            [args.cli, "environment", "document", "--project", str(args.project),
             "--no-input", "--jq", jq, "--", args.environment],
            capture_output=True, check=True, timeout=30,
        )
        states = json.loads(result.stdout)["feature_states"]
        if len(states) != 1 or states[0]["feature"]["name"] != args.flag:
            raise ValueError("Expected exactly one matching feature.")
        document = {
            "api_key": "redacted-snapshot",
            "name": "environment snapshot",
            "project": {"segments": []},
            "identity_overrides": [],
            "feature_states": states,
        }
        serialized = json.dumps(document, indent=2) + "\n"
        with args.snapshot.open("x", encoding="utf-8") as output:
            output.write(serialized)
    except subprocess.CalledProcessError:
        print("Flagsmith CLI could not read the requested environment.", file=sys.stderr)
        return 2
    except (OSError, ValueError, KeyError, TypeError, subprocess.TimeoutExpired):
        print("The feature could not be saved. Check the CLI, flag and destination.", file=sys.stderr)
        return 2
    print(f"Saved {args.flag} to {args.snapshot}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
