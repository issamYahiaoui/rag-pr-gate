# 2. Relevance is a character span, not a chunk id

Status: accepted

## Context

An eval set that names relevant chunk ids breaks the moment chunking changes, which is exactly
the kind of change the gate exists to measure.

## Decision

Each eval case quotes its evidence verbatim and names its document. At eval time the evidence
is located in the document as a character span. Every chunk carries exact `start` and `end`
offsets. A retrieved chunk is relevant when it covers at least half of the evidence span. A
citation is correct when the cited chunk covers at least a quarter of it, and an answer scores
1 only if all of its citations are correct and there is at least one.

## Consequences

Chunking can change freely; the eval set does not. An eval case whose evidence is no longer in
the corpus fails loudly (`EvidenceNotFoundError`) instead of silently scoring zero. Evidence must
be unique in its document, which the eval-set check enforces.
