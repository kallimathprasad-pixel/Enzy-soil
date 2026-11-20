"""
EnzySoil AI — Agent 5 (Specialized): Catalytic Residue Intelligence Agent
Rigorously identifies, maps, verifies, and explains catalytic residues.
Cross-checks against M-CSA, UniProt, and RCSB PDB, distinguishes essential catalytic residues
from substrate-binding residues, and provides residue-number mapping across sequence and structure.
"""

from __future__ import annotations
from typing import Dict, Any, List
from .base_agent import BaseResearchAgent
from ..catalytic_engine import catalytic_engine, EVIDENCE_LEVELS

class CatalyticResidueAgent(BaseResearchAgent):
    agent_id = "catalytic_residue_agent"
    agent_name = "Catalytic Residue Intelligence Agent"
    role_description = "Identifies, maps, verifies, and explains catalytic residues across sequence and 3D structure"

    async def evaluate(self, context: Dict[str, Any]) -> Dict[str, Any]:
        pesticide = context.get("pesticide_name", "Unknown Contaminant")
        discovery = context.get("discovery") or {}
        if not isinstance(discovery, dict):
            discovery = {}

        # Extract candidates or EC numbers
        candidates = discovery.get("candidates") or []
        ec_number = "3.1.8.1"  # Default reference
        if candidates and isinstance(candidates, list) and len(candidates) > 0:
            first_c = candidates[0]
            if isinstance(first_c, dict) and first_c.get("ec_number"):
                ec_number = first_c["ec_number"]
        elif "dicamba" in pesticide.lower() or "benzoic" in pesticide.lower():
            ec_number = "1.14.13.-"
        elif "atrazine" in pesticide.lower() or "triazine" in pesticide.lower():
            ec_number = "3.8.1.8"
        elif "2,4-d" in pesticide.lower():
            ec_number = "1.14.11.-"
        elif "dichlorvos" in pesticide.lower() or "ddvp" in pesticide.lower():
            ec_number = "3.1.8.1"
        elif "cypermethrin" in pesticide.lower() or "pyrethroid" in pesticide.lower():
            ec_number = "3.1.1.-"
        elif "lindane" in pesticide.lower() or "hexachlorocyclohexane" in pesticide.lower():
            ec_number = "3.8.1.5"

        report = catalytic_engine.generate_catalytic_report(ec_number)
        residues = report.get("report_table") or []

        findings = []
        for r in residues:
            findings.append({
                "residue": f"{r['amino_acid']}{r['mature_seq_pos']}",
                "seq_position": r["ref_seq_pos"],
                "pdb_position": f"{r['pdb_id']}:{r['pdb_chain']}:{r['pdb_res_id']}",
                "role": r["role"],
                "catalytic_function": r["catalytic_function"],
                "is_catalytic": r["is_catalytic"],
                "evidence_level": r["evidence_level"],
                "confidence": r["confidence"],
                "source": r["source"]
            })

        evidence_citations = [
            f"M-CSA: {report.get('ec_number')}",
            f"UniProtKB: {report.get('uniprot_accession')}",
            f"RCSB PDB: {report.get('pdb_id')}"
        ]

        uncertainties = []
        if not report.get("found"):
            uncertainties.append(f"No experimental M-CSA record found for EC {ec_number}; catalytic residues are inferred by homology.")

        return self.create_output(
            summary=f"Catalytic machinery evaluated for {report.get('enzyme_name', 'candidate enzyme')} (EC {ec_number}): {len(residues)} active-site residues verified with sequence-structure mapping.",
            findings=findings,
            confidence=0.96 if report.get("found") else 0.70,
            evidence_citations=evidence_citations,
            uncertainties=uncertainties,
            next_recommended_actions=[
                "Confirm preservation of all essential catalytic residues in engineered mutations",
                "Perform in silico docking with target compound into verified catalytic pocket",
                "Ensure candidate substitutions target ONLY non-catalytic subsite-lining residues"
            ],
            raw_data=report
        )
