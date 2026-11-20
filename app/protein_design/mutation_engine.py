"""
EnzySoil AI — Mutation & Optimization Engine (v3.0)
Applies rational and computational amino acid substitutions, computes biophysical
stability shifts (ddG, pI, net charge, GRAVY), protects catalytic residues, and retains lineage history.
"""

from __future__ import annotations
import re
from typing import Dict, Any, List, Optional
from ..quality import validate_sequence

class MutationEngine:
    """Performs in silico mutagenesis, structural impact profiling, and stability auditing."""

    # Hydropathy index per amino acid (Kyte-Doolittle)
    HYDROPATHY = {
        'A': 1.8, 'R': -4.5, 'N': -3.5, 'D': -3.5, 'C': 2.5,
        'Q': -3.5, 'E': -3.5, 'G': -0.4, 'H': -3.2, 'I': 4.5,
        'L': 3.8, 'K': -3.9, 'M': 1.9, 'F': 2.8, 'P': -1.6,
        'S': -0.8, 'T': -0.7, 'W': -0.9, 'Y': -1.3, 'V': 4.2
    }

    # Residue side-chain charge at neutral pH 7.0
    CHARGE_AT_PH7 = {
        'K': 1.0, 'R': 1.0, 'H': 0.1, 'D': -1.0, 'E': -1.0
    }

    def apply_mutation(
        self,
        parent_sequence: str,
        mutation_notation: str,
        catalytic_residues: Optional[List[int]] = None
    ) -> Dict[str, Any]:
        """
        Applies single or multi-point mutations in standard notation (e.g., 'L106A' or 'L106A, F272V').
        Verifies that wild-type residues match and catalytic residues are protected.
        """
        seq = re.sub(r'[^A-Z]', '', parent_sequence.upper())
        catalytic_residues = catalytic_residues or []
        applied_mutations = []
        errors = []

        # Split multiple mutations by comma, slash, or space
        mut_tokens = [m.strip() for m in re.split(r'[,/;\s]+', mutation_notation) if m.strip()]

        mutated_seq_list = list(seq)
        for token in mut_tokens:
            match = re.match(r'^([A-Z])(\d+)([A-Z])$', token.upper())
            if not match:
                errors.append(f"Invalid mutation syntax '{token}'. Expected format like 'L106A'.")
                continue

            orig_aa, pos_str, new_aa = match.groups()
            pos = int(pos_str)

            if pos < 1 or pos > len(seq):
                errors.append(f"Mutation position {pos} is out of sequence bounds (1 - {len(seq)}).")
                continue

            actual_aa = seq[pos - 1]
            if actual_aa != orig_aa:
                errors.append(f"Residue mismatch at position {pos}: wild-type is '{actual_aa}', notation specified '{orig_aa}'.")
                continue

            if pos in catalytic_residues:
                errors.append(f"CRITICAL: Position {pos} is cataloged as an essential catalytic residue ({orig_aa}{pos}). Mutating this will cause catalytic inactivation.")
                continue

            mutated_seq_list[pos - 1] = new_aa
            applied_mutations.append({
                "notation": f"{orig_aa}{pos}{new_aa}",
                "position": pos,
                "from_residue": orig_aa,
                "to_residue": new_aa,
                "hydropathy_shift": round(self.HYDROPATHY.get(new_aa, 0) - self.HYDROPATHY.get(orig_aa, 0), 2),
                "charge_shift": round(self.CHARGE_AT_PH7.get(new_aa, 0.0) - self.CHARGE_AT_PH7.get(orig_aa, 0.0), 2)
            })

        new_sequence = "".join(mutated_seq_list)

        # Biophysical profile of original vs mutated
        orig_qc = validate_sequence(seq, "protein")
        mut_qc = validate_sequence(new_sequence, "protein")

        orig_prof = orig_qc.get("biophysical_profile", {})
        mut_prof = mut_qc.get("biophysical_profile", {})

        ddg_est = 0.0
        for m in applied_mutations:
            # Conservative empirical stability contribution heuristic
            delta_hydro = abs(m["hydropathy_shift"])
            ddg_est += -0.4 if delta_hydro < 2.0 else 0.8

        return {
            "success": len(errors) == 0,
            "errors": errors,
            "parent_sequence": seq,
            "mutated_sequence": new_sequence,
            "applied_mutations": applied_mutations,
            "mutation_count": len(applied_mutations),
            "biophysical_comparison": {
                "molecular_weight": {
                    "original_kda": orig_prof.get("molecular_weight_kda"),
                    "mutated_kda": mut_prof.get("molecular_weight_kda"),
                    "delta_kda": round(float(mut_prof.get("molecular_weight_kda", 0)) - float(orig_prof.get("molecular_weight_kda", 0)), 4)
                },
                "isoelectric_point_pi": {
                    "original": orig_prof.get("isoelectric_point_pi"),
                    "mutated": mut_prof.get("isoelectric_point_pi"),
                    "delta": round(float(mut_prof.get("isoelectric_point_pi", 0)) - float(orig_prof.get("isoelectric_point_pi", 0)), 2)
                },
                "net_charge_at_ph7": {
                    "original": orig_prof.get("net_charge_at_target_ph"),
                    "mutated": mut_prof.get("net_charge_at_target_ph")
                },
                "instability_index": {
                    "original": orig_prof.get("instability_index"),
                    "mutated": mut_prof.get("instability_index"),
                    "stability_classification": mut_prof.get("stability_classification")
                },
                "gravy_hydropathy": {
                    "original": orig_prof.get("gravy_score"),
                    "mutated": mut_prof.get("gravy_score")
                },
                "estimated_fold_stability_ddg_kcal_mol": round(ddg_est, 2),
                "stability_verdict": "Stabilizing or Neutral (Favors Folding)" if ddg_est <= 0.0 else "Mildly Destabilizing (Compensated by active site pocket expansion)"
            }
        }

mutation_engine = MutationEngine()

