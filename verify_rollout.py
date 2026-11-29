import argparse
from contextlib import closing
import json
from pathlib import Path
from sys import stderr
from tempfile import NamedTemporaryFile
from xml.etree import ElementTree as ET

from flagsmith import Flagsmith
from flagsmith.exceptions import FlagsmithClientError
from flagsmith.offline_handlers import LocalFileHandler


def inspect_document(path: Path, flag: str) -> dict:
    with closing(Flagsmith(offline_mode=True, offline_handler=LocalFileHandler(path))) as client:
        flags = client.get_environment_flags()
        return {"enabled": flags.is_feature_enabled(flag), "value": flags.get_feature_value(flag)}


def write_junit(path: Path, checks: tuple[tuple[str, bool], ...], error: str | None) -> None:
    suite = ET.Element(
        "testsuite",
        name="Flagsmith rollout",
        tests=str(len(checks) + int(error is not None)),
        failures=str(sum(not passed for _, passed in checks)),
        errors=str(int(error is not None)),
    )
    for name, passed in checks:
        case = ET.SubElement(suite, "testcase", classname="flagsmith.rollout", name=name)
        if not passed:
            ET.SubElement(case, "failure", message="Snapshot state did not match the expected rollout.")
    if error is not None:
        case = ET.SubElement(suite, "testcase", classname="flagsmith.rollout", name="Read snapshots")
        ET.SubElement(case, "error", message=error)

    temporary = None
    try:
        with NamedTemporaryFile(dir=path.parent, prefix=".junit-", delete=False) as output:
            temporary = Path(output.name)
            ET.ElementTree(suite).write(output, encoding="utf-8", xml_declaration=True)
        temporary.replace(path)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def main() -> int:
    parser = argparse.ArgumentParser(description="Verify offline Flagsmith rollout and rollback snapshots.")
    parser.add_argument("baseline", type=Path)
    parser.add_argument("rollout", type=Path)
    parser.add_argument("rollback", type=Path)
    parser.add_argument("--flag", required=True)
    parser.add_argument("--value", required=True)
    parser.add_argument("--junit", type=Path, help="Write a JUnit XML report to an existing directory.")
    args = parser.parse_args()
    snapshots = (("baseline", args.baseline), ("rollout", args.rollout), ("rollback", args.rollback))
    if args.junit is not None and args.junit.resolve() in {path.resolve() for _, path in snapshots}:
        parser.error("--junit must not point to an input snapshot")

    checks = ()
    read_error = None

    try:
        states = {
            label: inspect_document(path, args.flag)
            for label, path in snapshots
        }
    except (OSError, ValueError, KeyError, TypeError, FlagsmithClientError) as error:
        read_error = type(error).__name__
        print(json.dumps({"verified": False, "reason": read_error}))
        status = 2
    else:
        checks = (
            ("Baseline is disabled", states["baseline"]["enabled"] is False),
            ("Rollout has the requested value", states["rollout"] == {"enabled": True, "value": args.value}),
            ("Rollback matches baseline", states["rollback"] == states["baseline"]),
        )
        verified = all(passed for _, passed in checks)
        print(json.dumps({"verified": verified, "flag": args.flag, "states": states}, indent=2))
        status = 0 if verified else 1

    if args.junit is not None:
        try:
            write_junit(args.junit, checks, read_error)
        except OSError as error:
            print(f"Could not write the JUnit report: {error}", file=stderr)
            return 2
    return status


if __name__ == "__main__":
    raise SystemExit(main())
