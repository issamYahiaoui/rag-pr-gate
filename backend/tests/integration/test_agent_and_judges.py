from pydantic_ai.messages import ModelMessage, ModelResponse, ToolCallPart
from pydantic_ai.models.function import AgentInfo, FunctionModel

from rag_pr_gate.adapters.fake_embedder import HashingEmbedder
from rag_pr_gate.adapters.fake_model import NO_ANSWER, compose_answer, fake_chat_model
from rag_pr_gate.adapters.hybrid_retriever import HandRolledHybridRetriever
from rag_pr_gate.adapters.judges import LLMJudge, OverlapJudge
from rag_pr_gate.adapters.qdrant_store import QdrantVectorStore
from rag_pr_gate.adapters.rag_agent import Passage, PydanticAIAnswerer, build_rag_agent
from rag_pr_gate.domain.citations import parse_citations
from rag_pr_gate.domain.models import Answer, Chunk

CHUNKS = [
    Chunk("d.md#0", "d.md", "Proxies are set with the proxy argument.", 0, 41),
    Chunk(
        "d.md#1",
        "d.md",
        "The default timeout is five seconds. It applies to network inactivity.",
        41,
        110,
    ),
]


async def _answerer() -> PydanticAIAnswerer:
    retriever = HandRolledHybridRetriever(
        HashingEmbedder(), QdrantVectorStore.connect(":memory:", "a", 256)
    )
    await retriever.index(CHUNKS)
    return PydanticAIAnswerer(build_rag_agent(fake_chat_model(), retriever, 2), retriever)


async def test_agent_answers_with_a_citation_to_the_retrieved_passage() -> None:
    answer = await (await _answerer()).answer("What is the default timeout?")
    assert answer.text == "The default timeout is five seconds. [1]"
    assert [c.chunk_id for c in answer.cited_chunks] == ["d.md#1"]


def test_compose_answer_quotes_plain_prose() -> None:
    passage = Passage(
        n=2, chunk_id="x", doc_id="x", heading="", text="* The **connect** timeout applies."
    )
    assert compose_answer("connect timeout", [passage]) == "The connect timeout applies. [2]"


def test_compose_answer_without_overlap_declines() -> None:
    passage = Passage(n=1, chunk_id="x", doc_id="x", heading="", text="Unrelated words.")
    assert compose_answer("timeouts?", [passage]) == NO_ANSWER


async def test_overlap_judge() -> None:
    judge = OverlapJudge()
    supported = Answer("The default timeout is five seconds. [1]", (CHUNKS[1],))
    supported = Answer(
        supported.text, supported.passages, parse_citations(supported.text, supported.passages)
    )
    assert await judge.faithfulness("q", supported) == 1.0
    invented = Answer("Bananas are yellow fruit. [1]", (CHUNKS[1],))
    invented = Answer(
        invented.text, invented.passages, parse_citations(invented.text, invented.passages)
    )
    assert await judge.faithfulness("q", invented) == 0.0
    assert await judge.faithfulness("q", Answer("no cites", (CHUNKS[1],))) == 0.0


async def test_llm_judge_validates_structured_output() -> None:
    def verdict(messages: list[ModelMessage], info: AgentInfo) -> ModelResponse:
        tool = info.output_tools[0].name
        return ModelResponse(parts=[ToolCallPart(tool, {"score": 0.75, "reason": "mostly"})])

    judge = LLMJudge(FunctionModel(verdict))
    text = "Timeout is five seconds. [1]"
    answer = Answer(text, (CHUNKS[1],), parse_citations(text, (CHUNKS[1],)))
    assert await judge.faithfulness("q", answer) == 0.75
