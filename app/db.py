import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional, List, Dict, Any
from .config import DATABASE_PATH

def connect():
    DATABASE_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DATABASE_PATH)
    conn.row_factory = sqlite3.Row
    
    # 1. Existing research_runs table (100% preserved)
    conn.execute('''CREATE TABLE IF NOT EXISTS research_runs (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        created_at TEXT NOT NULL,
        pesticide TEXT NOT NULL,
        request_json TEXT NOT NULL,
        result_json TEXT NOT NULL
    )''')

    # 2. Normalized Compounds table
    conn.execute('''CREATE TABLE IF NOT EXISTS compounds (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT UNIQUE NOT NULL,
        cas TEXT,
        formula TEXT,
        smiles TEXT,
        inchi TEXT,
        inchi_key TEXT,
        molecular_weight REAL,
        chemical_class TEXT,
        ppdb_id TEXT,
        pubchem_cid TEXT,
        chemspider_id TEXT,
        half_life_days REAL,
        toxicity_class TEXT,
        environmental_fate TEXT,
        description TEXT,
        created_at TEXT NOT NULL
    )''')

    # 3. Normalized Enzymes & Scaffolds table
    conn.execute('''CREATE TABLE IF NOT EXISTS enzymes (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        ec_number TEXT,
        uniprot_accession TEXT,
        pdb_id TEXT,
        organism TEXT,
        superfamily TEXT,
        catalytic_residues TEXT,
        cofactors TEXT,
        substrate TEXT,
        reaction_type TEXT,
        evidence_tier TEXT DEFAULT 'database_annotation',
        limitations TEXT,
        created_at TEXT NOT NULL
    )''')

    # 4. Protein Structures table
    conn.execute('''CREATE TABLE IF NOT EXISTS protein_structures (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        pdb_id TEXT UNIQUE NOT NULL,
        title TEXT,
        resolution REAL,
        experimental_method TEXT,
        organism TEXT,
        chain_ids TEXT,
        ligands TEXT,
        structure_format TEXT DEFAULT 'mmcif',
        alphafold_plddt REAL,
        created_at TEXT NOT NULL
    )''')

    # 5. Metabolic Pathways table
    conn.execute('''CREATE TABLE IF NOT EXISTS pathways (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        compound_name TEXT NOT NULL,
        pathway_name TEXT NOT NULL,
        kegg_pathway_id TEXT,
        steps_json TEXT NOT NULL,
        intermediate_toxicity_json TEXT,
        bottleneck_analysis TEXT,
        created_at TEXT NOT NULL
    )''')

    # 6. Catalytic Mechanisms (M-CSA / ExPASy)
    conn.execute('''CREATE TABLE IF NOT EXISTS catalytic_mechanisms (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        ec_number TEXT NOT NULL,
        enzyme_name TEXT NOT NULL,
        mcsa_id TEXT,
        reaction_type TEXT,
        catalytic_residues TEXT,
        mechanism_steps_json TEXT NOT NULL,
        cofactors TEXT,
        created_at TEXT NOT NULL
    )''')

    # 7. Literature Evidence & Citations
    conn.execute('''CREATE TABLE IF NOT EXISTS literature_evidence (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        pmid TEXT UNIQUE,
        doi TEXT,
        title TEXT NOT NULL,
        authors TEXT,
        journal TEXT,
        year INTEGER,
        abstract TEXT,
        key_findings TEXT,
        evidence_tier TEXT NOT NULL DEFAULT 'peer_reviewed',
        verified INTEGER DEFAULT 1,
        created_at TEXT NOT NULL
    )''')

    # 8. Hypotheses & Critic Audit
    conn.execute('''CREATE TABLE IF NOT EXISTS hypotheses_records (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        run_id INTEGER,
        compound_name TEXT NOT NULL,
        title TEXT NOT NULL,
        statement TEXT NOT NULL,
        rationale TEXT NOT NULL,
        confidence_score REAL NOT NULL,
        status TEXT DEFAULT 'active',
        critic_feedback TEXT,
        suggested_test TEXT,
        created_at TEXT NOT NULL
    )''')

    # 9. Candidate Enzyme Designs & Mutation History
    conn.execute('''CREATE TABLE IF NOT EXISTS candidate_designs (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        run_id INTEGER,
        compound_name TEXT NOT NULL,
        candidate_name TEXT NOT NULL,
        parent_scaffold_accession TEXT,
        parent_enzyme_name TEXT,
        protein_sequence TEXT NOT NULL,
        mutations_json TEXT NOT NULL,
        host_chassis TEXT NOT NULL,
        scores_json TEXT NOT NULL,
        composite_score REAL NOT NULL,
        status TEXT DEFAULT 'proposed',
        created_at TEXT NOT NULL
    )''')

    # 10. Research Memory & Audit Log
    conn.execute('''CREATE TABLE IF NOT EXISTS research_memory (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        session_id TEXT,
        query_type TEXT NOT NULL,
        query_text TEXT NOT NULL,
        evidence_summary TEXT NOT NULL,
        key_entities_json TEXT,
        outcome_json TEXT,
        user_rating INTEGER,
        created_at TEXT NOT NULL
    )''')

    # 11. System Audit Trail
    conn.execute('''CREATE TABLE IF NOT EXISTS system_audit_log (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        timestamp TEXT NOT NULL,
        actor TEXT NOT NULL,
        action TEXT NOT NULL,
        details_json TEXT
    )''')

    # 12. EnzySoil AI Intelligence Engine Research Runs
    conn.execute('''CREATE TABLE IF NOT EXISTS intelligence_research_runs (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        target_name TEXT NOT NULL,
        model_mode TEXT NOT NULL,
        status TEXT NOT NULL,
        request_json TEXT NOT NULL,
        result_json TEXT NOT NULL,
        created_at TEXT NOT NULL
    )''')

    # 13. EnzySoil AI Intelligence De Novo Design Proposals
    conn.execute('''CREATE TABLE IF NOT EXISTS intelligence_design_proposals (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        target_name TEXT NOT NULL,
        strategy TEXT NOT NULL,
        status TEXT NOT NULL,
        parent_accession TEXT,
        sequence TEXT,
        mutations_json TEXT,
        rationale TEXT,
        provenance_json TEXT,
        validation_json TEXT,
        warnings_json TEXT,
        created_at TEXT NOT NULL
    )''')

    # 14. Submitted Pesticide Library (Master PPDB 784 catalog)
    conn.execute('''CREATE TABLE IF NOT EXISTS submitted_pesticide_library (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        catalog_id TEXT UNIQUE NOT NULL,
        submitted_name TEXT NOT NULL,
        standard_name TEXT NOT NULL,
        section TEXT NOT NULL,
        ppdb_id TEXT,
        ppdb_url TEXT,
        category TEXT NOT NULL,
        chemical_class TEXT,
        target_bonds TEXT,
        primary_enzymes TEXT,
        secondary_enzymes TEXT,
        known_organisms TEXT,
        primary_degradation_pathway TEXT,
        toxic_metabolites TEXT,
        half_life_days TEXT,
        degradation_difficulty TEXT,
        verification_status TEXT,
        import_date TEXT NOT NULL
    )''')

    # 15. Result Verification Laboratory Audits
    conn.execute('''CREATE TABLE IF NOT EXISTS result_verifications (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        claim_hash TEXT,
        claim_text TEXT NOT NULL,
        overall_verdict TEXT NOT NULL,
        confidence_score REAL NOT NULL,
        dimension_scores_json TEXT NOT NULL,
        dimension_findings_json TEXT NOT NULL,
        recommendation TEXT,
        verified_at TEXT NOT NULL
    )''')

    # 16. Conversational AI Assistant Messages
    conn.execute('''CREATE TABLE IF NOT EXISTS chat_messages (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        conversation_id TEXT NOT NULL,
        sender TEXT NOT NULL,
        message TEXT NOT NULL,
        metadata_json TEXT,
        created_at TEXT NOT NULL
    )''')

    # 17. EAIE Conversational Sessions
    conn.execute('''CREATE TABLE IF NOT EXISTS eaie_conversations (
        id TEXT PRIMARY KEY,
        title TEXT NOT NULL,
        model TEXT NOT NULL DEFAULT 'eslm-1.5b',
        research_mode TEXT NOT NULL DEFAULT 'autonomous_research',
        pinned INTEGER NOT NULL DEFAULT 0,
        archived INTEGER NOT NULL DEFAULT 0,
        created_at TEXT NOT NULL,
        updated_at TEXT NOT NULL
    )''')

    # 18. EAIE Messages
    conn.execute('''CREATE TABLE IF NOT EXISTS eaie_messages (
        id TEXT PRIMARY KEY,
        conversation_id TEXT NOT NULL,
        role TEXT NOT NULL,
        content TEXT NOT NULL,
        metadata_json TEXT,
        created_at TEXT NOT NULL,
        FOREIGN KEY(conversation_id) REFERENCES eaie_conversations(id) ON DELETE CASCADE
    )''')

    # 19. EAIE Tool Executions
    conn.execute('''CREATE TABLE IF NOT EXISTS eaie_tool_executions (
        id TEXT PRIMARY KEY,
        conversation_id TEXT NOT NULL,
        message_id TEXT NOT NULL,
        tool_name TEXT NOT NULL,
        input_json TEXT NOT NULL,
        output_json TEXT NOT NULL,
        status TEXT NOT NULL,
        duration_ms INTEGER NOT NULL,
        created_at TEXT NOT NULL,
        FOREIGN KEY(conversation_id) REFERENCES eaie_conversations(id) ON DELETE CASCADE
    )''')

    # 20. EAIE Agent Tasks & Plans
    conn.execute('''CREATE TABLE IF NOT EXISTS eaie_agent_tasks (
        id TEXT PRIMARY KEY,
        conversation_id TEXT NOT NULL,
        message_id TEXT NOT NULL,
        goal TEXT NOT NULL,
        plan_json TEXT NOT NULL,
        status TEXT NOT NULL,
        created_at TEXT NOT NULL,
        updated_at TEXT NOT NULL,
        FOREIGN KEY(conversation_id) REFERENCES eaie_conversations(id) ON DELETE CASCADE
    )''')

    # 21. EAIE User Preferences & Long-Term Settings
    conn.execute('''CREATE TABLE IF NOT EXISTS eaie_user_preferences (
        preference_key TEXT PRIMARY KEY,
        preference_value TEXT NOT NULL,
        updated_at TEXT NOT NULL
    )''')

    # 22. EAIE Scientific Long-Term Memory
    conn.execute('''CREATE TABLE IF NOT EXISTS eaie_scientific_memories (
        id TEXT PRIMARY KEY,
        category TEXT NOT NULL,
        subject_key TEXT NOT NULL,
        content_json TEXT NOT NULL,
        source TEXT NOT NULL,
        confidence_score REAL NOT NULL DEFAULT 1.0,
        created_at TEXT NOT NULL
    )''')

    # 23. ES-SVE Scientific Provenance & Multi-Gate Audit Log
    conn.execute('''CREATE TABLE IF NOT EXISTS sve_scientific_provenance_audit (
        claim_id TEXT PRIMARY KEY,
        claim_text TEXT NOT NULL,
        compound_name TEXT NOT NULL,
        enzyme_name TEXT,
        ec_number TEXT,
        evidence_tier TEXT NOT NULL,
        overall_status TEXT NOT NULL,
        quality_gates_json TEXT NOT NULL,
        source_records_json TEXT NOT NULL,
        computational_tool TEXT,
        software_version TEXT,
        calculation_parameters_json TEXT,
        original_claim_json TEXT,
        corrections_applied_json TEXT,
        reviewer_status TEXT DEFAULT 'automated_audit',
        created_at TEXT NOT NULL
    )''')

    conn.execute('CREATE INDEX IF NOT EXISTS idx_eaie_messages_conv ON eaie_messages(conversation_id)')
    conn.execute('CREATE INDEX IF NOT EXISTS idx_eaie_tool_exec_conv ON eaie_tool_executions(conversation_id)')
    conn.execute('CREATE INDEX IF NOT EXISTS idx_eaie_memories_key ON eaie_scientific_memories(subject_key)')
    conn.execute('CREATE INDEX IF NOT EXISTS idx_sve_compound ON sve_scientific_provenance_audit(compound_name)')
    conn.execute('CREATE INDEX IF NOT EXISTS idx_sve_evidence_tier ON sve_scientific_provenance_audit(evidence_tier)')

    conn.commit()
    return conn

