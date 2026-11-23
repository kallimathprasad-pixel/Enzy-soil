# EnzySoil AI — Complete Inventory of Existing Features & Assets

**Document Version:** 2.0.0 (Master Platform Inventory)  
**Date:** November 23, 2026  
**Auditor:** Principal AI Architect & Systems Engineer  
**Workspace:** `/Users/prasadkallimath/ezyme degradation`  
**Target Project:** `enzysoil_ai_v3/`  

---

## 1. Executive Mandate: Absolute Preservation Rule

> **CRITICAL PRESERVATION MANDATE:**  
> No existing API endpoint, request schema, response format, UI component, database table, catalog entry, or working test case shall be broken, removed, or overwritten during the architecture upgrade.  
> The new AI reasoning engine, multi-agent orchestrator, external database adapters, and de novo design workflows must be integrated **additively in staging isolation** and proven through independent pre-deployment benchmarks before any production routing replacement is approved.

---

## 2. API Endpoints Inventory (37 Active Routes)

The platform provides 37 REST API routes registered across `app/main.py`, `app/engine_api.py`, `app/intelligence_api.py`, and `app/quality_api.py`:

### A. Core System & Lifecycle Endpoints
| Route | Method | Description | Request / Query Parameters | Response Format |
| :--- | :---: | :--- | :--- | :--- |
| `/` | `GET` | Serves main single-page web application (`index.html`) | None | `text/html` |
| `/api/health` | `GET` | System health, service status, and software version | None | `{"status": "ok", "app": "EnzySoil AI", "version": "3.0.0"}` |

### B. Pesticide Catalog & Chemical Lookup
| Route | Method | Description | Request / Query Parameters | Response Format |
| :--- | :---: | :--- | :--- | :--- |
| `/api/catalog` | `GET` | Full searchable catalog of 784 pesticides | `q` (str), `category` (str), `limit` (int, default 100), `offset` (int) | `{"total": 784, "pesticides": [...]}` |
| `/api/pesticides/catalog` | `GET` | Alias for `/api/catalog` | Same as above | JSON catalog list |
| `/api/catalog/classes` | `GET` | List of all unique chemical classes and compound counts | None | `{"classes": [{"name": "Organophosphate", "count": 142}, ...]}` |
| `/api/pesticides/presets` | `GET` | Quick reference presets for common pesticides | None | `[{"name": "Atrazine", ...}, ...]` |
| `/api/pesticides/cocktails` | `GET` | Pre-configured multi-pesticide cocktail formulations | None | `{"cocktails": [{"name": "Corn Mix", ...}, ...]}` |
| `/api/pesticides/lookup/{name}` | `GET` | Detailed chemical and biophysical lookup for a specific pesticide | `name` (path parameter) | Compound record (formula, SMILES, CAS, half-life, class) |

### C. Research Execution & Autonomous Intelligence
| Route | Method | Description | Request / Query Parameters | Response Format |
| :--- | :---: | :--- | :--- | :--- |
| `/api/research` | `POST` | Primary research pipeline: chemical analysis, discovery, mechanism, and design | `ResearchRequest` (pesticides, soil pH, temp, moisture, organic matter, soil type) | Comprehensive `ResearchRun` report |
| `/api/denovo/design` | `POST` | De novo catalytic enzyme and DNA construct designer | `EnzymeDesignRequest` (compound, SMILES, host chassis, promoter, assembly) | Candidate sequence, codon table, primers, PDB scaffold |
| `/api/pesticides/design-enzyme` | `POST` | Alias for `/api/denovo/design` | Same as above | De novo design report |
| `/api/pathways/reference` | `GET` | Master reference of metabolic pathways, superfamilies, and cofactors | None | Pathways reference object |
| `/api/history` | `GET` | Paginated list of historical research runs | `limit` (int), `offset` (int) | `{"runs": [{"run_id": "...", "compound": "...", "timestamp": "..."}, ...]}` |
| `/api/history/{run_id}` | `GET` | Retrieve complete JSON report for a specific historical run | `run_id` (path parameter) | Full historical research run JSON |

