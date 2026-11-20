# EnzySoil AI — Inventory of Existing Features & Integrations
**Document Version:** 1.0.0 (Pre-Expansion Baseline)  
**Date:** 2026-11-12  

## 1. Overview & Mandate
This inventory documents all pre-existing features, integrations, API endpoints, database structures, UI components, and business logic of the EnzySoil AI platform prior to the additive integration of the Autonomous Biotechnology Research & Enzyme Design Engine. 

**Preservation Mandate:** No existing feature, API route, parameter, database record, UI design component, or test case shall be broken, removed, or overwritten. All new modules and databases will be added additively on top of this established foundation.

---

## 2. Existing Backend Architecture & File Structure
- `server.py`: Root launcher running Uvicorn server on `http://127.0.0.1:8000` with hot reload.
- `enzysoil_ai_v3/app/main.py`: Primary FastAPI application orchestrating all endpoints and mounting static assets.
- `enzysoil_ai_v3/app/config.py`: Environment configurations (`APP_NAME`, `DATABASE_PATH`, `OPENAI_API_KEY`, `OPENAI_MODEL`, `REQUEST_TIMEOUT_SECONDS`, `MAX_SEARCH_RESULTS`).
- `enzysoil_ai_v3/app/db.py`: SQLite persistent database layer managing `data/enzysoil.db` and the `research_runs` table.
- `enzysoil_ai_v3/app/schemas.py`: Pydantic request models:
  - `ResearchRequest`: Single/cocktail pesticide input, soil pH, temperature, moisture, organic matter, soil type, notes.
  - `EnzymeDesignRequest`: Compound name, formula, SMILES, IUPAC, host chassis, promoter, assembly method, target pH/temp.
  - `SearchRequest`: External search query and limit.
  - `SequenceFilterRequest`: Sequence filtering by length, type, and ambiguous symbol thresholds.
- `enzysoil_ai_v3/app/science.py`:
  - `pubchem_lookup()`: PubChem PUG-REST connector for compound properties and 2D structures.
  - `pubmed_search()`: NCBI E-utilities connector for literature abstracts.
  - `uniprot_search()`: UniProtKB REST connector for homolog protein sequences.
  - `soil_interpretation()`: Multi-factor soil viability, half-life modifiers, feasibility index.
  - `filter_records()`: Relevance and quality filtering for literature and protein hits.
  - `filter_sequence()`: Protein/DNA sequence validator.
- `enzysoil_ai_v3/app/enzyme_designer.py`:
  - `analyze_chemical_structure()`: Functional group & scissile bond determination across chemical classes (organophosphates, triazines, carbamates, chlorophenoxy, neonicotinoids, pyrethroids, organochlorines).
  - `design_de_novo_enzyme()`: Catalytic site specification, protein sequence generation, codon optimization across 5 bacterial chassis (`Pseudomonas putida`, `Cupriavidus necator`, `Escherichia coli`, `Bacillus subtilis`, `Rhodococcus erythropolis`), DNA expression cassette synthesis.
  - `analyze_cocktail_synergy()`: Cross-inhibition, competitive degradation, consortium formulation, and enzyme cocktail ratios.
- `enzysoil_ai_v3/app/quality.py` & `quality_api.py`:
  - Sequence QC API endpoints (`/api/quality/sequence`, `/api/quality/samples`).
  - Biophysical profiling: Molecular weight, isoelectric point (pI), net charge at target pH, instability index, aliphatic index, GRAVY hydropathy score, extinction coefficient.
- `enzysoil_ai_v3/app/pesticide_catalog.py`:
  - 164 curated agricultural pesticides with CAS, molecular formula, chemical class, half-life, primary enzymes, and known microbial strains.
  - Multi-pesticide cocktail formulations (Corn Mix, Cotton Defense, Orchard Shield, Pasture Mix, Veg Triple).
