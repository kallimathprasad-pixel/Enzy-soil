"""
EnzySoil AI — Final Reporting Agent & Master Scientific Orchestrator
=====================================================================
Coordinates execution across all 10 specialized agents and produces
the final certified research synthesis record.
"""
import time
import uuid
from datetime import datetime, timezone
from typing import Dict, Any, List, Optional

from app.staging_ai_engine.base_agent import StagingBaseAgent
from app.staging_ai_engine.provider import StagingAIProvider
from app.staging_ai_engine.schemas.evidence import (
    ResearchSynthesisRecord, ChemicalStructureRecord, ChallengerAuditReport
)
from app.staging_ai_engine.agents.chemical_structure_agent import ChemicalStructureAgent
from app.staging_ai_engine.agents.literature_research_agent import LiteratureResearchAgent
from app.staging_ai_engine.agents.natural_enzyme_discovery_agent import NaturalEnzymeDiscoveryAgent
from app.staging_ai_engine.agents.enzyme_mechanism_agent import EnzymeMechanismAgent
from app.staging_ai_engine.agents.structural_and_engineering_agents import (
    StructuralBiologyAgent, EnzymeEngineeringAgent
)
from app.staging_ai_engine.agents.denovo_design_agent import DeNovoProteinDesignAgent
from app.staging_ai_engine.agents.independent_challenger_agent import IndependentChallengerAgent


class FinalReportingAgent(StagingBaseAgent):
    def __init__(self, provider=None):
        super().__init__(name="final_reporting_agent", role="Scientific Report Synthesis Specialist", provider=provider)

    def run(self, context: Optional[Dict[str, Any]]) -> ResearchSynthesisRecord:
        ctx = context if isinstance(context, dict) else {}
        task_id = ctx.get("task_id", f"task_{uuid.uuid4().hex[:8]}")
        pesticide = ctx.get("pesticide")
        if pesticide is None:
            pesticide = ChemicalStructureRecord(
                compound_name="Unknown compound",
                molecular_formula="",
                smiles="",
                is_chemically_valid=False,
                validation_errors=["Missing pesticide structure record."],
            )
        natural_enzymes = ctx.get("natural_enzymes") or []
        mechanisms = ctx.get("mechanisms") or []
        engineered_proposals = ctx.get("engineered_proposals") or []
        de_novo_designs = ctx.get("de_novo_designs") or []
        challenger_audit = ctx.get("challenger_audit")
        if challenger_audit is None:
            challenger_audit = ChallengerAuditReport(
                audit_id=f"audit_{uuid.uuid4().hex[:8]}",
                timestamp=datetime.now(timezone.utc).isoformat(),
                claims_rejected_count=1,
                contradictions_detected=["Independent Challenger audit was skipped or missing."],
                final_certification="REJECTED",
                certification_notes="Missing Independent Challenger audit — report blocked.",
            )
        provider_info = ctx.get("provider_info") or {}
        execution_time = float(ctx.get("execution_time") or 0.0)

        limitations = [
            "In silico computational predictions require in vitro experimental validation before industrial application.",
            "Soil degradation kinetics depend heavily on local microbial diversity, moisture, and soil matrix composition."
        ]
        if challenger_audit.contradictions_detected:
            limitations.extend(challenger_audit.contradictions_detected)

        tier = "HIGH" if (natural_enzymes and challenger_audit.final_certification == "CERTIFIED") else "MEDIUM"
        if challenger_audit.final_certification == "REJECTED":
            tier = "REJECTED"

        return ResearchSynthesisRecord(
            task_id=task_id,
            pesticide=pesticide,
            natural_enzymes=natural_enzymes,
            mechanisms=mechanisms,
            engineered_proposals=engineered_proposals,
            de_novo_designs=de_novo_designs,
            challenger_audit=challenger_audit,
            provider_info=provider_info,
            confidence_tier=tier,
            limitations=limitations,
            execution_time_seconds=execution_time
        )


class StagingScientificOrchestrator:
    """
    Master Orchestrator coordinating all 10 specialized agents.
    Operates in isolated staging to prove reliability before any production migration.
    """

    def __init__(self, provider: StagingAIProvider = None):
        self.provider = provider or StagingAIProvider()
        self.chem_agent = ChemicalStructureAgent(provider=self.provider)
        self.lit_agent = LiteratureResearchAgent(provider=self.provider)
        self.discovery_agent = NaturalEnzymeDiscoveryAgent(provider=self.provider)
        self.mechanism_agent = EnzymeMechanismAgent(provider=self.provider)
        self.structure_agent = StructuralBiologyAgent(provider=self.provider)
        self.engineering_agent = EnzymeEngineeringAgent(provider=self.provider)
        self.denovo_agent = DeNovoProteinDesignAgent(provider=self.provider)
        self.challenger_agent = IndependentChallengerAgent(provider=self.provider)
        self.reporting_agent = FinalReportingAgent(provider=self.provider)

    def execute_research_workflow(
        self,
        compound_name: str,
        smiles: str = "",
        soil_ph: float = 7.0,
        soil_temp: float = 25.0
    ) -> ResearchSynthesisRecord:
        """
        Executes complete multi-agent research workflow in staging.
        """
        start_time = time.time()
        task_id = f"stg_{uuid.uuid4().hex[:10]}"

        # Step 1: Chemical Structure Analysis
        pesticide_record = self.chem_agent.run({
            "compound_name": compound_name,
            "smiles": smiles
        })

        # Step 2: Literature Research
        citations = self.lit_agent.run({"compound_name": compound_name})

        # Step 3: Natural Enzyme Discovery
        natural_candidates = self.discovery_agent.run({
            "compound_name": compound_name,
            "pesticide": pesticide_record
        })

        # Step 4: Catalytic Mechanism
        mechanisms = self.mechanism_agent.run({
            "compound_name": compound_name,
            "pesticide": pesticide_record
        })

        # Step 5: Enzyme Engineering
        engineered_proposals = []
        if natural_candidates:
            engineered_proposals = self.engineering_agent.run({
                "natural_candidates": natural_candidates,
                "soil_ph": soil_ph
            })

        # Step 6: De Novo Design (initiated if natural candidates are absent or for synthetic xenobiotics)
        de_novo_designs = []
        if not natural_candidates or "novel" in compound_name.lower() or "synthetic" in compound_name.lower():
            de_novo_designs = self.denovo_agent.run({
                "compound_name": compound_name,
                "scissile_bonds": pesticide_record.scissile_bonds,
                "host_chassis": "Pseudomonas putida"
            })

        # Step 7: Independent Challenger Adversarial Verification
        challenger_audit = self.challenger_agent.run({
            "pesticide": pesticide_record,
            "citations": citations,
            "natural_candidates": natural_candidates,
            "mechanisms": mechanisms,
            "engineered_proposals": engineered_proposals,
            "de_novo_designs": de_novo_designs
        })

        # Step 8: Final Synthesis and Reporting
        elapsed = round(time.time() - start_time, 3)
        final_record = self.reporting_agent.run({
            "task_id": task_id,
            "pesticide": pesticide_record,
            "natural_enzymes": natural_candidates,
            "mechanisms": mechanisms,
            "engineered_proposals": engineered_proposals,
            "de_novo_designs": de_novo_designs,
            "challenger_audit": challenger_audit,
            "provider_info": self.provider.get_provider_metadata(),
            "execution_time": elapsed
        })

        return final_record