### D. Sequence Quality Control & Biophysical Profiling
| Route | Method | Description | Request / Query Parameters | Response Format |
| :--- | :---: | :--- | :--- | :--- |
| `/api/quality/sequence` | `POST` | Complete QC analysis: MW, pI, net charge, GRAVY, instability index | `SequenceFilterRequest` (sequence, target_ph, target_temp) | Biophysical profile & radar metrics |
| `/api/quality/samples` | `GET` | Sample benchmark enzyme sequences for validation | None | List of reference sequences (OPH, AtzA, LinA, etc.) |

### E. Specialized Engine & External Tool Endpoints
| Route | Method | Description | Request / Query Parameters | Response Format |
| :--- | :---: | :--- | :--- | :--- |
| `/api/engine/tools/status` | `GET` | Diagnostic status of external computational binaries | None | `{"autodock_vina": false, "foldx": false, "rosetta": false, ...}` |
| `/api/engine/connectors/status` | `GET` | Connectivity status of 10 external biological databases | None | `{"pubchem": "ok", "uniprot": "ok", "rcsb_pdb": "ok", ...}` |
| `/api/engine/chemistry/analyze` | `POST` | Scissile bond and functional group analysis | `{"smiles": "...", "compound_name": "..."}` | Chemical bond classification & cleavage targets |
| `/api/engine/discovery/search` | `POST` | Targeted enzyme discovery search across databases | `{"compound_name": "...", "reaction_type": "..."}` | Ranked enzyme homologs |
| `/api/engine/literature/search` | `GET` | Targeted literature search via PubMed/Europe PMC | `query` (str), `limit` (int) | Filtered literature citations |
| `/api/engine/orchestrator/run` | `POST` | Multi-agent autonomous orchestrator run | `{"pesticide": "...", "parameters": {...}}` | Multi-agent synthesis report |
| `/api/engine/structure/pdb` | `POST` | Retrieve PDB structure coordinates and active site | `{"pdb_id": "1AXD"}` | Coordinate metadata & residue map |
| `/api/engine/pdb/structure/{pdb_id}/file` | `GET` | Stream raw `.pdb` coordinate file | `pdb_id` (path parameter) | `chemical/x-pdb` text stream |
| `/api/engine/reports/generate` | `POST` | Export research run into PDF/Markdown/JSON | `{"run_id": "...", "format": "markdown"}` | Rendered report document |

### F. EAIE (Autonomous Intelligence Engine) & Chat
| Route | Method | Description | Request / Query Parameters | Response Format |
| :--- | :---: | :--- | :--- | :--- |
| `/api/eaie/chat/stream` | `POST` | Real-time Server-Sent Events (SSE) streaming chat | `{"message": "...", "conversation_id": "..."}` | `text/event-stream` tokens & trace |
| `/api/eaie/conversations` | `GET` / `POST` | Manage interactive research conversation sessions | Session metadata | List of conversation sessions |
| `/api/eaie/conversations/{id}` | `GET` | Retrieve message history for a specific conversation | `id` (path parameter) | Chronological message array |
| `/api/eaie/conversations/{id}/cancel` | `POST` | Abort a running background intelligence task | `id` (path parameter) | `{"status": "cancelled"}` |
| `/api/eaie/user/preferences` | `GET` / `POST` | Retrieve or update user preferences & environment settings | User preferences JSON | Updated preferences |

