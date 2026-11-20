from __future__ import annotations
from collections import Counter
import re

PROTEIN_ALPHABET = set("ACDEFGHIKLMNPQRSTVWY")
AMBIGUOUS_AA = set("BJOUXZ")

def validate_protein_sequence(sequence: str) -> dict:
    cleaned = re.sub(r"\s+", "", (sequence or "")).upper()
    if cleaned.startswith(">"):
        return {"valid": False, "error": "Provide a sequence, not FASTA header text. Use parse_fasta for FASTA."}
    if not cleaned:
        return {"valid": False, "error": "Sequence is empty."}
    invalid = sorted(set(cleaned) - PROTEIN_ALPHABET - AMBIGUOUS_AA - {"*"})
    ambiguous = sorted(set(cleaned) & AMBIGUOUS_AA)
    counts = Counter(cleaned)
    n = len(cleaned)
    longest_run = max((len(x) for x in re.findall(r"(.)\1*", cleaned)), default=0)
    warnings = []
    if ambiguous:
        warnings.append(f"Ambiguous/non-standard amino-acid symbols present: {', '.join(ambiguous)}")
    if "*" in cleaned[:-1]:
        warnings.append("Internal stop symbol detected.")
    if n < 30:
        warnings.append("Very short sequence; verify that this is a complete protein.")
    if n > 10000:
        warnings.append("Unusually long sequence; verify input.")
    if longest_run / n > 0.2:
        warnings.append("Long single-residue repeat; possible low-complexity region.")
    return {
        "valid": not invalid and "*" not in cleaned[:-1],
        "length": n,
        "invalid_symbols": invalid,
        "ambiguous_symbols": ambiguous,
        "terminal_stop": cleaned.endswith("*"),
        "residue_counts": dict(counts),
        "longest_single_residue_run": longest_run,
        "warnings": warnings
    }

def parse_fasta(text: str) -> list[dict]:
    records, header, chunks = [], None, []
    for raw in (text or "").splitlines():
        line = raw.strip()
        if not line:
            continue
        if line.startswith(">"):
            if header is not None:
                seq = "".join(chunks)
                records.append({"header": header, "sequence": seq, "qc": validate_protein_sequence(seq)})
            header, chunks = line[1:].strip(), []
        elif header is None:
            raise ValueError("FASTA sequence data appeared before the first '>' header.")
        else:
            chunks.append(line)
    if header is not None:
        seq = "".join(chunks)
        records.append({"header": header, "sequence": seq, "qc": validate_protein_sequence(seq)})
    if not records:
        raise ValueError("No FASTA records found.")
    return records
