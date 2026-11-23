# EnzySoil AI — Master Implementation Roadmap & Pre-Deployment Execution Plan

**Document Version:** 1.0.0  
**Date:** November 23, 2026  
**Author:** Principal AI Systems Architect & QA Lead  
**Governing Rule:** **PROVE FIRST. REPLACE LATER.**  

---

## 1. Master Strategic Overview

This roadmap defines the 10-stage technical engineering plan to transform EnzySoil AI into a scientifically verified, multi-agent biotechnology research and de novo enzyme design platform.

To protect the existing production environment and user data, all engineering activities follow a **strict isolation-and-staging paradigm**:
- The active web application and its 37 production API endpoints remain untouched and fully operational.
- The new AI reasoning engine, multi-agent orchestrator, external database adapters, and challenger verification system are developed inside an isolated staging module (`enzysoil_ai_v3/app/staging_ai_engine/`).
- The new engine must pass all pre-deployment proof tests, false-information benchmarks, and baseline comparisons before any migration plan is presented for user approval.

---

## 2. 10-Stage Execution Plan

```mermaid
flowchart LR
    S1[Stage 1: Audit & Document] --> S2[Stage 2: Architecture Design]
    S2 --> S3[Stage 3: Staging AI Engine]
    S3 --> S4[Stage 4: Database Integrations]
    S4 --> S5[Stage 5: Discovery & Engineering]
    S5 --> S6[Stage 6: De Novo Design]
    S6 --> S7[Stage 7: Database Persistence]
    S7 --> S8[Stage 8: Benchmark & Challenger]
    S8 --> S9[Stage 9: Baseline Comparison]
    S9 --> S10[Stage 10: Proof Reports & Approval Gate]
```

---

### STAGE 1: Inspect & Document the Existing Project (COMPLETED)
- **Objective:** Deep audit of all source files, frontend views, backend APIs, databases, configurations, and existing AI behaviors.
- **Deliverables:**
  * ✅ `EXISTING_SYSTEM_AUDIT.md`
  * ✅ `EXISTING_FEATURE_INVENTORY.md`
  * ✅ `AI_ENGINE_ARCHITECTURE.md`
  * ✅ `IMPLEMENTATION_ROADMAP.md`
- **Exit Gate:** Verified inventory of all 37 API routes, 34 UI panels, 25 database tables, and exact identification of rule-based fallback status.

---

### STAGE 2: Design the New Architecture
- **Objective:** Finalize the concrete Python Pydantic schemas, agent communication interfaces, evidence provenance data structures, and isolation boundaries.
- **Key Tasks:**
  1. Define `ClaimEvidenceRecord`, `EvidenceStatus`, `ChallengerVerdict`, and `LiteratureEvidenceRecord` schemas.
  2. Define the 10-agent communication bus with strictly typed inputs and outputs.
  3. Specify the pre-deployment test harness and benchmark criteria.
- **Deliverables:**
  * Schema definitions in `app/staging_ai_engine/schemas/`.
  * Agent base interfaces in `app/staging_ai_engine/base_agent.py`.
- **Exit Gate:** Schema validation tests pass without circular dependencies.

---

### STAGE 3: Build the New AI Engine in Isolation
- **Objective:** Implement the core multi-agent orchestrator and the multi-provider runtime in `app/staging_ai_engine/`.
- **Key Tasks:**
  1. Build `UnifiedAIProvider` supporting OpenAI, Anthropic Claude, Local ESLM (llama.cpp GGUF), and transparent Rule-Based Fallback.
  2. Implement the `ScientificOrchestrator` coordinating execution flow.
  3. Implement `ChemicalStructureAgent` (SMILES validation, scissile bond classification, chiral centers via RDKit/Biopython).
  4. Implement `LiteratureResearchAgent` (PubMed E-utilities, Europe PMC, Crossref).
  5. Implement `EnzymeMechanismAgent` (catalytic triads/dyads, electron flow, cofactors).
  6. Implement `StructuralBiologyAgent` (PDB coordinates, AlphaFold models, pocket volume).
  7. Implement `FinalReportingAgent` (structured JSON and Markdown generation).
