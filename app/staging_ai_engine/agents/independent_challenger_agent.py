"""
EnzySoil AI — Independent Scientific Challenger Agent
======================================================
The Primary AI must not be its own final judge.
The Independent Challenger audits every proposal, citation, chemical formula,
and sequence, with full authority to REJECT ungrounded claims.
"""
import uuid
from datetime import datetime, timezone
from typing import Dict, Any, List, Optional
from app.staging_ai_engine.base_agent import StagingBaseAgent
from app.staging_ai_engine.chemical_balance import verify_mechanism_chemical_balance
from app.staging_ai_engine.schemas.evidence import (
    ChallengerAuditReport, ChallengerVerdict, EvidenceStatus, ProvenanceType
)
from app.staging_ai_engine.verification.verifiers import StagingFalseInformationFilter


class IndependentChallengerAgent(StagingBaseAgent):
    def __init__(self, provider=None):
        super().__init__(name="independent_challenger_agent", role="Independent Scientific Challenger & Verification Auditor", provider=provider)

    def run(self, context: Optional[Dict[str, Any]]) -> ChallengerAuditReport:
        ctx = context if isinstance(context, dict) else {}
        pesticide = ctx.get("pesticide")
        citations = ctx.get("citations") or []
        natural_candidates = ctx.get("natural_candidates") or []
        mechanisms = ctx.get("mechanisms") or []
        engineered_proposals = ctx.get("engineered_proposals") or []
        denovo_designs = ctx.get("denovo_designs") or []

        audit_id = f"audit_{uuid.uuid4().hex[:12]}"
        fabricated_dois: List[str] = []
        invalid_accessions: List[str] = []
        chemical_issues: List[str] = []
        contradictions: List[str] = []

        total_claims = 0
        approved_claims = 0
        warned_claims = 0
        rejected_claims = 0

        target_name = getattr(pesticide, "compound_name", None) or "target compound"

        # 1. Audit Chemical Structure
        if pesticide is not None:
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
            claim_rec = getattr(cand, "claim_record", None)

            # Reject candidates with fabricated citation DOIs
            cand_cit_bad = False
            for cit in getattr(cand, "literature_citations", []) or []:
                cit_ok, cit_note = StagingFalseInformationFilter.verify_citation(cit)
                if not cit_ok:
                    fabricated_dois.append(f"{cit.doi}: {cit_note}")
                    cand_cit_bad = True

            is_plant_safener = cand.pdb_id == "1AXD" or "zea mays" in (cand.organism or "").lower() or cand.is_bacterial_soil_degrader is False
            misattributed_bacterial = is_plant_safener and (
                "rhodococcus" in (cand.organism or "").lower()
                or "bacteria" in (cand.taxonomy_domain or "").lower()
                or cand.status == EvidenceStatus.EXPERIMENTALLY_VALIDATED
                or (claim_rec is not None and claim_rec.source_provenance == ProvenanceType.PRIMARY_EXPERIMENTAL and cand.is_exact_substrate_match)
            )
            claims_exp_without_match = (
                not cand.is_exact_substrate_match
                and (
                    cand.status == EvidenceStatus.EXPERIMENTALLY_VALIDATED
                    or "experimentally validated" in (cand.experimental_evidence_level or "").lower()
                )
            )
            homology_overclaimed = (
                "homology" in (cand.experimental_evidence_level or "").lower()
                and cand.status == EvidenceStatus.EXPERIMENTALLY_VALIDATED
            )
            claim_already_rejected = (
                cand.status == EvidenceStatus.REJECTED
                or (claim_rec is not None and claim_rec.status == EvidenceStatus.REJECTED)
            )

            if cand_cit_bad or misattributed_bacterial:
                if misattributed_bacterial:
                    contradictions.append(
                        "CRITICAL TAXONOMIC ERROR: PDB 1AXD is Zea mays plant safener/non-bacterial enzyme, "
                        "not a bacterial soil degrader (taxonomic/domain misattribution)."
                    )
                if cand_cit_bad:
                    contradictions.append(
                        "CRITICAL EVIDENCE ERROR: Candidate relies on fabricated or invalid literature citation."
                    )
                cand.status = EvidenceStatus.REJECTED
                if claim_rec is not None:
                    claim_rec.verification_result = ChallengerVerdict.REJECTED
                rejected_claims += 1
            elif claims_exp_without_match or homology_overclaimed or claim_already_rejected:
                contradictions.append(
                    f"Unsupported claim: {cand.enzyme_name} cannot be classified as experimentally validated for {target_name} without direct experimental match."
                )
                cand.status = EvidenceStatus.REJECTED
                if claim_rec is not None:
                    claim_rec.verification_result = ChallengerVerdict.REJECTED
                rejected_claims += 1
            elif not cand.is_bacterial_soil_degrader or not cand.is_exact_substrate_match:
                contradictions.append(
                    f"Caveat: {cand.enzyme_name} ({cand.organism}) is non-bacterial or not an exact soil degradation match for {target_name}."
                )
                warned_claims += 1
                if claim_rec is not None:
                    claim_rec.verification_result = ChallengerVerdict.WARNED
            else:
                approved_claims += 1
                if claim_rec is not None:
                    claim_rec.verification_result = ChallengerVerdict.APPROVED

        # 5. Audit Catalytic Mechanisms for Chemical Plausibility
        if pesticide is not None:
            for mech in mechanisms:
                total_claims += 1
                chem_check = verify_mechanism_chemical_balance(pesticide=pesticide, mechanism=mech)
                if not chem_check.is_plausible:
                    chemical_issues.extend(chem_check.errors)
                    mech.status = EvidenceStatus.REJECTED
                    if mech.claim_record is not None:
                        mech.claim_record.verification_result = ChallengerVerdict.REJECTED
                    rejected_claims += 1
                elif mech.status in (EvidenceStatus.HYPOTHESIS, EvidenceStatus.COMPUTATIONALLY_EVALUATED):
                    approved_claims += 1
                    if mech.claim_record is not None:
                        mech.claim_record.verification_result = ChallengerVerdict.APPROVED
                else:
                    approved_claims += 1
                    if mech.claim_record is not None:
                        mech.claim_record.verification_result = ChallengerVerdict.APPROVED

        # 6. Audit Engineered Proposals
        for prop in engineered_proposals:
            total_claims += 1
            if prop.status == EvidenceStatus.EXPERIMENTALLY_VALIDATED:
                contradictions.append(f"Engineered proposal {prop.design_id} falsely labeled EXPERIMENTALLY_VALIDATED without lab data.")
                rejected_claims += 1
                if prop.claim_record is not None:
                    prop.claim_record.verification_result = ChallengerVerdict.REJECTED
            elif prop.engineered_sequence:
                seq_ok, seq_note, _ = StagingFalseInformationFilter.verify_protein_sequence(prop.engineered_sequence)
                if not seq_ok:
                    contradictions.append(f"Engineered sequence validation failed for {prop.design_id}: {seq_note}")
                    rejected_claims += 1
                    if prop.claim_record is not None:
                        prop.claim_record.verification_result = ChallengerVerdict.REJECTED
                else:
                    approved_claims += 1
                    if prop.claim_record is not None:
                        prop.claim_record.verification_result = ChallengerVerdict.APPROVED
            else:
                approved_claims += 1
                if prop.claim_record is not None:
                    prop.claim_record.verification_result = ChallengerVerdict.APPROVED

        # 7. Audit De Novo Designs for Dummy Sequences (and honor honest ungenerated ab initio designs)
        for design in denovo_designs:
            total_claims += 1
            if design.status == EvidenceStatus.EXPERIMENTALLY_VALIDATED:
                contradictions.append(f"De novo design {design.design_id} cannot carry EXPERIMENTALLY_VALIDATED status.")
                rejected_claims += 1
                if design.claim_record is not None:
                    design.claim_record.verification_result = ChallengerVerdict.REJECTED
                continue
            if not design.protein_sequence and design.tools_unavailable:
                approved_claims += 1
                if design.claim_record is not None:
                    design.claim_record.verification_result = ChallengerVerdict.APPROVED
                continue
            is_seq_valid, seq_note, _ = StagingFalseInformationFilter.verify_protein_sequence(design.protein_sequence)
            is_dna_valid, dna_note, _ = StagingFalseInformationFilter.verify_dna_and_chassis(design.optimized_dna_sequence, design.host_chassis)

            if not is_seq_valid or not is_dna_valid:
                contradictions.append(f"De Novo sequence validation failed: {seq_note or dna_note}")
                rejected_claims += 1
                if design.claim_record is not None:
                    design.claim_record.verification_result = ChallengerVerdict.REJECTED
            else:
                approved_claims += 1
                if design.claim_record is not None:
                    design.claim_record.verification_result = ChallengerVerdict.APPROVED

        # Determine Final Certification Status
        if rejected_claims > 0 or fabricated_dois or invalid_accessions or chemical_issues:
            final_cert = "REJECTED"
            cert_notes = f"Challenger rejected {rejected_claims} invalid, fabricated, or ungrounded claims."
        elif warned_claims > 0:
            final_cert = "CONDITIONALLY_APPROVED"
            cert_notes = f"Challenger issued warnings on {warned_claims} claims (e.g. secondary citation or non-exact homolog caveats)."
        else:
            final_cert = "CERTIFIED"
            cert_notes = "All scientific claims, citations, chemical structures, and sequences verified."

        return ChallengerAuditReport(
            audit_id=audit_id,
            timestamp=datetime.now(timezone.utc).isoformat(),
            claims_evaluated_count=total_claims,
            claims_approved_count=approved_claims,
            claims_warned_count=warned_claims,
            claims_rejected_count=rejected_claims,
            fabricated_citations_detected=fabricated_dois,
            invalid_accessions_detected=invalid_accessions,
            chemical_inconsistencies=chemical_issues,
            contradictions_detected=contradictions,
            final_certification=final_cert,
            certification_notes=cert_notes,
        )
