# `make` lists targets. Asset targets rebuild only when their inputs changed (stamps in .make/).
.DEFAULT_GOAL := help
.PHONY: help setup check py-check web-check test sim dev api web art pnp tts dist release clean
PY   := uv run python
SPEC := spec/game.yaml
N    ?= 10000
BOTS ?= random,random
SEED ?= 1
export API_PORT ?= 8787

help: ## list targets
	@grep -E '^[a-z-]+:.*## ' $(MAKEFILE_LIST) | awk 'BEGIN{FS=":.*## "}{printf "  %-10s %s\n",$$1,$$2}'

setup: ## install py + web deps, enable commit hook
	uv sync
	cd web && npm ci
	git config core.hooksPath tools/hooks

check: py-check web-check ## everything CI runs
py-check: ## ruff + pytest + tools/check.py
	uv run ruff check .
	uv run pytest -q
	$(PY) tools/check.py
web-check: ## web lint + build
	cd web && npm run lint && npm run build

test: ## python tests only
	uv run pytest -q

sim: ## Monte Carlo: make sim N=10000 BOTS=random,random SEED=1
	$(PY) -m sim -n $(N) --bots $(BOTS) --seed $(SEED)

dev: ## api :8787 (API_PORT=) + web :5173 together (Ctrl-C stops both)
	$(MAKE) -j2 api web
api:
	uv run uvicorn server.app:app --reload --port $(API_PORT)
web:
	cd web && npm run dev

# --- assets: art -> pnp, art -> tts ---
.make:
	mkdir -p $@
.make/art: $(SPEC) $(wildcard art/*.py art/src/*.svg) | .make
	uv run --group build python art/render.py
	touch $@
.make/pnp: .make/art README.md $(wildcard pnp/*.py)
	uv run --group build python pnp/build.py
	touch $@
.make/tts: .make/art README.md $(SPEC) $(wildcard tts/*.py tts/*.json tts/lua/*.lua)
	$(PY) tts/build.py
	touch $@
art: .make/art ## render SVG -> dist/img
pnp: .make/pnp ## build dist/pnp PDFs (after art)
tts: .make/tts ## build dist/tts save (after art)
dist: pnp tts ## rebuild all stale assets in order

release: check ## pre-release gate: all checks + every target on current rules
	$(PY) tools/check.py --release

clean: ## remove local outputs (keeps committed dist/)
	rm -rf .make sim/out art/out web/dist
