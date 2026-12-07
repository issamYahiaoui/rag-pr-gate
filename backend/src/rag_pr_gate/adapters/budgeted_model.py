"""A Pydantic AI model wrapper that checks the monthly budget before each request and charges
the tokens the provider reports after it."""

from __future__ import annotations

from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from typing import Any

from pydantic_ai import RunContext
from pydantic_ai.messages import ModelMessage, ModelResponse
from pydantic_ai.models import Model, ModelRequestParameters, StreamedResponse
from pydantic_ai.models.wrapper import WrapperModel
from pydantic_ai.settings import ModelSettings

from rag_pr_gate.application.budget import BudgetGuard


class BudgetedModel(WrapperModel):
    def __init__(self, wrapped: Model, guard: BudgetGuard) -> None:
        super().__init__(wrapped)
        self.guard = guard

    async def request(
        self,
        messages: list[ModelMessage],
        model_settings: ModelSettings | None,
        model_request_parameters: ModelRequestParameters,
    ) -> ModelResponse:
        self.guard.ensure_available()
        response = await super().request(messages, model_settings, model_request_parameters)
        self.guard.charge_chat(response.usage.input_tokens, response.usage.output_tokens)
        return response

    @asynccontextmanager
    async def request_stream(
        self,
        messages: list[ModelMessage],
        model_settings: ModelSettings | None,
        model_request_parameters: ModelRequestParameters,
        run_context: RunContext[Any] | None = None,
    ) -> AsyncGenerator[StreamedResponse]:
        self.guard.ensure_available()
        async with super().request_stream(
            messages, model_settings, model_request_parameters, run_context
        ) as stream:
            try:
                yield stream
            finally:  # charge what was streamed, even when the client hung up
                usage = stream.usage
                self.guard.charge_chat(usage.input_tokens, usage.output_tokens)
