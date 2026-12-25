"""Run each LakeGuard role against a local Ollama model and report actual provenance."""

import argparse
import asyncio
import json
from uuid import uuid4

from lakeguard.agents.providers import OllamaStructuredProvider
from lakeguard.agents.runtime import AgentCallError, AgentRuntime
from lakeguard.agents.schemas import AgentContext


async def check_model(model: str) -> int:
    provider = OllamaStructuredProvider.from_config(
        model_name=model, request_timeout_seconds=60
    )
    runtime = AgentRuntime(provider, timeout_seconds=60, max_attempts=2)
    context = AgentContext(
        run_id=uuid4(),
        issue_ids=["field:customer_id:required"],
        evidence_refs=["profile:counts"],
        contract_fields=["customer_id"],
        allowed_operations=["quarantine_by_rule"],
        aggregate_counts={"raw_rows": 10, "candidate_rows": 7},
        decision_status="PENDING",
    )
    failures = 0
    for role in ("investigator", "remediator", "reporter"):
        try:
            result = await runtime.invoke(role, context)
            provenance = result.provenance
        except AgentCallError as exc:
            failures += 1
            provenance = exc.provenance
        print(
            json.dumps(
                provenance.model_dump(mode="json")
                if provenance
                else {"error": "no_provenance"}
            )
        )
    return int(failures > 0)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", required=True)
    args = parser.parse_args()
    raise SystemExit(asyncio.run(check_model(args.model)))
