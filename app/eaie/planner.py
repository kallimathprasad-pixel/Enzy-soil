"""
EnzySoil Autonomous Intelligence Engine (EAIE) — Dynamic Goal Planner
Provides intent understanding, goal decomposition, dynamic DAG plan formulation,
and adaptive plan revision when evidence changes.
"""

from __future__ import annotations
import uuid
import re
from typing import Dict, Any, List, Optional
from pydantic import BaseModel, Field

class AgentTask(BaseModel):
    task_id: str
    objective: str
    required_tool: str
    tool_input: Dict[str, Any] = Field(default_factory=dict)
    status: str = "pending"  # pending, running, completed, failed, skipped, waiting_approval
    dependencies: List[str] = Field(default_factory=list)
    output_summary: Optional[str] = None
    verification_criteria: str = ""
    error_message: Optional[str] = None

class DynamicPlan(BaseModel):
    plan_id: str
    goal: str
    intent_category: str  # informational, scientific_research, de_novo_design, verification, comparative
    tasks: List[AgentTask] = Field(default_factory=list)
    active_task_index: int = 0
    is_completed: bool = False

class DynamicGoalPlanner:
    """Decomposes complex scientific inquiries into executable, dependency-aware task graphs."""

    def analyze_intent(self, user_text: str) -> Dict[str, Any]:
        """Classifies inquiry intent and extracts target chemical compounds or EC numbers."""
        text_lower = user_text.lower()

        # Extract pesticide name if mentioned
        from ..pesticide_catalog import CATALOG
        target_compound = None
        for key in CATALOG.keys():
            if key in text_lower:
                target_compound = CATALOG[key]["name"]
                break

        # Check for EC number pattern (e.g., 3.1.8.1 or EC 3.1.8.1)
        ec_match = re.search(r'\b(?:ec\s*)?(\d+\.\d+\.\d+\.\d+)\b', text_lower)
        ec_number = ec_match.group(1) if ec_match else None

        # Determine intent category
        if any(w in text_lower for w in ["design", "engineer", "develop a candidate", "variant", "construct", "mutate", "synthesize"]):
            category = "de_novo_design"
        elif any(w in text_lower for w in ["verify", "audit", "claim", "evidence", "support", "contradict"]):
            category = "verification"
        elif any(w in text_lower for w in ["compare", "versus", "vs", "difference between"]):
            category = "comparative"
        elif any(w in text_lower for w in ["research", "investigate", "pathway", "mechanism", "catalytic", "literature", "pubmed", "kinetics", "structure"]):
            category = "scientific_research"
        else:
            category = "informational"

        return {
            "intent_category": category,
            "target_compound": target_compound,
            "ec_number": ec_number,
            "requires_tools": category != "informational" or target_compound is not None or ec_number is not None
        }

    def create_initial_plan(self, user_text: str, context: Optional[Dict[str, Any]] = None) -> DynamicPlan:
        """Formulates an initial dynamic task graph based on user intent and identified targets."""
        intent = self.analyze_intent(user_text)
        category = intent["intent_category"]
        compound = intent.get("target_compound") or "target compound"
        ec = intent.get("ec_number") or "3.1.8.1"
        plan_id = f"plan-{uuid.uuid4().hex[:8]}"

        tasks: List[AgentTask] = []

        if category == "de_novo_design":
            # 1. Chemical identity
            t1_id = f"task-1-resolve-{uuid.uuid4().hex[:4]}"
            tasks.append(AgentTask(
                task_id=t1_id,
                objective=f"Resolve chemical structure and degradation enzyme classes for {compound}",
                required_tool="pesticide_lookup",
                tool_input={"compound_name": compound},
                verification_criteria="Target bond and functional groups resolved"
            ))

            # 2. Catalytic site inspection
            t2_id = f"task-2-catalytic-{uuid.uuid4().hex[:4]}"
            tasks.append(AgentTask(
                task_id=t2_id,
                objective=f"Inspect essential catalytic residues and reaction mechanism for {compound} degradation",
                required_tool="catalytic_residue_analysis",
                tool_input={"ec_or_enzyme": ec},
                dependencies=[t1_id],
                verification_criteria="Essential catalytic residues identified and protected"
            ))

            # 3. De novo candidate generation
            t3_id = f"task-3-design-{uuid.uuid4().hex[:4]}"
            tasks.append(AgentTask(
                task_id=t3_id,
                objective=f"Generate 4 distinct engineered candidate variants and expression cassette for {compound}",
                required_tool="de_novo_enzyme_designer",
                tool_input={"compound_name": compound, "host": "Pseudomonas putida"},
                dependencies=[t1_id, t2_id],
                verification_criteria="Multi-variant candidate suite generated with composite scores"
            ))

            # 4. Independent verification
            t4_id = f"task-4-verify-{uuid.uuid4().hex[:4]}"
            tasks.append(AgentTask(
                task_id=t4_id,
                objective=f"Perform independent scientific verification audit on candidate variants for {compound}",
                required_tool="scientific_claim_verifier",
                tool_input={
                    "claim_text": f"Engineered enzyme degrades {compound}",
                    "pesticide_name": compound,
                    "ec_number": ec,
                    "sequence": "" # Dynamically updated by loop
                },
                dependencies=[t3_id],
                verification_criteria="8-dimension verification verdict produced"
            ))

        elif category == "scientific_research":
            # 1. Chemical lookup
            t1_id = f"task-1-lookup-{uuid.uuid4().hex[:4]}"
            tasks.append(AgentTask(
                task_id=t1_id,
                objective=f"Retrieve chemical descriptors and environmental fate data for {compound}",
                required_tool="pesticide_lookup",
                tool_input={"compound_name": compound},
                verification_criteria="Formula, SMILES, and scissile bonds resolved"
            ))

            # 2. Literature search
            t2_id = f"task-2-lit-{uuid.uuid4().hex[:4]}"
            tasks.append(AgentTask(
                task_id=t2_id,
                objective=f"Search PubMed literature for known biodegradation pathways of {compound}",
                required_tool="pubmed_literature_search",
                tool_input={"query": f"{compound} biodegradation enzyme pathway", "max_results": 4},
                dependencies=[t1_id],
                verification_criteria="Peer-reviewed citations retrieved"
            ))

            # 3. Pathway analysis
            t3_id = f"task-3-pathway-{uuid.uuid4().hex[:4]}"
            tasks.append(AgentTask(
                task_id=t3_id,
                objective=f"Query KEGG biodegradation pathway and intermediate metabolites for {compound}",
                required_tool="kegg_pathway_query",
                tool_input={"compound_name": compound},
                dependencies=[t1_id],
                verification_criteria="Metabolic cascade mapped"
            ))

        elif category == "verification":
            t1_id = f"task-1-verify-{uuid.uuid4().hex[:4]}"
            tasks.append(AgentTask(
                task_id=t1_id,
                objective=f"Audit scientific claim for {compound} across 8 dimensions",
                required_tool="scientific_claim_verifier",
                tool_input={
                    "claim_text": user_text,
                    "pesticide_name": compound,
                    "ec_number": ec,
                    "sequence": ""
                },
                verification_criteria="Audit verdict returned"
            ))

        else:
            # Informational / General inquiry: lookup if relevant compound found
            if intent.get("target_compound"):
                t1_id = f"task-1-info-{uuid.uuid4().hex[:4]}"
                tasks.append(AgentTask(
                    task_id=t1_id,
                    objective=f"Retrieve chemical and biological data for {compound}",
                    required_tool="pesticide_lookup",
                    tool_input={"compound_name": compound},
                    verification_criteria="Profile retrieved"
                ))

        return DynamicPlan(
            plan_id=plan_id,
            goal=user_text,
            intent_category=category,
            tasks=tasks,
            active_task_index=0,
            is_completed=len(tasks) == 0
        )

    def revise_plan(self, plan: DynamicPlan, last_task_result: Dict[str, Any]) -> DynamicPlan:
        """
        Dynamically adjusts the remaining tasks in the plan based on evidence returned
        from recently executed tools.
        """
        # If de novo design produced lead candidate sequence, inject it into downstream verification
        if last_task_result.get("tool_name") == "de_novo_enzyme_designer" and last_task_result.get("status") == "success":
            data = last_task_result.get("data", {})
            lead = data.get("lead_candidate") or {}
            seq = lead.get("mutated_sequence") or data.get("protein_sequence", "")
            pdb_id = lead.get("pdb_id", "1HZY")

            for t in plan.tasks:
                if t.required_tool == "scientific_claim_verifier":
                    t.tool_input["sequence"] = seq
                    t.tool_input["pdb_id"] = pdb_id

        # If a pesticide lookup failed or returned no match, fall back to literature query
        if last_task_result.get("tool_name") == "pesticide_lookup" and last_task_result.get("status") == "error":
            extra_task = AgentTask(
                task_id=f"task-extra-lit-{uuid.uuid4().hex[:4]}",
                objective="Search scientific literature directly for unrecognized compound",
                required_tool="pubmed_literature_search",
                tool_input={"query": f"{plan.goal} degradation", "max_results": 3},
                verification_criteria="Literature search attempted"
            )
            plan.tasks.insert(plan.active_task_index + 1, extra_task)

        return plan

planner = DynamicGoalPlanner()
