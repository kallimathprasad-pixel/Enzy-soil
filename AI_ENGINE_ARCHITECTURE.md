# EnzySoil AI — Next-Generation Scientific AI Engine Architecture

**Document Version:** 1.0.0  
**Date:** November 23, 2026  
**Architect:** Principal AI Systems Architect & Computational Biochemist  
**Target Environment:** Isolated Staging Architecture (`enzysoil_ai_v3/app/staging_ai_engine/`)  

---

## 1. Architectural Philosophy: Evidence-Driven Scientific Reasoning

The primary failure mode of automated biotechnology platforms is **premature conclusion synthesis** — treating AI-generated text or unverified database annotations as established biochemical facts. 

The new EnzySoil AI Engine is built on three inviolable scientific principles:
1. **Separation of Evidence and Hypothesis:** Computational predictions, homology models, and generative sequences are explicitly tagged and never presented as experimental facts.
2. **Typed Evidence Exchange:** Agents do not pass conversational prose to one another; they communicate strictly via strongly typed, cryptographically hashable **Evidence Records** containing explicit citations, accession IDs, and confidence bounds.
3. **Adversarial Verification:** An independent **Challenger Agent** operates with unilateral veto power to reject ungrounded claims, fabricated citations, impossible chemical valences, and uncalibrated sequence predictions before a report can be certified.

---

## 2. 10-Agent Multi-Agent Topology

The engine architecture divides scientific research into 10 specialized agents organized in a directed acyclic orchestration graph:

```mermaid
flowchart TD
    User([User Request / Pesticide Input]) --> Orchestrator[1. Scientific Orchestrator]
    
    subgraph Analysis_Phase [Stage 1: Primary Characterization]
        Orchestrator --> ChemAgent[2. Chemical Structure Analysis Agent]
        Orchestrator --> LitAgent[3. Literature Research Agent]
    end
    
    subgraph Discovery_Phase [Stage 2: Natural Discovery & Mechanism]
        ChemAgent --> DiscAgent[4. Natural Enzyme Discovery Agent]
        LitAgent --> DiscAgent
        DiscAgent --> MechAgent[5. Enzyme Mechanism Agent]
        DiscAgent --> StructAgent[6. Structural Biology Agent]
    end
    
    subgraph Engineering_Phase [Stage 3: Engineering & De Novo Design]
        MechAgent --> EngAgent[7. Enzyme Engineering Agent]
        StructAgent --> EngAgent
        EngAgent -->|Natural enzyme insufficient| DeNovoAgent[8. De Novo Protein Design Agent]
    end
    
    subgraph Verification_Phase [Stage 4: Adversarial Audit]
        DiscAgent -.-> Challenger[9. Independent Verification Challenger]
        EngAgent -.-> Challenger
        DeNovoAgent -.-> Challenger
    end
    
    subgraph Synthesis_Phase [Stage 5: Final Evaluation]
        Challenger --> FinalAgent[10. Final Evaluation & Reporting Agent]
        FinalAgent --> CertifiedReport([Certified Scientific Research Report])
    end
```

---

## 3. Agent Responsibilities, Schemas & Failure Boundaries

### 1. Scientific Orchestrator (`ScientificOrchestrator`)
- **Role:** Central coordinator managing research workflow execution, dependency resolution between agents, budget/context limits, and lifecycle events.
- **Input:** `ResearchTaskRequest` (pesticide name, SMILES, target soil conditions, allowable confidence threshold).
- **Output:** Coordinated execution graph and finalized `ResearchSynthesisRecord`.
- **Honesty Rule:** Never synthesizes conclusions when sub-agents fail; marks incomplete branches as `BLOCKED` or `INSUFFICIENT_EVIDENCE`.

### 2. Chemical Structure Analysis Agent (`ChemicalStructureAgent`)
- **Role:** Rigorous cheminformatics analysis of pesticide molecular structure.
- **Capabilities:**
  * Canonical SMILES, InChI, InChIKey, and IUPAC name resolution via PubChem PUG REST.
  * Scissile bond identification (organophosphorus ester, amide, carbamate, ether, aliphatic/aromatic C-Cl).
  * Stereochemistry and chiral center tracking.
  * Physicochemical profiling: LogP, pKa, TPSA, solubility, and molecular flexibility.
- **Output:** `ChemicalStructureRecord` containing scissile bonds, functional groups, and 2D topology.
- **Veto Rule:** Immediately halts pipeline if SMILES is chemically invalid or valence rules are violated.

### 3. Literature Research Agent (`LiteratureResearchAgent`)
- **Role:** Queries peer-reviewed literature databases (PubMed, NCBI, Europe PMC, Crossref).
- **Capabilities:**
  * Retrieves verified publication abstracts with valid DOIs.
  * Evaluates study relevance (distinguishes microbial degradation from mammalian toxicity or environmental runoff).
  * Identifies original discoverers vs. review secondary citations.
