"""
EnzySoil AI — Autonomous Biotechnology Research Agents Package
Multi-agent collaborative architecture for enzyme discovery, scientific reasoning, and enzyme engineering.
"""

from .chief_agent import ChiefResearchIntelligenceAgent
from .literature_agent import ScientificLiteratureIntelligenceAgent
from .chemistry_agent import PesticideChemistryAgent
from .discovery_agent import EnzymeDiscoveryAgent
from .structure_agent import ProteinStructureIntelligenceAgent
from .engineering_agent import EnzymeEngineeringAgent
from .pathway_agent import PathwayIntelligenceAgent
from .catalytic_agent import CatalyticResidueAgent
from .critic_agent import IndependentScientificCritic
from .decision_agent import ResearchDecisionAgent
from .orchestrator import orchestrator, AutonomousResearchOrchestrator

__all__ = [
    "ChiefResearchIntelligenceAgent",
    "ScientificLiteratureIntelligenceAgent",
    "PesticideChemistryAgent",
    "EnzymeDiscoveryAgent",
    "ProteinStructureIntelligenceAgent",
    "CatalyticResidueAgent",
    "EnzymeEngineeringAgent",
    "PathwayIntelligenceAgent",
    "IndependentScientificCritic",
    "ResearchDecisionAgent",
    "AutonomousResearchOrchestrator",
    "orchestrator"
]

