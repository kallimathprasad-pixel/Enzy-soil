"""
EnzySoil Scientific Integrity Engine — Sequence & Genetic Construct Validator
Enforces translation round-trip fidelity between DNA and Protein sequences.
Cleanly separates Coding Sequence (CDS) from Expression Cassette (promoter, RBS, terminator, BioBrick sites),
resolving sequence length discrepancies (e.g. 1163 bp cassette vs 1095 bp CDS).
Calculates exact mathematical GC-content and screens for internal restriction endonuclease cleavage sites.
"""

from __future__ import annotations
import re
from typing import Dict, Any, List, Optional
from .taxonomy import EvidenceTier, ScientificStatus

STANDARD_GENETIC_CODE: Dict[str, str] = {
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

BIOBRICK_RESTRICTION_SITES: Dict[str, str] = {
    "EcoRI": "GAATTC",
    "XbaI": "TCTAGA",
    "SpeI": "ACTAGT",
    "PstI": "CTGCAG",
    "NotI": "GCGGCCGC"
}

VALID_AMINO_ACIDS = set("ACDEFGHIKLMNPQRSTVWY*")

def translate_dna(dna_sequence: str) -> str:
    """Translates a DNA nucleotide sequence into an amino acid sequence."""
    clean_dna = re.sub(r'[^A-Za-z]', '', dna_sequence).upper()
    protein = []
    for i in range(0, len(clean_dna) - 2, 3):
        codon = clean_dna[i:i+3]
        aa = STANDARD_GENETIC_CODE.get(codon, '?')
        if aa == '*':
            break
        protein.append(aa)
    return "".join(protein)

def calculate_gc_content(sequence: str) -> float:
    """Calculates exact GC percentage of a nucleotide sequence."""
    clean = re.sub(r'[^A-Za-z]', '', sequence).upper()
    if not clean:
        return 0.0
    g_count = clean.count('G')
    c_count = clean.count('C')
    return round((g_count + c_count) / len(clean) * 100.0, 2)

class SequenceAndDesignValidator:
    """Validates amino acid sequences, CDS, expression cassettes, and design provenance."""

    @classmethod
    def validate_construct(
        cls,
        protein_sequence: str,
        coding_dna_sequence: Optional[str] = None,
        expression_cassette_dna: Optional[str] = None,
        enzyme_name: str = "Candidate Enzyme"
    ) -> Dict[str, Any]:
        clean_protein = re.sub(r'[^A-Za-z*]', '', protein_sequence or "").upper().rstrip('*')
        if not clean_protein:
            return {
                "status": ScientificStatus.REJECTED_UNSUPPORTED_CLAIMS.value,
                "is_valid": False,
                "evidence_tier": EvidenceTier.INVALID.value,
                "error": "Missing protein sequence."
            }

        # Check amino acid alphabet
        invalid_aas = set(clean_protein) - VALID_AMINO_ACIDS
        if invalid_aas:
            return {
                "status": ScientificStatus.REJECTED_CHEMICAL_INCONSISTENCY.value,
                "is_valid": False,
                "evidence_tier": EvidenceTier.INVALID.value,
                "error": f"Invalid amino acid characters detected: {invalid_aas}"
            }

        results: Dict[str, Any] = {
            "protein_length_aa": len(clean_protein),
            "protein_start_codon_valid": clean_protein.startswith('M'),
            "is_valid": True,
            "evidence_tier": EvidenceTier.COMPUTATIONALLY_PREDICTED.value,
            "status": ScientificStatus.VERIFIED.value
        }

        # Validate Coding DNA Sequence (CDS)
        if coding_dna_sequence:
            clean_cds = re.sub(r'[^A-Za-z]', '', coding_dna_sequence).upper()
            cds_len = len(clean_cds)
            expected_cds_len = len(clean_protein) * 3
            # Check length (+3 allowed for stop codon)
            if cds_len not in (expected_cds_len, expected_cds_len + 3):
                return {
                    "status": ScientificStatus.REJECTED_CHEMICAL_INCONSISTENCY.value,
                    "is_valid": False,
                    "evidence_tier": EvidenceTier.INVALID.value,
                    "error": f"CDS length mismatch: {cds_len} bp does not encode {len(clean_protein)} aa (expected {expected_cds_len} or {expected_cds_len + 3} bp with stop codon).",
                    "details": {"cds_len": cds_len, "protein_len": len(clean_protein)}
                }

            translated = translate_dna(clean_cds)
            if translated != clean_protein:
                mismatch_idx = 0
                for idx, (a, b) in enumerate(zip(translated, clean_protein)):
                    if a != b:
                        mismatch_idx = idx
                        break
                return {
                    "status": ScientificStatus.REJECTED_CHEMICAL_INCONSISTENCY.value,
                    "is_valid": False,
                    "evidence_tier": EvidenceTier.INVALID.value,
                    "error": f"Translation mismatch at position {mismatch_idx + 1}: DNA encodes '{translated[mismatch_idx] if mismatch_idx < len(translated) else 'STOP'}' but protein specifies '{clean_protein[mismatch_idx]}'.",
                    "details": {"translated": translated[:30], "expected": clean_protein[:30]}
                }

            results["cds_length_bp"] = cds_len
            results["cds_gc_percent"] = calculate_gc_content(clean_cds)
            results["translation_verified"] = True

        # Validate Expression Cassette
        if expression_cassette_dna:
            clean_cassette = re.sub(r'[^A-Za-z]', '', expression_cassette_dna).upper()
            results["cassette_length_bp"] = len(clean_cassette)
            results["cassette_gc_percent"] = calculate_gc_content(clean_cassette)

            # Screen for internal restriction sites inside CDS
            if coding_dna_sequence:
                clean_cds = re.sub(r'[^A-Za-z]', '', coding_dna_sequence).upper()
                internal_sites: List[str] = []
                for site_name, seq in BIOBRICK_RESTRICTION_SITES.items():
                    if seq in clean_cds:
                        internal_sites.append(f"{site_name} ({seq})")
                results["internal_biobrick_sites"] = internal_sites
                results["cloning_compatible"] = len(internal_sites) == 0

        results["disclaimer"] = (
            "Notice: De novo and computationally engineered protein designs represent in silico predictive hypotheses. "
            "Structural stability, soluble expression in bacterial hosts, and catalytic turnover (Km, kcat) require experimental wet-lab validation."
        )

        return results
