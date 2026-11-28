"""Run the official Flagsmith CLI against synthetic loopback environments."""

import argparse
from contextlib import ExitStack
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import subprocess
from sys import executable, stderr
from tempfile import TemporaryDirectory
from threading import Thread
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parent
STAGES = ("baseline", "rollout", "rollback")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cli", required=True, type=Path)
    parser.add_argument("--leave-enabled", action="store_true")
    args = parser.parse_args()

    environments = [
        {"id": index, "name": stage, "api_key": f"demo-{stage}", "project": 101}
        for index, stage in enumerate(STAGES, 1)
    ]
    documents = {}
    for stage in STAGES:
        source = "rollout" if args.leave_enabled and stage == "rollback" else stage
        document = json.loads((ROOT / f"{source}.json").read_text(encoding="utf-8"))
        document["api_key"] = f"demo-{stage}"
        documents[f"/api/v1/environments/demo-{stage}/document/"] = document

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            path = urlsplit(self.path).path
            payload = environments if path == "/api/v1/environments/" else documents.get(path)
            if payload is None:
                self.send_error(404)
                return
            data = json.dumps(payload).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def log_message(self, *_args):
            pass

    with ExitStack() as stack:
        temporary = Path(stack.enter_context(TemporaryDirectory()))
        config = temporary / "flagsmith.json"
        config.write_text('{"project":101}', encoding="utf-8")
        server = stack.enter_context(ThreadingHTTPServer(("127.0.0.1", 0), Handler))
        background = Thread(target=server.serve_forever, daemon=True)
        background.start()
        stack.callback(background.join)
        stack.callback(server.shutdown)
        port = server.server_port
        env = {
            name: value for name, value in os.environ.items()
            if not name.upper().startswith("FLAGSMITH_")
        }
        env[f"FLAGSMITH_API_KEY_127_0_0_1_{port}"] = "demo.local-only"
        env["NO_PROXY"] = "127.0.0.1"
        paths = []
        for stage in STAGES:
            response = subprocess.run(
                [
                    str(args.cli.resolve()), "environment", "document", stage,
                    "--api-url", f"http://127.0.0.1:{port}", "--config-path", str(config),
                    "--no-input", "--jq", "{feature_states: .feature_states}"
                ],
                env=env, cwd=temporary, capture_output=True, check=True, timeout=15,
            )
            path = temporary / f"{stage}.json"
            minimized = json.loads(response.stdout)
            # LocalFileHandler requires an environment key; use a synthetic placeholder.
            minimized["api_key"] = "offline-fixture-only"
            minimized["name"] = stage
            minimized["project"] = {"segments": []}
            minimized["identity_overrides"] = []
            path.write_text(json.dumps(minimized), encoding="utf-8")
            paths.append(path)

        return subprocess.run(
            [
                executable, str(ROOT / "verify_rollout.py"), *map(str, paths),
                "--flag", "installer_retry", "--value", "bounded",
            ],
            check=False, timeout=15,
        ).returncode


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except subprocess.CalledProcessError as error:
        print(f"Flagsmith CLI exited with code {error.returncode}.", file=stderr)
        print(error.stderr.decode("utf-8", errors="replace").strip(), file=stderr)
    except (OSError, ValueError, subprocess.TimeoutExpired) as error:
        print(f"Demo setup failed: {error}", file=stderr)
    raise SystemExit(2)