def init_db():
    with connect():
        pass
    try:
        from .expanded_library import get_all_submitted_pesticides
        items = get_all_submitted_pesticides()
        if items:
            seed_submitted_pesticides(items)
    except Exception as e:
        logger.warning(f"Could not auto-seed submitted pesticides: {e}")

def _init_discovery_and_denovo_tables(conn: sqlite3.Connection) -> None:
    """Create Part 7 provenance tables cleanly without modifying existing tables or historical runs."""
    conn.execute("""
    CREATE TABLE IF NOT EXISTS discovery_sessions (
        session_id TEXT PRIMARY KEY,
        run_id INTEGER,
        compound_query TEXT NOT NULL,
        resolved_name TEXT,
        chemical_verification_json TEXT NOT NULL,
        search_audit_json TEXT NOT NULL,
        decision_case TEXT NOT NULL,
        decision_banner TEXT,
        auto_open_denovo INTEGER DEFAULT 0,
        natural_enzyme_available INTEGER DEFAULT 0,
        created_at TEXT NOT NULL
    )
    """)
    conn.execute("""
    CREATE TABLE IF NOT EXISTS discovery_candidates (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        session_id TEXT NOT NULL,
        candidate_id TEXT NOT NULL,
        enzyme_name TEXT NOT NULL,
        ec_number TEXT,
        uniprot_accession TEXT,
        classification_6 TEXT NOT NULL,
        evidence_tier_7 TEXT NOT NULL,
        provenance_label TEXT NOT NULL,
        is_rejected INTEGER DEFAULT 0,
        card_json TEXT NOT NULL,
        kinetics_json TEXT,
        created_at TEXT NOT NULL
    )
    """)
    conn.execute("""
    CREATE TABLE IF NOT EXISTS rate_improvement_analyses (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        session_id TEXT NOT NULL,
        enzyme_name TEXT,
        target_compound TEXT NOT NULL,
        analysis_json TEXT NOT NULL,
        created_at TEXT NOT NULL
    )
    """)
    conn.execute("""
    CREATE TABLE IF NOT EXISTS denovo_workflow_sessions (
        design_run_id TEXT PRIMARY KEY,
        session_id TEXT,
        compound_name TEXT NOT NULL,
        trigger_case TEXT,
        candidate_label TEXT NOT NULL,
        provenance_label TEXT NOT NULL,
        lead_sequence_sha256 TEXT,
        installed_tools_json TEXT NOT NULL,
        stages_json TEXT NOT NULL,
        candidates_json TEXT NOT NULL,
        validation_status TEXT NOT NULL,
        created_at TEXT NOT NULL
    )
    """)
    conn.commit()


