"""Add-on intelligence and enzyme-design workflow for EnzySoil AI."""
from .models import EvidenceRecord, ResearchRequest, ResearchResult, ProteinCandidate
from .orchestrator import ResearchOrchestrator
from .providers import OpenAIChatProvider, RuleBasedProvider

__all__ = [
    "EvidenceRecord", "ResearchRequest", "ResearchResult", "ProteinCandidate",
    "ResearchOrchestrator", "OpenAIChatProvider", "RuleBasedProvider"
]
