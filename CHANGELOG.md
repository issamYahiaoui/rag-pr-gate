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