# --- Existing Research Runs Methods (100% Preserved) ---
def save_run(request_data: dict, result_data: dict) -> int:
    with connect() as conn:
        cur = conn.execute(
            "INSERT INTO research_runs(created_at,pesticide,request_json,result_json) VALUES(?,?,?,?)",
            (datetime.now(timezone.utc).isoformat(), request_data["pesticide"],
             json.dumps(request_data), json.dumps(result_data))
        )
        conn.commit()
        return int(cur.lastrowid)

def list_runs(limit: int = 10000):
    with connect() as conn:
        rows = conn.execute(
            "SELECT id,created_at,pesticide FROM research_runs ORDER BY id DESC LIMIT ?",
            (max(1, min(limit, 50000)),)
        ).fetchall()
        return [dict(row) for row in rows]

def get_run(run_id: int):
    with connect() as conn:
        row = conn.execute("SELECT * FROM research_runs WHERE id=?", (run_id,)).fetchone()
        if not row:
            return None
        return {
            "id": row["id"], "created_at": row["created_at"],
            "pesticide": row["pesticide"],
            "request": json.loads(row["request_json"]),
            "result": json.loads(row["result_json"])
        }

def delete_run(run_id: int) -> bool:
    with connect() as conn:
        cur = conn.execute("DELETE FROM research_runs WHERE id=?", (run_id,))
        conn.commit()
        return cur.rowcount > 0

# --- Additive Helper Methods for Normalized Entities ---

def save_compound(data: Dict[str, Any]) -> int:
    with connect() as conn:
        cur = conn.execute('''
            INSERT INTO compounds (name, cas, formula, smiles, inchi, inchi_key, molecular_weight,
                                   chemical_class, ppdb_id, pubchem_cid, chemspider_id, half_life_days,
                                   toxicity_class, environmental_fate, description, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(name) DO UPDATE SET
                cas=COALESCE(excluded.cas, compounds.cas),
                formula=COALESCE(excluded.formula, compounds.formula),
                smiles=COALESCE(excluded.smiles, compounds.smiles),
                molecular_weight=COALESCE(excluded.molecular_weight, compounds.molecular_weight),
                half_life_days=COALESCE(excluded.half_life_days, compounds.half_life_days),
                environmental_fate=COALESCE(excluded.environmental_fate, compounds.environmental_fate)
        ''', (
            data.get("name"), data.get("cas"), data.get("formula"), data.get("smiles"),
            data.get("inchi"), data.get("inchi_key"), data.get("molecular_weight"),
            data.get("chemical_class"), data.get("ppdb_id"), data.get("pubchem_cid"),
            data.get("chemspider_id"), data.get("half_life_days"), data.get("toxicity_class"),
            data.get("environmental_fate"), data.get("description"),
            datetime.now(timezone.utc).isoformat()
        ))
        conn.commit()
        return int(cur.lastrowid or 0)

def get_compound(name: str) -> Optional[Dict[str, Any]]:
    with connect() as conn:
        row = conn.execute("SELECT * FROM compounds WHERE LOWER(name)=LOWER(?)", (name.strip(),)).fetchone()
        return dict(row) if row else None

