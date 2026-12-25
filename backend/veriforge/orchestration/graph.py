from __future__ import annotations

from typing import Literal, NotRequired, TypedDict
from uuid import UUID

from langgraph.graph import END, START, StateGraph
from langgraph.types import interrupt

from veriforge.agents.runtime import AgentRuntime
from veriforge.agents.schemas import (
    AgentContext,
    AgentProvenance,
    AgentReport,
    Diagnosis,
    RemediationProposal,
)

GRAPH_VERSION = "lakeguard-agent-v1"


class AgentWorkflowState(TypedDict):
    run_id: str
    context: AgentContext
    graph_version: NotRequired[str]
    diagnosis: NotRequired[Diagnosis]
    proposal: NotRequired[RemediationProposal]
    report: NotRequired[AgentReport]
    agent_records: NotRequired[list[AgentProvenance]]
    mode: NotRequired[Literal["rules", "model"]]


class ApprovalWaitState(TypedDict):
    run_id: str
    graph_version: str
    proposal_id: str
    revision: int
    proposal_hash: str
    acknowledgement_id: NotRequired[str]


def build_agent_workflow(runtime: AgentRuntime, *, checkpointer: object | None = None):
    """Build deterministic routing over pure inference nodes; no node publishes or mutates data."""

    builder = StateGraph(AgentWorkflowState)

    async def investigate(state: AgentWorkflowState) -> dict:
        if UUID(state["run_id"]) != state["context"].run_id:
            raise ValueError("workflow run ID does not match the typed agent context")
        execution = await runtime.invoke("investigator", state["context"])
        return {
            "diagnosis": execution.output,
            "agent_records": [execution.provenance],
            "mode": execution.provenance.mode,
            "graph_version": GRAPH_VERSION,
        }

    def route_after_investigation(state: AgentWorkflowState) -> str:
        # Routing follows the deterministic profiler's issue IDs, never model confidence/output.
        return "remediate" if state["context"].issue_ids else "report"

    async def remediate(state: AgentWorkflowState) -> dict:
        execution = await runtime.invoke("remediator", state["context"])
        return {
            "proposal": execution.output,
            "agent_records": [*state.get("agent_records", []), execution.provenance],
        }

    async def report(state: AgentWorkflowState) -> dict:
        execution = await runtime.invoke("reporter", state["context"])
        return {
            "report": execution.output,
            "agent_records": [*state.get("agent_records", []), execution.provenance],
        }

    builder.add_node("investigate", investigate)
    builder.add_node("remediate", remediate)
    builder.add_node("report", report)
    builder.add_edge(START, "investigate")
    builder.add_conditional_edges(
        "investigate", route_after_investigation, {"remediate": "remediate", "report": "report"}
    )
    builder.add_edge("remediate", "report")
    builder.add_edge("report", END)
    return builder.compile(checkpointer=checkpointer)


def build_approval_wait_graph(*, checkpointer: object | None = None):
    """Separate, side-effect-free interrupt graph; persistence happens before this graph starts."""

    builder = StateGraph(ApprovalWaitState)

    def wait_for_acknowledgement(state: ApprovalWaitState) -> dict[str, str]:
        if state["graph_version"] != GRAPH_VERSION:
            raise ValueError("pending run graph version is incompatible; recovery is required")
        acknowledgement = interrupt(
            {
                "proposal_id": state["proposal_id"],
                "revision": state["revision"],
                "proposal_hash": state["proposal_hash"],
            }
        )
        if not isinstance(acknowledgement, dict):
            raise ValueError("resume requires an acknowledgement object")
        acknowledgement_id = acknowledgement.get("acknowledgement_id")
        if not isinstance(acknowledgement_id, str) or not acknowledgement_id:
            raise ValueError("resume acknowledgement identifier is required")
        # The acknowledgement is only a lookup key. The worker must load authority from its DB.
        return {"acknowledgement_id": acknowledgement_id}

    builder.add_node("await_decision", wait_for_acknowledgement)
    builder.add_edge(START, "await_decision")
    builder.add_edge("await_decision", END)
    return builder.compile(checkpointer=checkpointer)


def approval_thread_id(run_id: UUID) -> str:
    return str(run_id)
