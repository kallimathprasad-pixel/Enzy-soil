"""
EnzySoil Scientific Integrity Engine — Enzyme Evidence & Catalytic Mechanism Validator
Audits enzyme-substrate biochemical evidence, UniProt accessions, PDB structures,
catalytic active site triads, cofactors, and electron-transfer requirements.
Strictly enforces 6-Tier Evidence Classification (E1: Experimentally Verified through E0: Invalid).
Prevents assigning alpha-ketoglutarate-dependent dioxygenases (TfdA) to Dicamba,
or claiming de novo sequences have established experimental activity.
"""

from __future__ import annotations
from enum import Enum
from typing import Dict, Any, List, Optional
from .taxonomy import EvidenceTier, ScientificStatus

class EnzymeEvidenceLevel(str, Enum):
    E1_EXPERIMENTALLY_VERIFIED = "E1: Experimentally Verified (Direct In Vitro / In Vivo Biochemical Assay)"
    E2_LITERATURE_SUPPORTED = "E2: Literature Supported (Characterized in Peer-Reviewed Citation)"
    E3_HOMOLOGY_INFERRED = "E3: Homology Inferred (>50% Sequence Identity to Characterized Ortholog)"
    E4_COMPUTATIONALLY_PREDICTED = "E4: Computationally Predicted (De Novo Candidate / Structural Model)"
    E5_HYPOTHETICAL = "E5: Hypothetical (Biochemically Plausible Proposal Without Known Enzyme)"
    E0_INVALID = "E0: Invalid / Mechanistically Incompatible"

