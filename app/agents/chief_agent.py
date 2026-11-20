"""
EnzySoil AI — Agent 1: Chief Research Intelligence Agent
Understands research objectives, decomposes problems into scientific subproblems,
coordinates the agent team, and establishes the master research plan.
"""

from __future__ import annotations
from typing import Dict, Any, List
from .base_agent import BaseResearchAgent

class ChiefResearchIntelligenceAgent(BaseResearchAgent):
    agent_id = "chief_research_intelligence"
    agent_name = "Chief Research Intelligence Agent"
    role_description = "Formulates scientific subproblems, coordinates specialized agents, and maintains research roadmap"

    async def evaluate(self, context: Dict[str, Any]) -> Dict[str, Any]:
        pesticide = context.get("pesticide_name", "Unknown Contaminant")
        soil_ph = context.get("soil_ph", 7.0)
        is_cocktail = context.get("is_cocktail", False)

        subproblems = [
            {
                "subproblem_id": "SP-1",
                "title": "Molecular Scissile Bond & Transformation Site Identification",
                "assigned_agent": "Pesticide Chemistry Agent",
                "required_databases": ["PPDB", "ChemSpider", "PubChem"],
                "target": f"Map susceptible bonds for {pesticide}."
            },
            {
                "subproblem_id": "SP-2",
                "title": "Homologous & Functional Enzyme Scaffold Discovery",
                "assigned_agent": "Enzyme Discovery Agent",
                "required_databases": ["UniProtKB", "BRENDA", "ExPASy ENZYME"],
                "target": "Identify natural degrading homologs and active-site architectures."
            },
            {
                "subproblem_id": "SP-3",
                "title": "Macromolecular Structural Feasibility & Active-Site Geometry",
                "assigned_agent": "Protein Structure Intelligence Agent",
                "required_databases": ["RCSB PDB", "AlphaFold DB", "M-CSA"],
                "target": "Analyze catalytic residues and steric pocket volume."
            },
            {
                "subproblem_id": "SP-4",
                "title": "Downstream Pathway Integrity & Ecotoxicity Bottlenecks",
                "assigned_agent": "Pathway Intelligence Agent",
                "required_databases": ["KEGG", "PPDB"],
                "target": "Verify complete mineralisation and prevent accumulation of toxic intermediates."
            },
            {
                "subproblem_id": "SP-5",
                "title": "Independent Evidence-Based Challenge & Counter-Hypothesis",
                "assigned_agent": "Independent Scientific Critic",
                "required_databases": ["PubMed", "Audit Memory"],
                "target": "Challenge unsupported assumptions and enforce experimental stop rules."
            }
        ]

        summary = (
            f"Formulated 5 core scientific subproblems for {pesticide}. "
            f"Configured targeted queries across 8 scientific databases under environmental pH {soil_ph}."
        )

        return self.create_output(
            summary=summary,
            findings=subproblems,
            confidence=0.92,
            evidence_citations=["EnzySoil AI Master Research Protocol (v3.0)"],
            uncertainties=[
                "Exact soil-matrix sorption kinetics may alter apparent substrate bioavailability.",
                "Presence of co-contaminants could induce competitive active-site inhibition."
            ],
            next_recommended_actions=[
                "Deploy Pesticide Chemistry Agent to resolve chemical scissile bonds.",
                "Initiate concurrent literature extraction and homolog search."
            ]
        )

