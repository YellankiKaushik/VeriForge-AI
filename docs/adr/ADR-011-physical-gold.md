# ADR 011 — Physical sales Gold tables

## Decision

For contracts with `order_id`, `customer_id` and a required decimal `amount`, publish a physical Gold Iceberg table after Silver verification. Each version contains an order count, total amount, source Silver snapshot ID and source candidate hash. Other contracts currently have no Gold transformation.

The worker independently compares the Python sum with a fixed DuckDB aggregate over the verified Silver snapshot. Gold uses its own durable publication ledger and the same snapshot reconciliation protocol as Silver. The run becomes successful only after both required publications complete.

## Consequences

Silver and Gold commits are separate catalog transactions. A crash can leave Silver ahead of Gold. Recovery reads the committed Silver version and reconciles or completes the Gold operation using the original intent. An admitted write with no verifiable snapshot remains blocked for operator investigation. Historical Gold rows retain their Silver lineage.

Evidence is in `tests/test_gold_publication.py` and `tests/test_worker_crash_recovery.py`.
