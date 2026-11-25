"""
EnzySoil AI — Universal Sequence & DNA Construct Validator (Phase 5)

Validates protein and DNA sequences for expression constructs:
 - Reading frame integrity
 - Start/stop codons
 - Translation consistency
 - GC content
 - Premature stop detection
 - Restriction site scanning
 - Codon Adaptation Index (CAI)
"""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Genetic code (standard)
# ---------------------------------------------------------------------------

GENETIC_CODE: Dict[str, str] = {
    'TTT': 'F', 'TTC': 'F', 'TTA': 'L', 'TTG': 'L',
    'CTT': 'L', 'CTC': 'L', 'CTA': 'L', 'CTG': 'L',
    'ATT': 'I', 'ATC': 'I', 'ATA': 'I', 'ATG': 'M',
    'GTT': 'V', 'GTC': 'V', 'GTA': 'V', 'GTG': 'V',
    'TCT': 'S', 'TCC': 'S', 'TCA': 'S', 'TCG': 'S',
    'CCT': 'P', 'CCC': 'P', 'CCA': 'P', 'CCG': 'P',
    'ACT': 'T', 'ACC': 'T', 'ACA': 'T', 'ACG': 'T',
    'GCT': 'A', 'GCC': 'A', 'GCA': 'A', 'GCG': 'A',
    'TAT': 'Y', 'TAC': 'Y', 'TAA': '*', 'TAG': '*',
    'CAT': 'H', 'CAC': 'H', 'CAA': 'Q', 'CAG': 'Q',
    'CAT': 'H', 'CAC': 'H',
    'AAT': 'N', 'AAC': 'N', 'AAA': 'K', 'AAG': 'K',
    'GAT': 'D', 'GAC': 'D', 'GAA': 'E', 'GAG': 'E',
    'TGT': 'C', 'TGC': 'C', 'TGA': '*', 'TGG': 'W',
    'CGT': 'R', 'CGC': 'R', 'CGA': 'R', 'CGG': 'R',
    'AGT': 'S', 'AGC': 'S', 'AGA': 'R', 'AGG': 'R',
    'GGT': 'G', 'GGC': 'G', 'GGA': 'G', 'GGG': 'G',
}

STOP_CODONS = {'TAA', 'TAG', 'TGA'}

# Common restriction sites (name → recognition sequence)
RESTRICTION_SITES: Dict[str, str] = {
    'EcoRI':   'GAATTC',
    'BamHI':   'GGATCC',
    'HindIII': 'AAGCTT',
    'NcoI':    'CCATGG',
    'NdeI':    'CATATG',
    'XhoI':    'CTCGAG',
}

# 3-letter to 1-letter amino acid mapping
AA_3_TO_1: Dict[str, str] = {
    'ALA': 'A', 'ARG': 'R', 'ASN': 'N', 'ASP': 'D', 'CYS': 'C',
    'GLU': 'E', 'GLN': 'Q', 'GLY': 'G', 'HIS': 'H', 'ILE': 'I',
    'LEU': 'L', 'LYS': 'K', 'MET': 'M', 'PHE': 'F', 'PRO': 'P',
    'SER': 'S', 'THR': 'T', 'TRP': 'W', 'TYR': 'Y', 'VAL': 'V',
    'SEC': 'U', 'PYL': 'O'
}

# Calibrated host GC content ranges (%)
HOST_GC_BOUNDS: Dict[str, Tuple[float, float]] = {
    "Pseudomonas putida": (58.0, 66.0),
    "Cupriavidus necator": (62.0, 69.0),
    "Escherichia coli": (48.0, 54.0),
    "Bacillus subtilis": (40.0, 46.0),
    "Rhodococcus erythropolis": (62.0, 70.0),
}

# BioBrick cloning prefix and suffix
BIOBRICK_PREFIX = "GAATTCGCGGCCGCTTCTAGAG"
BIOBRICK_SUFFIX = "TACTAGTAGCGGCCGCTGCAG"

