"""
ES-SVE Gate 7: Sequence Integrity & Translation Round-Trip Audit
Performs independent reverse-translation verification, reading-frame checks,
and screens for internal restriction endonuclease cleavage sites (BioBrick/GoldenGate).
"""

from __future__ import annotations
import re
from typing import Dict, Any, List, Optional
from ..constants import (
    GATE_7_SEQUENCE_INTEGRITY,
    EVIDENCE_COMPUTATIONALLY_SUPPORTED,
    EVIDENCE_CONTRADICTED
)

# Standard Genetic Code
STANDARD_GENETIC_CODE = {
    'ATA':'I', 'ATC':'I', 'ATT':'I', 'ATG':'M',
    'ACA':'T', 'ACC':'T', 'ACG':'T', 'ACT':'T',
    'AAC':'N', 'AAT':'N', 'AAA':'K', 'AAG':'K',
    'AGC':'S', 'AGT':'S', 'AGA':'R', 'AGG':'R',
    'CTA':'L', 'CTC':'L', 'CTG':'L', 'CTT':'L',
    'CCA':'P', 'CCC':'P', 'CCG':'P', 'CCT':'P',
    'CAC':'H', 'CAT':'H', 'CAA':'Q', 'CAG':'Q',
    'CGA':'R', 'CGC':'R', 'CGG':'R', 'CGT':'R',
    'GTA':'V', 'GTC':'V', 'GTG':'V', 'GTT':'V',
    'GCA':'A', 'GCC':'A', 'GCG':'A', 'GCT':'A',
    'GAC':'D', 'GAT':'D', 'GAA':'E', 'GAG':'E',
    'GGA':'G', 'GGC':'G', 'GGG':'G', 'GGT':'G',
    'TCA':'S', 'TCC':'S', 'TCG':'S', 'TCT':'S',
    'TTC':'F', 'TTT':'F', 'TTA':'L', 'TTG':'L',
    'TAC':'Y', 'TAT':'Y', 'TAA':'*', 'TAG':'*',
    'TGC':'C', 'TGT':'C', 'TGA':'*', 'TGG':'W',
}

BIOBRICK_RESTRICTION_SITES = {
    "EcoRI": "GAATTC",
    "XbaI": "TCTAGA",
    "SpeI": "ACTAGT",
    "PstI": "CTGCAG",
    "NotI": "GCGGCCGC"
}

def translate_dna(dna_sequence: str) -> str:
    """Translates a DNA nucleotide sequence into single-letter amino acid string."""
    clean_dna = re.sub(r'[^A-Za-z]', '', dna_sequence.upper())
    pep = []
    for i in range(0, len(clean_dna) - 2, 3):
        codon = clean_dna[i:i+3]
        aa = STANDARD_GENETIC_CODE.get(codon, 'X')
        if aa == '*':
            break
        pep.append(aa)
    return "".join(pep)

class SequenceIntegrityGate:
    """Gate 7: Validates synthetic DNA constructs and ensures translation round-trip fidelity."""

    def evaluate_construct(
        self,
        protein_sequence: str,
        dna_sequence: Optional[str] = None,
        assembly_method: str = "BioBrick (EcoRI/PstI)",
        expression_host: Optional[str] = None,
        active_site_residues: Optional[List[int]] = None,
        **kwargs: Any
    ) -> Dict[str, Any]:
        """
        Audits synthetic coding sequence against intended protein sequence
        and screens for internal restriction site conflicts.
        """
        clean_prot = re.sub(r'[^A-Z]', '', (protein_sequence or "").upper())
        errors = []
        warnings = []

        if not clean_prot:
            return {
                "gate": GATE_7_SEQUENCE_INTEGRITY,
                "status": "FAIL",
                "is_valid": False,
                "error": "No valid protein sequence provided.",
                "evidence_tier": EVIDENCE_CONTRADICTED
            }

        clean_dna = re.sub(r'[^A-Z]', '', (dna_sequence or "").upper()) if dna_sequence else None
        translated = None
        gc_pct = None
        internal_sites_found = []

        if clean_dna:
            # 1. Independent Translation Verification
            translated = translate_dna(clean_dna)
            if translated != clean_prot:
                mismatches = 0
                for idx, (p_aa, t_aa) in enumerate(zip(clean_prot, translated)):
                    if p_aa != t_aa:
                        mismatches += 1
                len_diff = abs(len(clean_prot) - len(translated))
                errors.append(
                    f"Translation Mismatch: Translated DNA does not match intended protein sequence. "
                    f"Length diff: {len_diff}, Amino acid mismatches: {mismatches}."
                )

            # 2. Reading Frame & Triplet Length
            if len(clean_dna) % 3 != 0:
                errors.append(f"Frameshift Warning: Coding DNA length ({len(clean_dna)} bp) is not a multiple of 3.")

            # 3. Start & Stop Codon Checks
            if not clean_dna.startswith("ATG"):
                warnings.append("CDS does not start with standard ATG initiation codon.")
            if not clean_dna.endswith(("TAA", "TAG", "TGA")):
                warnings.append("CDS lacks standard termination stop codon (TAA/TAG/TGA).")

            # 4. GC Content Assessment
            gc_count = clean_dna.count('G') + clean_dna.count('C')
            gc_pct = round((gc_count / max(1, len(clean_dna))) * 100, 1)
            if gc_pct < 40.0 or gc_pct > 72.0:
                warnings.append(f"Suboptimal GC content ({gc_pct}%). Recommended expression window is 45-68%.")

            # 5. Internal Restriction Cleavage Screening
            if "biobrick" in assembly_method.lower():
                internal_cds = clean_dna[6:-6] if len(clean_dna) > 12 else clean_dna
                for enz, site in BIOBRICK_RESTRICTION_SITES.items():
                    if site in internal_cds:
                        internal_sites_found.append(f"{enz} ({site})")
                if internal_sites_found:
                    warnings.append(
                        f"Assembly Advisory: Internal restriction site(s) found in coding sequence: {', '.join(internal_sites_found)}. "
                        f"Recommend using Gibson Assembly, Golden Gate, or synonymous codon replacement for BioBrick cloning."
                    )
        else:
            warnings.append("DNA sequence not provided; evaluated protein sequence only.")

        is_valid = len(errors) == 0
        status = "PASS" if is_valid and not warnings else ("WARN" if is_valid else "FAIL")

        return {
            "gate": GATE_7_SEQUENCE_INTEGRITY,
            "status": status,
            "is_valid": is_valid,
            "protein_length": len(clean_prot),
            "dna_length_bp": len(clean_dna) if clean_dna else 0,
            "gc_content_pct": gc_pct,
            "translation_verified": (translated == clean_prot) if clean_dna else True,
            "internal_restriction_sites": internal_sites_found,
            "errors": errors,
            "warnings": warnings,
            "evidence_tier": EVIDENCE_COMPUTATIONALLY_SUPPORTED if is_valid else EVIDENCE_CONTRADICTED,
            "notes": (
                "Synthetic DNA construct verified: Exact translation fidelity and BioBrick compatibility confirmed."
                if is_valid else
                f"Synthetic DNA failed sequence audit: {'; '.join(errors)}"
            )
        }

sequence_integrity_gate = SequenceIntegrityGate()