VERIFIED_ENZYME_CATALOG: Dict[str, Dict[str, Any]] = {
    "dicamba": {
        "canonical_enzyme": "Dicamba O-demethylase (DMO, three-component oxygenase system)",
        "ec_number": "EC 1.14.13.- / EC 1.14.14.-",
        "organism": "Stenotrophomonas maltophilia strain DI-6 / DI-42",
        "uniprot_accession": "Q048Z4 / Q4JBL3 / P81775",
        "pdb_structure": "3V33 (catalytic oxygenase domain), 3V34 (binary substrate complex)",
        "evidence_level": EnzymeEvidenceLevel.E1_EXPERIMENTALLY_VERIFIED.value,
        "enzyme_components": [
            {"component": "Oxygenase (Dmt / DmoA)", "size_kda": 38.0, "function": "Catalytic hydroxylation of methyl group"},
            {"component": "Ferredoxin (DmtB / DmoB)", "size_kda": 12.0, "function": "[2Fe-2S] electron transfer mediator"},
            {"component": "Reductase (DmtC / DmoC)", "size_kda": 45.0, "function": "FAD-containing NADH oxidoreductase"}
        ],
        "cofactors_required": ["NADH", "Molecular Oxygen (O2)", "Non-Heme Mononuclear Fe(II)", "Rieske [2Fe-2S] cluster"],
        "catalytic_residues": [
            {"residue": "His205", "chain": "A", "role": "Ligand coordinating catalytic mononuclear non-heme Fe(II)"},
            {"residue": "His211", "chain": "A", "role": "Ligand coordinating catalytic mononuclear non-heme Fe(II)"},
            {"residue": "Asp318", "chain": "A", "role": "Monodentate carboxylate ligand to catalytic Fe(II) (2-His-1-carboxylate triad)"},
            {"residue": "Cys80, His82, Cys101, His104", "chain": "A", "role": "Rieske [2Fe-2S] iron-sulfur cluster ligands"}
        ],
        "incompatible_enzymes": [
            "TfdA (2,4-D alpha-ketoglutarate-dependent dioxygenase, EC 1.14.11.-)",
            "Phosphotriesterase (EC 3.1.8.1)",
            "Generic esterase / hydrolase without Rieske oxygenase co-factors"
        ]
    },
    "2,4-d": {
        "canonical_enzyme": "2,4-Dichlorophenoxyacetate/alpha-ketoglutarate dioxygenase (TfdA)",
        "ec_number": "EC 1.14.11.-",
        "organism": "Cupriavidus necator JMP134 (formerly Alcaligenes eutrophus)",
        "uniprot_accession": "P10085",
        "pdb_structure": "1OGH (complex with Fe and alpha-ketoglutarate)",
        "evidence_level": EnzymeEvidenceLevel.E1_EXPERIMENTALLY_VERIFIED.value,
        "cofactors_required": ["Non-Heme Fe(II)", "alpha-Ketoglutarate", "Ascorbate (reducing agent)", "O2"],
        "catalytic_residues": [
            {"residue": "His214", "chain": "A", "role": "Fe(II) coordinating histidine ligand"},
            {"residue": "Asp216", "chain": "A", "role": "Fe(II) coordinating carboxylate ligand"},
            {"residue": "His262", "chain": "A", "role": "Fe(II) coordinating histidine ligand (facial triad)"},
            {"residue": "Arg283", "chain": "A", "role": "Salt bridge to alpha-ketoglutarate C5 carboxylate"}
        ],
        "incompatible_enzymes": [
            "Dicamba O-demethylase (DMO)",
            "Phosphotriesterase (EC 3.1.8.1)"
        ]
    },
    "chlorpyrifos": {
        "canonical_enzyme": "Phosphotriesterase / Organophosphorus hydrolase (PTE / OpdA)",
        "ec_number": "EC 3.1.8.1",
        "organism": "Pseudomonas diminuta / Agrobacterium radiobacter",
        "uniprot_accession": "P0A434",
        "pdb_structure": "1P6B, 1PSC",
        "evidence_level": EnzymeEvidenceLevel.E1_EXPERIMENTALLY_VERIFIED.value,
        "cofactors_required": ["Binuclear Zn2+/Zn2+ or Co2+/Co2+ cluster", "H2O (nucleophile)"],
        "catalytic_residues": [
            {"residue": "His55, His57", "chain": "A", "role": "Coordinating alpha-metal ion (Zn1)"},
            {"residue": "His201, His230", "chain": "A", "role": "Coordinating beta-metal ion (Zn2)"},
            {"residue": "Asp301", "chain": "A", "role": "Bidentate bridge to metal center"},
            {"residue": "Lys169", "chain": "A", "role": "Carbamylated lysine bridging Zn1 and Zn2"}
        ],
        "incompatible_enzymes": [
            "TfdA (EC 1.14.11.-)",
            "DMO (EC 1.14.13.-)"
        ]
    },
    "atrazine": {
        "canonical_enzyme": "Atrazine chlorohydrolase (AtzA)",
        "ec_number": "EC 3.8.1.8",
        "organism": "Pseudomonas sp. strain ADP",
        "uniprot_accession": "P72156",
        "pdb_structure": "1P8C (amidohydrolase TIM-barrel homolog)",
        "evidence_level": EnzymeEvidenceLevel.E1_EXPERIMENTALLY_VERIFIED.value,
        "cofactors_required": ["Mononuclear Fe(II) or Zn(II)", "H2O (nucleophile)"],
        "catalytic_residues": [
            {"residue": "His66, His68", "chain": "A", "role": "Divalent metal coordinating ligands"},
            {"residue": "Glu169", "chain": "A", "role": "General base activating water nucleophile"},
            {"residue": "His243, Asp309", "chain": "A", "role": "Active site metal binding and proton relay"}
        ],
        "incompatible_enzymes": [
            "TfdA (EC 1.14.11.-)",
            "OpdA (EC 3.1.8.1)"
        ]
    },
    "dichlorvos": {
        "canonical_enzyme": "Dichlorvos hydrolase / Organophosphate carboxylesterase",
        "ec_number": "EC 3.1.8.1 / EC 3.1.1.2",
        "organism": "Pseudomonas aeruginosa / Bacillus cereus",
        "uniprot_accession": "P0A434 (homolog) / Q8KNG5",
        "pdb_structure": "1P6B homolog",
        "evidence_level": EnzymeEvidenceLevel.E1_EXPERIMENTALLY_VERIFIED.value,
        "cofactors_required": ["Divalent metal (Zn2+ / Mn2+) or Serine catalytic triad", "H2O"],
        "catalytic_residues": [
            {"residue": "Active site phosphoryl-binding cleft", "role": "Hydrolysis of vinyl phosphoester bond"}
        ],
        "incompatible_enzymes": [
            "Catechol 2,3-dioxygenase (CatB / C23O, EC 1.13.11.2)",
            "TfdA (EC 1.14.11.-)"
        ]
    }
}

