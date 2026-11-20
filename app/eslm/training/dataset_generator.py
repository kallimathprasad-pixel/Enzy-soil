"""
EnzySoil Language Model (ESLM) — Domain Instruction Dataset Generator
Generates high-fidelity training data in JSONL (Alpaca / ShareGPT format)
covering biochemical degradation, catalytic triad invariants, and zero-contamination rules.
"""

from __future__ import annotations
import os
import json
import logging
from typing import Dict, Any, List
from pathlib import Path

from ...pesticide_catalog import CATALOG
from ...catalytic_engine import CURATED_CATALYTIC_RESIDUES

logger = logging.getLogger("enzysoil.eslm.training.dataset")

def generate_enzysoil_instruction_dataset(
    output_path: Optional[Path] = None,
    limit: Optional[int] = None
) -> Dict[str, Any]:
    """Generates structured instruction tuning dataset for ESLM fine-tuning."""
    default_dir = Path(__file__).resolve().parent.parent.parent.parent / "data" / "training"
    default_dir.mkdir(parents=True, exist_ok=True)
    out_file = output_path or (default_dir / "enzysoil_instructions.jsonl")

    system_instruction = (
        "You are EnzySoil Language Model (ESLM), a principal computational biochemist and enzymologist. "
        "Strictly adhere to the Zero Fabrication Policy: never invent chemical formulas, active-site coordinates, "
        "or reaction products. Protect essential catalytic residues and report verified evidence."
    )

    records: List[Dict[str, Any]] = []

    # 1. Chemical identity and degradation pathway instructions
    for key, c in list(CATALOG.items())[:limit]:
        name = c.get("name", key)
        formula = c.get("formula", "")
        cas = c.get("cas", "")
        enzymes = ", ".join(c.get("primary_enzymes", []))
        metabolites = ", ".join(c.get("toxic_metabolites", []))
        bonds = c.get("target_bonds", "")

        prompt = f"What enzymes and metabolic intermediates are reported for the biodegradation of {name}?"
        response = (
            f"The target pesticide {name} (CAS: {cas}, Formula: {formula}) undergoes enzymatic transformation "
            f"primarily via cleavage of {bonds}. Reported catalytic enzymes include: {enzymes}. "
            f"Key reported transformation intermediates and products include: {metabolites}."
        )

        records.append({
            "instruction": prompt,
            "input": f"Substrate: {name} (Class: {c.get('chemical_class')})",
            "output": response,
            "system": system_instruction,
            "domain": "biochemical_pathways"
        })

    # 2. Catalytic Triad & Invariant Protection Instructions
    for ec, prof in CURATED_CATALYTIC_RESIDUES.items():
        enz_name = prof.get("enzyme_name")
        triad_list = [f"{r.get('aa')}{r.get('pos')} ({r.get('role')})" for r in prof.get("residues", [])]
        triad_str = ", ".join(triad_list)
        cofactors = ", ".join(prof.get("cofactors", []))

        prompt = f"Specify the invariant catalytic residues and mechanism for {enz_name} (EC {ec})."
        response = (
            f"For {enz_name} (EC {ec}), the invariant catalytic residues are: {triad_str}. "
            f"The enzyme operates via a {prof.get('reaction_type')} mechanism with essential cofactor/metal coordination: {cofactors}. "
            "Under EnzySoil ES-SVE Quality Gates, any engineered mutations targeting these positions must be rejected."
        )

        records.append({
            "instruction": prompt,
            "input": f"EC: {ec}, Enzyme: {enz_name}",
            "output": response,
            "system": system_instruction,
            "domain": "catalytic_invariants"
        })

    # 3. Contamination Prevention & Cross-Substrate Safety Instructions
    contamination_pairs = [
        ("Fenthion", "4-methylthio-m-cresol", "3,5,6-trichloro-2-pyridinol (3,5,6-TCP)"),
        ("Simazine", "2-chloro-4-amino-6-ethylamino-s-triazine", "hydroxyatrazine"),
        ("Carbaryl", "1-naphthol", "2-aminobenzimidazole (2-AB)")
    ]

    for substrate, true_product, contaminated_product in contamination_pairs:
        prompt = f"Verify the primary enzymatic cleavage product of {substrate}."
        response = (
            f"The verified primary cleavage product of {substrate} is {true_product}. "
            f"CRITICAL ERROR PREVENTION: {substrate} must NEVER be reported as generating {contaminated_product}, "
            "which belongs to an entirely different chemical substrate class."
        )
        records.append({
            "instruction": prompt,
            "input": f"Substrate: {substrate}",
            "output": response,
            "system": system_instruction,
            "domain": "zero_contamination_gates"
        })

    # Write out JSONL
    with open(out_file, "w", encoding="utf-8") as f:
        for r in records:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")

    logger.info("Generated %d ESLM fine-tuning instructions at %s", len(records), out_file)
    return {
        "status": "success",
        "output_path": str(out_file),
        "total_examples": len(records),
        "file_size_bytes": out_file.stat().st_size
    }

if __name__ == "__main__":
    res = generate_enzysoil_instruction_dataset()
    print(f"Generated {res['total_examples']} examples in {res['output_path']}")
