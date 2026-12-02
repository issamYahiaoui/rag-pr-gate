# Backlog

Ranked. One item per session, top first, delivered with tests and docs, then ticked. New ideas
go at the bottom.

- [x] **Show the gate failing, then passing, on a real pull request.** Why: it is a spec acceptance criterion and the repo's whole claim. Check: a merged PR in this repo whose "Retrieval gate" run failed on one commit and passed on a later one, linked from the README.
- [ ] **Publish the real-model headline number.** Why: the README number is offline-fakes only. Check: a manually dispatched workflow runs `gate eval` with `GATE_PROVIDER=openai` when the key secret is set, commits `bench/results/eval-real.json`, and the "By the numbers" table shows its recall, MRR, citation correctness and faithfulness rows.
- [ ] **Shrink the API image below 600 MB.** Why: it is about 1.2 GB, mostly LlamaIndex's transitive dependencies, which slows Cloudflare Container cold starts. Check: `make stats` reports the image under 600 MB and `make test` still passes.
- [ ] **Rate limit and monthly budget cap for real providers in the deployed demo.** Why: standards 4.12 require both before a live demo may spend tokens. Check: tests show a 429 after the per-IP limit and a refusal once the configured monthly budget is reached; both are documented in `.env.example`.
- [ ] **Expose `search_docs` as an MCP tool with FastMCP.** Why: contract C2 and the series chain (`rag-pr-gate` feeds `agent-harness-shootout`). Check: an integration test connects an MCP client, lists the tool, and gets passages back.
- [ ] **Bootstrap confidence intervals in the gate comment.** Why: with 50 cases one flipped question moves recall by 0.02, the threshold. Check: the comment shows a 95% interval per metric and the unit tests cover a drop that is inside the noise.
- [ ] **Per-case detail in the PR comment.** Why: reviewers need to see which questions regressed and why. Check: the comment lists each flipped case with its question and the rank of the evidence before and after.
- [ ] **A model-based reranker adapter.** Why: the only reranker is lexical. Check: a cross-encoder or LLM reranker behind the `Reranker` port with a fake, and an eval report with `GATE_RERANK=true` in `bench/results/`.
- [ ] **Gate both retrievers in one comment.** Why: a change to shared code can help one retriever and hurt the other. Check: the gate workflow evaluates both and the comment has one table per retriever.
- [ ] **Store the LlamaIndex retriever's vectors in Qdrant.** Why: today it keeps its index in memory, so it does not survive restarts and is not compared on the same store. Check: the contract tests pass with both retrievers backed by Qdrant.
- [ ] **Check the Grafana dashboard against a live LGTM stack in CI.** Why: the dashboard queries are written to the documented metric names but have not been run against a live stack. Check: a CI job brings up `--profile obs`, sends traffic and an eval, and asserts every panel query returns data.
- [ ] **Switch to `agent-trajectory-evals`' Action once it is published.** Why: the spec prefers the shared Action over the local script. Check: `gate.yml` uses the Action and the PR comment keeps the same shape.
