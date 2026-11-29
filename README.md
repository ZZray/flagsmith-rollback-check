# Flagsmith rollback check

Use a CI exit code to catch a rollback that leaves a feature flag enabled. The Flagsmith CLI reads three environment documents. The Flagsmith Python SDK evaluates `installer_retry` and checks that the rollback restored both the enabled state and the baseline value.

[Watch the 23-second Windows demo](https://github.com/ZZray/flagsmith-rollback-check/releases/tag/v0.1.0) to see both the successful rollback and the failure case.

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

## Export a JUnit report

Run the verifier with `--junit` to let a CI runner collect the result. The report directory must already exist.

```powershell
python verify_rollout.py baseline.json rollout.json rollback.json --flag installer_retry --value bounded --junit rollout-results.xml
```

The report records the baseline, rollout and rollback checks when all three snapshots can be read. A mismatch is a JUnit failure and exits 1. An unreadable snapshot is a JUnit error and exits 2. A successful check exits 0. The XML omits snapshot paths and flag values. In CI, configure report collection to run even if the verifier exits nonzero.

QA Sphere links uploaded results to existing test cases through case markers. Map the report to your authorized project before uploading. This example was verified locally with the bundled snapshots. [QA Sphere result-upload documentation](https://qasphere.com/docs/integrations/result-upload/)

## Verify against a self-hosted Flagsmith server

The [live integration workflow](.github/workflows/live-flagsmith.yml) starts a disposable, loopback-only Flagsmith server and creates a test flag. The official CLI captures a disabled baseline, enables the flag with a new value, then restores the baseline. The verifier rejects the still-enabled state with exit code 1 and accepts the restored state with exit code 0. The job removes the containers and their test data.

[Successful integration run](https://github.com/ZZray/flagsmith-rollback-check/actions/runs/46182738011). This run used a GitHub-hosted Linux runner with CLI 2.0.0 and Python SDK 6.6.0. The Windows recording uses the synthetic local demo. The integration covers one environment-level flag on the disposable server.

## Fixed-price rollback verification pilot

CNY 900 for one Flagsmith flag in one authorized non-production environment. Provide the expected baseline, rollout value and rollback state. I'll deliver a rerunnable CI check, a diagnostic report and one round of acceptance fixes. Plan for two business days after agreeing on the CI runner, scope and sample inputs.

The demo uses a synthetic environment to prove that the check can catch a flag left enabled. Identity overrides, segments and direct changes to your Flagsmith environment require separate scope. You can run the check on your side and share only redacted output.

[Ask about a paid pilot](https://tally.so/r/EqW6ko?entry=flagsmith_rollback) with your runner and expected state. Please keep API keys, environment documents and payment details out of the form. We agree the payment method and acceptance criteria before work starts.

If you prefer to start on GitHub, [open a public pilot inquiry](https://github.com/ZZray/flagsmith-rollback-check/issues/new?title=Rollback%20verification%20pilot%20inquiry). A short note about your CI runner and whether your test environment is hosted or self-hosted is enough. Keep company details, flag names, logs and credentials out of the public issue.

中文合作可在 [GitHub 公开咨询](https://github.com/ZZray/flagsmith-rollback-check/issues/new?title=Flagsmith%20%E5%9B%9E%E6%BB%9A%E9%AA%8C%E6%94%B6%E8%AF%95%E5%8D%95)。900 元试单覆盖一个测试环境的一条开关，交付可复跑的 CI 检查、问题报告和一次复查。公开留言只需说明 CI 环境类型和想核对的结果，付款、交付和保密事项另行沟通。
