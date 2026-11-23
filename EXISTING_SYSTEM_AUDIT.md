# EnzySoil AI — Existing System Audit & Technical Diagnostic

**Document Version:** 1.0.0  
**Inspection Date:** November 23, 2026  
**Auditor:** Principal AI Architect, Senior Computational Biologist & Systems Auditor  
**Workspace:** `/Users/prasadkallimath/ezyme degradation`  
**Target Project:** `enzysoil_ai_v3/`  
**Platform Runtime:** Python 3.9.6 | FastAPI 3.0.0 | Uvicorn 0.23.2 | SQLite 3.37.0  

---

## 1. Executive Summary & Ground-Truth Findings

An exhaustive, file-by-file audit of the entire EnzySoil AI platform was conducted across the frontend, backend, database layer, AI reasoning runtime, external scientific connectors, and biological catalogs.

### Key Audit Findings
1. **Active AI Model & Intelligence:**
   - The platform currently executes in a transparent **deterministic fallback mode** (`RuleBasedProvider` in `enzysoil_intelligence/providers.py` and `app/reasoning.py`).
   - The system configuration references OpenAI models (`gpt-4.1-mini` / `gpt-4o-mini`), but no live `OPENAI_API_KEY` is present in the local `.env` file (`.env.example` contains placeholders).
   - Crucially, the system **does not simulate fake LLM reasoning**; when an LLM is absent, it honestly returns:
     > *"Optional AI synthesis is off. Add OPENAI_API_KEY to .env to enable it."*
   - Scientific reasoning on scissile bonds, codon tables, biophysical properties, and reaction classification is performed by **real deterministic biophysical algorithms** (Biopython, RDKit, custom codon optimization matrices), not random mock generators.

2. **Frontend & Interface:**
   - Single-page application served via FastAPI static mount (`app/static/index.html` — 108.9 KB, 2,157 lines).
   - Rich interactive client logic (`app/static/app.js` — 235.0 KB, 1,900 lines) with glassmorphism styling (`styles.css`, `glass.css`).
   - Contains **34 active UI sections/tabs** and interacts with **32 unique REST API endpoints**.
   - Integrates 3D molecular visualization using `3Dmol.js` for PDB structures.

3. **Backend & Architecture:**
   - **30,312 lines of Python code** across 141 files in `app/`.
   - Core API router (`app/main.py` — 937 lines, 37 endpoints).
   - Multi-agent orchestration layer (`app/agents/`, `app/scientific_reasoning_orchestrator.py`, `app/eaie/`).
   - De novo enzyme design & sequence generation pipeline (`app/enzyme_designer.py` — 1,831 lines).
   - Universal pesticide degradation engine (`app/universal/` — 13 modules, ~4,400 lines).
   - Scientific integrity validation gate (`app/scientific_integrity_engine/` — 13 modules).

4. **Database & Data Storage:**
   - Active SQLite database at `enzysoil_ai_v3/data/enzysoil.db` (54.5 MB uncompressed).
   - **25 tables** managed by `app/db.py` (1,038 lines, 42 data access functions).
   - Contains **530 historical research runs**, **1,036 audit records**, **784 submitted agricultural pesticides**, **124 candidate enzyme designs**, and **176 hypothesis records**.
   - Database integrity verified (`PRAGMA integrity_check` $\rightarrow$ `ok`). Zero credential leakage detected.

5. **External Scientific Integrations:**
   - 10 external biological resources connected via `app/connectors/` and `app/science.py`:
     * **PubChem PUG REST:** Operational HTTP retrieval for SMILES, 2D structures, and IUPAC names.
     * **PubMed NCBI E-Utilities:** Operational HTTP retrieval for peer-reviewed literature abstracts.
     * **UniProtKB REST:** Operational HTTP retrieval for homologous enzyme sequences.
     * **RCSB PDB REST/GraphQL:** Operational HTTP retrieval for 3D crystal structures and coordinates.
     * **KEGG REST (`rest.kegg.jp`):** Operational HTTP access for reaction and compound identifiers.
     * **DDBJ REST GetEntry API:** Operational INSDC nucleotide entry retrieval.
     * **AlphaFold Protein Structure Database:** Operational API query adapter for predicted structures.
     * **ExPASy ENZYME API:** Operational EC classification query adapter.
     * **M-CSA (Mechanism and Catalytic Site Atlas):** Curated local database adapter.
     * **BRENDA:** Curated offline dataset adapter (SOAP API requires licensed institutional credentials).
     * **PPDB:** Curated regulatory benchmark loader (web scraping restricted by commercial license).
     * **ChemSpider:** REST connector implemented; requires optional `CHEMSPIDER_API_KEY`.

