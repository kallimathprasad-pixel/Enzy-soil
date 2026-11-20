from .config import OPENAI_API_KEY, OPENAI_MODEL

def build_hypotheses(request: dict, soil: dict, pubchem: dict, papers: list, proteins: list) -> list[dict]:
    pesticide = request["pesticide"]
    hypotheses = [{
        "title": "Screen for microbial transformation potential",
        "statement": f"Microbial communities from the supplied {request['soil_type']} soil may contain organisms able to transform {pesticide}.",
        "basis": "General biodegradation research strategy; not a pesticide-specific activity claim.",
        "test": "Enrichment and controlled microcosm screening with untreated, sterile and no-substrate controls.",
        "confidence": "Exploratory"
    }]
    if proteins:
        hypotheses.append({
            "title": "Prioritise annotated candidate proteins for review",
            "statement": f"The protein search returned {len(proteins)} database record(s) for a related query; these can be inspected as candidate leads.",
            "basis": "Database retrieval only. Similarity or annotation does not establish substrate specificity or catalytic activity.",
            "test": "Verify sequence provenance, domains, catalytic residues and published biochemical evidence before selecting candidates.",
            "confidence": "Low until independently verified"
        })
    if papers:
        hypotheses.append({
            "title": "Build a literature-backed pathway hypothesis",
            "statement": f"The literature search returned {len(papers)} article record(s) to screen for transformation pathways and product identities.",
            "basis": "Search results are not yet critically appraised and may not directly study the supplied pesticide.",
            "test": "Read full methods/results; map parent compound, intermediates, end products and toxicity evidence.",
            "confidence": "Pending literature review"
        })
    return hypotheses

async def optional_ai_synthesis(request: dict, soil: dict, pubchem: dict,
                                papers: list, proteins: list) -> dict:
    if not OPENAI_API_KEY:
        return {"enabled": False, "summary": None,
                "message": "Optional AI synthesis is off. Add OPENAI_API_KEY to .env to enable it."}
    try:
        from openai import AsyncOpenAI
        client = AsyncOpenAI(api_key=OPENAI_API_KEY)
        prompt = (
            "You are EnzySoil AI, a cautious biotechnology research analyst. Perform a bounded, explicit "
            "research cycle in this single response: (1) state the research question and a short plan; "
            "(2) separate retrieved observations from inference; (3) compare competing explanations; "
            "(4) challenge your strongest hypothesis and identify what could falsify it; "
            "(5) identify missing evidence and propose the next database search or safe validation study. "
            "Do not claim consciousness, autonomous wet-lab capability, enzyme activity, detoxification, "
            "or mineralisation without direct evidence. Never invent citations, sequences, results, or sources. "
            "State that sequence similarity/annotation and docking are not proof of catalysis. "
            f"Research request: {request}\nSoil context: {soil}\nPubChem record: {pubchem}\n"
            f"PubMed records: {papers}\nUniProt records: {proteins}"
        )
        response = await client.chat.completions.create(
            model=OPENAI_MODEL, messages=[{"role": "user", "content": prompt}],
            temperature=0.2, max_tokens=700
        )
        return {"enabled": True, "summary": response.choices[0].message.content,
                "message": "AI-generated bounded plan/critique; verify every claim against primary sources. No autonomous external actions were taken."}
    except Exception as exc:
        return {"enabled": True, "summary": None,
                "message": f"AI synthesis unavailable ({type(exc).__name__}). Other research results remain available."}
