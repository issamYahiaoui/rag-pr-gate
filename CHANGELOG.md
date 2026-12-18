## [0.11.0](https://github.com/issamYahiaoui/rag-pr-gate/compare/v0.10.1...v0.11.0) (2026-12-18)

### Features

* **gate:** assert on the agent's run for every eval case with trajassert ([b6e2e4f](https://github.com/issamYahiaoui/rag-pr-gate/commit/b6e2e4f379455fa6ca4bcbcfec79c21312172596))

## [0.10.1](https://github.com/issamYahiaoui/rag-pr-gate/compare/v0.10.0...v0.10.1) (2026-12-17)

### Bug Fixes

* **compose:** give env_file as a list so current Compose accepts the file ([3c3c6f1](https://github.com/issamYahiaoui/rag-pr-gate/commit/3c3c6f130d4187883e2533d9d977e38b67a46441))
* **grafana:** query the metrics and log fields the stack actually receives ([4e23fe3](https://github.com/issamYahiaoui/rag-pr-gate/commit/4e23fe36ae1c6704b9b6f214aa2391fa435116f8))

## [0.10.0](https://github.com/issamYahiaoui/rag-pr-gate/compare/v0.9.0...v0.10.0) (2026-12-16)

### Features

* **llamaindex:** store the LlamaIndex retriever's vectors in Qdrant ([63833ac](https://github.com/issamYahiaoui/rag-pr-gate/commit/63833ac52961b7ce301f201f81e30ea914eed41c))

## [0.9.0](https://github.com/issamYahiaoui/rag-pr-gate/compare/v0.8.0...v0.9.0) (2026-12-15)

### Features

* **gate:** compare both retrievers in one comment ([f70af10](https://github.com/issamYahiaoui/rag-pr-gate/commit/f70af100ae28516c227cd422697eb1527f4b3472))

## [0.8.0](https://github.com/issamYahiaoui/rag-pr-gate/compare/v0.7.0...v0.8.0) (2026-12-14)

### Features

* **retrieval:** add a model-based reranker behind the Reranker port ([8ea08ff](https://github.com/issamYahiaoui/rag-pr-gate/commit/8ea08ffe83e5392a89cbf845ff54f023aeeba60f))

## [0.7.0](https://github.com/issamYahiaoui/rag-pr-gate/compare/v0.6.0...v0.7.0) (2026-12-11)

### Features

* **gate:** list each changed case with its question and evidence rank ([d9e130e](https://github.com/issamYahiaoui/rag-pr-gate/commit/d9e130e24e991e4b14e5dcf1983eeb608aea7bf5))
* **gate:** show a 95% bootstrap interval per metric in the PR comment ([e8ad9fd](https://github.com/issamYahiaoui/rag-pr-gate/commit/e8ad9fd5b60f8d6f89f91b573d0a6402ba526d26))

## [0.6.0](https://github.com/issamYahiaoui/rag-pr-gate/compare/v0.5.0...v0.6.0) (2026-12-09)

### Features

* **mcp:** serve search_docs as an MCP tool with FastMCP ([01330be](https://github.com/issamYahiaoui/rag-pr-gate/commit/01330be2ec97f8bb1ef45b3fdd3cb7e5d553f843))

### Bug Fixes

* **mcp:** make FastMCP an optional extra to keep the API image under 600 MB ([bfc79c7](https://github.com/issamYahiaoui/rag-pr-gate/commit/bfc79c72838298d573fb3cd9a35d22c109eb21c4))

## [0.5.0](https://github.com/issamYahiaoui/rag-pr-gate/compare/v0.4.1...v0.5.0) (2026-12-08)

### Features

* **api:** cap monthly spend on real model providers ([5787bee](https://github.com/issamYahiaoui/rag-pr-gate/commit/5787bee0685a490e7f893f9a0829b280754e0a53))
* **web:** explain a refusal when the model budget is used up ([9394ac2](https://github.com/issamYahiaoui/rag-pr-gate/commit/9394ac24e3186775e0e7058f52cec927dd5d8047))

## [0.4.1](https://github.com/issamYahiaoui/rag-pr-gate/compare/v0.4.0...v0.4.1) (2026-12-06)

### Bug Fixes

* take the shared stylesheet with the violet accent ([21fc8d8](https://github.com/issamYahiaoui/rag-pr-gate/commit/21fc8d816822384cb47a9ee8601c89f16240f250))

## [0.4.0](https://github.com/issamYahiaoui/rag-pr-gate/compare/v0.3.0...v0.4.0) (2026-12-04)

### Features

* **web:** render backtick spans in answers as inline code ([4c41e5c](https://github.com/issamYahiaoui/rag-pr-gate/commit/4c41e5c55611b1f917d72529b5e75d168128376e))

### Bug Fixes

* **backend:** answer each example question directly in the offline answerer ([c221a87](https://github.com/issamYahiaoui/rag-pr-gate/commit/c221a878289fc6aebe83dad8914c6bf69e80b78a))
* **web:** sync the shared stylesheet and drop the local chip border rule ([3e4ffb3](https://github.com/issamYahiaoui/rag-pr-gate/commit/3e4ffb31afd02b55db71b7bc38ce56cdea2ca045))

## [0.3.0](https://github.com/issamYahiaoui/rag-pr-gate/compare/v0.2.1...v0.3.0) (2026-12-03)

### Features

* **web:** icon-only theme switch driven by the design system script ([4c8825d](https://github.com/issamYahiaoui/rag-pr-gate/commit/4c8825d0a3b13f912344e9ce1e8e7635d2254c4e))
* **web:** put the gate, chat, source panel and 404 on one grid and spacing scale ([5a99675](https://github.com/issamYahiaoui/rag-pr-gate/commit/5a99675476101a81e9e931fe36eee7b8b63dd586))
* **web:** shared code and data table blocks with copy and sorting ([166c69e](https://github.com/issamYahiaoui/rag-pr-gate/commit/166c69ec02f54e3c527eab051c24ce18da9a438b))

## [0.2.1](https://github.com/issamYahiaoui/rag-pr-gate/compare/v0.2.0...v0.2.1) (2026-12-03)

### Bug Fixes

* **deploy:** roll the API container out in one step and wait for it in the smoke test ([c5d2427](https://github.com/issamYahiaoui/rag-pr-gate/commit/c5d2427e37b5e610835f73add1d3b5f093b1394e))

## [0.2.0](https://github.com/issamYahiaoui/rag-pr-gate/compare/v0.1.2...v0.2.0) (2026-12-03)

### Features

* **api:** rate-limit, size-cap and time-cap public requests ([aac190b](https://github.com/issamYahiaoui/rag-pr-gate/commit/aac190b920c59b6fb677584d37c775234cade819))
* **web:** one header on every page, a remembered light theme switch and a styled 404 ([dec044b](https://github.com/issamYahiaoui/rag-pr-gate/commit/dec044be646e9ece0a54da6246986cc36fd00cf7))
* **web:** open the chat with a cited answer already on screen ([7277ab7](https://github.com/issamYahiaoui/rag-pr-gate/commit/7277ab765e7167f836bafdd80cc143931e48332e))
* **web:** serve the black and white stylesheet and fonts from the site itself ([35e178f](https://github.com/issamYahiaoui/rag-pr-gate/commit/35e178f2b5684a32193baa32b407c3ac85a82e71))
* **web:** show the gate failing, then passing, on pull request [#2](https://github.com/issamYahiaoui/rag-pr-gate/issues/2) ([183c648](https://github.com/issamYahiaoui/rag-pr-gate/commit/183c648d0e8391c5fd6f06b14779a24cdb761c4d))

## [0.1.2](https://github.com/issamYahiaoui/rag-pr-gate/compare/v0.1.1...v0.1.2) (2026-12-03)

### Performance Improvements

* **docker:** build the API image in two stages without the uv cache ([bb747c0](https://github.com/issamYahiaoui/rag-pr-gate/commit/bb747c0d2ce0ccc1d66a6acd39c6d95569e4ea14))

## [0.1.1](https://github.com/issamYahiaoui/rag-pr-gate/compare/v0.1.0...v0.1.1) (2026-12-02)

### Bug Fixes

* **deploy:** point WEB_ORIGIN at the real workers.dev host so CORS allows the UI ([69bbeea](https://github.com/issamYahiaoui/rag-pr-gate/commit/69bbeead917a08ed057f95084e078eba452f8a04))

## [0.1.0](https://github.com/issamYahiaoui/rag-pr-gate/compare/v0.0.0...v0.1.0) (2026-12-02)

### Features

* add Grafana dashboard for retrieval latency, TTFT, tokens and eval scores ([ba3e362](https://github.com/issamYahiaoui/rag-pr-gate/commit/ba3e362ab324fcd498fd4ae66858cd8c26a7f63b))
* add LlamaIndex retriever behind the same port, contract tests, HTTP API ([e3c85cb](https://github.com/issamYahiaoui/rag-pr-gate/commit/e3c85cbb720e058db4ed2ba05d3fc108cac05171))
* add Next.js chat with streamed answers and clickable citations ([8752774](https://github.com/issamYahiaoui/rag-pr-gate/commit/8752774b5c50368671e39820add3c3b3c49fd503))
* domain, ports, ingestion and chunking strategies, fakes, compose with Qdrant ([b74de47](https://github.com/issamYahiaoui/rag-pr-gate/commit/b74de47bb8594a2300d33203b2664c75ea1f8290))
* eval set, metrics and the pull-request retrieval gate ([91937a9](https://github.com/issamYahiaoui/rag-pr-gate/commit/91937a9a0c9b138c3397eb001760e2e7088747a6))
* **eval:** record the models and date in real-provider eval reports ([961fc48](https://github.com/issamYahiaoui/rag-pr-gate/commit/961fc48e0e369bf8cf1535c897509621b072a36c))
* hand-rolled hybrid retriever and answers with citations ([249aff6](https://github.com/issamYahiaoui/rag-pr-gate/commit/249aff6e20fce8e561cef941c08d867e4c9ba501))
* **stats:** add real-model rows to the README table when eval-real.json exists ([ccea4a0](https://github.com/issamYahiaoui/rag-pr-gate/commit/ccea4a0d8aba4e48265342b55b7c1ed05597f363))

### Bug Fixes

* pin pnpm 10.28.0 through packageManager ([90c2d01](https://github.com/issamYahiaoui/rag-pr-gate/commit/90c2d01c75c1f3c393c2e28638242b5b8cc19875))
* quote fake answers as plain prose without Markdown markers ([3a57c91](https://github.com/issamYahiaoui/rag-pr-gate/commit/3a57c916eef688758de0f17a07fdcd225ce07ec2))
* **release:** pin semantic-release to 25.x, which supports Node 22 LTS ([f378643](https://github.com/issamYahiaoui/rag-pr-gate/commit/f378643b483f15bacc0dc59af0f1276cbbfc74d1))
* **release:** pin the conventionalcommits preset to 9.x to match the changelog writer ([d94f43b](https://github.com/issamYahiaoui/rag-pr-gate/commit/d94f43b794171bf08058c8ec353eccd198fe18c3))
* serialise benchmark stats from slotted dataclasses, test gate bench ([4eb48a7](https://github.com/issamYahiaoui/rag-pr-gate/commit/4eb48a7e8076c8e979a6a8dbb2f139ec7b7805b0))

### Performance Improvements

* **retrieval:** narrow the fusion candidate pool from 20 to 15 ([7b01fbb](https://github.com/issamYahiaoui/rag-pr-gate/commit/7b01fbbb8047ef77cec6caf81ee9256ec4dd0d63))

### Reverts

* restore the fusion candidate pool of 20 ([08e6f42](https://github.com/issamYahiaoui/rag-pr-gate/commit/08e6f4200cfb9f417e38fab4b22830d7f543459c))

# Changelog

All notable changes are recorded here by semantic-release on every merge to `main`.
