from .config import OPENAI_API_KEY, OPENAI_MODEL

def build_plan(request):
    return [
        {"step": 1, "task": "Resolve compound identity", "goal": "Check the supplied name and chemical identity."},
        {"step": 2, "task": "Gather literature and protein leads", "goal": "Retrieve possible evidence from public databases."},
        {"step": 3, "task": "Filter and audit records", "goal": "Deduplicate records and flag weak or incomplete matches."},
        {"step": 4, "task": "Generate and challenge hypotheses", "goal": "Separate observations from proposals and identify missing evidence."}
    ]

def self_critique(pesticide, papers, proteins, compound):
    gaps = []
    if not compound or compound.get("status") != "ok":
        gaps.append("Compound identity has not been confirmed.")
    if not papers:
        gaps.append("No literature records returned; try synonyms, CAS number and broader pathway terms.")
    if not proteins:
        gaps.append("No protein records returned; search enzyme families and relevant organisms.")
    gaps.extend([
        "No experimental degradation, metabolite, toxicity or mass-balance data were supplied.",
        "Text relevance, sequence similarity and annotation do not establish substrate specificity or catalysis."
    ])
    return {
        "critique": "The current evidence is insufficient to claim that an enzyme degrades this pesticide.",
        "evidence_gaps": gaps,
        "next_steps": [
            "Confirm compound identity, synonyms and CAS number.",
            "Read primary papers and verify organisms, conditions, metabolites and analytical methods.",
            "Inspect protein accessions, sequence provenance, domains and catalytic residues.",
            "Use controlled experiments to measure parent compound, products, toxicity and mass balance."
        ],
        "stop_rule": "Do not increase confidence or claim detoxification/mineralisation without direct, reproducible evidence."
    }

async def optional_ai_review(packet):
    if not OPENAI_API_KEY:
        return {"enabled": False, "summary": None, "note": "Deterministic planning and critique remain active; optional LLM is disabled."}
    try:
        from openai import AsyncOpenAI
        client = AsyncOpenAI(api_key=OPENAI_API_KEY)
        response = await client.chat.completions.create(
            model=OPENAI_MODEL, temperature=0.15, max_tokens=900,
            messages=[
                {"role": "system", "content": "Critically review only supplied evidence. Separate records, literature claims and hypotheses. Never infer enzyme activity from similarity or docking. State counterarguments, uncertainty and validation steps. Never invent citations."},
                {"role": "user", "content": str(packet)}
            ])
        return {"enabled": True, "summary": response.choices[0].message.content,
                "note": "AI-generated critical review; verify claims independently."}
    except Exception as exc:
        return {"enabled": True, "summary": None, "note": f"AI review unavailable: {type(exc).__name__}"}