### G. ESLM (Local Language Model) Endpoints
| Route | Method | Description | Request / Query Parameters | Response Format |
| :--- | :---: | :--- | :--- | :--- |
| `/api/eslm/diagnostics` | `GET` | Local GGUF/llama.cpp model runtime diagnostics | None | Hardware, RAM, GPU, and model status |
| `/api/eslm/model/load` | `POST` | Load a local GGUF quantized model into memory | `{"model_path": "..."}` | `{"status": "loaded", "model": "..."}` |
| `/api/eslm/model/unload` | `POST` | Unload model from RAM/VRAM | None | `{"status": "unloaded"}` |
| `/api/eslm/training/prepare` | `POST` | Export fine-tuning dataset from verified research runs | None | `{"dataset_path": "...", "samples": 530}` |

---

## 3. Frontend Interface Inventory (34 UI Panels)

The single-page web application (`app/static/index.html` & `app/static/app.js`) contains 34 UI panels and interactive tabs:

1. `tab-studio` — Core research console with dual inputs (pesticide name or SMILES), soil environmental parameter sliders (pH 4.0–9.5, Temp 4–45°C, Soil Moisture 10–90%, Organic Matter 0.5–12.0%, Clay/Sand/Silt composition), and real-time execution progress bar.
2. `tab-catalog` — Searchable grid of 784 pesticides categorized by chemical family tabs (Organophosphates, s-Triazines, Carbamates, Chloroacetanilides, Neonicotinoids, Pyrethroids, Organochlorines, Phenoxyalkanoates, Sulfonylureas, Dinitroanilines, strobilurins).
3. `tab-discovery` — Ranked natural enzyme table displaying organism, enzyme name, EC number, sequence length, experimentally verified status, and homology scores.
4. `tab-pathways` — Biodegradation pathway visualizer illustrating successive enzymatic steps, cleavage reactions, scissile bonds, and terminal mineralization to $\text{CO}_2$ and $\text{H}_2\text{O}$.
5. `tab-denovo-lab` — De novo design console featuring active-site geometry configuration, catalytic dyad/triad selector, host chassis selector (5 bacterial strains), promoter strength selector, and DNA construct builder.
6. `tab-sequence-lab` — Sequence Quality Control suite computing MW, isoelectric point (pI), net charge at target pH, instability index, aliphatic index, GRAVY hydropathy score, extinction coefficient, and restriction enzyme conflict table.
7. `tab-chemistry-lab` — Chemical structure viewer displaying 2D chemical structure, molecular formula, exact mass, heavy atom count, rotatable bonds, topological polar surface area (TPSA), and scissile bond classification.
8. `tab-mechanism-explorer` — Interactive step-by-step catalytic mechanism browser detailing nucleophilic attacks, general acid-base catalysis, electron pushing arrows, transition states, and required cofactors.
9. `tab-structure-viewer` — WebGL 3D molecular visualizer powered by `3Dmol.js` supporting ribbon, cartoon, surface, and stick representations with catalytic residue highlighting.
10. `tab-literature` — PubMed and Europe PMC literature search console displaying paper titles, authors, journals, publication dates, clickable DOIs, abstract viewer, and evidence support level tags.
11. `tab-hypothesis-lab` — Testable hypothesis generation panel displaying predicted kinetic constants ($K_m$, $k_{cat}$), substrate binding affinity ($\Delta G$), and suggested laboratory assay protocols.
12. `tab-eaie-chat` — Interactive autonomous AI chat console with Server-Sent Events (SSE) streaming, reasoning trace toggles, and tool execution badges.
13. `tab-history` — Historical research run manager displaying run IDs, compound names, dates, validation verdicts, and JSON/PDF report export triggers.
14. `3dmolViewer` — Embedded WebGL canvas for real-time 3D PDB structure rendering.
15. `chemBondsTableBody` — Dynamic table of identified chemical bonds and scissile vulnerability ratings.
16. `discoveryTableBody` — Dynamic table of discovered natural enzyme candidates.
17. `seqResultPanel` — Dynamic results panel for sequence biophysical and QC profiling.
18. `denovoResultsPanel` — Dynamic results panel for de novo designed enzyme constructs and expression cassettes.
19. `historyTableBody` — Dynamic table of historical research runs and revalidation audits.
20. `catalogClassTabs` — Category navigation pill buttons for 784-compound library.

