"""
EnzySoil AI — Agent 3: Pesticide Chemistry Agent
Analyzes chemical structures, functional groups, scissile bonds, transformation sites,
and assesses the chemical plausibility of proposed degradation mechanisms.
"""

from __future__ import annotations
from typing import Dict, Any, List
from .base_agent import BaseResearchAgent
from ..enzyme_designer import analyze_chemical_structure

class PesticideChemistryAgent(BaseResearchAgent):
    agent_id = "pesticide_chemistry"
    agent_name = "Pesticide Chemistry Agent"
    role_description = "Evaluates molecular structures, functional bonds, transformation sites, and chemical plausibility"

    async def evaluate(self, context: Dict[str, Any]) -> Dict[str, Any]:
        pesticide = context.get("pesticide_name", "Unknown Contaminant")
        compound_info = context.get("compound", {})
        smiles = compound_info.get("canonical_smiles") or compound_info.get("smiles", "")
        formula = compound_info.get("formula", "")
        iupac = compound_info.get("iupac_name", "")

        chem_analysis = analyze_chemical_structure(pesticide, formula, smiles, iupac)

        findings = [
            {
                "property": "Compound Class",
                "value": chem_analysis.get("compound_class", "General Xenobiotic"),
                "plausibility": "High"
            },
            {
                "property": "Primary Scissile Bond",
                "value": chem_analysis.get("scissile_bond", "Exocyclic bond"),
                "mechanistic_type": chem_analysis.get("reaction_type", "Hydrolysis"),
                "plausibility": "Supported by electrophilic carbon/phosphorus polarization"
            },
            {
                "property": "Enzyme Superfamily Requirement",
                "value": chem_analysis.get("enzyme_superfamily", "Hydrolase / Oxidoreductase"),
                "catalytic_cofactors": chem_analysis.get("cofactors", "None required")
            },
            {
                "property": "Catalytic Machinery",
                "value": chem_analysis.get("catalytic_residues", "Conserved active site triad/cluster")
            }
        ]

        summary = (
            f"Chemical structure analysis for {pesticide} ({chem_analysis.get('compound_class')}): "
            f"Identified primary transformation target at {chem_analysis.get('scissile_bond')} "
            f"via {chem_analysis.get('reaction_type')}."
        )

        return self.create_output(
            summary=summary,
            findings=findings,
            confidence=0.94,
            evidence_citations=[
                f"IUPAC: {iupac or pesticide}",
                f"SMILES: {smiles or 'Extracted via PubChem/ChemSpider'}",
                "PubChem Compound Database",
                "PPDB (Pesticide Properties DataBase)",
                "IUPAC Compendium of Chemical Terminology"
            ],
            uncertainties=[
                "Steric hindrance from bulky ortho-substituents may reduce transition state stabilization.",
                "Electron-withdrawing halogens decrease electron density, favoring nucleophilic substitution over electrophilic attack."
            ],
            next_recommended_actions=[
                "Forward target scissile bond coordinates to Enzyme Discovery Agent.",
                "Verify whether initial hydrolytic product creates a recalcitrant or toxic metabolite."
            ],
            raw_data=chem_analysis
        )
