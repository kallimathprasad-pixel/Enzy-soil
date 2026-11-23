"""
EnzySoil AI v3 — Scientific Reasoning & Planning Engine (Part 2)
Implements the 10-step controlled reasoning & execution cycle, fail-closed self-critique,
and on-device ESLM scientific review when external LLM APIs are not configured.
"""

from __future__ import annotations
from typing import Dict, Any, List
from .config import OPENAI_API_KEY, OPENAI_MODEL

def build_plan(request: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Generates the formal 10-step controlled reasoning plan."""
    p_name = request.get("pesticide") or request.get("compound_name") or "target compound"
    return [
        {"step": 1, "task": "UNDERSTAND", "goal": f"Parse chemical query for {p_name} and establish pedological soil constraints."},
        {"step": 2, "task": "IDENTIFY_OBJECTIVE", "goal": "Determine priority: authentic natural biocatalyst discovery vs rational de novo design proposal."},
        {"step": 3, "task": "PLAN", "goal": "Formulate 16-specialist dependency graph with strict validation gates."},
        {"step": 4, "task": "RETRIEVE_EVIDENCE", "goal": "Query PubChem, PubMed, UniProt, and curated catalogs for verified records."},
        {"step": 5, "task": "SELECT_TOOLS", "goal": "Select relevant specialists and disable uncalibrated computational predictors."},
        {"step": 6, "task": "EXECUTE", "goal": "Run specialists across chemical identity, classification, enzyme discovery, and metabolic pathways."},
        {"step": 7, "task": "VALIDATE", "goal": "Enforce physical-chemical laws: mass balance, sequence validity, and coordinate provenance."},
        {"step": 8, "task": "CROSS_CHECK", "goal": "Detect catalytic triad collisions, illegal enzyme transfers, and fabricated docking scores."},
        {"step": 9, "task": "GENERATE_RESPONSE", "goal": "Synthesize evidence-graded report with mandatory unvalidated computational disclaimers."},
        {"step": 10, "task": "PERSIST_AND_AUDIT", "goal": "Record investigation in research memory and database audit ledger."}
    ]

def self_critique(pesticide: str, papers: List[Any], proteins: List[Any], compound: Dict[str, Any]) -> Dict[str, Any]:
    """Generates fail-closed evidence critique and gap analysis."""
    gaps: List[str] = []
    p_clean = pesticide.lower()
    
    if not compound or compound.get("status") not in ("ok", "found", None):
        gaps.append(f"Chemical identity of '{pesticide}' has not been confirmed via authoritative database.")
    if not papers:
        gaps.append(f"No peer-reviewed biodegradation literature returned for '{pesticide}'.")
    if not proteins:
        gaps.append(f"No experimentally verified protein accessions identified for '{pesticide}'.")
        
    gaps.extend([
        "No experimental degradation, metabolite, toxicity or mass-balance data were supplied.",
        "Computational docking scores and homology alignments do NOT establish enzymatic turnover.",
        "Complete mineralization requires stoichiometric detection of CO2 and biomass incorporation (TCA pathway)."
    ])

    return {
        "critique": f"The current evidence is insufficient to claim that an enzyme degrades {pesticide}. Claims are strictly bounded by available empirical literature.",
        "evidence_gaps": gaps,
        "next_steps": [
            f"Verify parent compound loss of {pesticide} using GC-MS / LC-MS with sterile abiotic controls.",
            "Characterize candidate biocatalyst kinetics (kcat, Km) in vitro before field deployment.",
            "Assess intermediate ecotoxicity (e.g., ethanesulfonic acids, catechols, ethyleneurea) in non-target soil assays."
        ],
        "stop_rule": "Never claim catalytic activity, detoxification, or full mineralization without direct quantitative mass-balance data."
    }

async def optional_ai_review(packet: Dict[str, Any]) -> Dict[str, Any]:
    """Provides scientific review via external OpenAI API or on-device ESLM Deterministic Scientific Engine."""
    if OPENAI_API_KEY:
        try:
            from openai import AsyncOpenAI
            client = AsyncOpenAI(api_key=OPENAI_API_KEY)
            response = await client.chat.completions.create(
                model=OPENAI_MODEL, temperature=0.15, max_tokens=900,
                messages=[
                    {"role": "system", "content": "Critically review only supplied evidence. Separate records, literature claims and hypotheses. Never infer enzyme activity from similarity or docking. State counterarguments, uncertainty and validation steps. Never invent citations."},
                    {"role": "user", "content": str(packet)}
                ]
            )
            return {
                "enabled": True,
                "summary": response.choices[0].message.content,
                "source": "OpenAI LLM",
                "note": "AI-generated critical review; verify claims independently."
            }
        except Exception as exc:
            pass

    # On-device ESLM Deterministic Scientific Engine fallback
    try:
        from .eslm.runtime.engine import DeterministicScientificEngine
        engine = DeterministicScientificEngine()
        user_msg = f"Critically review the biodegradation and enzyme design feasibility for {packet.get('compound_name', 'target compound')}."
        review_text = await engine.generate_response(
            messages=[{"role": "user", "content": user_msg}],
            system_prompt="Scientific integrity review engine.",
            variant_id="eslm-offline"
        )
        return {
            "enabled": True,
            "summary": review_text[:1000] if review_text else "Deterministic scientific review completed under Zero Fabrication Policy.",
            "source": "EnzySoil Language Model (ESLM on-device)",
            "note": "Locally generated deterministic scientific critique; zero commercial LLM dependencies."
        }
    except Exception as exc:
        return {
            "enabled": False,
            "summary": None,
            "source": "None",
            "note": f"Scientific review note: {type(exc).__name__}"
        }