- **Deliverables:**
  * Fully implemented staging agent suite in `app/staging_ai_engine/agents/`.
- **Exit Gate:** All agents execute in isolation and successfully exchange typed evidence records.

---

### STAGE 4: Integrate Scientific Databases & False-Information Verification
- **Objective:** Connect 12 biological and chemical databases with strict validation, duplicate detection, and DOI existence checking.
- **Key Tasks:**
  1. Implement robust HTTP connectors with rate limiting, timeouts, and retrieval date stamps for:
     * PubChem PUG REST, UniProtKB REST, RCSB PDB, PubMed, Europe PMC, Crossref, KEGG, DDBJ, AlphaFold, ExPASy, M-CSA, BRENDA.
  2. Implement `CitationValidator` (verifies DOIs against Crossref API; flags fabricated or hallucinated citations).
  3. Implement `AccessionValidator` (checks UniProt and PDB accessions for genuine existence).
  4. Implement `DuplicateSourceDetector` (flags secondary reviews that merely cite the same primary experimental paper).
  5. Implement `ContradictionDetector` (identifies conflicting degradation claims).
- **Deliverables:**
  * `SCIENTIFIC_DATABASE_INTEGRATION_REPORT.md`
  * `SOURCE_VERIFICATION_REPORT.md`
- **Exit Gate:** 100% rejection of deliberately fabricated DOIs and accessions in synthetic test sets.

---

### STAGE 5: Implement Natural Enzyme Discovery & Engineering
- **Objective:** Evidence-based identification and rational mutation design of wild-type enzymes.
- **Key Tasks:**
  1. Build `NaturalEnzymeDiscoveryAgent` ranking candidates by experimental proof level ($K_m, k_{cat}$ vs. homology).
  2. Enforce strict distinction between demonstrated pesticide degradation and activity on related analogues.
  3. Correct known historical legacy errors (ZmGSTF1 plant safener vs. *Rhodococcus* bacterial catabolism; Mancozeb abiotic dissociation vs. "chelate dissociase"; Aldrin P450 epoxidation vs. catechol pathway).
  4. Build `EnzymeEngineeringAgent` proposing rational active-site substitutions with biophysical rationales ($\Delta\Delta G$, cavity volume).
- **Deliverables:**
  * `NATURAL_ENZYME_DISCOVERY_TESTS.md`
  * `ENZYME_ENGINEERING_TESTS.md`
- **Exit Gate:** Pass all targeted natural enzyme discovery and mutagenesis benchmark cases.

---

### STAGE 6: Implement De Novo Enzyme Design Pipeline
- **Objective:** Separate de novo design workflow for pesticides lacking natural degradation enzymes.
- **Key Tasks:**
  1. Build `DeNovoProteinDesignAgent`:
     * Target theozyme geometry definition (catalytic residues and distances).
     * Scaffold selection ($\alpha/\beta$ hydrolase, TIM barrel).
     * Sequence generation with biophysical compatibility screening.
     * Codon optimization across 5 bacterial chassis (*P. putida, C. necator, E. coli, B. subtilis, R. erythropolis*).
     * Expression cassette and BioBrick/Gibson cloning primer calculation.
     * Restriction site screening (EcoRI, BamHI, NdeI, XhoI, SpeI, PstI).
  2. Enforce biological honesty: report tool execution status truthfully; label generated proteins as `COMPUTATIONAL_HYPOTHESIS`.
- **Deliverables:**
  * `DE_NOVO_DESIGN_TESTS.md`
- **Exit Gate:** Verified de novo design generation for 3 recalcitrant synthetic xenobiotics with zero mock dummy peptide bypasses.

---