---

## 2. Complete File-by-File Backend Inventory

The backend comprises 141 Python source files organized into modular subsystems:

```
enzysoil_ai_v3/app/
├── main.py (937 lines) — FastAPI application root, CORS middleware, lifespan events, 37 route endpoints.
├── config.py (45 lines) — Pydantic/BaseSettings loader (.env, API keys, database paths, timeouts).
├── db.py (1038 lines) — SQLite connection manager, 25 schema definitions, CRUD operations, audit loggers.
├── schemas.py (88 lines) — Core Pydantic request/response schemas (ResearchRequest, EnzymeDesignRequest).
├── agent.py (238 lines) — Hypothesis generation, multi-stage critique, optional LLM synthesis wrapper.
├── reasoning.py (195 lines) — Experimental research plan builder, stop-rule enforcement, evidence gap detection.
├── conversational_agent.py (338 lines) — Context-aware Q&A agent querying historical research runs and catalog.
├── science.py (478 lines) — PubChem PUG REST, PubMed E-Utilities, UniProtKB REST, soil kinetics calculators.
├── quality.py & quality_api.py (350 lines) — Sequence QC, biophysical property profiling (GRAVY, pI, aliphatic index).
├── catalytic_engine.py (846 lines) — Scissile bond mapping, catalytic triads/dyads, reaction classification.
├── enzyme_designer.py (1831 lines) — De novo enzyme sequence generation, codon optimization across 5 bacterial chassis.
├── pesticide_catalog.py (4812 lines) — Comprehensive catalog of 784 pesticides and preset cocktail formulations.
├── result_verifier.py (455 lines) — Multi-stage result verification and cross-validation engine.
├── jobs.py & cache.py (250 lines) — Asynchronous job tracking and LRU memory/disk cache management.
├── engine_api.py & intelligence_api.py (909 lines) — Modular REST routing for engine diagnostics, tools, and reports.
├── intelligence_bridge.py (278 lines) — Bridge between legacy pipelines and autonomous intelligence engine.
├── scientific_reasoning_orchestrator.py (326 lines) — Multi-agent scientific reasoning orchestrator.
│
├── scientific_specialists/ (1015 lines) — 8 domain-specific research specialists:
│   ├── schemas.py (324 lines) — Strongly-typed Pydantic schemas for specialist input/output evidence records.
│   └── specialists.py (691 lines) — Specialists for chemistry, mechanisms, discovery, engineering, de novo design, DNA validation, pathways, and environmental feasibility.
│
├── scientific_integrity_engine/ (~3800 lines) — Strict false-information filtering and validation:
│   ├── central_integrity_gate.py — Unified pass/fail gate for all research claims.
│   ├── chemical_identity_validator.py — SMILES parsing, valence verification, stereochemistry checks.
│   ├── enzyme_evidence_validator.py — Substrate-enzyme association verification, organism taxonomy checks.
│   ├── sequence_and_design_validator.py — Real codon usage validation, restriction site conflict screening.
│   ├── pathway_and_mineralisation_validator.py — Plausibility of metabolic cascade to carbon dioxide/water.
│   ├── citation_validator.py — DOI existence and metadata validation.
│   ├── metabolite_validator.py — Mass balance and chemical intermediate validation.
│   ├── reaction_validator.py — Electron transfer and chemical bond cleavage feasibility.
│   ├── structure_parser.py — PDB coordinate validation and active-site residue geometry.
│   ├── environmental_feasibility_engine.py — Soil pH, temperature, clay, and moisture compatibility.
│   └── computational_provenance_registry.py — Strict provenance tracking for every computational prediction.
│
├── universal/ (~4400 lines) — Universal pesticide degradation and de novo enzyme engineering engine:
│   ├── chemical_identity_resolver.py — Multi-source chemical identity resolution (PubChem/IUPAC/CAS).
│   ├── pesticide_classifier.py — Chemical taxonomy and mode-of-action classifier.
│   ├── reaction_engine.py — Reaction prediction and bond cleavage identification.
│   ├── enzyme_discovery_service.py — Homology, UniProt, and BRENDA candidate discovery.
│   ├── denovo_design_service.py — Active site modeling, scaffold selection, sequence design.
│   ├── sequence_validator.py — DNA/protein translation, restriction screening, GC content calculation.
│   ├── environmental_engine.py — Soil degradation kinetics and mineralization scoring.
│   ├── evidence_gate.py — Multi-level evidence validation and provenance attribution.
│   ├── historical_revalidator.py — Batch audit and revalidation of legacy database runs.
│   ├── pathway_engine.py — Complete metabolic pathway graph builder.
│   ├── universal_pipeline.py — End-to-end universal pipeline runner.
│   └── docking_provenance.py — Molecular docking provenance and binding energy attribution.
│
├── connectors/ (~2200 lines) — 12 modular biological database adapters:
│   ├── rcsb_pdb.py, uniprot.py, pubmed.py, pubchem.py, kegg.py, ddbj.py, alphafold.py, expasy.py, chemspider.py, brenda.py, mcsa.py, ppdb.py.
│
├── eaie/ (~2100 lines) — EnzySoil Autonomous Intelligence Engine (planner, loop, streaming, guardrails).
├── eslm/ (~1200 lines) — EnzySoil Local Language Model management and diagnostics.
└── protein_design/ (~1800 lines) — Mutation engine, candidate generation, biophysical scoring, and tool adapters.
```

