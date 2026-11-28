# Flagsmith rollback check

Use a CI exit code to catch a rollback that leaves a feature flag enabled. The Flagsmith CLI reads three environment documents. The Flagsmith Python SDK evaluates `installer_retry` and checks that the rollback restored both the enabled state and the baseline value.

## Run the demo on Windows

Install [Flagsmith CLI 2.0.0](https://github.com/Flagsmith/flagsmith-cli/releases/tag/v2.0.0) and Python 3.10 or later. In a virtual environment, install the Python SDK and run:

```powershell
python -m pip install flagsmith==6.6.0
$cli = (Get-Command flagsmith).Source
python demo_cli.py --cli $cli
python demo_cli.py --cli $cli --leave-enabled
```

The first run exits 0. The second exits 1 because the simulated rollback leaves the flag enabled. Exit 2 indicates an input or setup error.

The demo starts an HTTP fixture on loopback. It uses the real CLI and SDK with synthetic documents and a placeholder credential. It sends no requests to Flagsmith Cloud and makes no writes to any Flagsmith environment.

## Verify your own snapshots

Use a disposable test environment with a configured Flagsmith CLI connection. Capture the same environment before rollout, after rollout, and after rollback. For example, with project ID 101:

```powershell
# Capture each file at its named stage.
python capture_snapshot.py 'Test' installer_retry baseline.json --project 101
python capture_snapshot.py 'Test' installer_retry rollout.json --project 101
python capture_snapshot.py 'Test' installer_retry rollback.json --project 101
python verify_rollout.py baseline.json rollout.json rollback.json --flag installer_retry --value bounded
```

Run these commands in a separate working directory or choose distinct paths to avoid colliding with the sample files. Capture keeps only the selected feature and refuses to overwrite an existing snapshot. Store snapshots locally with restricted access because flag values can contain internal information.

The verifier covers environment-level state. Identity and segment overrides require their own checks. The included fixture does not establish behavior against a live instance.
