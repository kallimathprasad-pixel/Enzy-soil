import hashlib, re
from collections import Counter

AA = set("ACDEFGHIKLMNPQRSTVWYBXZJUO")
DNA = set("ACGTN")
RNA = set("ACGUN")

AA_RESIDUE_WEIGHTS = {
    'A': 71.08, 'R': 156.19, 'N': 114.10, 'D': 115.09, 'C': 103.14,
    'E': 129.12, 'Q': 128.13, 'G': 57.05, 'H': 137.14, 'I': 113.16,
    'L': 113.16, 'K': 128.17, 'M': 131.19, 'F': 147.18, 'P': 97.12,
    'S': 87.08, 'T': 101.11, 'W': 186.21, 'Y': 163.18, 'V': 99.13,
    'U': 150.04, 'O': 237.30, 'B': 114.59, 'Z': 128.62, 'X': 110.0
}

DNA_WEIGHTS = {'A': 313.21, 'T': 304.20, 'C': 289.18, 'G': 329.21, 'N': 308.95}
RNA_WEIGHTS = {'A': 329.21, 'U': 306.17, 'C': 305.18, 'G': 345.21, 'N': 321.44}

def record_fingerprint(source, identifier, title=""):
    raw = f"{source}|{identifier or ''}|{title.strip().lower()}"
    return hashlib.sha256(raw.encode()).hexdigest()

def filter_records(records, query, source):
    terms = {x.lower() for x in re.findall(r"[a-z0-9]+", query) if len(x) > 2}
    seen, kept, rejected = set(), [], []
    for record in records:
        title = str(record.get("title") or record.get("protein") or record.get("accession") or "").strip()
        ident = str(record.get("pmid") or record.get("accession") or record.get("protein_id") or record.get("url") or title)
        if not title and not ident:
            rejected.append({"record": record, "reason": "Missing title and identifier"})
            continue
        fp = record_fingerprint(source, ident, title)
        if fp in seen:
            rejected.append({"record": record, "reason": "Duplicate record"})
            continue
        seen.add(fp)
        searchable = " ".join(str(v) for v in record.values() if isinstance(v, (str, int, float))).lower()
        score = round(sum(1 for term in terms if term in searchable) / max(1, len(terms)), 3)
        kept.append({**record, "quality": {"fingerprint": fp, "relevance_score": score,
            "relevance_label": "text overlap only; not biological evidence", "source": source}})
    kept.sort(key=lambda x: x["quality"]["relevance_score"], reverse=True)
    return {"records": kept, "rejected": rejected, "input_count": len(records),
            "kept_count": len(kept), "rejected_count": len(rejected)}

def calculate_protein_pi(seq: str) -> float:
    """Estimate protein isoelectric point (pI) using Lehninger pKa values."""
    pKa_Nterm = 9.69
    pKa_Cterm = 2.34
    pKa = {
        'C': 8.33, 'D': 3.86, 'E': 4.25, 'H': 6.00,
        'K': 10.53, 'R': 12.48, 'Y': 10.07
    }
    counts = Counter(seq)
    
    def net_charge(pH: float) -> float:
        charge = 1.0 / (1.0 + 10.0 ** (pH - pKa_Nterm)) - 1.0 / (1.0 + 10.0 ** (pKa_Cterm - pH))
        # Positive side chains
        charge += counts['H'] / (1.0 + 10.0 ** (pH - pKa['H']))
        charge += counts['K'] / (1.0 + 10.0 ** (pH - pKa['K']))
        charge += counts['R'] / (1.0 + 10.0 ** (pH - pKa['R']))
        # Negative side chains
        charge -= counts['D'] / (1.0 + 10.0 ** (pKa['D'] - pH))
        charge -= counts['E'] / (1.0 + 10.0 ** (pKa['E'] - pH))
        charge -= counts['C'] / (1.0 + 10.0 ** (pKa['C'] - pH))
        charge -= counts['Y'] / (1.0 + 10.0 ** (pKa['Y'] - pH))
        return charge

    low, high = 0.0, 14.0
    for _ in range(25):
        mid = (low + high) / 2.0
        c = net_charge(mid)
        if c > 0:
            low = mid
        else:
            high = mid
    return round((low + high) / 2.0, 2)

def calculate_net_charge(seq: str, pH: float = 7.0) -> float:
    """Calculate net charge of protein at specified pH."""
    pKa_Nterm = 9.69
    pKa_Cterm = 2.34
    pKa = {
        'C': 8.33, 'D': 3.86, 'E': 4.25, 'H': 6.00,
        'K': 10.53, 'R': 12.48, 'Y': 10.07
    }
    counts = Counter(seq)
    charge = 1.0 / (1.0 + 10.0 ** (pH - pKa_Nterm)) - 1.0 / (1.0 + 10.0 ** (pKa_Cterm - pH))
    charge += counts['H'] / (1.0 + 10.0 ** (pH - pKa['H']))
    charge += counts['K'] / (1.0 + 10.0 ** (pH - pKa['K']))
    charge += counts['R'] / (1.0 + 10.0 ** (pH - pKa['R']))
    charge -= counts['D'] / (1.0 + 10.0 ** (pKa['D'] - pH))
    charge -= counts['E'] / (1.0 + 10.0 ** (pKa['E'] - pH))
    charge -= counts['C'] / (1.0 + 10.0 ** (pKa['C'] - pH))
    charge -= counts['Y'] / (1.0 + 10.0 ** (pKa['Y'] - pH))
    return round(charge, 2)

