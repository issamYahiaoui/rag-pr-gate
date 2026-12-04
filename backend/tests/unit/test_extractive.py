"""The offline answerer's sentence choice: instructions for "how", statements otherwise."""

from rag_pr_gate.adapters.extractive import pick_sentence, prose_sentences

GUIDE = """## Enabling the cache

The cache is not enabled by default. A future version may enable the cache by default.

Install the extra first...

```shell
$ pip install tool[cache]
```

And then create a client with the cache enabled:

```python
client = Client(cache=True)
```
"""


def test_how_question_gets_the_instruction_and_its_one_line_snippet() -> None:
    choice = pick_sentence("How do I enable the cache?", [(1, GUIDE)])
    assert choice is not None
    assert choice.render() == (
        "Create a client with the cache enabled: `client = Client(cache=True)` [1]"
    )


def test_what_question_gets_a_statement_not_an_instruction() -> None:
    text = (
        "You can set a default timeout on a client:\n\n```python\nClient(timeout=10)\n```\n\n"
        "The default timeout is five seconds."
    )
    choice = pick_sentence("What is the default timeout?", [(1, text)])
    assert choice is not None
    assert choice.render() == "The default timeout is five seconds. [1]"


def test_adjacent_question_terms_break_a_tie_across_passages() -> None:
    first = "Timeouts are on by default for every request."
    second = "The default timeout for network inactivity is five seconds."
    choice = pick_sentence("What is the default timeout?", [(1, first), (2, second)])
    assert choice is not None
    assert choice.render() == f"{second} [2]"


def test_equal_scores_go_to_the_earlier_passage() -> None:
    choice = pick_sentence("proxy", [(1, "Set a proxy."), (2, "Use a proxy.")])
    assert choice is not None
    assert choice.passage_n == 1


def test_a_chunk_that_starts_inside_a_code_block_offers_no_code_as_prose() -> None:
    text = "    transport.close()\nclient = Client(proxy=p)\n```\n\nA proxy is set per client."
    assert [s.text for s in prose_sentences(text)] == ["A proxy is set per client."]


def test_multi_line_code_is_not_quoted_inline() -> None:
    text = "Mount a proxy:\n\n```python\na = 1\nb = 2\n```\n"
    [sentence] = prose_sentences(text)
    assert sentence.leads_into_code
    assert sentence.snippet is None


def test_headings_are_not_answers() -> None:
    assert pick_sentence("cache", [(1, "## Cache")]) is None
