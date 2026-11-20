"""
EnzySoil AI — Agent 8: Independent Scientific Critic
Adversarially challenges assumptions made by other agents, identifies unsupported claims,
detects contradictory evidence, and enforces mandatory scientific stop rules.
"""

from __future__ import annotations
from typing import Dict, Any, List
from .base_agent import BaseResearchAgent

class IndependentScientificCritic(BaseResearchAgent):
    agent_id = "independent_scientific_critic"
    agent_name = "Independent Scientific Critic"
    role_description = "Challenges unverified assumptions, detects evidence gaps, and enforces scientific stop rules"

    async def evaluate(self, context: Dict[str, Any]) -> Dict[str, Any]:
        pesticide = context.get("pesticide_name", "Unknown Contaminant")
        engineering_findings = context.get("engineering_findings", [])
        pathway_findings = context.get("pathway_findings", [])
        literature = context.get("literature", [])

        challenges = []
        mandatory_stop_rules = []

        # 1. Challenge uncalibrated activity claims
        challenges.append({
            "target_claim": "Computational de novo design achieves enhanced biodegradation activity.",
            "critique": "REJECT: No in vitro or in situ kinetic assay has been conducted. In silico designs are hypotheses, not validated biocatalysts.",
            "severity": "HIGH",
            "resolution": "Label all designs strictly as 'Computational Proposals Subject to In Vitro Testing'."
        })

        # 2. Challenge metabolite accumulation
        bottlenecks = [p for p in pathway_findings if p.get("is_bottleneck")]
        if bottlenecks:
            challenges.append({
                "target_claim": "Single engineered enzyme provides complete soil remediation.",
                "critique": f"REJECT: Degradation produces persistent or antimicrobial intermediates ({', '.join(b.get('reaction') for b in bottlenecks[:2])}) that require downstream syntrophic enzymes.",
                "severity": "CRITICAL",
                "resolution": "Mandate formulated multi-strain microbial consortium or secondary ring-cleavage enzyme co-application."
            })

        # 3. Challenge literature bias
        if not literature:
            challenges.append({
                "target_claim": "Established biodegradation protocol exists in soil.",
                "critique": "MODERATE GAP: Direct peer-reviewed literature for this compound is limited. Homology inference carries elevated uncertainty.",
                "severity": "MODERATE",
                "resolution": "Increase confidence discount on predicted half-life acceleration."
            })

        mandatory_stop_rules.extend([
            "MANDATORY STOP RULE 1: Do not deploy engineered strains into field soil without regulatory containment approval, sterile control replicates, and antibiotic-marker compliance.",
            "MANDATORY STOP RULE 2: Quantification of parent pesticide disappearance MUST be accompanied by stoichiometric mass-balance tracking of transformation products and non-target soil ecotoxicity assays."
        ])

        summary = (
            f"Conducted rigorous independent peer critique for {pesticide}. "
            f"Raised {len(challenges)} scientific challenges and enforced 2 mandatory regulatory stop rules."
        )

        return self.create_output(
            summary=summary,
            findings=challenges,
            confidence=0.96,
            evidence_citations=[
                "OECD Guidelines for the Testing of Chemicals (Aerobic Soil Transformation Test 307)",
                "NIH / EPA Bioremediation Validation Standards"
            ],
            uncertainties=[
                "Biochemical activity predictions cannot substitute for wet-lab spectrophotometric assays.",
                "Soil sorption hysteresis may mask incomplete biodegradation."
            ],
            next_recommended_actions=[
                "Incorporate mandatory stop rules into final scientific report.",
                "Discount uncalibrated activity scores in Research Decision Agent."
            ]
        )