- **Output:** Array of `LiteratureEvidenceRecord` items with verified publication metadata.
- **Veto Rule:** Rejects any citation whose DOI cannot be confirmed via Crossref or PubMed Entrez APIs.

### 4. Natural Enzyme Discovery Agent (`NaturalEnzymeDiscoveryAgent`)
- **Role:** Discovers wild-type enzymes with experimentally demonstrated or high-homology activity on the target pesticide or structural analogues.
- **Sources:** UniProtKB, BRENDA, KEGG, M-CSA, and curated biocatalysis databases.
- **Output:** Ranked array of `NaturalEnzymeCandidate` objects with wild-type sequences, organism taxonomy, EC numbers, and kinetic constants ($K_m, k_{cat}, v_{max}$).
- **Veto Rule:** Rejects candidates where the cited substrate does not match the query chemical structure without an explicit "homolog analogue" caveat.

### 5. Enzyme Mechanism Agent (`EnzymeMechanismAgent`)
- **Role:** Models the catalytic transformation at the atomic level.
- **Capabilities:**
  * Maps catalytic triads, dyads, or metal-binding cofactors ($\text{Zn}^{2+}, \text{Mn}^{2+}, \text{Fe}^{3+}, \text{Mg}^{2+}$).
  * Defines nucleophile, general acid/base, and oxyanion hole stabilizers.
  * Outlines transition states and predicts intermediate and terminal metabolites.
- **Output:** `CatalyticMechanismRecord` with catalytic residues, scissile bond targets, and electron-pushing sequence.
- **Honesty Rule:** Discloses whether catalytic residues are experimentally proven (mutagenesis/crystallography) or predicted via sequence alignment.

### 6. Structural Biology Agent (`StructuralBiologyAgent`)
- **Role:** Retrieves or predicts 3D atomic coordinates for candidate enzymes.
- **Sources:** RCSB PDB crystal structures and AlphaFold Structure Database models.
- **Capabilities:**
  * Active-site cavity volume and surface pocket geometry calculation.
  * Substrate access tunnel dimensions.
  * Distinguishes experimental crystallographic/NMR structures ($<2.5 \text{ \AA}$) from AlphaFold computational predictions ($pLDDT > 70$).
- **Output:** `StructuralEvaluationRecord` with PDB coordinates, resolution, and active site geometry.

### 7. Enzyme Engineering Agent (`EnzymeEngineeringAgent`)
- **Role:** Rational mutation design for wild-type enzymes that require optimization for soil persistence, pH adaptation, or enlarged active-site cavities.
- **Capabilities:**
  * Identifies steric clashes between pesticide substituents and active-site lining residues.
  * Proposes targeted amino acid substitutions (e.g., Leu $\rightarrow$ Ala to accommodate bulky chlorophenoxy groups).
  * Evaluates thermostability changes ($\Delta\Delta G$) and surface charge distribution at soil pH.
- **Output:** `EngineeredEnzymeProposal` with specific mutations (e.g., `L272A`, `I106V`), rationales, and parent wild-type comparison.
- **Constraint:** Never reports an improvement in catalytic activity as an established fact; labels all proposals as `COMPUTATIONAL_HYPOTHESIS`.

### 8. De Novo Protein Design Agent (`DeNovoDesignAgent`)
- **Role:** Initiates *de novo* enzyme generation when no suitable natural enzyme exists.
- **Capabilities:**
  * Defines the target transition state and catalytic geometry (the "theozyme").
  * Evaluates suitable structural scaffolds (TIM barrel, $\alpha/\beta$ hydrolase, $\beta$-propeller).
  * Generates sequence variants compatible with the catalytic geometry.
  * Evaluates folding stability and active-site preservation.
  * Performs host-specific codon optimization across 5 industrial chassis (*P. putida, C. necator, E. coli, B. subtilis, R. erythropolis*).
  * Generates BioBrick and Gibson cloning primers with restriction site conflict screening.
- **Output:** `DeNovoDesignRecord` containing the synthetic sequence, catalytic residues, codon table, and cloning cassette.
- **Constraint:** Clearly reports which computational design tools were executed vs. which were unavailable.

### 9. Independent Scientific Verification Agent / Challenger (`IndependentChallengerAgent`)
- **Role:** **Adversarial Auditor** that independently challenges and cross-examines every claim produced by agents 2 through 8.
- **Capabilities:**
  * Re-verifies chemical formula, valence, and bond plausibility.
  * Re-checks cited DOIs, titles, and journal names against authoritative registries.
  * Verifies that catalytic residues are physically possible within the target enzyme's sequence and structure.
  * Detects duplicate sources, secondary-citation inflation, and contradictory evidence.
  * Issues binding `REJECT`, `WARN`, or `CERTIFY` verdicts.
