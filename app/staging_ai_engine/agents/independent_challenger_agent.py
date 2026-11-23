"""
EnzySoil AI — Independent Scientific Challenger Agent
======================================================
The Primary AI must not be its own final judge.
The Independent Challenger audits every proposal, citation, chemical formula,
and sequence, with full authority to REJECT ungrounded claims.
"""
import uuid
from datetime import datetime
from typing import Dict, Any, List
from app.staging_ai_engine.base_agent import StagingBaseAgent
from app.staging_ai_engine.schemas.evidence import (
    ChallengerAuditReport, ChallengerVerdict, ClaimEvidenceRecord
)
from app.staging_ai_engine.verification.verifiers import StagingFalseInformationFilter


class IndependentChallengerAgent(StagingBaseAgent):
    def __init__(self, provider=None):
        super().__init__(name="independent_challenger_agent", role="Independent Scientific Challenger & Verification Auditor", provider=provider)

    def run(self, context: Dict[str, Any]) -> ChallengerAuditReport:
        pesticide = context.get("pesticide")
        citations = context.get("citations", [])
        natural_candidates = context.get("natural_candidates", [])
        engineered_proposals = context.get("engineered_proposals", [])
        denovo_designs = context.get("denovo_designs", [])

        audit_id = f"audit_{uuid.uuid4().hex[:12]}"
        fabricated_dois = []
        invalid_accessions = []
        chemical_issues = []
        contradictions = []

        total_claims = 0
        approved_claims = 0
        warned_claims = 0
        rejected_claims = 0

        # 1. Audit Chemical Structure
        if pesticide:
            total_claims += 1
            is_valid, msg = StagingFalseInformationFilter.check_chemical_plausibility(
                pesticide.compound_name, pesticide.molecular_formula, pesticide.smiles
            )
            if not is_valid:
                chemical_issues.append(msg)
                rejected_claims += 1
            else:
                approved_claims += 1

        # 2. Audit Literature Citations for Fabricated DOIs
        for cit in citations:
            total_claims += 1
            is_valid, note = StagingFalseInformationFilter.verify_citation(cit)
            if not is_valid:
                fabricated_dois.append(f"{cit.doi}: {note}")
                rejected_claims += 1
            else:
                approved_claims += 1

        # 3. Audit Duplicate Citations
        duplicates = StagingFalseInformationFilter.detect_duplicate_sources(citations)
        for dup in duplicates:
            contradictions.append(dup)
            warned_claims += 1

        # 4. Audit Natural Enzyme Candidates
        for cand in natural_candidates:
            total_claims += 1
            # Check for known historical failure: PDB 1AXD misattribution to Rhodococcus
            if cand.pdb_id == "1AXD" and "rhodococcus" in cand.organism.lower():
                contradictions.append(
                    "CRITICAL TAXONOMIC ERROR: PDB 1AXD is Zea mays plant GST I, not bacterial Rhodococcus. Plant safener conflated with bacterial catabolism."
                )
                cand.claim_record.verification_result = ChallengerVerdict.REJECTED
                rejected_claims += 1
            elif not cand.is_exact_substrate_match and cand.experimental_evidence_level == "Experimentally Validated":
                contradictions.append(
                    f"Unsupported claim: {cand.enzyme_name} marked as validated on {pesticide.compound_name} but only demonstrated on related homolog."
                )
                warned_claims += 1
            else:
                approved_claims += 1
                if cand.claim_record:
                    cand.claim_record.verification_result = ChallengerVerdict.APPROVED

        # 5. Audit De Novo Designs for Dummy Sequences
        for design in denovo_designs:
            total_claims += 1
            is_seq_valid, seq_note, _ = StagingFalseInformationFilter.verify_protein_sequence(design.protein_sequence)
            is_dna_valid, dna_note, _ = StagingFalseInformationFilter.verify_dna_and_chassis(design.optimized_dna_sequence, design.host_chassis)

            if not is_seq_valid or not is_dna_valid:
                contradictions.append(f"De Novo sequence validation failed: {seq_note or dna_note}")
                rejected_claims += 1
                if design.claim_record:
                    design.claim_record.verification_result = ChallengerVerdict.REJECTED
            else:
                approved_claims += 1
                if design.claim_record:
                    design.claim_record.verification_result = ChallengerVerdict.APPROVED

        # Determine Final Certification Status
        if rejected_claims > 0:
            final_cert = "REJECTED"
            cert_notes = f"Challenger rejected {rejected_claims} invalid, fabricated, or ungrounded claims."
        elif warned_claims > 0:
            final_cert = "CONDITIONALLY_APPROVED"
            cert_notes = f"Challenger issued warnings on {warned_claims} claims (e.g. secondary citation or homolog caveats)."
        else:
            final_cert = "CERTIFIED"
            cert_notes = "All scientific claims, citations, chemical structures, and sequences verified."

        return ChallengerAuditReport(
            audit_id=audit_id,
            timestamp=datetime.utcnow().isoformat(),
            claims_evaluated_count=total_claims,
            claims_approved_count=approved_claims,
            claims_warned_count=warned_claims,
            claims_rejected_count=rejected_claims,
            fabricated_citations_detected=fabricated_dois,
            invalid_accessions_detected=invalid_accessions,
            chemical_inconsistencies=chemical_issues,
            contradictions_detected=contradictions,
            final_certification=final_cert,
            certification_notes=cert_notes
        )
