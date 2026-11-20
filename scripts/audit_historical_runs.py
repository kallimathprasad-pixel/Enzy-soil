#!/usr/bin/env python3
"""
EnzySoil AI — Historical Research Run Scientific Integrity Auditor
Audits all historical runs in data/enzysoil.db against the zero-fabrication and scientific-validity standards.
Inserts audit logs into `historical_revalidation_audits` without deleting historical data.
"""

import sys
import os
import json
import sqlite3
from datetime import datetime, timezone

DB_PATH = os.path.join(os.path.dirname(os.path.dirname(__file__)), "data", "enzysoil.db")

FAKE_PMIDS = {"31048123", "29845112", "36184920", "34912805"}
FAKE_FORMULAS = {"Differentiated Xenobiotic", "Inferred", "Inferred Xenobiotic"}

def audit_all_runs():
    if not os.path.exists(DB_PATH):
        print(f"Error: Database not found at {DB_PATH}")
        sys.exit(1)

    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    # 1. Create audit table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS historical_revalidation_audits (
        audit_id INTEGER PRIMARY KEY AUTOINCREMENT,
        run_id INTEGER,
        audit_date TEXT NOT NULL,
        original_pesticide TEXT,
        audit_status TEXT NOT NULL,
        detected_violations_json TEXT,
        remediation_notes TEXT,
        FOREIGN KEY(run_id) REFERENCES research_runs(id)
    )
    """)
    conn.commit()

    # Clear previous audit runs in this session if needed, or check existing
    cursor.execute("DELETE FROM historical_revalidation_audits")
    conn.commit()

    # 2. Query all runs
    cursor.execute("SELECT id, pesticide, result_json FROM research_runs ORDER BY id ASC")
    runs = cursor.fetchall()
    print(f"Auditing {len(runs)} historical research runs...")

    flagged_count = 0
    passed_count = 0
    specific_audits = {}

    for run_id, pesticide, result_json_str in runs:
        violations = []
        try:
            res = json.loads(result_json_str) if result_json_str else {}
        except Exception as e:
            violations.append(f"MALFORMED_JSON: Could not parse result_json: {e}")
            res = {}

        p_lower = (pesticide or "").lower()

        # Check 1: Fake PMIDs in citations or literature
        res_str = result_json_str or ""
        for fake_pmid in FAKE_PMIDS:
            if fake_pmid in res_str:
                violations.append(f"FABRICATED_CITATION: Contains blacklisted fabricated PMID {fake_pmid}")

        # Check 2: Fake formulas or SMILES
        for fake_form in FAKE_FORMULAS:
            if fake_form in res_str:
                violations.append(f"FABRICATED_STRUCTURE: Contains placeholder formula/identity '{fake_form}'")

        # Check 3: Dicamba misclassification / wrong enzyme
        if "dicamba" in p_lower:
            chem_cls = str(res.get("chemical_class", "")).lower()
            if "chlorophenoxy" in chem_cls or "phenoxy" in chem_cls:
                violations.append("CHEMICAL_MISCLASSIFICATION: Dicamba classified as chlorophenoxy instead of benzoic acid")
            if "tfda" in res_str.lower() and "dmo" not in res_str.lower():
                violations.append("INCORRECT_ENZYME_MECHANISM: TfdA (EC 1.14.11.-) assigned to Dicamba instead of DMO (EC 1.14.13.-)")

        # Check 4: Acyclic ring fission (e.g. Dichlorvos or Glyphosate)
        if ("dichlorvos" in p_lower or "ddvp" in p_lower or "glyphosate" in p_lower) and "ring fission" in res_str.lower():
            violations.append(f"IMPOSSIBLE_PATHWAY_TOPOLOGY: Acyclic compound '{pesticide}' assigned aromatic ring fission")

        # Check 5: Docking score copied directly from predicted_ddg_kcal_mol
        candidates = res.get("candidate_variants") or res.get("engineering_proposals") or []
        for c in candidates:
            if isinstance(c, dict):
                dock = c.get("docking_score")
                ddg = c.get("predicted_ddg_kcal_mol")
                if dock is not None and dock == ddg and dock not in [0, None]:
                    violations.append(f"DOCKING_PROVENANCE_VIOLATION: Docking score {dock} copied directly from predicted_ddg_kcal_mol without execution")
                    break

        # Check 6: Uncalibrated 100/100 soil feasibility
        soil_indices = res.get("soil_indices") or res.get("soil_feasibility") or {}
        if isinstance(soil_indices, dict):
            score = soil_indices.get("overall_score") or soil_indices.get("composite_score")
            if score == 100:
                violations.append("UNCALIBRATED_SOIL_INDEX: Feasibility score reported as 100/100 without empirical calibration")

        # Check 7: Arbitrary synthetic enzyme name (e.g. Syn-DICA-Hydrolase for Dicamba)
        if "dicamba" in p_lower and "syn-dica-hydrolase" in res_str.lower():
            violations.append("MISNAMED_DE_NOVO_ENZYME: Dicamba demethylase misnamed as Hydrolase ('Syn-DICA-Hydrolase')")

        # Determine status
        if violations:
            status = "REJECTED_UNSUPPORTED_CLAIMS"
            notes = f"Flagged {len(violations)} scientific integrity violations. Retained for historical audit provenance; excluded from verified knowledge base."
            flagged_count += 1
        else:
            status = "VALIDATED_HISTORICAL_RECORD"
            notes = "Historical record passed baseline integrity cross-validation."
            passed_count += 1

        cursor.execute("""
        INSERT INTO historical_revalidation_audits (
            run_id, audit_date, original_pesticide, audit_status, detected_violations_json, remediation_notes
        ) VALUES (?, ?, ?, ?, ?, ?)
        """, (
            run_id,
            datetime.now(timezone.utc).isoformat(),
            pesticide,
            status,
            json.dumps(violations),
            notes
        ))

        if run_id in (87, 489) or "dicamba" in p_lower:
            specific_audits[run_id] = {
                "run_id": run_id,
                "pesticide": pesticide,
                "status": status,
                "violations": violations
            }

    conn.commit()
    conn.close()

    print("\n=== AUDIT COMPLETE ===")
    print(f"Total runs audited: {len(runs)}")
    print(f"Flagged with REJECTED_UNSUPPORTED_CLAIMS: {flagged_count}")
    print(f"Validated as VALIDATED_HISTORICAL_RECORD: {passed_count}")

    print("\n=== SPOTLIGHT RUN AUDITS ===")
    for rid, info in specific_audits.items():
        print(f"\nRun #{info['run_id']} ({info['pesticide']}): Status = {info['status']}")
        for v in info['violations']:
            print(f"  - {v}")

if __name__ == "__main__":
    audit_all_runs()
