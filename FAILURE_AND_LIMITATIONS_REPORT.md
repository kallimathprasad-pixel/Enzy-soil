# EnzySoil AI — Failures, Limitations & Boundary Conditions Report

**Date:** November 23, 2026  
**Auditor:** Principal AI Systems Architect & QA Lead  
**Governing Rule:** Never hide errors, never invent data to fill gaps, never claim 100% accuracy.  

---

## 1. Executive Summary

This report provides an unvarnished, empirical accounting of the known technical limitations, boundary conditions, and uninstalled external dependencies of EnzySoil AI v3.

---

## 2. Active Technical Limitations & Boundary Conditions

| Dimension | Observed State | Boundary Condition / Impact | Remediation Pathway |
| :--- | :--- | :--- | :--- |
| **LLM Reasoning Layer** | Operating in `rule_based_fallback` mode. No `OPENAI_API_KEY` or `ANTHROPIC_API_KEY` present. | Open-ended conversational synthesis is deterministic; does not generate novel prose beyond structured templates. | Add live API key to `.env` or run local quantized GGUF biological model via ESLM. |
| **Atomic Docking (AutoDock Vina)** | Binary not installed on host machine. | Stages involving atomic-resolution substrate ligand docking run in simplified biophysical approximation mode. | Install AutoDock Vina binary and set path in `app/config.py`. |
| **Thermodynamic $\Delta\Delta G$ (FoldX / Rosetta)** | Binaries not installed on host machine. | Free-energy changes for engineered mutations are estimated via Kyte-Doolittle hydropathy deltas rather than atomistic force fields. | Install FoldX or Rosetta suite with academic license. |
| **PPDB Database Access** | Operating on curated regulatory benchmarks (784 compounds). | Automated real-time scraping of PPDB is prohibited by commercial terms of service. | License local PPDB TSV data dump for enterprise air-gapped deployments. |
| **De Novo Design Validation** | In silico theozyme and sequence generation verified. | Generated sequences are **computational hypotheses** and must not be claimed as proven degraders without wet-lab assay. | Mandatory gene synthesis, cloning into *P. putida*, and spectrophotometric HPLC/GC-MS assay. |
| **Soil Microcosm Kinetics** | Mathematical half-life modifiers calibrated for standard agricultural loam. | In extreme soil matrices (heavy clay $>60\%$, hyper-saline, or pH $<4.0$), empirical degradation rates may diverge from predictions. | Calibrate kinetic modifiers against site-specific microbial metagenomic sequencing data. |

---

## 3. Disclosed Failure Modes & Stop-Rules

1. **Mandatory Stop-Rule 1 (Chemical Impossibility):**  
   If a user submits an impossible chemical structure (e.g. 5 chlorines on a single carbon, or missing valences), the engine **halts immediately** and refuses to design an enzyme.
2. **Mandatory Stop-Rule 2 (Fabricated Citation):**  
   If a proposed literature citation fails DOI verification or contains synthetic markers, the **Independent Challenger vetoes the candidate**, marking the report as `REJECTED`.
3. **Mandatory Stop-Rule 3 (Uncalibrated Chassis Sequence):**  
   If a generated DNA construct violates the host organism's GC content envelope (e.g. $<58\%$ or $>65\%$ for *Pseudomonas putida*), the sequence validator **halts translation** and flags codon optimization failure.
