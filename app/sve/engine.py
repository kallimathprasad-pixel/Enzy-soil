"""
EnzySoil Scientific Verification Engine (ES-SVE) — Central Engine
Orchestrates all 10 Mandatory Scientific Quality Gates, computes evidence tiers
under the 7-Tier Scientific Evidence Classification Taxonomy, and persists
audit records into the database.
"""

from __future__ import annotations
import uuid
from datetime import datetime, timezone
from typing import Dict, Any, List, Optional

from .constants import (
    GATE_1_CHEMICAL_IDENTITY,
    GATE_2_REACTION_CHEMISTRY,
    GATE_3_METABOLITE_IDENTITY,
    GATE_4_ENZYME_EVIDENCE,
    GATE_5_CITATION_VALIDITY,
    GATE_6_COMPUTATIONAL,
    GATE_7_SEQUENCE_INTEGRITY,
    GATE_8_STRUCTURAL,
    GATE_9_ENVIRONMENTAL,
    GATE_10_FINAL_AUDIT,
    EVIDENCE_VERIFIED_EXPERIMENTAL,
    EVIDENCE_PUBLISHED_BIOCHEMICAL,
    EVIDENCE_COMPUTATIONALLY_SUPPORTED,
    EVIDENCE_LITERATURE_HYPOTHESIS,
    EVIDENCE_AI_HYPOTHESIS,
    EVIDENCE_UNVERIFIED,
    EVIDENCE_CONTRADICTED,
    STATUS_PASSED,
    STATUS_DOWNGRADED,
    STATUS_REJECTED,
    STATUS_INCONCLUSIVE
)

from .gates.chemical_identity_gate import ChemicalIdentityGate
from .gates.reaction_chemistry_gate import ReactionChemistryGate
from .gates.metabolite_gate import MetaboliteIdentityGate
from .gates.enzyme_evidence_gate import EnzymeEvidenceGate
from .gates.citation_validity_gate import CitationValidityGate
from .gates.computational_gate import ComputationalReproducibilityGate
from .gates.sequence_integrity_gate import SequenceIntegrityGate
from .gates.structural_gate import StructuralPlausibilityGate
from .gates.environmental_gate import EnvironmentalRelevanceGate
from .gates.final_audit_gate import FinalScientificAuditGate

from ..db import save_sve_audit_record, get_sve_audit_record, list_sve_audit_records


