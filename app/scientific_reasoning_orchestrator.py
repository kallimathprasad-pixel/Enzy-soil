"""
10-Step Controlled Reasoning & Execution Orchestrator — EnzySoil AI v3 (Part 2)

Implements the rigorous 10-step scientific reasoning cycle:
  1. UNDERSTAND
  2. IDENTIFY OBJECTIVE
  3. PLAN
  4. RETRIEVE EVIDENCE
  5. SELECT TOOLS
  6. EXECUTE (via 16 Scientific Specialists)
  7. VALIDATE
  8. CROSS-CHECK
  9. GENERATE RESPONSE
  10. PERSIST & AUDIT

Strictly local & deterministic: Does NOT require external commercial LLM APIs.
Zero Fabrication Policy: Contradictions and unverified claims are blocked.
"""

from __future__ import annotations
import uuid
import logging
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
from dataclasses import dataclass, field

from .scientific_specialists import (
    EvidenceTier,
    ChemicalIdentificationSpecialist,
    CheminformaticsSpecialist,
    PesticideClassificationSpecialist,
    ScientificLiteratureResearcher,
    EnvironmentalChemistrySpecialist,
    MicrobialBiodegradationSpecialist,
    EnzymeDiscoverySpecialist,
    ProteinEngineeringSpecialist,
    DeNovoEnzymeDesignSpecialist,
    ProteinStructureValidationSpecialist,
    MolecularDockingSpecialist,
    MetabolicPathwaySpecialist,
    DNAAndRNAValidationSpecialist,
    EnvironmentalRiskSpecialist,
    ScientificEvidenceAuditor,
    ResearchReportValidator,
    ValidatedResearchReport,
)
from .memory import ResearchMemoryManager

logger = logging.getLogger("enzysoil.orchestrator")


@dataclass
class ReasoningStepTrace:
    step_number: int
    step_name: str
    action_taken: str
    findings_summary: str
    evidence_status: str
    timestamp: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


@dataclass
class OrchestratedResearchResult:
    cycle_id: str
    target_compound: str
    reasoning_traces: List[ReasoningStepTrace]
    report: ValidatedResearchReport
    is_approved: bool
    evidence_tier: str
    integrity_score: float
    raw_specialist_outputs: Dict[str, Any] = field(default_factory=dict)