# Codon tables — mirrors CODON_TABLES in enzyme_designer.py
CODON_TABLES: Dict[str, Dict[str, str]] = {
    "Pseudomonas putida": {
        'A': 'GCC', 'R': 'CGC', 'N': 'AAC', 'D': 'GAC', 'C': 'TGC',
        'E': 'GAG', 'Q': 'CAG', 'G': 'GGC', 'H': 'CAC', 'I': 'ATC',
        'L': 'CTG', 'K': 'AAG', 'M': 'ATG', 'F': 'TTC', 'P': 'CCG',
        'S': 'AGC', 'T': 'ACC', 'W': 'TGG', 'Y': 'TAC', 'V': 'GTG',
        '*': 'TAA',
    },
    "Cupriavidus necator": {
        'A': 'GCC', 'R': 'CGC', 'N': 'AAC', 'D': 'GAC', 'C': 'TGC',
        'E': 'GAG', 'Q': 'CAG', 'G': 'GGC', 'H': 'CAC', 'I': 'ATC',
        'L': 'CTG', 'K': 'AAG', 'M': 'ATG', 'F': 'TTC', 'P': 'CCG',
        'S': 'AGC', 'T': 'ACC', 'W': 'TGG', 'Y': 'TAC', 'V': 'GTG',
        '*': 'TGA',
    },
    "Escherichia coli": {
        'A': 'GCG', 'R': 'CGT', 'N': 'AAC', 'D': 'GAT', 'C': 'TGC',
        'E': 'GAA', 'Q': 'CAG', 'G': 'GGT', 'H': 'CAT', 'I': 'ATT',
        'L': 'CTG', 'K': 'AAA', 'M': 'ATG', 'F': 'TTT', 'P': 'CCG',
        'S': 'AGC', 'T': 'ACC', 'W': 'TGG', 'Y': 'TAT', 'V': 'GTG',
        '*': 'TAA',
    },
    "Bacillus subtilis": {
        'A': 'GCA', 'R': 'AGA', 'N': 'AAT', 'D': 'GAT', 'C': 'TGT',
        'E': 'GAA', 'Q': 'CAA', 'G': 'GGA', 'H': 'CAT', 'I': 'ATT',
        'L': 'TTA', 'K': 'AAA', 'M': 'ATG', 'F': 'TTT', 'P': 'CCA',
        'S': 'AGT', 'T': 'ACA', 'W': 'TGG', 'Y': 'TAT', 'V': 'GTA',
        '*': 'TAA',
    },
    "Rhodococcus erythropolis": {
        'A': 'GCC', 'R': 'CGC', 'N': 'AAC', 'D': 'GAC', 'C': 'TGC',
        'E': 'GAG', 'Q': 'CAG', 'G': 'GGC', 'H': 'CAC', 'I': 'ATC',
        'L': 'CTG', 'K': 'AAG', 'M': 'ATG', 'F': 'TTC', 'P': 'CCG',
        'S': 'TCG', 'T': 'ACC', 'W': 'TGG', 'Y': 'TAC', 'V': 'GTG',
        '*': 'TGA',
    },
}


# ---------------------------------------------------------------------------
# Result dataclass
# ---------------------------------------------------------------------------

@dataclass
class SequenceValidationResult:
    """Comprehensive validation report for a protein/DNA construct."""
    protein_sequence: str
    dna_sequence: str
    is_valid: bool

    start_codon_present: bool
    stop_codon_present: bool
    reading_frame_intact: bool

    translated_sequence: Optional[str]
    translation_matches_protein: bool

    sequence_length_aa: int
    dna_length_bp: int
    gc_content_percent: float

    premature_stops_detected: List[int] = field(default_factory=list)
    # Positions (1-based codon index) of premature stop codons

    restriction_sites_detected: List[Dict[str, object]] = field(default_factory=list)
    # Each item: {"enzyme": str, "site": str, "positions": List[int]}

    codon_usage_host: str = "Escherichia coli"
    codon_adaptation_index: Optional[float] = None

    validation_errors: List[str] = field(default_factory=list)
    validation_warnings: List[str] = field(default_factory=list)
    design_status: str = "DESIGN STATUS: DESIGN GENERATED — NOT VALIDATED"


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

def _translate(dna: str) -> Tuple[str, List[int]]:
    """
    Translate a DNA sequence (must start at frame 0).
    Returns (translated_string_including_stop, premature_stop_positions_1based).

    Premature stops are those that occur before the final codon.
    """
    dna = dna.upper().replace(" ", "")
    n_codons = len(dna) // 3
    peptide_chars: List[str] = []
    premature_stops: List[int] = []

    for i in range(n_codons):
        codon = dna[i * 3: i * 3 + 3]
        aa = GENETIC_CODE.get(codon, "X")
        if aa == "*":
            # If this stop is not the last codon, it is premature
            if i < n_codons - 1:
                premature_stops.append(i + 1)  # 1-based codon position
            peptide_chars.append("*")
            break  # stop translation
        peptide_chars.append(aa)

    return "".join(peptide_chars), premature_stops


def _gc_content(dna: str) -> float:
    """Calculate GC content as a percentage."""
    dna = dna.upper()
    total = len(dna)
    if total == 0:
        return 0.0
    gc = dna.count("G") + dna.count("C")
    return round(gc / total * 100, 2)