def save_candidate_design(data: Dict[str, Any]) -> int:
    with connect() as conn:
        cur = conn.execute('''
            INSERT INTO candidate_designs (run_id, compound_name, candidate_name, parent_scaffold_accession,
                                           parent_enzyme_name, protein_sequence, mutations_json, host_chassis,
                                           scores_json, composite_score, status, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ''', (
            data.get("run_id"), data.get("compound_name", "Unknown"), data.get("candidate_name"),
            data.get("parent_scaffold_accession"), data.get("parent_enzyme_name"),
            data.get("protein_sequence"), json.dumps(data.get("mutations", [])),
            data.get("host_chassis", "Pseudomonas putida"), json.dumps(data.get("scores", {})),
            data.get("composite_score", 0.0), data.get("status", "proposed"),
            datetime.now(timezone.utc).isoformat()
        ))
        conn.commit()
        return int(cur.lastrowid)

def list_candidate_designs(compound_name: Optional[str] = None, limit: int = 50) -> List[Dict[str, Any]]:
    with connect() as conn:
        if compound_name:
            rows = conn.execute(
                "SELECT * FROM candidate_designs WHERE LOWER(compound_name)=LOWER(?) ORDER BY composite_score DESC LIMIT ?",
                (compound_name.strip(), limit)
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM candidate_designs ORDER BY id DESC LIMIT ?", (limit,)
            ).fetchall()
        res = []
        for r in rows:
            d = dict(r)
            d["mutations"] = json.loads(d.pop("mutations_json", "[]"))
            d["scores"] = json.loads(d.pop("scores_json", "{}"))
            res.append(d)
        return res

def log_audit(actor: str, action: str, details: Optional[Dict[str, Any]] = None):
    with connect() as conn:
        conn.execute(
            "INSERT INTO system_audit_log (timestamp, actor, action, details_json) VALUES (?, ?, ?, ?)",
            (datetime.now(timezone.utc).isoformat(), actor, action, json.dumps(details or {}))
        )
        conn.commit()

# --- EnzySoil Intelligence Engine Persistence Methods ---

def save_intelligence_run(target_name: str, model_mode: str, status: str, request_data: dict, result_data: dict) -> int:
    with connect() as conn:
        now_iso = datetime.now(timezone.utc).isoformat()
        cur = conn.execute(
            '''INSERT INTO intelligence_research_runs (target_name, model_mode, status, request_json, result_json, created_at)
               VALUES (?, ?, ?, ?, ?, ?)''',
            (target_name, model_mode, status, json.dumps(request_data), json.dumps(result_data), now_iso)
        )
        # Also store into standard research_runs for backward compatibility
        conn.execute(
            '''INSERT INTO research_runs (created_at, pesticide, request_json, result_json)
               VALUES (?, ?, ?, ?)''',
            (now_iso, target_name, json.dumps(request_data), json.dumps(result_data))
        )
        conn.commit()
        return int(cur.lastrowid)

def get_intelligence_run(run_id: int) -> Optional[Dict[str, Any]]:
    with connect() as conn:
        row = conn.execute("SELECT * FROM intelligence_research_runs WHERE id=?", (run_id,)).fetchone()
        if not row:
            return None
        return {
            "id": row["id"],
            "target_name": row["target_name"],
            "model_mode": row["model_mode"],
            "status": row["status"],
            "request": json.loads(row["request_json"]),
            "result": json.loads(row["result_json"]),
            "created_at": row["created_at"],
        }

def list_intelligence_runs(limit: int = 30) -> List[Dict[str, Any]]:
    with connect() as conn:
        rows = conn.execute(
            "SELECT id, target_name, model_mode, status, created_at FROM intelligence_research_runs ORDER BY id DESC LIMIT ?",
            (max(1, min(limit, 100)),)
        ).fetchall()
        return [dict(r) for r in rows]

def save_intelligence_proposal(proposal: Dict[str, Any]) -> int:
    with connect() as conn:
        now_iso = datetime.now(timezone.utc).isoformat()
        cur = conn.execute(
            '''INSERT INTO intelligence_design_proposals 
               (target_name, strategy, status, parent_accession, sequence, mutations_json, rationale, provenance_json, validation_json, warnings_json, created_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)''',
            (
                proposal.get("target_name", "unknown"),
                proposal.get("strategy", "de_novo"),
                proposal.get("status", "proposed"),
                proposal.get("parent_accession"),
                proposal.get("sequence"),
                json.dumps(proposal.get("mutations", [])),
                proposal.get("rationale", ""),
                json.dumps(proposal.get("provenance", {})),
                json.dumps(proposal.get("validation", {})),
                json.dumps(proposal.get("warnings", [])),
                now_iso
            )
        )
        conn.commit()
        return int(cur.lastrowid)

def list_intelligence_proposals(limit: int = 30) -> List[Dict[str, Any]]:
    with connect() as conn:
        rows = conn.execute(
            "SELECT * FROM intelligence_design_proposals ORDER BY id DESC LIMIT ?",
            (max(1, min(limit, 100)),)
        ).fetchall()
        res = []
        for r in rows:
            d = dict(r)
            d["mutations"] = json.loads(d.pop("mutations_json", "[]"))
            d["provenance"] = json.loads(d.pop("provenance_json", "{}"))
            d["validation"] = json.loads(d.pop("validation_json", "{}"))
            d["warnings"] = json.loads(d.pop("warnings_json", "[]"))
            res.append(d)
        return res