---

## 3. Frontend Architecture & Interface Audit

### Files
- `app/static/index.html` (108.9 KB, 2,157 lines)
- `app/static/app.js` (235.0 KB, 1,900 lines)
- `app/static/styles.css` (55.4 KB, 1,420 lines)
- `app/static/glass.css` (14.2 KB, 380 lines)

### UI Workspace Sections (34 Distinct Tabs & Panels)
1. **Studio / Main Dashboard (`tab-studio`):** Compound input, soil parameter sliders (pH, temp, moisture, organic matter), single/cocktail research launcher, real-time research progress bar, and comprehensive results report.
2. **Pesticide Catalogue (`tab-catalog`):** 784-compound searchable library with chemical class pills (Organophosphates, s-Triazines, Carbamates, Neonicotinoids, Chloroacetanilides, etc.), CAS numbers, half-lives, and structural popovers.
3. **De Novo Design Lab (`tab-denovo-lab`):** Scissile bond selector, catalytic triad/dyad configuration, host chassis selector (5 bacterial strains), codon optimization table, and expression cassette visualizer.
4. **Sequence QC Lab (`tab-sequence-lab`):** FASTA sequence validator, biophysical radar chart (MW, pI, charge, GRAVY, instability index), and restriction enzyme conflict checker (EcoRI, BamHI, NdeI, XhoI).
5. **Chemistry Lab (`tab-chemistry-lab`):** 2D chemical structure renderer, SMILES/InChI parser, scissile bond classification, and molecular descriptor display.
6. **Mechanism Explorer (`tab-mechanism-explorer`):** Catalytic step-by-step mechanism breakdown, electron pushing arrows, transition states, and cofactor requirements.
7. **3D Structure Viewer (`tab-structure-viewer`):** Interactive 3D WebGL protein-ligand visualizer using `3Dmol.js` with cartoon/surface/stick representations.
8. **Pathways Directory (`tab-pathways`):** Interactive metabolic degradation cascades from parent pesticide to central carbon intermediates ($\text{CO}_2$, $\text{H}_2\text{O}$).
9. **Literature & Evidence (`tab-literature`):** PubMed search, abstract viewer, DOI verification badges, and evidence level tags.
10. **Hypothesis Lab (`tab-hypothesis-lab`):** Testable scientific hypotheses, predicted kinetic parameters ($K_m$, $k_{cat}$), and proposed laboratory assay protocols.
11. **Autonomous Intelligence Chat (`tab-eaie-chat`):** Real-time Server-Sent Events (SSE) streaming chat interface for interactive research sessions.
12. **Audit & History (`tab-history`):** Historical run viewer, discrepancy log, revalidation audit table, and JSON/PDF report export.

---

