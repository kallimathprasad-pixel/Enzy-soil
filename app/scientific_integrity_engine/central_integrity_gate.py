"""
EnzySoil Scientific Integrity Engine — Central Scientific Integrity Gate
The master platform-wide gatekeeper enforcing the Zero Fabrication Policy and 6-Tier Evidence Taxonomy.
Audits research runs, candidate designs, metabolic pathways, and literature citations.
Fails closed when critical scientific, stoichiometric, or topological violations occur.
"""

from __future__ import annotations
import uuid
import datetime
from typing import Dict, Any, List, Optional
from .taxonomy import EvidenceTier, ScientificStatus
from .structure_parser import MolecularStructureParser
from .chemical_identity_validator import ChemicalIdentityValidator
from .reaction_validator import ReactionValidator
from .metabolite_validator import MetaboliteValidator
from .enzyme_evidence_validator import EnzymeEvidenceValidator
from .sequence_and_design_validator import SequenceAndDesignValidator
from .computational_provenance_registry import ComputationalProvenanceRegistry
from .pathway_and_mineralisation_validator import PathwayAndMineralisationValidator
from .citation_validator import CitationValidator
from .environmental_feasibility_engine import EnvironmentalFeasibilityEngine

class CentralScientificIntegrityGate:
    """Master gatekeeper orchestrating all domain-specific scientific verification modules."""

    @classmethod
    def audit_research_run(cls, run_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Conducts a platform-wide scientific audit on an EnzySoil research run.
        """
        audit_id = f"audit-{uuid.uuid4().hex[:12]}"
        timestamp = datetime.datetime.now(datetime.timezone.utc).isoformat()
        gates_evaluated: Dict[str, Any] = {}
        critical_violations: List[str] = []

        # 1. Chemical Identity & Structure Gate
        compound = run_data.get("compound", {})
        compound_name = compound.get("name") or run_data.get("pesticide") or ""
        chem_audit = ChemicalIdentityValidator.validate_compound(
            compound_name=compound_name,
            formula=compound.get("formula"),
            smiles=compound.get("canonical_smiles"),
            molecular_weight=compound.get("molecular_weight"),
            iupac_name=compound.get("iupac_name"),
            cas=compound.get("cas")
        )
        gates_evaluated["Gate 1: Chemical Identity & Structure"] = chem_audit
        if not chem_audit["is_valid"]:
            critical_violations.append(chem_audit.get("error", "Chemical identity validation failed"))

        # 2. De Novo Enzyme / Candidate Design Gate (if present)
        de_novo = compound.get("de_novo_design", {})
        if de_novo:
            # Audit enzyme evidence
            designed_name = de_novo.get("designed_enzyme_name") or "De Novo Candidate"
            enz_audit = EnzymeEvidenceValidator.evaluate_enzyme_assignment(
                target_compound=compound_name,
                assigned_enzyme_name=designed_name,
                is_de_novo=True
            )
            gates_evaluated["Gate 4: Enzyme Evidence & Substrate Specificity"] = enz_audit
            if not enz_audit["is_valid"]:
                critical_violations.append(enz_audit.get("error", "Enzyme evidence validation failed"))

            # Audit sequence & construct
            seq_audit = SequenceAndDesignValidator.validate_construct(
                protein_sequence=de_novo.get("protein_sequence", ""),
                coding_dna_sequence=de_novo.get("coding_dna_sequence"),
                expression_cassette_dna=de_novo.get("full_dna_sequence") or de_novo.get("dna_sequence"),
                enzyme_name=designed_name
            )
            gates_evaluated["Gate 7: Sequence Integrity & Translation Round-Trip"] = seq_audit
            if not seq_audit["is_valid"]:
                critical_violations.append(seq_audit.get("error", "Sequence integrity validation failed"))

            # Audit computational docking provenance
            comp_audit = ComputationalProvenanceRegistry.evaluate_docking_metric(
                docking_score=de_novo.get("docking_score") or de_novo.get("binding_affinity_kcal_mol"),
                is_computed=de_novo.get("is_docking_computed", False)
            )
            gates_evaluated["Gate 6: Computational Reproducibility"] = comp_audit

        # 3. Pathway Gate
        pathways = run_data.get("pesticide_results", [{}])[0].get("metabolic_pathways", [])
        if pathways:
            path_audit = PathwayAndMineralisationValidator.validate_pathway(
                pesticide_name=compound_name,
                smiles=compound.get("canonical_smiles", ""),
                formula=compound.get("formula", ""),
                steps=pathways
            )
            gates_evaluated["Gate 2: Reaction Chemistry & Pathway Continuity"] = path_audit
            if not path_audit["is_valid"]:
                critical_violations.append(path_audit.get("error", "Pathway continuity validation failed"))

        # 4. Citations Gate
        literature = run_data.get("literature", [])
        verified_citations = []
        for lit in literature:
            cit_audit = CitationValidator.validate_citation(
                title=lit.get("title", ""),
                pmid=lit.get("pmid"),
                doi=lit.get("doi"),
                target_compound=compound_name
            )
            if cit_audit["is_valid"]:
                verified_citations.append(lit)
            else:
                critical_violations.append(cit_audit.get("error", "Citation invalid"))
        gates_evaluated["Gate 5: Citation Validity & Semantic Relevance"] = {
            "is_valid": len(critical_violations) == 0,
            "total_citations": len(literature),
            "verified_count": len(verified_citations)
        }

        # Determine overall verdict
        if critical_violations:
            overall_verdict = ScientificStatus.REJECTED_UNSUPPORTED_CLAIMS.value
            overall_tier = EvidenceTier.INVALID.value
            is_valid = False
        elif de_novo:
            overall_verdict = ScientificStatus.REQUIRES_WET_LAB_CONFIRMATION.value
            overall_tier = EvidenceTier.COMPUTATIONALLY_PREDICTED.value
            is_valid = True
        else:
            overall_verdict = ScientificStatus.VERIFIED.value
            overall_tier = chem_audit.get("evidence_tier", EvidenceTier.LITERATURE_SUPPORTED.value)
            is_valid = True

        return {
            "audit_id": audit_id,
            "timestamp": timestamp,
            "compound_name": compound_name,
            "is_valid": is_valid,
            "overall_verdict": overall_verdict,
            "evidence_tier": overall_tier,
            "critical_violations": critical_violations,
            "quality_gates": gates_evaluated,
            "disclaimer": (
                "Governed by the EnzySoil Zero Fabrication Policy. "
                "Computational designs represent predictive models requiring wet-lab validation."
            )
        }