- `enzysoil_ai_v3/app/reasoning.py`:
  - Multi-stage experimental research plan builder.
  - Scientific self-critique & evidence gap analyzer with mandatory stop-rules.
- `enzysoil_ai_v3/app/agent.py`:
  - Testable scientific hypothesis generation.
  - Optional OpenAI GPT-4 synthesis with strict fallback handling.

---

## 3. Existing API Endpoints Inventory
1. `GET /` — Serves main single-page application (`index.html`).
2. `GET /api/health` — System status and version response.
3. `GET /api/pesticides/presets` — Curated quick pesticide reference list.
4. `GET /api/catalog` & `GET /api/pesticides/catalog` — Searchable catalog of 160+ pesticides with chemical class filtering.
5. `GET /api/catalog/classes` — Unique chemical classes and counts.
6. `GET /api/pesticides/cocktails` — Preset multi-pesticide cocktail definitions.
7. `POST /api/denovo/design` & `POST /api/pesticides/design-enzyme` — De novo catalytic enzyme and DNA construct designer.
8. `GET /api/pathways/reference` — Master metabolic pathways, enzyme superfamilies, cofactors, and mechanisms.
9. `POST /api/research` — Comprehensive single/cocktail pesticide research execution pipeline.
10. `POST /api/search/pubmed` — Standalone PubMed literature query.
11. `POST /api/search/uniprot` — Standalone UniProtKB protein sequence search.
12. `GET /api/history` — List of stored research runs.
13. `GET /api/history/{run_id}` — Detailed results of a specific research run.
14. `DELETE /api/history/{run_id}` — Deletes a stored research run.
15. `GET /api/history/{run_id}/export` — Exports run in Markdown or JSON format.
16. `POST /api/filter-sequence` — Basic sequence validation.
17. `POST /api/quality/sequence` — Sequence biophysical and QC profiling.
18. `GET /api/quality/samples` — Reference sample FASTA sequences (AtzA, OpdA, TfdA).

---

## 4. Existing Frontend & Design System Inventory
- **Design Language:** Apple macOS 27 / iOS Liquid Glass aesthetic.
  - Semi-translucent obsidian glass in dark mode (default) and crystal glass in light mode.
  - Specular edge highlights, backdrop-filter blurs, and continuous pointer-following ambient lighting.
  - Tactile audio feedback toggle with custom SVG sound-wave icon.
  - Dynamic sliding pill indicator physics on navigation tabs.
  - 100% high-contrast auto-adjusting text guarantees (white on dark surfaces, black on light pills).
- **Existing Main Navigation Tabs:**
  1. `Research Studio` (`tab-studio`): Input form, presets, single/cocktail toggle, sidebar library, live research execution.
  2. `De Novo Enzyme Designer` (`tab-denovo-lab`): Custom compound inputs, structural parameterization, cloning chassis selection, DNA sequence generation.
  3. `Pesticide Catalog` (`tab-catalog`): 164-item interactive searchable pesticide library.
  4. `Sequence QC Lab` (`tab-sequence-lab`): FASTA validator, biophysical profiler, sample sequence loaders.
  5. `Pathways Hub` (`tab-pathways`): Multi-step degradation cascades, cofactors, and reaction mechanisms.
  6. `Saved Runs` (`tab-history`): History log, run viewer, Markdown/JSON export, deletion.

---

## 5. Existing Verification & Test Suite
- `tests/test_enzyme_designer.py` (5 tests): Catalog verification, OP/novel chemical analysis, de novo design, cocktail synergy.
- `tests/test_science.py` (5 tests): Soil interpretation, pH/moisture flags, sequence filters, record deduplication.
- `tests/test_v3_features.py` (5 tests): Audit logging, sequence QC validation, ambiguity limits, critique verification.
- `tests/test_website_features.py` (11 tests): API health, presets, pathways, quality endpoints, catalog filtering, de novo API.
- **Total Existing Tests:** 26/26 passing (100% green).