class ScientificVerificationEngine:
    """
    Master engine orchestrating all 10 scientific quality gates and enforcing
    zero fabrication across EnzySoil AI.
    """

    def __init__(self):
        self.gate_1 = ChemicalIdentityGate()
        self.gate_2 = ReactionChemistryGate()
        self.gate_3 = MetaboliteIdentityGate()
        self.gate_4 = EnzymeEvidenceGate()
        self.gate_5 = CitationValidityGate()
        self.gate_6 = ComputationalReproducibilityGate()
        self.gate_7 = SequenceIntegrityGate()
        self.gate_8 = StructuralPlausibilityGate()
        self.gate_9 = EnvironmentalRelevanceGate()
        self.gate_10 = FinalScientificAuditGate()

    def verify_claim(
        self,
        claim_text: str,
        compound_name: str,
        enzyme_name: Optional[str] = None,
        ec_number: Optional[str] = None,
        context: Optional[Dict[str, Any]] = None,
        persist: bool = True
    ) -> Dict[str, Any]:
        """
        Executes an end-to-end multi-gate scientific verification of a claim,
        research hypothesis, or enzyme design construct.
        """
        context = context or {}
        claim_id = context.get("claim_id") or f"sve-{uuid.uuid4().hex[:12]}"
        gate_results: Dict[str, Dict[str, Any]] = {}
        corrections_applied: List[str] = []
        source_records: List[Dict[str, Any]] = []

        # Gate 1: Chemical Identity
        formula = context.get("formula")
        smiles = context.get("smiles")
        g1_res = self.gate_1.evaluate(compound_name, formula=formula, smiles=smiles)
        gate_results[GATE_1_CHEMICAL_IDENTITY] = g1_res
        if g1_res.get("canonical_name") and g1_res.get("canonical_name").lower() != (compound_name or "").lower():
            corrections_applied.append(f"Standardized compound name to '{g1_res.get('canonical_name')}'")
        if g1_res.get("reference"):
            source_records.append(g1_res["reference"])

        # Gate 2 & Gate 3: Reactions & Metabolites
        pathway_steps = context.get("pathway_steps") or context.get("steps")
        target_bond = context.get("target_bond")
        products = context.get("products")
        substrate_formula = g1_res.get("verified_formula") or formula or ""

        if target_bond or products:
            g2_res = self.gate_2.evaluate_transformation(
                substrate_name=compound_name,
                substrate_formula=substrate_formula,
                target_bond=target_bond or "Unknown bond",
                proposed_enzyme_class=enzyme_name or "Hydrolase",
                products=products
            )
            gate_results[GATE_2_REACTION_CHEMISTRY] = g2_res

        if products:
            # Check for cross-contamination
            g3_res = self.gate_3.evaluate_pathway_intermediates(compound_name, products, parent_formula=substrate_formula)
            gate_results[GATE_3_METABOLITE_IDENTITY] = g3_res
            if not g3_res.get("is_valid"):
                corrections_applied.append(f"Detected prohibited metabolite contamination: {g3_res.get('contaminated_metabolites')}")
        elif pathway_steps:
            # Check pathway steps
            step_products = []
            for step in pathway_steps:
                prods = step.get("products") or []
                if isinstance(prods, list):
                    for p in prods:
                        if isinstance(p, dict):
                            step_products.append(p)
                        elif isinstance(p, str):
                            step_products.append({"name": p})
            g3_res = self.gate_3.evaluate_pathway_intermediates(compound_name, step_products, parent_formula=substrate_formula)
            gate_results[GATE_3_METABOLITE_IDENTITY] = g3_res

        # Gate 4: Enzyme Evidence
        if enzyme_name or ec_number:
            catalytic_residues = context.get("catalytic_residues") or []
            uniprot_accession = context.get("uniprot_accession")
            g4_res = self.gate_4.evaluate_enzyme_evidence(
                enzyme_name=enzyme_name or "Unknown Enzyme",
                ec_number=ec_number or "",
                target_pesticide=compound_name,
                catalytic_residues=catalytic_residues,
                uniprot_accession=uniprot_accession
            )
            gate_results[GATE_4_ENZYME_EVIDENCE] = g4_res

        # Gate 5: Citation Validity
        citations = context.get("citations") or []
        pmid = context.get("pmid")
        doi = context.get("doi")
        if citations or pmid or doi:
            cit_evals = []
            if citations and isinstance(citations, list):
                for cit in citations:
                    cit_str = cit.get("title") if isinstance(cit, dict) else str(cit)
                    p_id = cit.get("pmid") if isinstance(cit, dict) else None
                    d_id = cit.get("doi") if isinstance(cit, dict) else None
                    c_res = self.gate_5.evaluate_citation(cit_str, pmid=p_id, doi=d_id, target_compound=compound_name)
                    cit_evals.append(c_res)
            elif pmid or doi:
                cit_evals.append(self.gate_5.evaluate_citation(claim_text, pmid=pmid, doi=doi, target_compound=compound_name))

            # Aggregate citation gate
            any_fail = any(c.get("status") == "FAIL" for c in cit_evals)
            any_pass = any(c.get("status") == "PASS" for c in cit_evals)
            gate_results[GATE_5_CITATION_VALIDITY] = {
                "gate": GATE_5_CITATION_VALIDITY,
                "status": "FAIL" if any_fail else ("PASS" if any_pass else "WARN"),
                "is_valid": not any_fail and any_pass,
                "evidence_tier": EVIDENCE_CONTRADICTED if any_fail else (EVIDENCE_VERIFIED_EXPERIMENTAL if any_pass else EVIDENCE_UNVERIFIED),
                "citations_evaluated": cit_evals
            }

        # Gate 6: Computational Metric
        if "computational_metric" in context or "docking_score" in context:
            metric_name = context.get("metric_name") or ("docking_score" if "docking_score" in context else "affinity")
            val = context.get("docking_score") if "docking_score" in context else context.get("computational_metric")
            method = context.get("method_declared") or "molecular docking"
            software = context.get("software")
            g6_res = self.gate_6.evaluate_computational_metric(metric_name, val, method, software=software)
            gate_results[GATE_6_COMPUTATIONAL] = g6_res

        # Gate 7: Sequence Integrity
        protein_seq = context.get("protein_sequence") or context.get("sequence")
        dna_seq = context.get("dna_sequence")
        if protein_seq or dna_seq:
            g7_res = self.gate_7.evaluate_construct(
                protein_sequence=protein_seq or "",
                dna_sequence=dna_seq,
                expression_host=context.get("expression_host", "E. coli"),
                active_site_residues=context.get("active_site_residues")
            )
            gate_results[GATE_7_SEQUENCE_INTEGRITY] = g7_res

        # Gate 8: Structural Plausibility
        pdb_id = context.get("pdb_id")
        mutations = context.get("mutations")
        if pdb_id or mutations:
            g8_res = self.gate_8.evaluate_structure_and_mutations(
                pdb_id=pdb_id or "1HZY",
                ec_number=ec_number or "3.1.8.1",
                mutations=mutations or [],
                sequence=protein_seq
            )
            gate_results[GATE_8_STRUCTURAL] = g8_res

        # Gate 9: Environmental Assessment
        soil_conds = context.get("soil_conditions") or {}
        if soil_conds or "ph" in context or "temperature_c" in context:
            ph = context.get("ph") or soil_conds.get("ph")
            temp = context.get("temperature_c") or soil_conds.get("temperature_c")
            texture = context.get("soil_texture") or soil_conds.get("soil_texture")
            om = context.get("organic_matter_pct") or soil_conds.get("organic_matter_pct")
            moist = context.get("moisture_pct") or soil_conds.get("moisture_pct")
            koc = context.get("koc_ml_g") or soil_conds.get("koc_ml_g")
            g9_res = self.gate_9.evaluate_soil_feasibility(
                pesticide_name=compound_name,
                ph=ph,
                temperature_c=temp,
                soil_texture=texture,
                organic_matter_pct=om,
                moisture_pct=moist,
                koc_ml_g=koc
            )
            gate_results[GATE_9_ENVIRONMENTAL] = g9_res

        # Gate 10: Final Scientific Audit & Evidence Tier Synthesis
        g10_res = self.gate_10.synthesize_audit(
            claim_text=claim_text,
            compound_name=compound_name,
            gate_results=gate_results
        )
        gate_results[GATE_10_FINAL_AUDIT] = g10_res

        now_iso = datetime.now(timezone.utc).isoformat()
        audit_record = {
            "claim_id": claim_id,
            "claim_text": claim_text,
            "compound_name": compound_name,
            "enzyme_name": enzyme_name,
            "ec_number": ec_number,
            "evidence_tier": g10_res.get("evidence_tier", EVIDENCE_UNVERIFIED),
            "overall_status": g10_res.get("overall_status", STATUS_INCONCLUSIVE),
            "verdict_summary": g10_res.get("verdict_summary", ""),
            "disclaimer": g10_res.get("disclaimer", ""),
            "critical_failures": g10_res.get("critical_failures", []),
            "quality_gates": gate_results,
            "source_records": source_records,
            "computational_tool": "ES-SVE v5.0",
            "software_version": "5.0.0",
            "calculation_parameters": {
                "compound_name": compound_name,
                "enzyme_name": enzyme_name,
                "ec_number": ec_number,
                "context_keys": list(context.keys())
            },
            "original_claim": {"claim_text": claim_text, "context": context},
            "corrections_applied": corrections_applied,
            "reviewer_status": "automated_audit",
            "created_at": now_iso
        }

        if persist:
            try:
                save_sve_audit_record(audit_record)
            except Exception as e:
                audit_record["persistence_error"] = str(e)

        return audit_record

    # --- Specialized High-Level Gate Helper Methods ---

    def verify_chemical_identity(self, compound_name: str, formula: Optional[str] = None, smiles: Optional[str] = None) -> Dict[str, Any]:
        return self.gate_1.evaluate(compound_name, formula=formula, smiles=smiles)

    def verify_metabolic_pathway(
        self,
        compound_name: str,
        steps: List[Dict[str, Any]],
        substrate_formula: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Audits an entire multi-step metabolic pathway for chemical mass balance and cross-contamination.
        """
        g1 = self.gate_1.evaluate(compound_name)
        formula = substrate_formula or g1.get("verified_formula", "")

        step_results = []
        all_products = []
        is_pathway_valid = True

        for idx, step in enumerate(steps, 1):
            prods = step.get("products") or []
            prod_dicts = []
            for p in prods:
                if isinstance(p, dict):
                    prod_dicts.append(p)
                    all_products.append(p)
                elif isinstance(p, str):
                    d = {"name": p}
                    prod_dicts.append(d)
                    all_products.append(d)

            # Check bond and products for this step
            r_eval = self.gate_2.evaluate_transformation(
                substrate_name=compound_name if idx == 1 else "Intermediate",
                substrate_formula=formula if idx == 1 else "",
                target_bond=step.get("scissile_bond") or step.get("target_bond") or "Hydrolysis",
                proposed_enzyme_class=step.get("enzyme_name") or "Hydrolase",
                products=prod_dicts
            )
            step_results.append({"step_index": idx, "evaluation": r_eval})
            if not r_eval.get("is_feasible"):
                is_pathway_valid = False

        # Metabolite cross-contamination check
        m_eval = self.gate_3.evaluate_pathway_intermediates(compound_name, all_products, parent_formula=formula)
        if not m_eval.get("is_valid"):
            is_pathway_valid = False

        # Gate 10 synthesis
        gate_map = {
            GATE_1_CHEMICAL_IDENTITY: g1,
            GATE_2_REACTION_CHEMISTRY: {"status": "PASS" if is_pathway_valid else "FAIL", "steps": step_results},
            GATE_3_METABOLITE_IDENTITY: m_eval
        }
        synthesis = self.gate_10.synthesize_audit(
            claim_text=f"Metabolic degradation pathway for {compound_name}",
            compound_name=compound_name,
            gate_results=gate_map
        )

        return {
            "compound_name": compound_name,
            "is_pathway_valid": is_pathway_valid and m_eval.get("is_valid", False),
            "evidence_tier": synthesis.get("evidence_tier"),
            "overall_status": synthesis.get("overall_status"),
            "verdict_summary": synthesis.get("verdict_summary"),
            "disclaimer": synthesis.get("disclaimer"),
            "cross_contamination_detected": not m_eval.get("is_valid", False),
            "prohibited_transfers": m_eval.get("prohibited_transfers", []),
            "step_evaluations": step_results,
            "metabolite_gate": m_eval
        }

    def verify_sequence_construct(
        self,
        protein_sequence: str,
        dna_sequence: Optional[str] = None,
        expression_host: str = "E. coli",
        active_site_residues: Optional[List[int]] = None,
        assembly_method: str = "BioBrick (EcoRI/PstI)"
    ) -> Dict[str, Any]:
        return self.gate_7.evaluate_construct(
            protein_sequence=protein_sequence,
            dna_sequence=dna_sequence,
            expression_host=expression_host,
            active_site_residues=active_site_residues,
            assembly_method=assembly_method
        )

    def verify_citation(
        self,
        citation_text: str,
        pmid: Optional[str] = None,
        doi: Optional[str] = None,
        abstract: Optional[str] = None,
        target_compound: Optional[str] = None
    ) -> Dict[str, Any]:
        return self.gate_5.evaluate_citation(
            citation_text=citation_text,
            pmid=pmid,
            doi=doi,
            abstract=abstract,
            target_compound=target_compound
        )

    def verify_soil_feasibility(
        self,
        pesticide_name: str,
        ph: Optional[float] = None,
        temperature_c: Optional[float] = None,
        soil_texture: Optional[str] = None,
        organic_matter_pct: Optional[float] = None,
        moisture_pct: Optional[float] = None,
        koc_ml_g: Optional[float] = None
    ) -> Dict[str, Any]:
        return self.gate_9.evaluate_soil_feasibility(
            pesticide_name=pesticide_name,
            ph=ph,
            temperature_c=temperature_c,
            soil_texture=soil_texture,
            organic_matter_pct=organic_matter_pct,
            moisture_pct=moisture_pct,
            koc_ml_g=koc_ml_g
        )

    def get_audit_record(self, claim_id: str) -> Optional[Dict[str, Any]]:
        return get_sve_audit_record(claim_id)

    def list_audits(self, compound_name: Optional[str] = None, evidence_tier: Optional[str] = None, limit: int = 50) -> List[Dict[str, Any]]:
        return list_sve_audit_records(compound_name=compound_name, evidence_tier=evidence_tier, limit=limit)


# Global singleton instance
scientific_verification_engine = ScientificVerificationEngine()