- **Output:** `ChallengerAuditReport` with itemized verdicts and discrepancy notes.

### 10. Final Evaluation and Reporting Agent (`FinalReportingAgent`)
- **Role:** Synthesizes the final verified research document.
- **Capabilities:**
  * Assembles the comprehensive research run JSON.
  * Incorporates all challenger audit badges and discrepancy warnings.
  * Generates downloadable scientific PDF/Markdown reports.
  * Stores verified records into persistent database storage.

---

## 4. Structured Evidence & Claim Record Schema

Every critical scientific assertion within the engine must be wrapped in a strongly typed Pydantic record:

```python
class EvidenceStatus(str, Enum):
    HYPOTHESIS = "HYPOTHESIS"
    UNVERIFIED = "UNVERIFIED"
    COMPUTATIONALLY_EVALUATED = "COMPUTATIONALLY_EVALUATED"
    EVIDENCE_SUPPORTED = "EVIDENCE_SUPPORTED"
    CONTRADICTORY = "CONTRADICTORY"
    REJECTED = "REJECTED"
    EXPERIMENTALLY_VALIDATED = "EXPERIMENTALLY_VALIDATED"

class ClaimEvidenceRecord(BaseModel):
    claim_id: str                          # Unique deterministic hash
    claim_type: str                        # "chemical_identity" | "substrate_specificity" | "catalytic_residue" | "pathway_step"
    claim_text: str                        # Concise scientific assertion
    supporting_source: str                 # DOI, PDB ID, UniProt accession, or algorithm
    source_url: Optional[str]              # Authoritative HTTPS link
    retrieval_date: str                    # ISO 8601 timestamp
    evidence_status: EvidenceStatus        # Strict status tier
    provenance_type: str                   # "PRIMARY_LITERATURE" | "DATABASE_ANNOTATION" | "COMPUTATIONAL_PREDICTION"
    challenger_verdict: str                # "APPROVED" | "CHALLENGED" | "REJECTED"
    confidence_score: float                # Calibrated score (0.00 to 1.00)
    contradictions_detected: List[str]     # Any opposing peer-reviewed claims
    limitations: str                       # Explicit uncertainty statement
```

---

## 5. Multi-Provider AI Foundation Layer

The platform integrates a unified provider abstraction allowing seamless switching between LLM backends without altering agent logic:

```
                  ┌───────────────────────────────┐
                  │    Agent Reasoning Layer      │
                  └───────────────┬───────────────┘
                                  │
                                  ▼
                  ┌───────────────────────────────┐
                  │    Unified AI Provider API    │
                  └───────────────┬───────────────┘
                                  │
         ┌────────────────────────┼────────────────────────┐
         ▼                        ▼                        ▼
┌──────────────────┐    ┌──────────────────┐    ┌──────────────────┐
│ OpenAI Provider  │    │ Anthropic Claude │    │ Local ESLM GGUF  │
│ (GPT-4o / mini)  │    │ (Claude 3.5 Son) │    │ (llama.cpp)      │
└──────────────────┘    └──────────────────┘    └──────────────────┘
         │                        │                        │
         └────────────────────────┼────────────────────────┘
                                  ▼ (If no API keys or models available)
                        ┌──────────────────┐
                        │ Transparent Rule │
                        │ Fallback Engine  │
                        └──────────────────┘
```

- **OpenAI:** Uses official SDK with strict JSON schema validation (`response_format={"type": "json_object"}`).
- **Anthropic Claude:** Supported for complex biochemical reasoning and long-context literature analysis.
- **Local ESLM (llama.cpp):** Runs quantized GGUF biological models locally on macOS Apple Silicon Metal.
- **Transparent Fallback:** When no LLM is available, the engine explicitly discloses:
  `{"provider": "rule_based_fallback", "model": "none", "llm_available": false}`. It never fakes AI reasoning.

---

## 6. Pre-Deployment Staging & Isolation Strategy

To adhere strictly to the rule **"DO NOT REPLACE THE EXISTING PRODUCTION AI ENGINE UNTIL THE NEW ENGINE HAS PASSED AN INDEPENDENT PRE-DEPLOYMENT TEST"**:

1. **Isolated Module Namespace:**  
   The new engine code will be developed under:
   `enzysoil_ai_v3/app/staging_ai_engine/`
   It will not modify or overwrite `app/main.py`, `app/agent.py`, `app/reasoning.py`, or `app/enzyme_designer.py`.

2. **Dedicated Staging Test Harness:**  
   Staging endpoints will be exposed via a separate router (`/api/staging/...`) or invoked directly via independent benchmark test runners (`tests/staging_benchmarks/`).

3. **Atomic Gate:**  
   Production routing in `app/main.py` will remain directed to the existing engine until:
   * All 15 required proof reports are generated with empirical logs.
   * The Pre-Deployment Acceptance Certificate receives explicit user approval.
