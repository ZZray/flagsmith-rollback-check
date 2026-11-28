"""Verify release gates against the job's isolated, disposable Flagsmith instance."""

import json
import os
from pathlib import Path
import secrets
import subprocess
import sys
from tempfile import TemporaryDirectory
from urllib.error import HTTPError
from urllib.request import Request, urlopen


BASE_URL = "http://localhost:8000"
FLAG = "installer_retry"
ENVIRONMENT = "CI Verification"


def api(path, payload=None, token=None):
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = f"Token {token}"
    data = None if payload is None else json.dumps(payload).encode()
    try:
        with urlopen(Request(f"{BASE_URL}{path}", data=data, headers=headers), timeout=15) as response:
            return json.load(response)
    except HTTPError as exc:
        raise SystemExit(f"Local Flagsmith request {path} returned HTTP {exc.code}.") from None


def main():
    version = api("/version/")
    if version["self_hosted_data"]["has_users"]:
        raise SystemExit("Expected an unused, disposable Flagsmith instance.")
    print("Self-hosted Flagsmith version:", version.get("version", "not reported"), flush=True)

    password = f"Disposable!{secrets.token_urlsafe(24)}1"
    token = api("/api/v1/auth/users/", {
        "email": "qa-fixture@example.com", "password": password, "re_password": password,
        "first_name": "QA", "last_name": "Fixture", "superuser": True,
    })["key"]
    organisation = api("/api/v1/organisations/", {"name": "Integration QA"}, token)["id"]
    project = str(api("/api/v1/projects/", {"name": "Rollback", "organisation": organisation}, token)["id"])
    environment_key = api("/api/v1/environments/", {"name": ENVIRONMENT, "project": int(project)}, token)["api_key"]
    key = api(f"/api/v1/organisations/{organisation}/master-api-keys/", {
        "name": "Disposable CI CLI", "is_admin": True,
    }, token)["key"]
    env = {**os.environ, "FLAGSMITH_API_URL": BASE_URL, "FLAGSMITH_API_KEY_localhost_8000": key}
    common = ["--project", project, "--no-input"]

    def cli(*args):
        result = subprocess.run(["flagsmith", *args, *common], env=env,
                                capture_output=True, text=True, timeout=30)
        if result.returncode:
            detail = result.stderr.replace(environment_key, "[environment]").replace(key, "[key]")
            raise SystemExit(f"Local Flagsmith CLI failed: {detail.strip()}")

    def capture(destination):
        subprocess.run([sys.executable, "capture_snapshot.py", ENVIRONMENT, FLAG,
                        str(destination), "--project", project], env=env, check=True, timeout=35)

    def verify(before, rollout, rollback, expected):
        result = subprocess.run([sys.executable, "verify_rollout.py", str(before), str(rollout),
                                 str(rollback), "--flag", FLAG, "--value", "bounded"], timeout=20)
        if result.returncode != expected:
            raise SystemExit(f"Expected gate status {expected}, got {result.returncode}.")

    with TemporaryDirectory() as directory:
        before, rollout, rollback = (Path(directory) / f"{name}.json"
                                      for name in ("before", "rollout", "rollback"))
        cli("feature", "create", FLAG, "--value", "legacy")
        capture(before)
        cli("flag", "update", FLAG, "--enable", "--value", "bounded", "--environment", environment_key, "--yes")
        capture(rollout)
        verify(before, rollout, rollout, expected=1)
        cli("flag", "update", FLAG, "--disable", "--value", "legacy", "--environment", environment_key, "--yes")
        capture(rollback)
        verify(before, rollout, rollback, expected=0)


if __name__ == "__main__":
    main()
