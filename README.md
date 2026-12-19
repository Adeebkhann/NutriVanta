# NutriVanta AI

NutriVanta AI is a grounded Food Intelligence & Personalised Nutrition assistant built with FastAPI, React/TypeScript, and local Ollama (`qwen2.5:7b` + `nomic-embed-text`).

## Architecture (4 Specialized Engines)
1. **Food Composition Engine (`foodanswer.py`, `composition.py`):** Deterministic lookups, comparisons, and net-carbohydrate calculations over `11,159` records (`USDA SR Legacy`, `USDA Foundation`, `CoFID 2021`).
2. **Recipe Intelligence Engine (`library.py`, `recipe_rag.py`, `first_party_keto.py`):** BM25+Rerank search over `3,763` `CC BY-SA 4.0` Wikibooks recipes, `13` verified external keto recipes, and `10` first-party Indian-first keto specifications.
3. **Scientific Knowledge RAG (`corpus.py`, `hybrid.py`):** Hybrid retrieval over `54` open-access nutrition sources (`1,846` chunks).
4. **Data Catalog Service (`catalog.py`):** Live dataset inventory and coverage reporting.

## Running Locally
- **Backend:** `cd app/backend && .venv\Scripts\python.exe -X utf8 -m uvicorn nutrivanta.main:create_app --factory --host 127.0.0.1 --port 8000`
- **Frontend build:** `cd app/frontend && npm run build`
- **Tests:** `cd app/backend && .venv\Scripts\python.exe -X utf8 -m pytest -q`

## Known Limitations
- Missing nutrition values remain explicitly unknown (never treated as zero).
- First-party keto recipes are original gram-specified specifications calculated from `Composition`, not externally published or physically kitchen-tested recipes.

## AI Dietitian workflow (2026-12-19)
Primary pages: AI Dietitian, My Diet Plan, My Progress, My Profile. Secondary: Recipes (with a Keto filter), Food & Nutrition, Settings.
The profile holds location, preferred and excluded cuisines, and regions in your own words (matched only to cuisine labels that exist in the library). Endpoints: `/api/dietitian/state|consult|assess|plan|plan/options|plan/adjust|log|weight`. Consultation messages are stored unencrypted until the profile or Settings history is cleared; use made-up details. Check: `npm run build`, `npm run e2e` (server running), `pytest` per file.
