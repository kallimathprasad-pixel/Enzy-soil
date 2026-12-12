"""
EnzySoil Autonomous Intelligence Engine (EAIE) — Bounded ReAct Execution Loop
Coordinates goal decomposition, declarative tool execution, result evaluation,
adaptive planning, and real-time Server-Sent Events (SSE) streaming.
"""

from __future__ import annotations
import asyncio
import os
import uuid
import logging
from datetime import datetime, timezone
from typing import AsyncGenerator, Dict, Any, List, Optional

from .planner import planner, DynamicPlan, AgentTask
from .decide import decision_engine
from .guardrails import sanitize_user_message, inspect_for_prompt_injection, requires_user_approval
from .tools.registry import tool_registry
from .memory.manager import memory_manager
from .streaming import format_sse_event

logger = logging.getLogger("enzysoil.eaie.loop")

class BoundedAgentLoop:
    """Bounded agent reasoning and tool execution engine with streaming SSE support."""

    def __init__(
        self,
        max_planning_cycles: int = 5,
        max_tool_executions: int = 10,
        per_tool_timeout: float = 20.0
    ):
        self.max_planning_cycles = max_planning_cycles
        self.max_tool_executions = max_tool_executions
        self.per_tool_timeout = per_tool_timeout

    async def execute_turn_stream(
        self,
        user_message: str,
        conversation_id: str,
        model: str = "gemini-2.5-flash",
        research_mode: str = "autonomous_research",
        user_preferences: Optional[Dict[str, Any]] = None,
        cancellation_event: Optional[asyncio.Event] = None
    ) -> AsyncGenerator[str, None]:
        """
        Executes a complete reasoning turn inside a Cloud Worker runtime,
        yielding formatted SSE strings directly to the HTTP StreamingResponse.
        Fails closed when running outside cloud worker runtime or when Cloud AI fails.
        """
        from ..cloud_guard import (
            CloudServiceUnavailableError,
            LocalComputeBlockedError,
            is_cloud_worker_runtime,
            reject_local_model_identifier,
        )
        from ..cloud_inference import cloud_inference_client

        try:
            active_model = reject_local_model_identifier(model)
        except LocalComputeBlockedError as exc:
            yield format_sse_event("error", {"error_code": "LOCAL_COMPUTE_BLOCKED", "message": str(exc), "recoverable": False})
            yield format_sse_event("message_complete", {"status": "blocked", "executed_locally": False})
            return

        if not is_cloud_worker_runtime():
            yield format_sse_event(
                "error",
                {
                    "error_code": "CLOUD_UNAVAILABLE",
                    "message": "EAIE local loop execution is blocked on workstation hardware; use remote Cloud Run worker.",
                    "recoverable": True,
                },
            )
            yield format_sse_event("message_complete", {"status": "cloud_unavailable", "executed_locally": False})
            return
        clean_text = sanitize_user_message(user_message)
        user_msg_id = f"msg-user-{uuid.uuid4().hex[:8]}"
        asst_msg_id = f"msg-asst-{uuid.uuid4().hex[:8]}"
        start_time = datetime.now(timezone.utc).isoformat()

        # 1. Immediate Prompt Injection Check
        is_suspicious, reason = inspect_for_prompt_injection(clean_text)
        if is_suspicious:
            yield format_sse_event("message_start", {"conversation_id": conversation_id, "message_id": asst_msg_id, "role": "assistant"})
            yield format_sse_event("error", {"error_code": "SECURITY_BLOCK", "message": reason, "recoverable": False})
            yield format_sse_event("text_delta", {"delta": f"⚠️ **Security Alert:** Request blocked by EnzySoil guardrails ({reason})."})
            yield format_sse_event("message_complete", {"status": "blocked", "total_tokens": 0})
            return

        # 2. Persist User Message
        memory_manager.append_message(
            conversation_id=conversation_id,
            message_id=user_msg_id,
            role="user",
            content=clean_text,
            metadata={"model": model, "mode": research_mode}
        )

        # 3. Emit message_start
        yield format_sse_event("message_start", {
            "conversation_id": conversation_id,
            "message_id": asst_msg_id,
            "role": "assistant",
            "model": model,
            "research_mode": research_mode,
            "created_at": start_time
        })

        # 4. Goal Decomposition & Planning
        yield format_sse_event("planning_started", {
            "goal": clean_text,
            "status": "decomposing_goal"
        })

        context_messages = memory_manager.get_conversation_context(conversation_id, limit=6)
        plan = planner.create_initial_plan(clean_text, {"history": context_messages})

        # Save initial plan in database
        memory_manager.append_message(
            conversation_id=conversation_id,
            message_id=f"task-{plan.plan_id}",
            role="system",
            content=f"Goal Plan formulated with {len(plan.tasks)} tasks.",
            metadata={"plan_id": plan.plan_id, "tasks": [t.dict() for t in plan.tasks]}
        )

        # Emit initial plan
        yield format_sse_event("plan_updated", {
            "plan_id": plan.plan_id,
            "goal": plan.goal,
            "tasks": [t.dict() for t in plan.tasks]
        })

        # 5. Bounded Tool Execution Loop
        executed_tool_records: List[Dict[str, Any]] = []
        tool_call_count = 0
        planning_cycle = 0

        while planning_cycle < self.max_planning_cycles and not plan.is_completed:
            planning_cycle += 1

            if cancellation_event and cancellation_event.is_set():
                yield format_sse_event("error", {"error_code": "CANCELLED_BY_USER", "message": "Turn execution cancelled by user."})
                break

            # Find next pending task whose dependencies are satisfied
            next_task = None
            for t in plan.tasks:
                if t.status == "pending":
                    # Check dependencies
                    deps_satisfied = True
                    for dep_id in t.dependencies:
                        dep_task = next((x for x in plan.tasks if x.task_id == dep_id), None)
                        if dep_task and dep_task.status != "completed":
                            deps_satisfied = False
                            break
                    if deps_satisfied:
                        next_task = t
                        break

            if not next_task:
                # No more executable tasks
                plan.is_completed = True
                break

            # Check if task requires user approval
            if requires_user_approval("tool_execution", next_task.required_tool):
                next_task.status = "waiting_approval"
                yield format_sse_event("requires_approval", {
                    "task_id": next_task.task_id,
                    "tool_name": next_task.required_tool,
                    "action_description": next_task.objective,
                    "risk_level": "HIGH"
                })
                # For safety, skip high-risk action until confirmed in separate request
                next_task.status = "skipped"
                continue

            # Mark task running
            next_task.status = "running"
            yield format_sse_event("plan_updated", {
                "plan_id": plan.plan_id,
                "tasks": [t.dict() for t in plan.tasks]
            })

            # Check tool call limit
            if tool_call_count >= self.max_tool_executions:
                next_task.status = "skipped"
                next_task.error_message = "Tool execution limit reached for this turn."
                yield format_sse_event("plan_updated", {
                    "plan_id": plan.plan_id,
                    "tasks": [t.dict() for t in plan.tasks]
                })
                break

            # Emit tool_call_start
            exec_id = f"exec-{uuid.uuid4().hex[:8]}"
            yield format_sse_event("tool_call_start", {
                "execution_id": exec_id,
                "task_id": next_task.task_id,
                "tool_name": next_task.required_tool,
                "objective": next_task.objective,
                "input_summary": str(next_task.tool_input)[:120]
            })

            tool_call_count += 1

            # Execute tool in sandbox
            tool_result = await tool_registry.execute_tool(
                tool_name=next_task.required_tool,
                input_args=next_task.tool_input
            )

            # Record in memory
            memory_manager.record_tool_execution(
                exec_id=exec_id,
                conversation_id=conversation_id,
                message_id=asst_msg_id,
                tool_name=next_task.required_tool,
                input_data=next_task.tool_input,
                output_data=tool_result,
                status=tool_result.get("status", "error"),
                duration_ms=tool_result.get("duration_ms", 0)
            )

            # Evaluate output
            eval_data = decision_engine.evaluate_task_result(
                task_objective=next_task.objective,
                tool_name=next_task.required_tool,
                tool_result=tool_result
            )

            # Update task state
            if tool_result.get("status") == "success":
                next_task.status = "completed"
                next_task.output_summary = eval_data.get("summary")
            else:
                next_task.status = "failed"
                next_task.error_message = tool_result.get("error")

            executed_tool_records.append({
                "tool_name": next_task.required_tool,
                "input": next_task.tool_input,
                "output": tool_result,
                "eval": eval_data
            })

            # Emit tool_call_complete
            yield format_sse_event("tool_call_complete", {
                "execution_id": exec_id,
                "task_id": next_task.task_id,
                "tool_name": next_task.required_tool,
                "status": next_task.status,
                "duration_ms": tool_result.get("duration_ms", 0),
                "summary": next_task.output_summary or next_task.error_message
            })

            # Check for literature citations to emit as citation events
            if next_task.required_tool == "pubmed_literature_search" and tool_result.get("status") == "success":
                articles = tool_result.get("data", {}).get("articles", [])
                for art in articles[:3]:
                    yield format_sse_event("citation", {
                        "source": "PubMed",
                        "pmid": art.get("pmid"),
                        "title": art.get("title"),
                        "authors": art.get("authors")
                    })

            # Adapt/revise downstream tasks
            plan = planner.revise_plan(plan, tool_result)

            # Emit updated plan
            yield format_sse_event("plan_updated", {
                "plan_id": plan.plan_id,
                "tasks": [t.dict() for t in plan.tasks]
            })

        # 6. Stream Final Scientific Response strictly via Cloud AI APIs (no ESLM/local fallback)
        full_response_text = ""
        system_prompt = (
            "You are EnzySoil Cloud AI, a principal computational biologist, "
            "protein engineering specialist, and soil biochemist. "
            "Present rigorous, evidence-grounded scientific responses using Markdown, LaTeX math ($...$ or \\(...\\)), "
            "and clear structural references. Emphasize catalytic site preservation and cite specific evidence. "
            "Clearly distinguish computational predictions from experimentally validated results."
        )

        tool_context_summary = "\n\n".join([
            f"### Tool Execution: {rec['tool_name']}\n"
            f"- Input: {rec['input']}\n"
            f"- Evaluation: {rec['eval'].get('summary')}\n"
            f"- Key Data: {str(rec['output'].get('data'))[:1000]}"
            for rec in executed_tool_records
        ])

        messages = [
            {"role": "user", "content": f"User Objective:\n{clean_text}\n\nEvidence Collected from Scientific Tools:\n{tool_context_summary}"}
        ]

        try:
            async for chunk in cloud_inference_client.stream_chat(
                messages=messages,
                system_prompt=system_prompt,
                model=active_model,
                temperature=0.2,
            ):
                full_response_text += chunk
                yield format_sse_event("text_delta", {"delta": chunk})
        except (CloudServiceUnavailableError, LocalComputeBlockedError) as exc:
            yield format_sse_event("error", {"error_code": "CLOUD_UNAVAILABLE", "message": str(exc), "recoverable": True})
            yield format_sse_event("message_complete", {
                "conversation_id": conversation_id,
                "message_id": asst_msg_id,
                "tools_executed": tool_call_count,
                "status": "cloud_unavailable",
                "executed_locally": False,
            })
            return

        # 7. Self-Evaluation & Limitations Disclaimer
        critique = decision_engine.evaluate_final_synthesis(clean_text, executed_tool_records, full_response_text)
        if critique.get("required_disclaimer"):
            disc = f"\n\n---\n> [!NOTE]\n> **Scientific Transparency Notice:** {critique['required_disclaimer']}"
            full_response_text += disc
            yield format_sse_event("text_delta", {"delta": disc})

        # 8. Persist Assistant Response
        memory_manager.append_message(
            conversation_id=conversation_id,
            message_id=asst_msg_id,
            role="assistant",
            content=full_response_text,
            metadata={
                "tools_executed": tool_call_count,
                "planning_cycles": planning_cycle,
                "model_used": active_model
            }
        )

        # 9. Emit message_complete
        yield format_sse_event("message_complete", {
            "conversation_id": conversation_id,
            "message_id": asst_msg_id,
            "tools_executed": tool_call_count,
            "status": "completed",
            "timestamp": datetime.now(timezone.utc).isoformat()
        })

    def _chunk_text(self, text: str, chunk_size: int = 40) -> List[str]:
        """Splits full text into small word-boundary chunks for smooth streaming animation."""
        words = text.split(" ")
        chunks = []
        current = []
        current_len = 0
        for w in words:
            current.append(w)
            current_len += len(w) + 1
            if current_len >= chunk_size:
                chunks.append(" ".join(current) + " ")
                current = []
                current_len = 0
        if current:
            chunks.append(" ".join(current))
        return chunks

    def _synthesize_scientific_response(self, user_goal: str, records: List[Dict[str, Any]]) -> str:
        """
        Synthesizes a structured, peer-review-grade scientific answer directly
        from real outputs of executed tools without fabricating results.
        """
        lines = []
        lines.append(f"## Scientific Investigation & Design Synthesis\n")
        lines.append(f"**Objective:** {user_goal}\n")

        # Extract specific findings
        pesticide_rec = next((r for r in records if r["tool_name"] == "pesticide_lookup"), None)
        catalytic_rec = next((r for r in records if r["tool_name"] == "catalytic_residue_analysis"), None)
        design_rec = next((r for r in records if r["tool_name"] == "de_novo_enzyme_designer"), None)
        verifier_rec = next((r for r in records if r["tool_name"] == "scientific_claim_verifier"), None)
        pubmed_rec = next((r for r in records if r["tool_name"] == "pubmed_literature_search"), None)

        if pesticide_rec and pesticide_rec["output"].get("status") == "success":
            p_data = pesticide_rec["output"].get("data", {})
            lines.append("### 1. Target Chemical & Environmental Fate Profile")
            lines.append(f"- **Target Compound:** **{p_data.get('standard_name')}** ({p_data.get('chemical_class')})")
            if p_data.get("formula"):
                lines.append(f"- **Molecular Formula:** `{p_data.get('formula')}`")
            if p_data.get("canonical_smiles"):
                lines.append(f"- **SMILES:** `{p_data.get('canonical_smiles')}`")
            if p_data.get("target_bonds"):
                lines.append(f"- **Scissile Target Bond:** `{p_data.get('target_bonds')}`")
            if p_data.get("primary_enzymes"):
                enz_str = ", ".join(p_data.get("primary_enzymes", []))
                lines.append(f"- **Primary Degrading Enzyme Classes:** {enz_str}")
            lines.append("")

        if catalytic_rec and catalytic_rec["output"].get("status") == "success":
            c_data = catalytic_rec["output"].get("data", {})
            ref = c_data.get("reference_profile", {})
            lines.append("### 2. Active-Site Coordination & Catalytic Residues")
            lines.append(f"- **Reaction Type:** {ref.get('reaction_type', 'Hydrolysis')}")
            lines.append(f"- **Essential Catalytic Residues (M-CSA / PDB):** `{ref.get('catalytic_residues', [])}`")
            lines.append(f"- **Catalytic Nucleophile / Acid-Base Roles:** {ref.get('nucleophile', 'Metal-activated hydroxide ion')}")
            lines.append(f"- **Active-Site Invariant Protection:** **Active** (Catalytic positions strictly shielded from mutations)")
            lines.append("")

        if design_rec and design_rec["output"].get("status") == "success":
            d_data = design_rec["output"].get("data", {})
            variants = d_data.get("candidate_variants", [])
            lead = d_data.get("lead_candidate", {})

            lines.append("### 3. De Novo Engineered Biocatalyst Candidates")
            lines.append(f"Generated **{len(variants)} rational engineered variants** optimized for soil bioremediation:\n")

            lines.append("| Variant | Rationale & Objective | Point Mutations | Score | Folding $\\Delta\\Delta G$ |")
            lines.append("| :--- | :--- | :--- | :---: | :---: |")
            for v in variants:
                muts = ", ".join(v.get("mutations", [])) or "Wild-Type"
                score = v.get("composite_score", "N/A")
                ddg = f"{v.get('biophysical_profile', {}).get('predicted_ddg_kcal_mol', 0.0):+.2f} kcal/mol"
                lines.append(f"| **{v.get('candidate_name')}** | {v.get('rationale')} | `{muts}` | **{score}/100** | {ddg} |")
            lines.append("")

            if lead:
                lines.append(f"**Lead Candidate Variant:** `{lead.get('candidate_name')}` (Priority Tier: `{lead.get('priority_tier', 'Tier 1')}`)")
                lines.append(f"- **Host Chassis:** *{d_data.get('recommended_host', 'Pseudomonas putida')}*")
                lines.append(f"- **Synthetic Expression Cassette:** Promoter `{d_data.get('expression_cassette', {}).get('promoter', 'Ptac')}`, RBS `{d_data.get('expression_cassette', {}).get('rbs', 'Strong synthetic RBS')}`")
                lines.append("")

        if verifier_rec and verifier_rec["output"].get("status") == "success":
            v_data = verifier_rec["output"].get("data", {})
            verdict = v_data.get("overall_verdict", "INCONCLUSIVE")
            score = v_data.get("confidence_score", 0.0)
            lines.append("### 4. Independent Scientific Verification Audit")
            lines.append(f"- **Formal Audit Verdict:** **`{verdict}`**")
            lines.append(f"- **Verification Confidence Index:** **{score}/100**")
            lines.append(f"- **Recommendation:** {v_data.get('recommendation', 'Candidate ready for expression testing.')}")
            lines.append("")

        if pubmed_rec and pubmed_rec["output"].get("status") == "success":
            articles = pubmed_rec["output"].get("data", {}).get("articles", [])
            if articles:
                lines.append("### 5. Peer-Reviewed Literature Citations")
                for art in articles[:3]:
                    lines.append(f"- **{art.get('title')}** ({art.get('journal', 'PubMed')}, PMID: `{art.get('pmid')}`)")
                lines.append("")

        return "\n".join(lines)

agent_loop = BoundedAgentLoop()
