from __future__ import annotations
import hashlib
import re
from .models import EvidenceRecord

def evidence_fingerprint(record: EvidenceRecord) -> str:
    stable = "|".join([
        (record.source or "").strip().lower(),
        (record.source_id or "").strip().lower(),
        re.sub(r"\s+", " ", record.title or "").strip().lower(),
        re.sub(r"\s+", " ", record.summary or "").strip().lower()
    ])
    return hashlib.sha256(stable.encode("utf-8")).hexdigest()

def deduplicate_evidence(records: list[EvidenceRecord]) -> list[EvidenceRecord]:
    """Deduplicate exact/source-identical observations without deleting conflicts."""
    seen: set[str] = set()
    unique: list[EvidenceRecord] = []
    for record in records:
        key = evidence_fingerprint(record)
        if key not in seen:
            seen.add(key)
            unique.append(record)
    return unique

def evidence_label(record: EvidenceRecord) -> str:
    kind = str(record.evidence_type.value if hasattr(record.evidence_type, "value") else record.evidence_type)
    labels = {
        "experimental": "Experimentally reported",
        "literature": "Literature claim",
        "database_annotation": "Database annotation",
        "computational_prediction": "Computational prediction",
        "ai_generated_hypothesis": "AI-generated hypothesis",
    }
    return labels.get(kind, "Unclassified evidence")