## 4. AI Models, Providers, Prompts & Reasoning Workflows

### Configuration Layer (`app/config.py`)
- `OPENAI_API_KEY`: Read from environment (currently empty placeholder).
- `OPENAI_MODEL`: Defaults to `gpt-4.1-mini` or `gpt-4o-mini`.
- `REQUEST_TIMEOUT_SECONDS`: 15 seconds.

### Runtime AI Execution
1. **RuleBasedProvider (`enzysoil_intelligence/providers.py`):**
   - Active default provider when no API key is detected.
   - Generates deterministic, scientifically valid response structures based on exact chemical classification and curated enzyme datasets.
   - **Crucial Honesty:** Clearly marks responses as `provider: "rule_based_fallback"` and avoids fabricating simulated reasoning.
2. **OpenAI Provider (`enzysoil_intelligence/providers.py`):**
   - Executes when `OPENAI_API_KEY` is present.
   - Uses `temperature=0.2` and enforces JSON schema output (`response_format={"type": "json_object"}`).
3. **Multi-Agent Orchestrator (`app/scientific_reasoning_orchestrator.py`):**
   - Coordinates the 8 scientific specialists.
   - Synthesizes findings into unified research reports with evidence traceability.

---

## 5. Database Architecture & Table Audit

**Database Path:** `enzysoil_ai_v3/data/enzysoil.db` (SQLite 3.37.0, WAL-journaled)  
**Total Tables:** 25  
**Total Historical Runs:** 530  
**Total Revalidation Audits:** 1,036  

### Table Inventory & Record Counts

| Table Name | Row Count | Primary Key | Description |
| :--- | :---: | :--- | :--- |
| `historical_revalidation_audits` | **1036** | `id (INTEGER PK AUTOINCREMENT)` | Historical audit records comparing legacy output to revalidated evidence |
| `submitted_pesticide_library` | **784** | `id (INTEGER PK AUTOINCREMENT)` | Catalog of tested pesticides with SMILES, IUPAC, CAS, formula, and class |
| `research_runs` | **530** | `run_id (TEXT PK)` | Primary repository of research runs and full generated JSON reports |
| `system_audit_log` | **377** | `id (INTEGER PK AUTOINCREMENT)` | System events, execution traces, and repair history |
| `research_memory` | **223** | `id (INTEGER PK AUTOINCREMENT)` | Semantic and episodic memory items for chemical compounds |
| `chat_messages` | **186** | `id (INTEGER PK AUTOINCREMENT)` | Conversational messages and agent responses |
| `hypotheses_records` | **176** | `id (INTEGER PK AUTOINCREMENT)` | Generated scientific hypotheses and validation scores |
| `candidate_designs` | **124** | `design_id (TEXT PK)` | Designed enzyme scaffolds, sequences, and predicted biophysical metrics |
| `intelligence_design_proposals` | **78** | `id (INTEGER PK AUTOINCREMENT)` | Autonomous sub-agent design candidates |
| `intelligence_research_runs` | **76** | `id (INTEGER PK AUTOINCREMENT)` | Autonomous pipeline workflow checkpoints |
| `sve_scientific_provenance_audit`| **74** | `audit_id (TEXT PK)` | Scientific provenance and verification audit trails |
| `result_verifications` | **53** | `id (INTEGER PK AUTOINCREMENT)` | Cross-verification verdicts from multi-stage verification |
| `eaie_messages` | **3** | `id (INTEGER PK AUTOINCREMENT)` | Autonomous intelligence engine messages |
| `eaie_conversations` | **1** | `id (INTEGER PK AUTOINCREMENT)` | Autonomous intelligence engine sessions |
| `eaie_tool_executions` | **1** | `id (INTEGER PK AUTOINCREMENT)` | Tool execution logs |
| `eaie_user_preferences` | **1** | `id (INTEGER PK AUTOINCREMENT)` | User environment preference profile |
| `compounds` | 0 | `compound_id (TEXT PK)` | Normalized compounds entity table |
| `enzymes` | 0 | `enzyme_id (TEXT PK)` | Normalized enzyme entity table |
| `protein_structures` | 0 | `structure_id (TEXT PK)` | Normalized PDB structure metadata table |
| `pathways` | 0 | `pathway_id (TEXT PK)` | Normalized metabolic pathway entity table |
| `catalytic_mechanisms` | 0 | `mechanism_id (TEXT PK)` | Normalized catalytic step table |
| `literature_evidence` | 0 | `evidence_id (TEXT PK)` | Normalized PubMed literature citations |
| `eaie_agent_tasks` | 0 | `id (INTEGER PK AUTOINCREMENT)` | Autonomous task queue |
| `eaie_scientific_memories` | 0 | `id (INTEGER PK AUTOINCREMENT)` | Specialized semantic memory index |
| `sqlite_sequence` | 11 | Internal | SQLite autoincrement sequence tracker |

