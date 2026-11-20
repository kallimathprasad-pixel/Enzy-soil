# EnzySoil AI v3 feature extension

This package extends the EnzySoil AI starter with modular quality filtering and independent research planning/self-critique.

## Run
Use Python 3.10–3.12:
```bash
python -m venv .venv
# activate the environment for your operating system
pip install -r requirements.txt
uvicorn app.main:app --reload
```
Open http://127.0.0.1:8000. API docs: http://127.0.0.1:8000/docs.

Optional LLM key: set `OPENAI_API_KEY` in `.env`. Do not put it in browser code.
Tests: `pytest -q`.

## New modules
- `app/quality.py`: deduplication, relevance scoring and sequence format/quality checks.
- `app/reasoning.py`: bounded research plan, self-critique, evidence gaps, next steps and optional LLM review.
- `app/quality_api.py`: standalone sequence QC router. To expose it in the existing app, add:
  `from .quality_api import router as quality_router`
  then `app.include_router(quality_router)` in `app/main.py`.

## Important
Filtering does not prove biological relevance. Sequence QC checks formatting and ambiguity only. Similarity, annotations and AI output do not prove enzymatic activity. No BLAST execution, molecular docking, molecular dynamics, de novo protein design, AlphaFold inference or wet-lab automation is included in this version. These require separately validated modules.
