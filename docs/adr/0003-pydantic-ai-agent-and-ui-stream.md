# 3. One Pydantic AI agent serves the chat UI and the eval

Status: accepted

## Context

The UI needs a streamed answer in the AI SDK UI message stream (contract C3). The eval needs the
same answers so citation correctness measures what a user actually sees. The project avoids
a hand-written stream encoder and hand-written spans an SDK can produce.

## Decision

The answering path is a Pydantic AI agent with one tool, `search_docs`, that calls the
`Retriever` port. `POST /api/chat` serves it through `VercelAIAdapter.dispatch_request`
(SDK version 7 wire format). The eval runs the same agent through `PydanticAIAnswerer`. The
fake model is a Pydantic AI `FunctionModel` that calls the tool, then quotes the passage
sentence with the most question terms, cited as `[n]`. Real models use `OpenAIChatModel` with a
configurable base URL and key (contract C4).

## Consequences

The UI shows the tool output as numbered passages, so citations open the exact passage without
an extra endpoint round trip, and `GET /api/passages/{id}` confirms it against the index. The
fake is extractive, so its faithfulness is close to 1 by construction; the faithfulness number
is meaningful only with a real model and the LLM judge.
