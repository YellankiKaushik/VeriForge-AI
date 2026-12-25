from __future__ import annotations

import asyncio
import time
from dataclasses import dataclass
from typing import Any, Generic, TypeVar

from pydantic import BaseModel, ValidationError

from veriforge.agents.providers import (
    MAX_CONTEXT_BYTES,
    MAX_OUTPUT_BYTES,
    PROMPT_VERSION,
    AgentRole,
    ProviderError,
    ProviderResult,
    StructuredProvider,
    assert_reference_bounds,
    schema_for_role,
)
from veriforge.agents.schemas import AgentContext, AgentProvenance

OutputType = TypeVar("OutputType", bound=BaseModel)


class AgentCallError(RuntimeError):
    def __init__(self, code: str, attempts: int, provenance: AgentProvenance | None = None) -> None:
        super().__init__(code)
        self.code = code
        self.attempts = attempts
        self.provenance = provenance


@dataclass(frozen=True)
class AgentExecution(Generic[OutputType]):
    output: OutputType
    provenance: AgentProvenance


class AgentRuntime:
    def __init__(
        self,
        provider: StructuredProvider,
        *,
        timeout_seconds: float = 60,
        max_attempts: int = 2,
    ) -> None:
        if timeout_seconds <= 0 or timeout_seconds > 60:
            raise ValueError("agent call timeout must be between 0 and 60 seconds")
        if max_attempts < 1 or max_attempts > 2:
            raise ValueError("agent runtime allows one or two attempts")
        self.provider = provider
        self.timeout_seconds = timeout_seconds
        self.max_attempts = max_attempts

    async def invoke(self, role: AgentRole, context: AgentContext) -> AgentExecution[Any]:
        schema = schema_for_role(role)
        if len(context.model_dump_json().encode("utf-8")) > MAX_CONTEXT_BYTES:
            raise AgentCallError("CONTEXT_LIMIT", 0)
        attempts = 0
        start = time.monotonic()
        failure_code = "PROVIDER_FAILURE"
        input_tokens: int | None = None
        output_tokens: int | None = None
        while attempts < self.max_attempts:
            attempts += 1
            try:
                provider_result = await asyncio.wait_for(
                    self.provider.generate(role, context, schema, self.timeout_seconds),
                    timeout=self.timeout_seconds,
                )
                if isinstance(provider_result, ProviderResult):
                    result = provider_result.value
                    input_tokens = provider_result.input_tokens
                    output_tokens = provider_result.output_tokens
                else:
                    result = provider_result
                validated = schema.model_validate(
                    result.model_dump() if isinstance(result, BaseModel) else result
                )
                assert_reference_bounds(role, validated, context)
                if len(validated.model_dump_json().encode("utf-8")) > MAX_OUTPUT_BYTES:
                    raise ProviderError("OUTPUT_LIMIT")
                latency_ms = max(0, int((time.monotonic() - start) * 1000))
                provenance = AgentProvenance(
                    role=role,
                    provider=self.provider.name,
                    model=self.provider.model_name,
                    prompt_version=PROMPT_VERSION,
                    mode=self.provider.mode,
                    latency_ms=latency_ms,
                    attempts=attempts,
                    input_tokens=input_tokens,
                    output_tokens=output_tokens,
                    outcome="SUCCESS",
                )
                return AgentExecution(output=validated, provenance=provenance)
            except TimeoutError:
                failure_code = "PROVIDER_TIMEOUT"
            except ProviderError as exc:
                failure_code = exc.code
                if failure_code.startswith("UNKNOWN_") or failure_code in {
                    "OPERATION_NOT_ALLOWLISTED",
                    "UNVERIFIED_REPORT_COUNTS",
                    "UNVERIFIED_DECISION_STATUS",
                    "UNVERIFIED_SNAPSHOT_REFERENCE",
                }:
                    break
            except (ValidationError, TypeError, ValueError):
                failure_code = "INVALID_STRUCTURED_OUTPUT"
            except Exception:
                # Do not persist or surface provider exception text; it may contain request data.
                failure_code = "PROVIDER_FAILURE"
        provenance = AgentProvenance(
            role=role,
            provider=self.provider.name,
            model=self.provider.model_name,
            prompt_version=PROMPT_VERSION,
            mode=self.provider.mode,
            latency_ms=max(0, int((time.monotonic() - start) * 1000)),
            attempts=attempts,
            outcome="FAILED",
            error_code=failure_code,
        )
        raise AgentCallError(failure_code, attempts, provenance)