def _scan_restriction_sites(dna: str) -> List[Dict[str, object]]:
    """Find all restriction site occurrences in the DNA sequence."""
    dna_upper = dna.upper()
    hits: List[Dict[str, object]] = []
    for enzyme, site in RESTRICTION_SITES.items():
        positions: List[int] = []
        start = 0
        while True:
            idx = dna_upper.find(site, start)
            if idx == -1:
                break
            positions.append(idx + 1)  # 1-based
            start = idx + 1
        if positions:
            hits.append({"enzyme": enzyme, "site": site, "positions": positions})
    return hits


def _compute_cai(dna: str, codon_table: Dict[str, str]) -> Optional[float]:
    """
    Compute a simplified Codon Adaptation Index.

    For each codon in the ORF (excluding the stop codon), check whether it
    is the preferred codon for its amino acid according to *codon_table*.
    CAI = fraction of codons that are the host's preferred codon.
    """
    dna_upper = dna.upper()
    n_codons = len(dna_upper) // 3
    if n_codons == 0:
        return None

    # Build reverse map: aa → preferred codon
    preferred: Dict[str, str] = {aa: codon for aa, codon in codon_table.items()
                                  if aa != "*"}

    matched = 0
    counted = 0
    for i in range(n_codons):
        codon = dna_upper[i * 3: i * 3 + 3]
        aa = GENETIC_CODE.get(codon, "X")
        if aa in ("*", "X"):
            continue
        counted += 1
        if preferred.get(aa) == codon:
            matched += 1

    if counted == 0:
        return None
    return round(matched / counted, 4)


def _normalise_dna(seq: str) -> str:
    """Strip whitespace/newlines and uppercase."""
    return re.sub(r'\s+', '', seq).upper()