### STAGE 7: Configure & Test Database Persistence
- **Objective:** Set up cloud database persistence (Supabase PostgreSQL / staging SQLite isolation) with row-level security and storage bucket support.
- **Key Tasks:**
  1. Prepare Supabase PostgreSQL migration scripts with `pgvector` support for embedding search.
  2. Implement dual-database abstraction: Supabase PostgreSQL when credentials exist, WAL-safe SQLite fallback.
  3. Validate persistent storage for claims, evidence, research runs, candidate sequences, and audit logs.
  4. Perform test inserts, reads, updates, deletes, and restart persistence checks.
- **Deliverables:**
  * `DATABASE_CONNECTION_REPORT.md`
  * SQL migration scripts in `enzysoil_ai_v3/scripts/migrations/`.
- **Exit Gate:** 100% database persistence success across restarts with zero leaked secrets.

---

### STAGE 8: Execute Independent Scientific Benchmarks & Challenger Tests
- **Objective:** Adversarial auditing of the staging engine using the Independent AI Challenger.
- **Key Tasks:**
  1. Build `IndependentChallengerAgent` with independent verification routines.
  2. Run the **False-Information Benchmark**:
     * 10 fabricated DOIs.
     * 10 invalid UniProt/PDB accessions.
     * 5 invalid chemical SMILES / impossible valences.
     * 5 chemically implausible reaction pathways.
     * 5 duplicate/secondary citation inflations.
     * 5 known scientific contradictions.
  3. Verify challenger unilateral veto capability (bad candidates rejected).
- **Deliverables:**
  * `FALSE_INFORMATION_BENCHMARK.md`
  * `SECURITY_AUDIT.md`
- **Exit Gate:** Achieve target acceptance criteria (100% fabricated citation rejection, zero unsupported claims accepted).

---

### STAGE 9: Run Baseline Comparison on Identical Compounds
- **Objective:** Run the existing engine and the new staging engine side-by-side on identical benchmark compounds.
- **Benchmark Compounds:**
  1. Atrazine (s-Triazine herbicide — known chlorohydrolase AtzA)
  2. Chlorpyrifos (Organophosphate insecticide — known phosphotriesterase / OPH)
  3. 2,4-D (Chlorophenoxy herbicide — known $\alpha$-ketoglutarate-dependent dioxygenase TfdA)
  4. Carbaryl (Carbamate insecticide — known carbaryl hydrolase CahA)
  5. Imidacloprid (Neonicotinoid insecticide — microbial nitro-reduction / P450)
  6. Dicamba (Chlorophenoxy herbicide — known ferredoxin-dependent monooxygenase Dmo)
  7. Acetochlor (Chloroacetanilide herbicide — bacterial dehalogenation vs. plant safener)
  8. Mancozeb (Dithiocarbamate fungicide — abiotic dissociation $\rightarrow$ ETU degradation)
  9. Aldrin (Cyclodiene organochlorine — P450 epoxidation to Dieldrin)
  10. Novel Fluorinated Xenobiotic (De novo design candidate — synthetic PFAS-pesticide hybrid)
- **Deliverables:**
  * `BASELINE_COMPARISON.md`
  * `FAILURE_AND_LIMITATIONS_REPORT.md`
- **Exit Gate:** Comprehensive diff of response quality, citation provenance, and catalytic accuracy.

---

### STAGE 10: Deliver Proof Reports & Await Final Approval Gate
- **Objective:** Assemble all 15 audit reports and determine final deployment readiness status.
- **Deliverables:**
  * `AI_ENGINE_PROOF_REPORT.md`
  * `PREDEPLOYMENT_ACCEPTANCE_CERTIFICATE.md`
- **Status Options:** `PASS` | `FAIL` | `BLOCKED` | `INSUFFICIENT_EVIDENCE`.
- **Mandatory Constraint:** **NO PRODUCTION ROUTING REPLACEMENT SHALL OCCUR WITHOUT EXPLICIT USER APPROVAL.**
