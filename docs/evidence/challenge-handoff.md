# VeriForge AI challenge handoff

The deterministic command below ran locally with synthetic sales data. Exit 0, 6.27 seconds. The timestamp is emitted by the application in IST. Snapshot IDs change on each run.

```powershell
backend\.venv\Scripts\python.exe -m lakeguard.demo --provider rules --summary
```

```text
VeriForge AI | Synthetic sales | 2026-12-25 16:24:13 IST
Sales v1: raw 10 | duplicates removed 2 | missing rows 1 | quarantined 1 | published 7 | Silver 1691243075869864660
Sales v2: raw 8 | duplicates removed 0 | missing rows 0 | quarantined 0 | published 8 | Silver 522500436337771302
Historical Silver: 7 rows | total 280.00
Current Silver:    8 rows | total 370.00
Gold 237835142534917012 | Silver 1691243075869864660 | total 280.00
Gold 6500087297912069150 | Silver 522500436337771302 | total 370.00
Provider: rules
```

The full backend suite passed 84 tests with 9 PyIceberg warnings. The standard browser suite passed 3 tests and skipped 3 opt-in tests. The outage and visual tests were run separately. See [release verification](rebrand-release.md) for commands, exclusions and limitations. The rules demo performs no LLM inference.

For the submission, run the command in Codex Desktop and capture the actual prompt and result with the visible date and time in one readable image under 10 MB. Exclude personal information. The text above and the application gallery do not replace that genuine screenshot. See [event notes](../event.md).
