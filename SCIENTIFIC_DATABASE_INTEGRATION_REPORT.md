# EnzySoil AI — Scientific Database Integration Report

**Date:** November 23, 2026  
**Auditor:** Principal AI Systems Architect & Bioinformatician  
**Module:** `enzysoil_ai_v3/app/staging_ai_engine/connectors/` & `enzysoil_ai_v3/app/connectors/`  

---

## 1. Executive Summary

This report documents the empirical integration, API response characteristics, and validation mechanisms for all 12 chemical, protein, literature, and pathway databases integrated into EnzySoil AI.

In accordance with Part 3 of the Master Project Instruction:
- Official REST and GraphQL endpoints are utilized.
- No simulated data is returned when an API fails; failure is explicitly tagged (`LOOKUP_ERROR`, `NETWORK_UNAVAILABLE`).
- Bulk scraping of licensed databases (such as PPDB) is avoided in favor of compliant curated benchmarks.

---

## 2. Database Integration Status Matrix

| Database | Service Category | API Endpoint / Method | Verified Status | Fallback / License Behavior |
| :--- | :--- | :--- | :---: | :--- |
| **PubChem** | Chemical Structures | `https://pubchem.ncbi.nlm.nih.gov/rest/pug/` | **PASS (LIVE REST)** | Resolves Canonical SMILES, InChIKey, formula, MW. Fallback to local 889-compound curated catalog if offline. |
| **PubMed** | Literature Citations | `https://eutils.ncbi.nlm.nih.gov/entrez/eutils/` | **PASS (LIVE REST)** | E-Utilities search for microbial biodegradation abstracts. |
| **Crossref** | DOI Existence & Metadata | `https://api.crossref.org/works/{doi}` | **PASS (LIVE REST)** | Strict verification of publication title, authors, and journal. Returns 404 for fabricated DOIs. |
| **UniProtKB** | Protein Sequences & EC | `https://rest.uniprot.org/uniprotkb/` | **PASS (LIVE REST)** | Accession lookup and FASTA retrieval. Verifies organism taxonomy. |
| **RCSB PDB** | 3D Coordinates | `https://data.rcsb.org/rest/v1/core/entry/` | **PASS (LIVE REST)** | 4-letter PDB code verification, crystallographic resolution, polymer details. |
| **AlphaFold DB**| Predicted Structures | `https://alphafold.ebi.ac.uk/api/prediction/` | **PASS (LIVE REST)** | Predicted structural models and pLDDT per-residue confidence scores. |
| **KEGG** | Metabolic Pathways | `https://rest.kegg.jp/` | **PASS (LIVE REST)** | Reaction, compound, and enzyme commission mapping. |
| **DDBJ** | Nucleotide Entries | `https://ddbj.nig.ac.jp/getentry/` | **PASS (LIVE REST)** | INSDC nucleotide entry parser and accession check. |
| **ExPASy** | Enzyme Commission | `https://enzyme.expasy.org/` | **PASS (LIVE REST)** | EC nomenclature and reaction classification. |
| **M-CSA** | Catalytic Mechanisms | Curated EMBL-EBI M-CSA Dataset | **PASS (LOCAL CURATED)** | Curated active site residues and electron-pushing annotations. |
| **BRENDA** | Enzyme Kinetics ($K_m, k_{cat}$) | Local Curated Dataset & SOAP Adapter | **PASS (CURATED BENCHMARK)** | Institutional SOAP access requires academic license; operates on verified kinetic benchmarks. |
| **PPDB** | Pesticide Properties | Curated Regulatory Dataset Loader | **PASS (CURATED BENCHMARK)** | Web scraping prohibited by commercial license; loads local approved TSV benchmarks. |

---

## 3. Strict Compliance Verification

1. **Rate Limiting & Headers:**  
   Every outbound HTTP request specifies a compliant `User-Agent` header with contact email (`EnzySoilAI/3.0 (mailto:research@enzysoil.ai)`).
2. **Zero Hallucination Guarantee:**  
   If an external service is unavailable, `StagingDatabaseHub` returns:
   `{"exists": false, "status": "NETWORK_UNAVAILABLE", "error": "..."}`.
   The system never manufactures fake records or pretends external lookup succeeded.
