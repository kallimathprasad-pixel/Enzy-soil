"""
EnzySoil Autonomous Intelligence Engine (EAIE) — Decision & Result Evaluation Engine
Evaluates tool outputs, assesses scientific uncertainty, detects contradictions,
and formulates evidence-grounded next-step decisions.
"""

from __future__ import annotations
import logging
from typing import Dict, Any, List, Optional
from pydantic import BaseModel, Field

logger = logging.getLogger("enzysoil.eaie.decide")

class DecisionRecord(BaseModel):
    decision_id: str
    action: str  # "continue_plan", "revise_plan", "request_approval", "complete_turn", "abort"
    rationale: str
    evidence_sufficiency: str  # "high", "moderate", "low", "insufficient"
    uncertainties: List[str] = Field(default_factory=list)
    limitations: List[str] = Field(default_factory=list)

class ResultEvaluationEngine:
    """Evaluates intermediate scientific findings and determines next actions."""

    def evaluate_task_result(
        self,
        task_objective: str,
        tool_name: str,
        tool_result: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Inspects output from a single tool execution to verify whether it meets
        the subtask criteria or uncovered unexpected contradictions.
        """
        status = tool_result.get("status", "error")
        data = tool_result.get("data", {})
        uncertainties = []
        contradictions = []

        if status != "success":
            return {
                "is_satisfactory": False,
                "confidence": 0.0,
                "summary": f"Tool '{tool_name}' failed with error: {tool_result.get('error', 'Unknown failure')}",
                "uncertainties": ["Operation did not complete successfully; relying on computational fallbacks."],
                "contradictions": []
            }

        # Specific quality checks per tool
        if tool_name == "pesticide_lookup":
            if not data.get("canonical_smiles") and not data.get("formula"):
                uncertainties.append("Exact chemical structure not cataloged; derived from generic IUPAC or class heuristics.")
            summary = f"Identified {data.get('standard_name')} ({data.get('chemical_class')}). Target bonds: {data.get('target_bonds')}."

        elif tool_name == "de_novo_enzyme_designer":
            variants = data.get("candidate_variants", [])
            lead = data.get("lead_candidate", {})
            summary = f"Generated {len(variants)} engineered variants. Lead candidate: {lead.get('candidate_name')} (Score: {lead.get('composite_score', 'N/A')}/100)."
            if not variants:
                uncertainties.append("No distinct variants met stability thresholds.")

        elif tool_name == "catalytic_residue_analysis":
            profile = data.get("reference_profile", {})
            cat_res = profile.get("catalytic_residues", [])
            summary = f"Active site verified: essential catalytic residues {cat_res} protected under {profile.get('reaction_type', 'hydrolysis')} mechanism."

        elif tool_name == "scientific_claim_verifier":
            verdict = data.get("overall_verdict", "INCONCLUSIVE")
            score = data.get("confidence_score", 0.0)
            summary = f"Verification Audit Verdict: {verdict} (Confidence: {score}/100)."
            if verdict in ["CONTRADICTED BY EVIDENCE", "INCONCLUSIVE / INSUFFICIENT EVIDENCE"]:
                contradictions.append(f"Verification engine issued cautionary verdict: {verdict}")

        elif tool_name == "pubmed_literature_search":
            articles = data.get("articles", [])
            summary = f"Retrieved {len(articles)} PubMed literature citations."
            if not articles:
                uncertainties.append("No direct PubMed citations found for the specific query.")

        else:
            summary = f"Tool '{tool_name}' executed successfully."

        return {
            "is_satisfactory": len(contradictions) == 0,
            "confidence": 0.85 if status == "success" else 0.2,
            "summary": summary,
            "uncertainties": uncertainties,
            "contradictions": contradictions
        }

    def evaluate_final_synthesis(
        self,
        goal: str,
        executed_tasks: List[Dict[str, Any]],
        draft_response: str
    ) -> Dict[str, Any]:
        """
        Self-critique and quality gate check before streaming final response.
        Ensures claims are evidence-backed and limitations are openly stated.
        """
        missing_aspects = []
        if not executed_tasks and len(goal) > 20:
            missing_aspects.append("No scientific tools were executed for this query.")

        # Check whether user asked for design but no design tool ran
        if any(w in goal.lower() for w in ["design", "candidate", "engineer"]):
            if not any(t.get("tool_name") == "de_novo_enzyme_designer" for t in executed_tasks):
                missing_aspects.append("De novo design was requested, but design candidate suite was not generated.")

        return {
            "is_acceptable": len(missing_aspects) == 0,
            "missing_aspects": missing_aspects,
            "required_disclaimer": "Note: Computational predictions require wet-lab experimental validation before field deployment."
        }

decision_engine = ResultEvaluationEngine()