def list_enzymes(limit: int = 50) -> List[Dict[str, Any]]:
    with connect() as conn:
        rows = conn.execute("SELECT * FROM enzymes ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
        return [dict(r) for r in rows]

# --- 784 Submitted Pesticides Database Support ---
def seed_submitted_pesticides(items: List[Dict[str, Any]]) -> int:
    """Seeds the submitted_pesticide_library table idempotently with all 784 catalog items."""
    with connect() as conn:
        count = conn.execute("SELECT COUNT(*) as c FROM submitted_pesticide_library").fetchone()["c"]
        if count >= len(items):
            return count

        now_iso = datetime.now(timezone.utc).isoformat()
        inserted = 0
        for p in items:
            conn.execute(
                '''INSERT OR IGNORE INTO submitted_pesticide_library 
                   (catalog_id, submitted_name, standard_name, section, ppdb_id, ppdb_url, category, 
                    chemical_class, target_bonds, primary_enzymes, secondary_enzymes, known_organisms, 
                    primary_degradation_pathway, toxic_metabolites, half_life_days, degradation_difficulty, 
                    verification_status, import_date)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)''',
                (
                    p.get("catalog_id", ""),
                    p.get("submitted_name", ""),
                    p.get("standard_name", ""),
                    p.get("section", ""),
                    p.get("ppdb_id", ""),
                    p.get("ppdb_url", ""),
                    p.get("category", ""),
                    p.get("chemical_class", ""),
                    p.get("target_bonds", ""),
                    json.dumps(p.get("primary_enzymes", [])),
                    json.dumps(p.get("secondary_enzymes", [])),
                    json.dumps(p.get("known_organisms", [])),
                    p.get("primary_degradation_pathway", ""),
                    json.dumps(p.get("toxic_metabolites", [])),
                    p.get("half_life_days", ""),
                    p.get("degradation_difficulty", ""),
                    p.get("verification_status", "VERIFIED_PPDB_MATCH"),
                    p.get("import_date", now_iso)
                )
            )
            inserted += 1
        conn.commit()
        return inserted

def save_result_verification(audit_result: Dict[str, Any]) -> int:
    """Persists a scientific claim audit from the Result Verification Laboratory."""
    with connect() as conn:
        now_iso = datetime.now(timezone.utc).isoformat()
        cur = conn.execute(
            '''INSERT INTO result_verifications 
               (claim_hash, claim_text, overall_verdict, confidence_score, dimension_scores_json, 
                dimension_findings_json, recommendation, verified_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)''',
            (
                audit_result.get("claim_hash", ""),
                audit_result.get("claim_text", ""),
                audit_result.get("overall_verdict", "INCONCLUSIVE / INSUFFICIENT EVIDENCE"),
                audit_result.get("confidence_score", 0.0),
                json.dumps(audit_result.get("dimension_scores", {})),
                json.dumps(audit_result.get("findings", [])),
                audit_result.get("recommendation", ""),
                now_iso
            )
        )
        conn.commit()
        return int(cur.lastrowid)

def list_result_verifications(limit: int = 50) -> List[Dict[str, Any]]:
    with connect() as conn:
        rows = conn.execute(
            "SELECT * FROM result_verifications ORDER BY id DESC LIMIT ?",
            (max(1, min(limit, 100)),)
        ).fetchall()
        results = []
        for r in rows:
            d = dict(r)
            d["dimension_scores"] = json.loads(d.pop("dimension_scores_json", "{}"))
            d["findings"] = json.loads(d.pop("dimension_findings_json", "[]"))
            results.append(d)
        return results

# --- Conversational AI Message Persistence ---
def save_chat_message(conversation_id: str, sender: str, message: str, metadata: Optional[Dict[str, Any]] = None) -> int:
    now_iso = datetime.now(timezone.utc).isoformat()
    with connect() as conn:
        cur = conn.execute(
            """INSERT INTO chat_messages (conversation_id, sender, message, metadata_json, created_at)
               VALUES (?, ?, ?, ?, ?)""",
            (conversation_id, sender, message, json.dumps(metadata or {}), now_iso)
        )
        conn.commit()
        return int(cur.lastrowid)

def list_chat_messages(conversation_id: str, limit: int = 50) -> List[Dict[str, Any]]:
    with connect() as conn:
        rows = conn.execute(
            "SELECT * FROM chat_messages WHERE conversation_id = ? ORDER BY id ASC LIMIT ?",
            (conversation_id, max(1, min(limit, 200)))
        ).fetchall()
        results = []
        for r in rows:
            d = dict(r)
            d["metadata"] = json.loads(d.pop("metadata_json", "{}"))
            results.append(d)
        return results

def clear_chat_messages(conversation_id: str) -> int:
    with connect() as conn:
        cur = conn.execute("DELETE FROM chat_messages WHERE conversation_id = ?", (conversation_id,))
        conn.commit()
        return cur.rowcount

# --- EAIE Autonomous Reasoning Engine Database API ---

def create_eaie_conversation(
    conv_id: str,
    title: str = "New Scientific Consultation",
    model: str = "eslm-1.5b",
    research_mode: str = "autonomous_research"
) -> Dict[str, Any]:
    now_iso = datetime.now(timezone.utc).isoformat()
    with connect() as conn:
        conn.execute(
            """INSERT INTO eaie_conversations (id, title, model, research_mode, pinned, archived, created_at, updated_at)
               VALUES (?, ?, ?, ?, 0, 0, ?, ?)""",
            (conv_id, title, model, research_mode, now_iso, now_iso)
        )
        conn.commit()
    return {
        "id": conv_id,
        "title": title,
        "model": model,
        "research_mode": research_mode,
        "pinned": 0,
        "archived": 0,
        "created_at": now_iso,
        "updated_at": now_iso
    }

def get_eaie_conversation(conv_id: str) -> Optional[Dict[str, Any]]:
    with connect() as conn:
        row = conn.execute("SELECT * FROM eaie_conversations WHERE id = ?", (conv_id,)).fetchone()
        return dict(row) if row else None

def list_eaie_conversations(search: Optional[str] = None, include_archived: bool = False, limit: int = 50) -> List[Dict[str, Any]]:
    with connect() as conn:
        query = "SELECT * FROM eaie_conversations WHERE 1=1"
        params: List[Any] = []
        if not include_archived:
            query += " AND archived = 0"
        if search:
            query += " AND (title LIKE ? OR id LIKE ?)"
            params.extend([f"%{search}%", f"%{search}%"])
        query += " ORDER BY pinned DESC, updated_at DESC LIMIT ?"
        params.append(max(1, min(limit, 200)))
        rows = conn.execute(query, params).fetchall()
        return [dict(r) for r in rows]

def update_eaie_conversation(
    conv_id: str,
    title: Optional[str] = None,
    pinned: Optional[int] = None,
    archived: Optional[int] = None,
    model: Optional[str] = None,
    research_mode: Optional[str] = None
) -> Optional[Dict[str, Any]]:
    now_iso = datetime.now(timezone.utc).isoformat()
    with connect() as conn:
        updates = ["updated_at = ?"]
        params: List[Any] = [now_iso]
        if title is not None:
            updates.append("title = ?")
            params.append(title.strip())
        if pinned is not None:
            updates.append("pinned = ?")
            params.append(1 if pinned else 0)
        if archived is not None:
            updates.append("archived = ?")
            params.append(1 if archived else 0)
        if model is not None:
            updates.append("model = ?")
            params.append(model)
        if research_mode is not None:
            updates.append("research_mode = ?")
            params.append(research_mode)
        params.append(conv_id)
        conn.execute(f"UPDATE eaie_conversations SET {', '.join(updates)} WHERE id = ?", params)
        conn.commit()
    return get_eaie_conversation(conv_id)

def delete_eaie_conversation(conv_id: str) -> bool:
    with connect() as conn:
        cur = conn.execute("DELETE FROM eaie_conversations WHERE id = ?", (conv_id,))
        conn.execute("DELETE FROM eaie_messages WHERE conversation_id = ?", (conv_id,))
        conn.execute("DELETE FROM eaie_tool_executions WHERE conversation_id = ?", (conv_id,))
        conn.execute("DELETE FROM eaie_agent_tasks WHERE conversation_id = ?", (conv_id,))
        conn.commit()
        return cur.rowcount > 0

def save_eaie_message(
    msg_id: str,
    conversation_id: str,
    role: str,
    content: str,
    metadata: Optional[Dict[str, Any]] = None
) -> Dict[str, Any]:
    now_iso = datetime.now(timezone.utc).isoformat()
    # Ensure conversation exists
    with connect() as conn:
        existing = conn.execute("SELECT id FROM eaie_conversations WHERE id = ?", (conversation_id,)).fetchone()
        if not existing:
            first_title = content[:36] + ("..." if len(content) > 36 else "") if role == "user" else "Scientific Consultation"
            conn.execute(
                """INSERT INTO eaie_conversations (id, title, model, research_mode, pinned, archived, created_at, updated_at)
                   VALUES (?, ?, 'eslm-1.5b', 'autonomous_research', 0, 0, ?, ?)""",
                (conversation_id, first_title, now_iso, now_iso)
            )
        else:
            conn.execute("UPDATE eaie_conversations SET updated_at = ? WHERE id = ?", (now_iso, conversation_id))

        conn.execute(
            """INSERT INTO eaie_messages (id, conversation_id, role, content, metadata_json, created_at)
               VALUES (?, ?, ?, ?, ?, ?)""",
            (msg_id, conversation_id, role, content, json.dumps(metadata or {}), now_iso)
        )
        conn.commit()
    return {
        "id": msg_id,
        "conversation_id": conversation_id,
        "role": role,
        "content": content,
        "metadata": metadata or {},
        "created_at": now_iso
    }

def list_eaie_messages(conversation_id: str, limit: int = 100) -> List[Dict[str, Any]]:
    with connect() as conn:
        rows = conn.execute(
            "SELECT * FROM eaie_messages WHERE conversation_id = ? ORDER BY created_at ASC LIMIT ?",
            (conversation_id, max(1, min(limit, 500)))
        ).fetchall()
        results = []
        for r in rows:
            d = dict(r)
            d["metadata"] = json.loads(d.pop("metadata_json", "{}"))
            results.append(d)
        return results

def save_eaie_tool_execution(
    exec_id: str,
    conversation_id: str,
    message_id: str,
    tool_name: str,
    input_data: Dict[str, Any],
    output_data: Dict[str, Any],
    status: str = "success",
    duration_ms: int = 0
) -> Dict[str, Any]:
    now_iso = datetime.now(timezone.utc).isoformat()
    with connect() as conn:
        conn.execute(
            """INSERT INTO eaie_tool_executions (id, conversation_id, message_id, tool_name, input_json, output_json, status, duration_ms, created_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (exec_id, conversation_id, message_id, tool_name, json.dumps(input_data), json.dumps(output_data), status, duration_ms, now_iso)
        )
        conn.commit()
    return {
        "id": exec_id,
        "conversation_id": conversation_id,
        "message_id": message_id,
        "tool_name": tool_name,
        "status": status,
        "duration_ms": duration_ms,
        "created_at": now_iso
    }

def list_eaie_tool_executions(conversation_id: str, message_id: Optional[str] = None) -> List[Dict[str, Any]]:
    with connect() as conn:
        if message_id:
            rows = conn.execute(
                "SELECT * FROM eaie_tool_executions WHERE conversation_id = ? AND message_id = ? ORDER BY created_at ASC",
                (conversation_id, message_id)
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM eaie_tool_executions WHERE conversation_id = ? ORDER BY created_at ASC",
                (conversation_id,)
            ).fetchall()
        results = []
        for r in rows:
            d = dict(r)
            d["input"] = json.loads(d.pop("input_json", "{}"))
            d["output"] = json.loads(d.pop("output_json", "{}"))
            results.append(d)
        return results

def save_eaie_agent_task(
    task_id: str,
    conversation_id: str,
    message_id: str,
    goal: str,
    plan: List[Dict[str, Any]],
    status: str = "planning"
) -> Dict[str, Any]:
    now_iso = datetime.now(timezone.utc).isoformat()
    with connect() as conn:
        conn.execute(
            """INSERT OR REPLACE INTO eaie_agent_tasks (id, conversation_id, message_id, goal, plan_json, status, created_at, updated_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            (task_id, conversation_id, message_id, goal, json.dumps(plan), status, now_iso, now_iso)
        )
        conn.commit()
    return {
        "id": task_id,
        "conversation_id": conversation_id,
        "message_id": message_id,
        "goal": goal,
        "plan": plan,
        "status": status,
        "created_at": now_iso,
        "updated_at": now_iso
    }

def get_eaie_agent_task(task_id: str) -> Optional[Dict[str, Any]]:
    with connect() as conn:
        row = conn.execute("SELECT * FROM eaie_agent_tasks WHERE id = ?", (task_id,)).fetchone()
        if not row:
            return None
        d = dict(row)
        d["plan"] = json.loads(d.pop("plan_json", "[]"))
        return d

def set_eaie_user_preference(key: str, value: Any) -> None:
    now_iso = datetime.now(timezone.utc).isoformat()
    with connect() as conn:
        conn.execute(
            """INSERT OR REPLACE INTO eaie_user_preferences (preference_key, preference_value, updated_at)
               VALUES (?, ?, ?)""",
            (key, json.dumps(value), now_iso)
        )
        conn.commit()

def get_eaie_user_preference(key: str, default: Any = None) -> Any:
    with connect() as conn:
        row = conn.execute("SELECT preference_value FROM eaie_user_preferences WHERE preference_key = ?", (key,)).fetchone()
        if not row:
            return default
        try:
            return json.loads(row["preference_value"])
        except Exception:
            return row["preference_value"]

def list_eaie_user_preferences() -> Dict[str, Any]:
    with connect() as conn:
        rows = conn.execute("SELECT preference_key, preference_value FROM eaie_user_preferences").fetchall()
        prefs = {}
        for r in rows:
            try:
                prefs[r["preference_key"]] = json.loads(r["preference_value"])
            except Exception:
                prefs[r["preference_key"]] = r["preference_value"]
        return prefs

def save_eaie_scientific_memory(
    mem_id: str,
    category: str,
    subject_key: str,
    content: Dict[str, Any],
    source: str = "literature_and_tools",
    confidence_score: float = 1.0
) -> Dict[str, Any]:
    now_iso = datetime.now(timezone.utc).isoformat()
    with connect() as conn:
        conn.execute(
            """INSERT OR REPLACE INTO eaie_scientific_memories (id, category, subject_key, content_json, source, confidence_score, created_at)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (mem_id, category, subject_key.lower().strip(), json.dumps(content), source, confidence_score, now_iso)
        )
        conn.commit()
    return {
        "id": mem_id,
        "category": category,
        "subject_key": subject_key,
        "source": source,
        "confidence_score": confidence_score,
        "created_at": now_iso
    }

def search_eaie_scientific_memories(query: str, limit: int = 10) -> List[Dict[str, Any]]:
    with connect() as conn:
        q = f"%{query.lower().strip()}%"
        rows = conn.execute(
            """SELECT * FROM eaie_scientific_memories 
               WHERE subject_key LIKE ? OR category LIKE ? OR content_json LIKE ?
               ORDER BY confidence_score DESC, created_at DESC LIMIT ?""",
            (q, q, q, max(1, min(limit, 50)))
        ).fetchall()
        results = []
        for r in rows:
            d = dict(r)
            d["content"] = json.loads(d.pop("content_json", "{}"))
            results.append(d)
        return results

# --- ES-SVE Scientific Provenance & Audit Trail Storage ---

def save_sve_audit_record(audit_data: Dict[str, Any]) -> str:
    """Persists a complete scientific verification record with Quality Gate breakdowns and provenance."""
    import uuid
    claim_id = audit_data.get("claim_id") or f"sve-{uuid.uuid4().hex[:12]}"
    now_iso = datetime.now(timezone.utc).isoformat()
    with connect() as conn:
        conn.execute(
            """INSERT OR REPLACE INTO sve_scientific_provenance_audit (
                claim_id, claim_text, compound_name, enzyme_name, ec_number,
                evidence_tier, overall_status, quality_gates_json, source_records_json,
                computational_tool, software_version, calculation_parameters_json,
                original_claim_json, corrections_applied_json, reviewer_status, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                claim_id,
                audit_data.get("claim_text", "Scientific claim audit"),
                audit_data.get("compound_name", "Unknown"),
                audit_data.get("enzyme_name"),
                audit_data.get("ec_number"),
                audit_data.get("evidence_tier", "UNVERIFIED"),
                audit_data.get("overall_status", "PENDING"),
                json.dumps(audit_data.get("quality_gates", {})),
                json.dumps(audit_data.get("source_records", [])),
                audit_data.get("computational_tool", "ES-SVE v5.0"),
                audit_data.get("software_version", "5.0.0"),
                json.dumps(audit_data.get("calculation_parameters", {})),
                json.dumps(audit_data.get("original_claim", {})),
                json.dumps(audit_data.get("corrections_applied", [])),
                audit_data.get("reviewer_status", "automated_audit"),
                now_iso
            )
        )
        conn.commit()
    return claim_id

def get_sve_audit_record(claim_id: str) -> Optional[Dict[str, Any]]:
    with connect() as conn:
        row = conn.execute("SELECT * FROM sve_scientific_provenance_audit WHERE claim_id = ?", (claim_id,)).fetchone()
        if not row:
            return None
        d = dict(row)
        d["quality_gates"] = json.loads(d.pop("quality_gates_json", "{}"))
        d["source_records"] = json.loads(d.pop("source_records_json", "[]"))
        d["calculation_parameters"] = json.loads(d.pop("calculation_parameters_json", "{}"))
        d["original_claim"] = json.loads(d.pop("original_claim_json", "{}"))
        d["corrections_applied"] = json.loads(d.pop("corrections_applied_json", "[]"))
        return d

def list_sve_audit_records(
    compound_name: Optional[str] = None,
    evidence_tier: Optional[str] = None,
    limit: int = 50
) -> List[Dict[str, Any]]:
    with connect() as conn:
        query = "SELECT * FROM sve_scientific_provenance_audit WHERE 1=1"
        params: List[Any] = []
        if compound_name:
            query += " AND compound_name LIKE ?"
            params.append(f"%{compound_name.strip()}%")
        if evidence_tier:
            query += " AND evidence_tier = ?"
            params.append(evidence_tier.strip())
        query += " ORDER BY created_at DESC LIMIT ?"
        params.append(max(1, min(limit, 200)))

        rows = conn.execute(query, params).fetchall()
        results = []
        for r in rows:
            d = dict(r)
            d["quality_gates"] = json.loads(d.pop("quality_gates_json", "{}"))
            d["source_records"] = json.loads(d.pop("source_records_json", "[]"))
            d["calculation_parameters"] = json.loads(d.pop("calculation_parameters_json", "{}"))
            d["original_claim"] = json.loads(d.pop("original_claim_json", "{}"))
            d["corrections_applied"] = json.loads(d.pop("corrections_applied_json", "[]"))
            results.append(d)
        return results


# --- Part 7: Evidence-Driven Natural Enzyme Discovery, Rate Improvement & 9-Stage De Novo Provenance ---

def ensure_discovery_denovo_schema() -> None:
    with connect() as conn:
        _init_discovery_and_denovo_tables(conn)


def save_discovery_session(
    session_id: str,
    compound_query: str,
    chemical_verification: Dict[str, Any],
    search_audit: Dict[str, Any],
    decision: Dict[str, Any],
    candidates: List[Dict[str, Any]],
    rejected_candidates: Optional[List[Dict[str, Any]]] = None,
    rate_improvement: Optional[Dict[str, Any]] = None,
    run_id: Optional[int] = None,
) -> str:
    now_iso = datetime.now(timezone.utc).isoformat()
    resolved_name = chemical_verification.get("resolved_name", compound_query)
    with connect() as conn:
        _init_discovery_and_denovo_tables(conn)
        conn.execute(
            """INSERT OR REPLACE INTO discovery_sessions (
                session_id, run_id, compound_query, resolved_name,
                chemical_verification_json, search_audit_json,
                decision_case, decision_banner, auto_open_denovo,
                natural_enzyme_available, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                session_id,
                run_id,
                compound_query,
                resolved_name,
                json.dumps(chemical_verification),
                json.dumps(search_audit),
                decision.get("decision_case", "UNKNOWN"),
                decision.get("banner_message", ""),
                1 if decision.get("auto_open_denovo") else 0,
                1 if decision.get("natural_enzyme_available") else 0,
                now_iso,
            ),
        )
        conn.execute("DELETE FROM discovery_candidates WHERE session_id = ?", (session_id,))
        for cand, is_rej in [(c, 0) for c in candidates] + [(c, 1) for c in (rejected_candidates or [])]:
            conn.execute(
                """INSERT INTO discovery_candidates (
                    session_id, candidate_id, enzyme_name, ec_number, uniprot_accession,
                    classification_6, evidence_tier_7, provenance_label,
                    is_rejected, card_json, kinetics_json, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    session_id,
                    cand.get("candidate_id", "cand"),
                    cand.get("enzyme_name", "Unknown"),
                    cand.get("ec_number"),
                    cand.get("uniprot_accession"),
                    cand.get("classification_6", "UNVERIFIED"),
                    cand.get("evidence_tier_7", "Tier 7"),
                    cand.get("provenance_label", "UNKNOWN"),
                    is_rej,
                    json.dumps(cand),
                    json.dumps(cand.get("published_kinetic_measurements", {})),
                    now_iso,
                ),
            )
        if rate_improvement:
            conn.execute(
                """INSERT INTO rate_improvement_analyses (
                    session_id, enzyme_name, target_compound, analysis_json, created_at
                ) VALUES (?, ?, ?, ?, ?)""",
                (
                    session_id,
                    rate_improvement.get("enzyme_name"),
                    rate_improvement.get("target_compound", resolved_name),
                    json.dumps(rate_improvement),
                    now_iso,
                ),
            )
        conn.commit()
    return session_id


def get_discovery_session(session_id: str) -> Optional[Dict[str, Any]]:
    with connect() as conn:
        _init_discovery_and_denovo_tables(conn)
        row = conn.execute("SELECT * FROM discovery_sessions WHERE session_id = ?", (session_id,)).fetchone()
        if not row:
            return None
        d = dict(row)
        d["chemical_verification"] = json.loads(d.pop("chemical_verification_json", "{}"))
        d["search_audit"] = json.loads(d.pop("search_audit_json", "{}"))
        d["auto_open_denovo"] = bool(d.get("auto_open_denovo"))
        d["natural_enzyme_available"] = bool(d.get("natural_enzyme_available"))

        cand_rows = conn.execute("SELECT * FROM discovery_candidates WHERE session_id = ? ORDER BY id ASC", (session_id,)).fetchall()
        d["candidates"] = [json.loads(c["card_json"]) for c in cand_rows if not c["is_rejected"]]
        d["rejected_candidates"] = [json.loads(c["card_json"]) for c in cand_rows if c["is_rejected"]]

        rate_row = conn.execute("SELECT analysis_json FROM rate_improvement_analyses WHERE session_id = ? ORDER BY id DESC LIMIT 1", (session_id,)).fetchone()
        d["rate_improvement_analysis"] = json.loads(rate_row["analysis_json"]) if rate_row else None

        dnv_row = conn.execute("SELECT * FROM denovo_workflow_sessions WHERE session_id = ? ORDER BY created_at DESC LIMIT 1", (session_id,)).fetchone()
        if dnv_row:
            dnv = dict(dnv_row)
            dnv["installed_tools"] = json.loads(dnv.pop("installed_tools_json", "{}"))
            dnv["stages"] = json.loads(dnv.pop("stages_json", "{}"))
            dnv["candidates"] = json.loads(dnv.pop("candidates_json", "[]"))
            d["denovo_workflow"] = dnv
        else:
            d["denovo_workflow"] = None
        return d


def list_discovery_sessions(limit: int = 30) -> List[Dict[str, Any]]:
    with connect() as conn:
        _init_discovery_and_denovo_tables(conn)
        rows = conn.execute(
            "SELECT session_id, run_id, compound_query, resolved_name, decision_case, auto_open_denovo, natural_enzyme_available, created_at "
            "FROM discovery_sessions ORDER BY created_at DESC LIMIT ?",
            (max(1, min(limit, 100)),),
        ).fetchall()
        return [dict(r) for r in rows]


def save_denovo_workflow_session(
    design_run_id: str,
    workflow_result: Dict[str, Any],
    session_id: Optional[str] = None,
) -> str:
    now_iso = datetime.now(timezone.utc).isoformat()
    lead = workflow_result.get("lead_candidate") or {}
    with connect() as conn:
        _init_discovery_and_denovo_tables(conn)
        conn.execute(
            """INSERT OR REPLACE INTO denovo_workflow_sessions (
                design_run_id, session_id, compound_name, trigger_case,
                candidate_label, provenance_label, lead_sequence_sha256,
                installed_tools_json, stages_json, candidates_json,
                validation_status, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                design_run_id,
                session_id,
                workflow_result.get("compound_name", "Unknown"),
                workflow_result.get("trigger_case", "MANUAL"),
                workflow_result.get("candidate_label", "COMPUTATIONAL_DE_NOVO_CANDIDATE"),
                workflow_result.get("provenance_label", "COMPUTATIONAL PREDICTION"),
                lead.get("sequence_sha256"),
                json.dumps(workflow_result.get("installed_tools", {})),
                json.dumps(workflow_result.get("stages", {})),
                json.dumps(workflow_result.get("candidates", [])),
                "EXPERIMENTALLY_UNVALIDATED_COMPUTATIONAL_CANDIDATE",
                now_iso,
            ),
        )
        conn.commit()
    return design_run_id

