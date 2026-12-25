# Runtime inference verification

On 2026-12-24, Ollama 0.34.4 was started locally with cloud access disabled and the existing `qwen2.5:0.5b` model. The server used `127.0.0.1:11435` and the project model directory. No model was downloaded. The server was stopped after the run.

From `backend`, the following command exited 0.

```powershell
$env:LAKEGUARD_OLLAMA_BASE_URL = 'http://127.0.0.1:11435'
$env:LAKEGUARD_AGENT_TIMEOUT_SECONDS = '60'
$env:LAKEGUARD_AGENT_PROVIDER = 'ollama'
.\.venv\Scripts\python.exe -m lakeguard.demo --provider ollama --model qwen2.5:0.5b
```

The synthetic sales v1 run `841b9e46-c212-492e-a018-3f1b6627e944` recorded successful structured model outputs for all three roles.

| Role | Provider | Model | Outcome | Recorded latency |
|---|---|---|---|---:|
| Investigator | Ollama | qwen2.5:0.5b | SUCCESS | 4,281 ms |
| Remediator | Ollama | qwen2.5:0.5b | SUCCESS | 125 ms |
| Reporter | Ollama | qwen2.5:0.5b | SUCCESS | 640 ms |

For the clean v2 run `30e51513-6075-429d-8709-6e2cfc203e51`, the model reporter returned an unverified count after 421 ms. The runtime recorded `UNVERIFIED_REPORT_COUNTS` and used successful rules-based investigator and reporter outputs. The remediator was skipped for clean input. The demo completed through fallback. These are individual recorded call durations, not throughput benchmarks.

The report was written at 23:17:51 IST. The local generated report remains under the ignored `var/demos` directory. The existing provider-outage browser test exercises an unavailable loopback provider separately.