def _normalise_protein(seq: str) -> str:
    """Strip whitespace/newlines, uppercase, remove trailing stop."""
    s = re.sub(r'\s+', '', seq).upper()
    return s.rstrip("*")


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def validate_sequence(
    protein_seq: Optional[str] = None,
    dna_seq: Optional[str] = None,
    host: str = "Escherichia coli",
    dna: Optional[str] = None,
    catalytic_residues: Optional[List[Dict[str, Any]]] = None,
) -> SequenceValidationResult:
    """
    Validate a protein and DNA construct pair with exact residue indexing,
    host-specific GC calibration, and cloning artifact detection.
    """
    if dna_seq is None and dna is not None:
        dna_seq = dna
    if dna_seq is None:
        dna_seq = ""

    # If protein sequence is not provided, translate from DNA
    if protein_seq is None and dna_seq:
        prot_trans, _ = _translate(dna_seq)
        protein_seq = prot_trans
    elif protein_seq is None:
        protein_seq = ""

    errors: List[str] = []
    warnings: List[str] = []

    # Normalise inputs
    dna = _normalise_dna(dna_seq) if dna_seq else ""
    prot = _normalise_protein(protein_seq) if protein_seq else ""

    # --- Basic length checks ------------------------------------------------
    dna_len = len(dna)
    prot_len = len(prot)

    # --- Reading frame ------------------------------------------------------
    reading_frame_intact = (dna_len % 3 == 0)
    if dna and not reading_frame_intact:
        errors.append(
            f"DNA length {dna_len} bp is not divisible by 3 — reading frame broken."
        )

    # --- Start codon --------------------------------------------------------
    start_codon_present = dna.startswith("ATG") if dna else False
    if dna and not start_codon_present:
        errors.append("Start codon ATG not found at position 1.")

    # --- Stop codon ---------------------------------------------------------
    last_codon = dna[-3:] if len(dna) >= 3 else ""
    stop_codon_present = last_codon in STOP_CODONS
    if dna and not stop_codon_present:
        warnings.append(
            f"Last triplet '{last_codon}' is not a canonical stop codon "
            f"(TAA/TAG/TGA)."
        )

    # --- Translation --------------------------------------------------------
    translated: Optional[str] = None
    premature_stops: List[int] = []
    translation_matches = False

    if dna and reading_frame_intact:
        full_translation, premature_stops = _translate(dna)
        # Remove trailing '*' for comparison
        translated = full_translation.rstrip("*")

        if prot:
            translation_matches = (translated == prot)
            if not translation_matches:
                errors.append(
                    f"DNA translation does not match protein sequence. "
                    f"Translated length: {len(translated)} aa; "
                    f"Provided protein length: {prot_len} aa."
                )

        if premature_stops:
            errors.append(
                f"Premature stop codon(s) detected at codon position(s): "
                f"{premature_stops}."
            )
    elif dna and not reading_frame_intact:
        translated = None

    # --- Catalytic residue indexing & identity check -----------------------
    target_protein = translated if (translated is not None) else prot
    if catalytic_residues and target_protein:
        for item in catalytic_residues:
            res_claim = str(item.get("residue", "")).strip()
            pos_claim = item.get("position")
            if pos_claim is not None and str(pos_claim).isdigit():
                pos_int = int(pos_claim)
                if pos_int < 1 or pos_int > len(target_protein):
                    errors.append(
                        f"Claimed catalytic residue {res_claim}{pos_int} is out of bounds "
                        f"for sequence of length {len(target_protein)} aa."
                    )
                else:
                    expected_aa = AA_3_TO_1.get(res_claim.upper(), res_claim.upper())
                    actual_aa = target_protein[pos_int - 1]
                    if expected_aa and expected_aa != actual_aa:
                        errors.append(
                            f"Claimed catalytic residue {res_claim}{pos_int} does not match "
                            f"translated sequence residue '{actual_aa}' at position {pos_int}."
                        )

    # --- GC content ---------------------------------------------------------
    gc = _gc_content(dna) if dna else 0.0
    if dna:
        if gc < 30.0:
            warnings.append(f"GC content {gc}% is very low (< 30%); may affect expression.")
        elif gc > 70.0:
            warnings.append(f"GC content {gc}% is very high (> 70%); may impair transcription.")

        # Host-calibrated GC bounds check
        if host in HOST_GC_BOUNDS:
            min_gc, max_gc = HOST_GC_BOUNDS[host]
            if gc < min_gc or gc > max_gc:
                warnings.append(
                    f"GC content {gc:.1f}% is outside calibrated range for {host} ({min_gc:.1f}–{max_gc:.1f}%)."
                )

    # --- BioBrick / Cloning Junction Scanning -------------------------------
    if dna:
        if dna.startswith("GAATTC") or dna.startswith(BIOBRICK_PREFIX):
            warnings.append(
                "BioBrick/EcoRI prefix detected at 5' terminus; verify that cloning junction is excluded from ORF."
            )
        if dna.endswith("CTGCAG") or dna.endswith(BIOBRICK_SUFFIX):
            warnings.append(
                "BioBrick/PstI suffix detected at 3' terminus; verify that cloning junction is excluded from ORF."
            )

    # --- Restriction sites --------------------------------------------------
    restriction_hits = _scan_restriction_sites(dna) if dna else []
    if restriction_hits:
        site_names = [h["enzyme"] for h in restriction_hits]
        warnings.append(
            f"Restriction site(s) detected: {', '.join(site_names)}. "
            "May interfere with standard cloning strategies."
        )

    # --- Codon Adaptation Index ---------------------------------------------
    codon_table = CODON_TABLES.get(host, CODON_TABLES["Escherichia coli"])
    if host not in CODON_TABLES:
        warnings.append(
            f"Host '{host}' not in codon table database; "
            "defaulting to Escherichia coli."
        )
    cai = _compute_cai(dna, codon_table) if dna and reading_frame_intact else None
    if cai is not None and cai < 0.5:
        warnings.append(
            f"Codon Adaptation Index (CAI) = {cai:.3f} < 0.5; "
            "consider codon optimisation for improved expression."
        )

    # --- Overall validity & Design Status -----------------------------------
    is_valid = len(errors) == 0
    if is_valid:
        design_status = "DESIGN STATUS: SEQUENCE VALIDATED — STRUCTURE UNVALIDATED"
    else:
        design_status = "DESIGN STATUS: INVALID — SEQUENCE VALIDATION FAILED"

    return SequenceValidationResult(
        protein_sequence=protein_seq,
        dna_sequence=dna_seq,
        is_valid=is_valid,
        start_codon_present=start_codon_present,
        stop_codon_present=stop_codon_present,
        reading_frame_intact=reading_frame_intact,
        translated_sequence=translated,
        translation_matches_protein=translation_matches,
        sequence_length_aa=prot_len,
        dna_length_bp=dna_len,
        gc_content_percent=gc,
        premature_stops_detected=premature_stops,
        restriction_sites_detected=restriction_hits,
        codon_usage_host=host,
        codon_adaptation_index=cai,
        validation_errors=errors,
        validation_warnings=warnings,
        design_status=design_status,
    )


def validate_dna_sequence(
    dna: str = "",
    host: str = "Escherichia coli",
    protein_seq: Optional[str] = None,
    dna_seq: Optional[str] = None,
    catalytic_residues: Optional[List[Dict[str, Any]]] = None,
) -> SequenceValidationResult:
    """Validate a DNA sequence construct, translating protein automatically if not provided."""
    target_dna = dna or dna_seq or ""
    return validate_sequence(
        protein_seq=protein_seq,
        dna_seq=target_dna,
        host=host,
        catalytic_residues=catalytic_residues,
    )

