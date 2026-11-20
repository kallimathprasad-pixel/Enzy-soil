# EnzySoil AI — reliable research-assistant starter

A local web application for organizing pesticide/soil biodegradation research.
It combines structured soil-context analysis, PubChem compound lookup, PubMed
literature search, UniProt protein search, a transparent hypothesis generator,
and saved research runs.

**Scientific boundary:** this is a research-support tool, not an autonomous
laboratory scientist. Search hits and sequence annotations are leads, not proof
of pesticide degradation. Docking/similarity do not establish catalysis or
detoxification. Validate products, toxicity, and mineralisation experimentally.

## Requirements
- Python 3.10–3.12 recommended
- Internet connection for external database searches
- Optional OpenAI API key for LLM-assisted synthesis

## Install and run

### Windows PowerShell
```powershell
cd enzysoil_ai_v2
py -3.11 -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
Copy-Item .env.example .env
uvicorn app.main:app --reload
```

### macOS / Linux
```bash
cd enzysoil_ai_v2
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements.txt
cp .env.example .env
uvicorn app.main:app --reload
```

Open http://127.0.0.1:8000
API documentation: http://127.0.0.1:8000/docs

The app runs without an OpenAI key. To enable optional synthesis, put your key
in `.env` as `OPENAI_API_KEY=...`. Never put secrets in frontend JavaScript or
commit `.env` to a public repository.

## Tests
```bash
pytest -q
```

## Current capabilities
- Validated research request form (pesticide, soil pH, temperature, moisture,
  soil type, concentration and optional notes)
- Soil-context interpretation with transparent rule-based outputs
- PubChem compound property lookup (proper URL encoding)
- PubMed article search
- UniProt protein search
- NCBI Protein search
- Duplicate/empty record filtering and relevance labels for retrieved literature/protein records
- Protein/DNA/RNA sequence-format quality screening endpoint (`/api/filter-sequence`)
- Bounded AI research cycle: plan, compare evidence, self-critique, identify gaps and propose next steps
- Evidence-labelled hypothesis generation
- SQLite history and run retrieval
- API health endpoint and interactive API docs

## Not implemented yet
Sequence QC only checks basic symbols, length and ambiguity; it does not determine sequence identity, contamination, folding or function. The AI self-critique is a bounded synthesis step, not unrestricted autonomous discovery.

This version does **not** perform BLAST alignments, molecular docking, molecular
dynamics, de novo protein design, enzyme sequence optimization, wet-lab
automation, or a 3D protein viewer. Those need separate validated modules and
careful testing. Do not represent generated hypotheses as experimentally
confirmed results.

## Troubleshooting
- If `uvicorn` is not found, activate the virtual environment and run
  `python -m pip install -r requirements.txt` again.
- If a database search fails, check internet access. The dashboard will show
  a source-specific warning; local soil interpretation still works.
- If port 8000 is occupied, run:
  `uvicorn app.main:app --reload --port 8001`
- If installation fails on a newer Python version, use Python 3.11.
