"""
EnzySoil AI — Agent 7: Pathway Intelligence Agent
Connects enzymes, reactions, substrates, and transformation products across metabolic cascades,
evaluates intermediate accumulation risks, and identifies metabolic bottlenecks.
"""

from __future__ import annotations
from typing import Dict, Any, List
from .base_agent import BaseResearchAgent

class PathwayIntelligenceAgent(BaseResearchAgent):
    agent_id = "pathway_intelligence"
    agent_name = "Pathway Intelligence Agent"
    role_description = "Evaluates complete metabolic degradation pathways, downstream mineralization, and intermediate toxicity"

    async def evaluate(self, context: Dict[str, Any]) -> Dict[str, Any]:
        pesticide = context.get("pesticide_name", "Unknown Contaminant")
        kegg_pathway = context.get("kegg_pathway", {})
        reaction_chain = kegg_pathway.get("reaction_chain", [])

        bottleneck_warnings = []
        pathway_steps = []

        if reaction_chain:
            for s in reaction_chain:
                tox = s.get("metabolite_toxicity", "")
                is_bottleneck = "warning" in tox.lower() or "antimicrobial" in tox.lower() or "toxic" in tox.lower()
                if is_bottleneck:
                    bottleneck_warnings.append(f"Step {s.get('step')}: {s.get('product')} — {tox}")
                pathway_steps.append({
                    "step": s.get("step"),
                    "enzyme": s.get("enzyme_name"),
                    "reaction": s.get("reaction_equation"),
                    "toxicity_status": tox,
                    "is_bottleneck": is_bottleneck
                })
        else:
            from ..discovery.conservative_pathway import build_conservative_pathway_sync

            cpw = build_conservative_pathway_sync(pesticide, environment=context.get("environment", "soil"))
            if cpw.get("pathway"):
                for s in cpw["pathway"]:
                    pathway_steps.append({
                        "step": s.get("step"),
                        "enzyme": f"{s.get('enzyme', 'uncharacterized microbial enzyme')} [{s.get('enzyme_status', 'proposed')}]",
                        "reaction": f"{s.get('reaction')}: {s.get('substrate')} -> {s.get('product')} ({s.get('product_status', 'proposed')})",
                        "evidence": s.get("evidence"),
                        "confidence": s.get("confidence"),
                        "ec_number": s.get("ec_number"),
                        "cofactors": s.get("cofactors", []),
                        "cofactor_status": s.get("cofactor_status", "unknown"),
                        "toxicity_status": f"{s.get('product_status', 'proposed')} metabolite",
                        "is_bottleneck": False,
                    })
            else:
                pathway_steps = [
                    {
                        "step": 0,
                        "enzyme": "enzyme unknown",
                        "reaction": cpw.get("insufficient_evidence_reason", "insufficient evidence"),
                        "toxicity_status": "insufficient evidence — no generic hydrolysis/ring-cleavage/TCA cascade assumed",
                        "is_bottleneck": False,
                    }
                ]

        summary = (
            f"Conservative pathway analysis for {pesticide}: "
            f"{len(pathway_steps)} step(s) evaluated cleanly without generic TCA-cycle assumptions."
        )

        return self.create_output(
            summary=summary,
            findings=pathway_steps,
            confidence=0.85 if pathway_steps and pathway_steps[0].get("step", 0) > 0 else 0.35,
            evidence_citations=[
                "FAO/JMPR & EFSA Regulatory Soil Metabolism Evaluations (when cited)",
                "Curated Experimental Enzyme Registry (UniProt / Rhea / M-CSA / PubMed)",
            ],
            uncertainties=[
                "Parent disappearance alone does not equate to complete mineralization without explicit CO2/biomass/product mass-balance.",
                "Unverified enzymes remain marked 'proposed' or 'uncharacterized microbial enzyme' with ec_number=null.",
            ],
            next_recommended_actions=[
                "Verify regulatory/experimental transformation products by LC-MS/GC-MS before assigning downstream enzymes.",
                "Separate soil, water, plant, and animal degradation compartments explicitly.",
            ]
        )