def validate_sequence(sequence, molecule_type="protein", min_length=10, max_length=100000,
                      max_ambiguous_fraction=0.05, target_ph=7.0):
    raw_lines = (sequence or "").splitlines()
    header = ""
    seq_lines = []
    for line in raw_lines:
        line_str = line.strip()
        if line_str.startswith(">"):
            if not header:
                header = line_str[1:].strip()
        else:
            seq_lines.append(line_str)
    
    joined = "".join(seq_lines)
    # Check for invalid raw characters before stripping
    raw_cleaned = re.sub(r"\s+", "", joined)
    
    alphabet = {"protein": AA, "dna": DNA, "rna": RNA}.get(molecule_type)
    if alphabet is None:
        return {"valid": False, "reason": "Unsupported molecule type"}
    
    # Strip whitespace & numbers for analysis
    seq = re.sub(r"\s|[0-9]", "", joined).upper()
    if not seq:
        return {"valid": False, "reason": "Empty sequence", "length": 0}
        
    invalid = sorted(set(seq) - alphabet)
    if invalid:
        return {"valid": False, "reason": "Invalid symbols: " + "".join(invalid), "length": len(seq)}
    if len(seq) < min_length:
        return {"valid": False, "reason": f"Too short; minimum is {min_length}", "length": len(seq)}
    if len(seq) > max_length:
        return {"valid": False, "reason": f"Too long; maximum is {max_length}", "length": len(seq)}
        
    ambiguous = set("BXZJUON") if molecule_type == "protein" else {"N"}
    fraction = sum(c in ambiguous for c in seq) / len(seq)
    if fraction > max_ambiguous_fraction:
        return {"valid": False, "reason": f"Ambiguous fraction {fraction:.1%} exceeds limit",
                "length": len(seq), "ambiguous_fraction": round(fraction, 4)}
                
    counts = Counter(seq)
    comp_pct = {k: round(v / len(seq) * 100, 2) for k, v in sorted(counts.items())}
    
    result = {
        "valid": True,
        "reason": "Passed basic format QC only; enzymatic function is not validated.",
        "length": len(seq),
        "ambiguous_fraction": round(fraction, 4),
        "unique_symbols": len(set(seq)),
        "composition": dict(counts),
        "composition_percentages": comp_pct,
        "molecule_type": molecule_type,
        "header": header,
        "formatted_sequence": "\n".join(seq[i:i+60] for i in range(0, len(seq), 60))
    }
    
    if molecule_type == "protein":
        # Estimate molecular weight
        mw = sum(AA_RESIDUE_WEIGHTS.get(aa, 110.0) for aa in seq) + 18.015
        pI = calculate_protein_pi(seq)
        charge_ph7 = calculate_net_charge(seq, 7.0)
        charge_target = calculate_net_charge(seq, float(target_ph or 7.0))
        hydrophobic_residues = set("AVILMFWP")
        hydrophobic_count = sum(counts[aa] for aa in hydrophobic_residues)
        hydrophobic_pct = round(hydrophobic_count / len(seq) * 100, 1)
        
        aromatic_residues = set("FYW")
        aromatic_count = sum(counts[aa] for aa in aromatic_residues)
        
        pos_residues = set("KRH")
        neg_residues = set("DE")
        pos_count = sum(counts[aa] for aa in pos_residues)
        neg_count = sum(counts[aa] for aa in neg_residues)
        
        result.update({
            "molecular_weight_da": round(mw, 2),
            "molecular_weight_kda": round(mw / 1000.0, 2),
            "isoelectric_point": pI,
            "net_charge_ph7": charge_ph7,
            "net_charge_target_ph": charge_target,
            "hydrophobic_percentage": hydrophobic_pct,
            "aromatic_count": aromatic_count,
            "basic_residues_count": pos_count,
            "acidic_residues_count": neg_count
        })
    elif molecule_type in ("dna", "rna"):
        gc = counts.get('G', 0) + counts.get('C', 0)
        gc_pct = round(gc / len(seq) * 100, 2)
        weights = DNA_WEIGHTS if molecule_type == "dna" else RNA_WEIGHTS
        mw = sum(weights.get(nt, 310.0) for nt in seq)
        result.update({
            "gc_content_percent": gc_pct,
            "at_or_au_content_percent": round(100 - gc_pct, 2),
            "molecular_weight_da": round(mw, 2),
            "molecular_weight_kda": round(mw / 1000.0, 2)
        })
        
    return result
