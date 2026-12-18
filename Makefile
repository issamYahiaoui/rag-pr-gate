.PHONY: dev test lint typecheck eval gate trail bench image stats stats-check demo ink up obs obs-check

UV := uv run --project backend

dev: ## API on :8000 and web on :3000, fake models, in-memory Qdrant
	cd backend && uv sync && (uv run uvicorn rag_pr_gate.api.app:create_app --factory --reload --port 8000 &) && cd ../web && pnpm install && pnpm dev

test:
	cd backend && uv run pytest -q
	cd web && pnpm test

lint:
	cd backend && uv run ruff check . && uv run ruff format --check .
	cd web && pnpm lint

typecheck:
	cd backend && uv run pyright
	cd web && pnpm typecheck

eval: ## run the eval set and write reports/head.json
	$(UV) gate eval --out reports/head.json

gate: ## eval both retrievers, then compare with reports/base-<retriever>.json as CI does
	$(UV) gate eval --retriever handrolled --out reports/head-handrolled.json
	$(UV) gate eval --retriever llamaindex --out reports/head-llamaindex.json
	$(UV) gate compare \
	  --base reports/base-handrolled.json --head reports/head-handrolled.json \
	  --base reports/base-llamaindex.json --head reports/head-llamaindex.json \
	  --cases evals/cases.jsonl --markdown reports/comment.md

trail: ## agent-run checks per eval case (trajassert); cases the fakes miss fail, the score is the result
	cd backend && uv run pytest trail -q -p no:cacheprovider \
	  --trail-score=../reports/trail.json --trail-html=../reports/trail.html || true

bench: ## retrieval latency, eval duration; raw JSON in bench/results/
	$(UV) gate bench --out bench/results/retrieval.json
	$(UV) gate eval --out bench/results/eval.json
	$(UV) gate eval --rerank model --out bench/results/eval-rerank.json

image: ## build the API image that `make stats` measures
	docker build -f backend/Dockerfile -t rag-pr-gate-api:local .

stats: ## regenerate stats/stats.json and the README table
	$(UV) python scripts/stats.py --write

stats-check: ## fail if the README table does not match the committed numbers
	$(UV) python scripts/stats.py --check

demo: ## regenerate the README demo and the walkthrough video
	cd demo && pnpm install && pnpm record

ink: ## download the shared design system (ink.css, ink.js, fonts) into web/
	./scripts/sync_ink.sh

up:
	docker compose up --build

obs:
	docker compose --profile obs up --build

obs-check: ## bring up --profile obs, send traffic and an eval, fail if a dashboard query is empty
	./scripts/obs_check.sh