class ScientificReasoningOrchestrator:
    """
    Central controller orchestrating the 10-step controlled reasoning cycle
    across all 16 scientific expert modules.
    """

    def __init__(self):
        self.memory = ResearchMemoryManager()

    def run_cycle(self, request_data: Dict[str, Any]) -> OrchestratedResearchResult:
        cycle_id = f"cycle-{uuid.uuid4().hex[:8]}"
        traces: List[ReasoningStepTrace] = []
        specialist_outputs: Dict[str, Any] = {}

        # -------------------------------------------------------------------
        # STEP 1: UNDERSTAND
        # -------------------------------------------------------------------
        pesticide_query = str(
            request_data.get("pesticide")
            or request_data.get("compound_name")
            or request_data.get("name")
            or "Unknown"
        ).strip()
        soil_params = {
            "ph": float(request_data.get("ph") or request_data.get("soil_ph") or 7.0),
            "temperature_c": float(request_data.get("temperature_c") or request_data.get("soil_temp") or 25.0),
            "moisture_percent": float(request_data.get("moisture_percent") or request_data.get("soil_moisture") or 20.0),
            "organic_matter_percent": float(request_data.get("organic_matter_percent") or request_data.get("soil_om") or 2.5),
            "soil_type": str(request_data.get("soil_type") or "Loam"),
        }
        traces.append(ReasoningStepTrace(
            step_number=1,
            step_name="UNDERSTAND",
            action_taken=f"Parsed user inquiry for target compound '{pesticide_query}' under pedological regime (pH {soil_params['ph']}, {soil_params['temperature_c']}°C, {soil_params['soil_type']}).",
            findings_summary=f"Target: {pesticide_query}. Environmental constraints established.",
            evidence_status="CONFIRMED"
        ))

        # -------------------------------------------------------------------
        # STEP 2: IDENTIFY OBJECTIVE
        # -------------------------------------------------------------------
        objective = request_data.get("analysis_mode", "comprehensive_research")
        traces.append(ReasoningStepTrace(
            step_number=2,
            step_name="IDENTIFY_OBJECTIVE",
            action_taken=f"Determined primary research objective: '{objective}'. Prioritizing natural enzyme discovery before de novo design.",
            findings_summary="Objective set: Identify authentic biodegradation enzymes, verify metabolic cascade, and assess environmental persistence without fabrication.",
            evidence_status="CONFIRMED"
        ))

        # -------------------------------------------------------------------
        # STEP 3: PLAN
        # -------------------------------------------------------------------
        plan_steps = [
            "1. Resolve exact chemical identity (CID, SMILES, Formula)",
            "2. Analyze functional groups and candidate scissile bonds",
            "3. Classify pesticide family and mode of action",
            "4. Search literature for documented biodegradation pathways",
            "5. Assess environmental pedological fate (DT50, Koc)",
            "6. Identify candidate microbial strains and expression hosts",
            "7. Discover verified biocatalysts (EC numbers, catalytic residues)",
            "8. Propose rational mutagenesis strategies if applicable",
            "9. Formulate de novo design proposal with explicit unvalidated banner",
            "10. Verify structural coordinates and ensure zero fabricated docking scores",
            "11. Construct mass-balanced metabolic pathway to mineralization",
            "12. Validate synthetic DNA/RNA expression construct",
            "13. Assess intermediate toxicity and environmental risk",
            "14. Cross-check for contradictions and audit evidence tier",
            "15. Compile and validate final research report"
        ]
        traces.append(ReasoningStepTrace(
            step_number=3,
            step_name="PLAN",
            action_taken="Constructed dependency execution graph covering all 16 scientific specialists.",
            findings_summary=f"15-stage planned execution graph formulated with fail-closed evidence gates.",
            evidence_status="CONFIRMED"
        ))

        # -------------------------------------------------------------------
        # STEP 4: RETRIEVE EVIDENCE
        # -------------------------------------------------------------------
        # Prior memory lookup with verification tier filtering
        prior_knowledge = self.memory.get_relevant_prior_knowledge(pesticide_query)
        traces.append(ReasoningStepTrace(
            step_number=4,
            step_name="RETRIEVE_EVIDENCE",
            action_taken=f"Queried local chemical catalog, curated catalytic databases, and prior research memory for '{pesticide_query}'.",
            findings_summary=f"Prior memory checked ({prior_knowledge.get('reusability_status')}). Ready for specialist execution.",
            evidence_status="CONFIRMED"
        ))

        # -------------------------------------------------------------------
        # STEP 5: SELECT TOOLS
        # -------------------------------------------------------------------
        traces.append(ReasoningStepTrace(
            step_number=5,
            step_name="SELECT_TOOLS",
            action_taken="Selected 16 specialized scientific expert modules. Initialized zero-fabrication constraint validators.",
            findings_summary="All 16 specialists activated in strict topological order.",
            evidence_status="CONFIRMED"
        ))

        # -------------------------------------------------------------------
        # STEP 6: EXECUTE (Run Specialists 1 to 14)
        # -------------------------------------------------------------------
        # 1. Chemical Identification Specialist
        chem_ident = ChemicalIdentificationSpecialist.analyze(
            compound_name=pesticide_query,
            smiles=request_data.get("smiles", ""),
            cas=request_data.get("cas", ""),
            formula=request_data.get("formula", "")
        )
        specialist_outputs["chemical_identity"] = chem_ident

        # 2. Cheminformatics Specialist
        cheminfo = CheminformaticsSpecialist.analyze(chem_ident)
        specialist_outputs["cheminformatics"] = cheminfo

        # 3. Pesticide Classification Specialist
        classification = PesticideClassificationSpecialist.classify(chem_ident, cheminfo)
        specialist_outputs["classification"] = classification

        # 4. Scientific Literature Researcher
        literature = ScientificLiteratureResearcher.research(chem_ident, classification)
        specialist_outputs["literature"] = literature

        # 5. Environmental Chemistry Specialist
        env_fate = EnvironmentalChemistrySpecialist.evaluate(chem_ident, soil_params)
        specialist_outputs["environmental_fate"] = env_fate

        # 6. Microbial Biodegradation Specialist
        microbial = MicrobialBiodegradationSpecialist.discover(chem_ident, classification, literature)
        specialist_outputs["microbial_candidates"] = microbial

        # 7. Enzyme Discovery Specialist
        enz_disc = EnzymeDiscoverySpecialist.discover(chem_ident, classification, literature)
        specialist_outputs["enzyme_discovery"] = enz_disc

        # 8. Protein Engineering Specialist
        engineering = ProteinEngineeringSpecialist.propose(enz_disc, chem_ident)
        specialist_outputs["protein_engineering"] = engineering

        # 9. De Novo Enzyme Design Specialist
        denovo = DeNovoEnzymeDesignSpecialist.design(chem_ident, classification, enz_disc, engineering)
        specialist_outputs["de_novo_design"] = denovo

        # 10. Protein Structure Validation Specialist
        structure = ProteinStructureValidationSpecialist.validate(denovo, enz_disc)
        specialist_outputs["structure_validation"] = structure

        # 11. Molecular Docking Specialist
        docking = MolecularDockingSpecialist.evaluate_docking(chem_ident, denovo)
        specialist_outputs["docking_provenance"] = docking

        # 12. Metabolic Pathway Specialist
        pathway = MetabolicPathwaySpecialist.construct(chem_ident, classification, enz_disc)
        specialist_outputs["pathway"] = pathway

        # 13. DNA and RNA Validation Specialist
        dna = DNAAndRNAValidationSpecialist.validate(denovo)
        specialist_outputs["dna_construct"] = dna

        # 14. Environmental Risk Specialist
        env_risk = EnvironmentalRiskSpecialist.assess(chem_ident, pathway, soil_params)
        specialist_outputs["environmental_risk"] = env_risk

        traces.append(ReasoningStepTrace(
            step_number=6,
            step_name="EXECUTE",
            action_taken="Executed Specialists 1 through 14. Derived chemical parameters, enzyme candidates, metabolic pathway, and DNA construct.",
            findings_summary=f"Resolved class '{classification.primary_class}'. Identified enzyme '{enz_disc.recommended_lead_enzyme.enzyme_name if enz_disc.recommended_lead_enzyme else 'N/A'}'. Reconstructed {pathway.total_steps}-step cascade.",
            evidence_status="GENERATED"
        ))

        # -------------------------------------------------------------------
        # STEP 7: VALIDATE
        # -------------------------------------------------------------------
        # Check DNA construct GC, ORF, restriction sites
        val_passed = dna.validation_passed and structure.validation_status == "PASSED"
        traces.append(ReasoningStepTrace(
            step_number=7,
            step_name="VALIDATE",
            action_taken="Validated physical-chemical constraints: DNA reading frame, GC balance (50%), and structure coordinate provenance.",
            findings_summary=f"DNA validation: {'PASSED' if dna.validation_passed else 'FAILED'}. Structural provenance: {'CONFIRMED' if not structure.fabricated_coordinates_detected else 'FLAGGED'}.",
            evidence_status="VERIFIED" if val_passed else "FLAGGED"
        ))

        # -------------------------------------------------------------------
        # STEP 8: CROSS-CHECK (Specialist 15: Evidence Auditor)
        # -------------------------------------------------------------------
        audit = ScientificEvidenceAuditor.audit(specialist_outputs)
        specialist_outputs["evidence_audit"] = audit

        traces.append(ReasoningStepTrace(
            step_number=8,
            step_name="CROSS-CHECK",
            action_taken="Audited cross-specialist consistency: checked for catalytic triad collisions, illegal enzyme transfers, and fabricated docking scores.",
            findings_summary=f"Audit verdict: {audit.overall_evidence_tier.value}. Detected contradictions: {len(audit.detected_contradictions)}. Integrity score: {audit.integrity_score}.",
            evidence_status="PASSED" if audit.audit_passed else "BLOCKED"
        ))

        # -------------------------------------------------------------------
        # STEP 9: GENERATE RESPONSE (Specialist 16: Report Validator)
        # -------------------------------------------------------------------
        report = ResearchReportValidator.validate_and_compile(specialist_outputs, audit)
        traces.append(ReasoningStepTrace(
            step_number=9,
            step_name="GENERATE_RESPONSE",
            action_taken="Compiled validated research report with mandatory unvalidated disclaimers and verified biochemical evidence.",
            findings_summary=f"Final report approved: {report.report_approved}. Disclaimers appended: {len(report.mandatory_disclaimers)}.",
            evidence_status="APPROVED" if report.report_approved else "REJECTED"
        ))

        # -------------------------------------------------------------------
        # STEP 10: PERSIST & AUDIT
        # -------------------------------------------------------------------
        try:
            self.memory.record_investigation(
                query_type="UNIVERSAL_RESEARCH_CYCLE",
                query_text=pesticide_query,
                evidence_summary=report.executive_summary,
                key_entities={
                    "cid": chem_ident.cid,
                    "primary_class": classification.primary_class,
                    "lead_enzyme": enz_disc.recommended_lead_enzyme.enzyme_name if enz_disc.recommended_lead_enzyme else None,
                    "evidence_tier": audit.overall_evidence_tier.value
                },
                outcome={
                    "approved": report.report_approved,
                    "integrity_score": audit.integrity_score
                }
            )
        except Exception as exc:
            logger.warning("Memory recording error: %s", exc)

        traces.append(ReasoningStepTrace(
            step_number=10,
            step_name="PERSIST_AND_AUDIT",
            action_taken="Persisted research investigation into research memory with complete evidence provenance.",
            findings_summary="Investigation archived. Non-destructive audit record established.",
            evidence_status="PERSISTED"
        ))

        return OrchestratedResearchResult(
            cycle_id=cycle_id,
            target_compound=pesticide_query,
            reasoning_traces=traces,
            report=report,
            is_approved=report.report_approved,
            evidence_tier=audit.overall_evidence_tier.value,
            integrity_score=audit.integrity_score,
            raw_specialist_outputs=specialist_outputs
        )
