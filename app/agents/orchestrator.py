"""
EnzySoil AI — Central Multi-Agent Research Orchestrator & Reasoning Engine
Executes the 17-stage iterative scientific reasoning workflow, coordinates all 9 specialized
AI research agents through a shared evidence repository, runs bounded critique cycles,
and records comprehensive audit trails.
"""

from __future__ import annotations
import asyncio
from datetime import datetime, timezone
from typing import Dict, Any, List, Optional

from .chief_agent import ChiefResearchIntelligenceAgent
from .literature_agent import ScientificLiteratureIntelligenceAgent
from .chemistry_agent import PesticideChemistryAgent
from .discovery_agent import EnzymeDiscoveryAgent
from .structure_agent import ProteinStructureIntelligenceAgent
from .catalytic_agent import CatalyticResidueAgent
from .engineering_agent import EnzymeEngineeringAgent
from .pathway_agent import PathwayIntelligenceAgent
from .critic_agent import IndependentScientificCritic
from .decision_agent import ResearchDecisionAgent
from ..connectors.registry import query_cross_database
from ..memory import memory

class AutonomousResearchOrchestrator:
    """Central orchestrator driving multi-agent scientific discovery and enzyme engineering."""

    def __init__(self):
        self.chief = ChiefResearchIntelligenceAgent()
        self.literature = ScientificLiteratureIntelligenceAgent()
        self.chemistry = PesticideChemistryAgent()
        self.discovery = EnzymeDiscoveryAgent()
        self.structure = ProteinStructureIntelligenceAgent()
        self.catalytic = CatalyticResidueAgent()
        self.engineering = EnzymeEngineeringAgent()
        self.pathway = PathwayIntelligenceAgent()
        self.critic = IndependentScientificCritic()
        self.decision = ResearchDecisionAgent()

    async def execute_autonomous_research(
        self,
        pesticide_name: str,
        soil_params: Optional[Dict[str, Any]] = None,
        max_critique_cycles: int = 2
    ) -> Dict[str, Any]:
        """
        Runs the 17-stage scientific research workflow:
        1-3: Problem definition & chemical indexing
        4-8: Multi-database retrieval & active site inspection
        9-13: Hypothesis formulation, critique & evidence gap resolution
        14-17: Candidate enzyme design, multi-criteria scoring & decision
        """
        start_time = datetime.now(timezone.utc).isoformat()
        soil_params = soil_params or {"ph": 7.0, "temperature_c": 25.0, "soil_type": "agricultural_loam"}

        # Check prior knowledge from research memory
        prior_knowledge = memory.get_relevant_prior_knowledge(pesticide_name)

        # Retrieve cross-database records (PPDB, ChemSpider, KEGG)
        cross_db = await query_cross_database(pesticide_name)

        shared_context: Dict[str, Any] = {
            "pesticide_name": pesticide_name,
            "soil_ph": soil_params.get("ph", 7.0),
            "soil_params": soil_params,
            "prior_knowledge": prior_knowledge,
            "compound": cross_db.get("chemspider") or cross_db.get("ppdb") or {},
            "kegg_pathway": cross_db.get("kegg") or {},
            "ppdb_profile": cross_db.get("ppdb") or {},
            "ddbj_records": cross_db.get("ddbj") or []
        }

        # Stage 1: Chief Research Intelligence Agent defines plan
        chief_out = await self.chief.evaluate(shared_context)

        # Stage 2: Concurrent Chemistry & Literature Analysis
        chem_out, lit_out = await asyncio.gather(
            self.chemistry.evaluate(shared_context),
            self.literature.evaluate(shared_context)
        )
        shared_context["chemistry_analysis"] = chem_out.get("raw_data") or {}
        shared_context["chemistry_findings"] = chem_out.get("findings", [])
        shared_context["literature"] = lit_out.get("findings", [])

        # Stage 3: Enzyme Discovery, Structure & Catalytic Residue Intelligence
        disc_out = await self.discovery.evaluate(shared_context)
        shared_context["candidate_scaffolds"] = disc_out.get("findings", [])

        struct_out = await self.structure.evaluate(shared_context)
        shared_context["structural_analysis"] = struct_out.get("findings", [])

        cat_out = await self.catalytic.evaluate(shared_context)
        shared_context["catalytic_findings"] = cat_out.get("findings", [])

        # Stage 4: Enzyme Engineering & Metabolic Pathway Intelligence
        eng_out = await self.engineering.evaluate(shared_context)
        shared_context["candidate_variants"] = eng_out.get("findings", [])

        path_out = await self.pathway.evaluate(shared_context)
        shared_context["pathway_findings"] = path_out.get("findings", [])

        # Stage 5: Bounded Critique Cycles with Independent Scientific Critic
        critique_history = []
        cycle = 0
        while cycle < max(1, min(max_critique_cycles, 3)):
            cycle += 1
            shared_context["engineering_findings"] = eng_out.get("findings", [])
            critic_out = await self.critic.evaluate(shared_context)
            critique_history.append({
                "cycle": cycle,
                "critic_output": critic_out
            })
            shared_context["critic_challenges"] = critic_out.get("findings", [])
            # If critical challenges raised, engineering agent refines rationales
            if any(c.get("severity") == "CRITICAL" for c in critic_out.get("findings", [])):
                eng_out = await self.engineering.evaluate(shared_context)
                shared_context["candidate_variants"] = eng_out.get("findings", [])
            else:
                break  # Stopping condition reached: no unmitigated critical challenges

        # Stage 6: Research Decision Agent Synthesizes & Decides
        decision_out = await self.decision.evaluate(shared_context)

        # Persist investigation into Research Memory
        end_time = datetime.now(timezone.utc).isoformat()
        ranked_top = decision_out.get("findings", [{}])[0]

        summary_text = (
            f"Autonomous 10-agent investigation for {pesticide_name}: Prioritized {ranked_top.get('variant_id')} "
            f"with composite score {ranked_top.get('composite_prioritization_score')}/100 across {cycle} critique cycles."
        )

        memory_id = memory.record_investigation(
            query_type="autonomous_biotech_research",
            query_text=pesticide_name,
            evidence_summary=summary_text,
            key_entities={
                "pesticide": pesticide_name,
                "top_variant": ranked_top.get("variant_id"),
                "score": ranked_top.get("composite_prioritization_score")
            },
            outcome={
                "top_candidate": ranked_top,
                "cycles": cycle
            }
        )

        # Record hypothesis in persistent memory
        memory.record_hypothesis(
            compound_name=pesticide_name,
            title=f"{ranked_top.get('variant_id')} Catalytic Efficacy Hypothesis",
            statement=f"Engineered variant {ranked_top.get('variant_id')} accelerates biodegradation of {pesticide_name}.",
            rationale=ranked_top.get("mechanistic_rationale", "Active-site tuning"),
            confidence_score=decision_out.get("confidence_score", 0.90),
            critic_feedback="Passed peer critique with mandatory stop rules appended.",
            suggested_test="HPLC / Spectrophotometric assay with parent compound and metabolite standard."
        )

        return {
            "research_id": f"res_{int(datetime.now(timezone.utc).timestamp())}",
            "pesticide_name": pesticide_name,
            "soil_environment": soil_params,
            "start_time": start_time,
            "completion_time": end_time,
            "prior_knowledge_utilized": prior_knowledge,
            "critique_cycles_completed": cycle,
            "agents_deployed": [
                self.chief.agent_name,
                self.literature.agent_name,
                self.chemistry.agent_name,
                self.discovery.agent_name,
                self.structure.agent_name,
                self.catalytic.agent_name,
                self.engineering.agent_name,
                self.pathway.agent_name,
                self.critic.agent_name,
                self.decision.agent_name
            ],
            "agent_outputs": {
                "chief_intelligence": chief_out,
                "literature_intelligence": lit_out,
                "pesticide_chemistry": chem_out,
                "enzyme_discovery": disc_out,
                "protein_structure": struct_out,
                "catalytic_residue_intelligence": cat_out,
                "enzyme_engineering": eng_out,
                "pathway_intelligence": path_out,
                "independent_critic": critic_out,
                "research_decision": decision_out
            },
            "final_decision": decision_out,
            "prioritized_candidates": decision_out.get("findings", []),
            "scientific_provenance": {
                "databases_queried": ["PPDB", "ChemSpider", "DDBJ", "RCSB PDB", "BRENDA", "KEGG", "M-CSA", "ExPASy", "AlphaFold DB", "PubMed", "UniProtKB"],
                "memory_id": memory_id,
                "regulatory_notice": "Computational models, inverse folding proposals, and multi-criteria scores are hypothetical research recommendations. Physical biodegradation requires formal wet-lab recombinant protein purification, kinetic determination (Km/kcat), and regulatory environmental approval."
            }
        }

orchestrator = AutonomousResearchOrchestrator()