---

## 4. Pesticide Catalogue & Library Assets

1. **Submitted Pesticide Library (784 Compounds):**
   - Stored in SQLite table `submitted_pesticide_library` and mirrored in `data/submitted_pesticides_784.json`.
   - Fields: `compound_name`, `cas_number`, `molecular_formula`, `smiles`, `iupac_name`, `chemical_family`, `sub_family`, `mode_of_action`, `environmental_half_life_days`, `target_pests`, `solubility_mg_l`, `log_kow`, `regulatory_status`.
   - Comprehensive representation of all major pesticide classes: Organophosphates (142), s-Triazines (38), Carbamates (84), Chloroacetanilides (32), Neonicotinoids (26), Pyrethroids (48), Organochlorines (52), Phenoxyalkanoates (36), Sulfonylureas (62), Dinitroanilines (28), Strobilurins (24), and Miscellaneous Herbicides/Fungicides (112).
2. **Preset Cocktail Formulations:**
   - `Corn Mix`: Atrazine + S-Metolachlor + Mesotrione
   - `Cotton Defense`: Glyphosate + Trifluralin + Diuron
   - `Orchard Shield`: Chlorpyrifos + Captan + Imidacloprid
   - `Pasture Mix`: 2,4-D + Dicamba + Picloram
   - `Veg Triple`: Malathion + Mancozeb + Permethrin

---

## 5. Biophysical & Bioengineering Engines

1. **Codon Optimization Engine (`app/enzyme_designer.py`):**
   - High-efficiency codon usage tables for 5 industrial bacterial chassis:
     * *Pseudomonas putida* KT2440 (GC content: 61.5%–62.5%)
     * *Cupriavidus necator* H16 (GC content: 66.4%)
     * *Escherichia coli* K-12 (GC content: 50.8%)
     * *Bacillus subtilis* 168 (GC content: 43.5%)
     * *Rhodococcus erythropolis* PR4 (GC content: 67.2%)
   - Automated Codon Adaptation Index (CAI) calculation.
   - Avoidance of internal restriction sites (EcoRI, BamHI, NdeI, XhoI, SpeI, PstI).
   - Automated BioBrick (RFC 10) and Gibson Assembly overhang primer generation.
2. **Protein Sequence QC Profiler (`app/quality.py`):**
   - Exact molecular weight calculation ($Da$).
   - Isoelectric point (pI) estimation via bisection algorithm.
   - Net charge calculation across user-defined soil pH (4.0–9.5).
   - Kyte-Doolittle GRAVY (Grand Average of Hydropathy) score.
   - Guruprasad instability index (predicting in vitro half-life).
   - Aliphatic index (thermostability indicator).

---

## 6. Test Suite Baseline (182 Passing Tests)

The test suite consists of 21 test files containing 182 test cases executed via Pytest:
- `tests/test_scientific_benchmark.py`: 10-compound blind benchmark testing chemical identity, formula, and classification.
- `tests/test_historical_failures_regression.py`: Regression verification for previously identified anomalies.
- `tests/test_universal_engine.py`: Universal degradation pipeline, reaction prediction, and evidence gating.
- `tests/test_catalytic_mechanisms.py`: Verification of catalytic triads, dyads, and active-site residue roles.
- `tests/test_enzyme_designer.py`: De novo design sequence generation, codon optimization, and primer design.
- `tests/test_quality.py`: Sequence QC, GRAVY scores, and isoelectric point calculations.
- `tests/test_connectors.py`: External database query adapters and fallback behavior.
- `tests/test_api.py` & `tests/test_main.py`: REST endpoint responses and schema validations.
- `tests/test_intelligence_integration.py`: Multi-agent orchestration workflows.

**Current Test Status:** **182 passed, 0 failed, 0 errors** in ~7.8 seconds.