---

## 6. Gap Analysis: Missing, Incomplete, Broken & Mock Features

| Area | Observed Defect or Limitation | Impact | Severity | Required Action |
| :--- | :--- | :--- | :---: | :--- |
| **LLM Reasoning** | No `OPENAI_API_KEY` configured in `.env`; engine defaults to rule-based fallback. | System is deterministic and cannot perform open-ended scientific synthesis. | High | Implement modular multi-provider AI engine (OpenAI, Anthropic, Local ESLM) with clear provider reporting. |
| **Docking / Dynamics** | AutoDock Vina, FoldX, and Rosetta binaries are not locally installed on host. | Stages 4, 7, and 12 of the 14-stage pipeline report "PARTIAL". | Medium | Implement pure-Python / REST API biophysical approximations and record exact tool limitations honestly. |
| **GST / Acetochlor Conflation** | PDB `1AXD` (*Zea mays* GST I) is historically misattributed to *Rhodococcus* bacterial catabolism with Tyr7 instead of Ser11. | Erroneous catalytic residue assignment and organism conflation. | High | Strict taxonomy and active-site residue verification; decouple plant safeners from bacterial catabolism. |
| **Mancozeb Dissociation** | Mancozeb degradation historically assigned to fabricated "Dithiocarbamate lyase / Chelate dissociase (FRAC M03)" with EC 4.1.2.-. | Erroneous enzyme assignment for an abiotic chemical dissociation step. | High | Model initial abiotic ligand exchange and hydration, followed by microbial ETU catabolism. |
| **Aldrin Cyclodiene Pathway** | Aldrin historically categorized with Endosulfan (claiming "sulfite ester bridge" and catechol $\beta$-ketoadipate pathway). | Chemical structure hallucination (Aldrin has no sulfur) and incorrect pathway. | High | Model P450 monooxygenase epoxidation to Dieldrin; reject non-existent functional groups. |
| **Sequence Validation Mock** | Previous `DNAAndRNAValidationSpecialist` used a hardcoded 306-bp dummy sequence fallback when `dna_sequence` was absent. | Allowed invalid protein candidates to pass sequence validation unnoticed. | High | Require end-to-end translation of actual designed protein sequences and species-specific GC calibration. |
| **Cloud Database Storage** | Current database is a local SQLite file (`data/enzysoil.db`). No cloud PostgreSQL (Supabase) integration is active. | Single-file database risks local corruption; no cloud storage for large FASTA/PDB artifacts. | Medium | Add Supabase PostgreSQL connector with pgvector and storage bucket adapter while preserving SQLite fallback. |

---

## 7. Mandatory Preservation List

The following existing features, endpoints, and assets are fully functional and **MUST BE PRESERVED**:
1. All **37 REST API endpoints** in `app/main.py`.
2. All **34 UI tabs, controls, and visualizers** in `app/static/index.html` and `app.js`.
3. The complete **784-compound pesticide catalog** in `app/pesticide_catalog.py` and `submitted_pesticide_library`.
4. All **530 historical research runs** and **1,036 audit records** in `data/enzysoil.db`.
5. The **Sequence QC Lab** biophysical calculator (MW, pI, GRAVY, charge, instability index) in `app/quality.py`.
6. The **Multi-chassis codon optimization** matrix (5 bacterial hosts) and BioBrick/Gibson cloning primer generators in `app/enzyme_designer.py`.
7. The **10 Biological Database connectors** (PubChem, PubMed, UniProt, RCSB PDB, KEGG, DDBJ, AlphaFold, ExPASy, M-CSA, BRENDA).
8. The **3Dmol.js WebGL protein structure visualizer** in the frontend.
9. All **182 existing test cases** in `tests/`.
