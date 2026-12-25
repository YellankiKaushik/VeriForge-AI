# Capacity and concurrency checks

On 2026-12-24, `backend\.venv\Scripts\python.exe -m pytest -q -s tests/test_capacity.py` exited 0 with 3 passed in 3.21 seconds. Eight threads submitted the same input alongside independent datasets. The queue admitted 100 runs, returned 7 duplicates and rejected the next dataset at capacity. Admission took 0.584 seconds in this synthetic run.

The parser accepted 100,000 rows and 200 columns and rejected the next row and column. The parser and exclusive worker lock checks took 0.166 seconds. An HTTP upload of exactly 26,214,400 bytes was accepted and one byte over was rejected in a 0.625 second test. These measurements include the specific test operations and do not establish sustained throughput or a production service level.

The backend release test run also exercised competing approval decisions (one durable decision, with the concurrent loser receiving a conflict), worker lease and recovery paths, duplicate publication requests, and per-dataset admission. Provider timeout behavior is covered by the runtime tests. Memory consumption and sustained multi-hour load were not measured.
