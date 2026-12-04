"""Picks the passage sentence that answers a question, for the offline answerer.

A "how" question is answered by an instruction: a sentence that leads into a code block, quoted
with the block when it is one line. Any other question is answered by a statement. Sentences
are ranked by the question terms and adjacent term pairs they contain; ties go to the earlier
passage, then the earlier sentence.
"""

from __future__ import annotations

import itertools
import re
from dataclasses import dataclass

from rag_pr_gate.domain.text import split_sentences, tokenize

_FENCE = re.compile(r"^\s*(```|~~~)")
_EMPHASIS = re.compile(r"\*\*|__")
_BULLET = re.compile(r"^\s*(?:[*+-]|\d+\.)\s+")
_CONNECTIVE = re.compile(r"^(?:and then|and|then|so),?\s+", re.IGNORECASE)
_PROMPT = re.compile(r"^(?:\$|>>>)\s+")
_HOW = re.compile(r"^\s*how\b", re.IGNORECASE)


@dataclass(frozen=True)
class Sentence:
    text: str
    leads_into_code: bool
    snippet: str | None


@dataclass(frozen=True)
class Choice:
    sentence: Sentence
    passage_n: int

    def render(self) -> str:
        text = _plain(self.sentence.text)
        if self.sentence.snippet:
            text = f"{text.rstrip('.:')}: `{self.sentence.snippet}`"
        return f"{text} [{self.passage_n}]"


def _plain(sentence: str) -> str:
    """Drops list markers, bold markers and a leading connective so the quote reads as prose."""
    text = " ".join(_EMPHASIS.sub("", _BULLET.sub("", sentence)).split())
    stripped = _CONNECTIVE.sub("", text)
    return stripped[:1].upper() + stripped[1:] if stripped != text else text


def _segments(text: str) -> list[tuple[bool, list[str]]]:
    """Splits a passage into (is_code, lines) runs.

    A chunk can start inside a code block. With an odd number of fences, a bare first fence
    (no language tag) closes a block opened in the previous chunk.
    """
    lines = text.splitlines()
    fences = [line for line in lines if _FENCE.match(line)]
    in_code = len(fences) % 2 == 1 and fences[0].strip() in ("```", "~~~")
    segments: list[tuple[bool, list[str]]] = [(in_code, [])]
    for line in lines:
        if _FENCE.match(line):
            in_code = not in_code
            segments.append((in_code, []))
        else:
            segments[-1][1].append(line)
    return [(code, body) for code, body in segments if any(line.strip() for line in body)]


def _one_line(code: list[str]) -> str | None:
    meaningful = [_PROMPT.sub("", line.strip()) for line in code if line.strip() not in ("", "...")]
    return meaningful[0] if len(meaningful) == 1 else None


def prose_sentences(text: str) -> list[Sentence]:
    """Prose sentences of a passage, skipping headings and code, with what code follows them."""
    segments = _segments(text)
    sentences: list[Sentence] = []
    for i, (is_code, body) in enumerate(segments):
        if is_code:
            continue
        prose = [s for s in split_sentences("\n".join(body)) if not s.startswith("#")]
        following = segments[i + 1][1] if i + 1 < len(segments) else None
        for j, sentence in enumerate(prose):
            last = j == len(prose) - 1
            leads = last and following is not None and sentence.endswith((":", "..."))
            snippet = _one_line(following) if leads and following is not None else None
            sentences.append(Sentence(sentence, leads, snippet))
    return sentences


def _fold(token: str) -> str:
    """Folds `enabled` and `enable` to one key, for matching question words only."""
    if len(token) > 4 and token.endswith("ed"):
        token = token[:-2]
    return token[:-1] if len(token) > 3 and token.endswith("e") else token


def _terms(text: str) -> list[str]:
    return [_fold(t) for t in tokenize(text)]


def _pairs(terms: list[str]) -> set[tuple[str, str]]:
    return set(itertools.pairwise(terms))


def pick_sentence(question: str, passages: list[tuple[int, str]]) -> Choice | None:
    """The best answering sentence among (n, text) passages, or None when none shares a term."""
    q_terms = _terms(question)
    q_set, q_pairs = set(q_terms), _pairs(q_terms)
    wants_instruction = bool(_HOW.match(question))
    scored: list[tuple[int, bool, Choice]] = []
    for n, text in passages:
        for sentence in prose_sentences(text):
            s_terms = _terms(sentence.text)
            overlap = len(q_set & set(s_terms))
            if overlap:
                score = overlap + len(q_pairs & _pairs(s_terms))
                fits = sentence.leads_into_code == wants_instruction
                scored.append((score, fits, Choice(sentence, n)))
    if not scored:
        return None
    preferred = [s for s in scored if s[1]] or scored
    best = preferred[0]
    for candidate in preferred[1:]:
        if candidate[0] > best[0]:
            best = candidate
    return best[2]
