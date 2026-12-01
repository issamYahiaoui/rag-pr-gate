import json

import httpx2

from rag_pr_gate.adapters.pydantic_ai_embedder import OpenAICompatibleEmbedder


async def test_embedder_calls_the_configured_base_url() -> None:
    seen: list[str] = []

    def handler(request: httpx2.Request) -> httpx2.Response:
        seen.append(str(request.url))
        raw: object = json.loads(request.content)["input"]
        inputs: list[object] = raw if isinstance(raw, list) else [raw]  # pyright: ignore[reportUnknownVariableType]
        data = [
            {"object": "embedding", "index": i, "embedding": [0.1, 0.2, 0.3]}
            for i in range(len(inputs))
        ]
        return httpx2.Response(
            200,
            json={
                "object": "list",
                "data": data,
                "model": "m",
                "usage": {"prompt_tokens": 1, "total_tokens": 1},
            },
        )

    client = httpx2.AsyncClient(transport=httpx2.MockTransport(handler))
    embedder = OpenAICompatibleEmbedder("m", "http://gateway.test/v1", "k", 3, http_client=client)
    assert await embedder.embed_documents(["a", "b"]) == [[0.1, 0.2, 0.3]] * 2
    assert await embedder.embed_query("q") == [0.1, 0.2, 0.3]
    assert seen[0].startswith("http://gateway.test/v1/embeddings")