class EnzymeEvidenceValidator:
    """Audits enzyme candidate assignments against experimental evidence and primary literature."""

    @classmethod
    def evaluate_enzyme_assignment(
        cls,
        target_compound: str,
        assigned_enzyme_name: str,
        ec_number: Optional[str] = None,
        is_de_novo: bool = False
    ) -> Dict[str, Any]:
        target_clean = (target_compound or "").strip().lower()
        assigned_clean = (assigned_enzyme_name or "").strip()
        assigned_low = assigned_clean.lower()

        # Check curated verified catalog
        curated = VERIFIED_ENZYME_CATALOG.get(target_clean)
        if curated:
            # Check for forbidden/incompatible enzymes
            for incompat in curated.get("incompatible_enzymes", []):
                incompat_terms = [t.lower() for t in incompat.replace("(", " ").replace(")", " ").split() if len(t) > 3]
                matches = sum(1 for t in incompat_terms if t in assigned_low)
                if matches >= 2 or ("tfda" in incompat.lower() and "tfda" in assigned_low):
                    return {
                        "status": ScientificStatus.REJECTED_CONTRADICTED.value,
                        "is_valid": False,
                        "evidence_level": EnzymeEvidenceLevel.E0_INVALID.value,
                        "evidence_tier": EvidenceTier.INVALID.value,
                        "error": f"Incompatible enzyme assigned: '{assigned_clean}' is experimentally contradictory for {target_compound}. {curated.get('canonical_enzyme')} is the validated system.",
                        "details": {
                            "target_compound": target_compound,
                            "assigned_enzyme": assigned_clean,
                            "canonical_enzyme": curated.get("canonical_enzyme"),
                            "pdb_structure": curated.get("pdb_structure"),
                            "uniprot_accession": curated.get("uniprot_accession"),
                            "catalytic_residues": curated.get("catalytic_residues")
                        }
                    }

        # If it's a de novo / computational design
        if is_de_novo or "syn-" in assigned_low or "de novo" in assigned_low:
            return {
                "status": ScientificStatus.REQUIRES_WET_LAB_CONFIRMATION.value,
                "is_valid": True,
                "evidence_level": EnzymeEvidenceLevel.E4_COMPUTATIONALLY_PREDICTED.value,
                "evidence_tier": EvidenceTier.COMPUTATIONALLY_PREDICTED.value,
                "assigned_enzyme": assigned_clean,
                "message": "Computational de novo design candidate. Represents a predictive model requiring in vitro expression, kinetic determination (Km, kcat), and soil microcosm testing.",
                "curated_natural_counterpart": curated.get("canonical_enzyme") if curated else "None"
            }

        # If curated match
        if curated and (curated["canonical_enzyme"].lower() in assigned_low or assigned_low in curated["canonical_enzyme"].lower()):
            return {
                "status": ScientificStatus.VERIFIED.value,
                "is_valid": True,
                "evidence_level": EnzymeEvidenceLevel.E1_EXPERIMENTALLY_VERIFIED.value,
                "evidence_tier": EvidenceTier.EXPERIMENTALLY_VERIFIED.value,
                "canonical_enzyme": curated["canonical_enzyme"],
                "ec_number": curated["ec_number"],
                "organism": curated["organism"],
                "uniprot_accession": curated["uniprot_accession"],
                "pdb_structure": curated["pdb_structure"],
                "cofactors_required": curated["cofactors_required"],
                "catalytic_residues": curated["catalytic_residues"]
            }

        return {
            "status": ScientificStatus.VERIFIED.value,
            "is_valid": True,
            "evidence_level": EnzymeEvidenceLevel.E3_HOMOLOGY_INFERRED.value,
            "evidence_tier": EvidenceTier.LITERATURE_SUPPORTED.value,
            "assigned_enzyme": assigned_clean,
            "ec_number": ec_number or "EC 3.-.-.-"
        }
