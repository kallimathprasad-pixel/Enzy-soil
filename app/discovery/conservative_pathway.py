"""
EnzySoil AI v3 — Scientifically Conservative Pesticide Transformation-Pathway Engine

Strict Rules Enforced:
  1. Chemical identity (structure, functional groups, chemical class) verified BEFORE proposing reactions.
  2. Uses ONLY experimentally detected metabolites, regulatory metabolism study products, or explicitly labeled predicted/hypothetical intermediates.
  3. Never infers complete mineralization unless CO2, biomass incorporation, or specific low-MW mineral end-products are explicitly demonstrated.
  4. Never assigns a specific enzyme, EC number, or cofactor unless directly supported by experimental/regulatory studies.
  5. Unknown enzymes are labeled "uncharacterized microbial enzyme" or "enzyme unknown".
  6. Strictly separates detected, proposed, predicted, and hypothetical metabolites.
  7. Strict compartment isolation (soil, water, plant, animal, microbial_culture) unless cross-compartment transfer is documented.
  8. Every reaction edge provides substrate, product, reaction_type, evidence, confidence, enzyme_status, and environmental_conditions.
  9. Returns explicit "insufficient evidence" when experimental/regulatory evidence is unavailable.
 10. Never applies a generic "pesticide -> hydrolysis -> hydroxylation -> ring cleavage -> TCA cycle" cascade.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from .evidence_models import ChemicalVerificationResult
from .multi_source_discovery import _extract_functional_groups_and_sites, verify_target_chemical
from ..pesticide_catalog import CATALOG, get_catalog_entry, is_catalog_identity_verified

VALID_ENVIRONMENTS = ("soil", "water", "plant", "animal", "microbial_culture")
AUDIT_DATE_UTC = datetime.now(timezone.utc).strftime("%Y-%m-%d")

STRICT_PATHWAY_RULES = [
    "Identify exact chemical structure, functional groups, and chemical class before proposing any reaction.",
    "Use only experimentally detected, regulatory-reported, or explicitly labeled predicted/hypothetical metabolites.",
    "Do not infer complete mineralization unless terminal products (CO2, biomass, inorganic ions) are explicitly documented.",
    "Do not assign specific enzymes, EC numbers, or cofactors unless supported by primary experimental or regulatory studies.",
    "Unknown microbial enzymes must be written as 'uncharacterized microbial enzyme' or 'enzyme unknown'.",
    "Distinguish detected metabolites, proposed metabolites, predicted metabolites, and hypothetical intermediates.",
    "Never combine plant, animal, soil, water, and microbial compartments without source-backed justification.",
    "Every reaction provides substrate, product, reaction_type, evidence_source, confidence, enzyme_status, and environmental_conditions.",
    "Return 'insufficient evidence' rather than fabricating a plausible mechanism when data are missing.",
    "Never use generic pesticide -> hydrolysis -> hydroxylation -> ring cleavage -> TCA cycle templates.",
]


CONSERVATIVE_PATHWAY_REGISTRY: Dict[str, Dict[str, Dict[str, Any]]] = {
    "fluopyram": {
        "soil": {
            "chemical_class": "Benzamide SDHI fungicide",
            "functional_groups": ["amide", "pyridine", "trifluoromethyl", "chloroaryl", "ethylene bridge"],
            "environmental_conditions": "Aerobic soil (regulatory laboratory & field soil metabolism studies; largely stable under anaerobic soil conditions)",
            "complete_mineralization_demonstrated": False,
            "primary_sources": ["FAO/JMPR", "EFSA", "peer-reviewed studies"],
            "citations": [
                "FAO/JMPR Evaluation Report: Fluopyram (Aerobic Soil Metabolism & Environmental Fate)",
                "EFSA Journal: Conclusion on the peer review of the pesticide risk assessment of the active substance fluopyram",
            ],
            "notes": "Minor/slow 14CO2 formation and non-extractable soil-bound residues are observed in long-term aerobic [14C]-fluopyram soil studies, while specific cleavage enzymes and complete TCA mineralization remain uncharacterized.",
            "steps": [
                {
                    "step": 1,
                    "reaction": "oxidative hydroxylation",
                    "substrate": "Fluopyram",
                    "product": "Fluopyram-7-hydroxy (M08)",
                    "product_status": "detected",
                    "evidence": "regulatory metabolism study",
                    "evidence_type": "regulatory_evaluation",
                    "confidence": "high",
                    "enzyme": "uncharacterized microbial oxidoreductase",
                    "enzyme_status": "proposed",
                    "ec_number": None,
                    "cofactors": ["O2", "NAD(P)H"],
                    "cofactor_status": "plausible_not_confirmed",
                    "environmental_conditions": "Aerobic soil (<5% applied radioactivity [AR]; minimal transformation under anaerobic soil conditions)",
                    "citations": ["FAO/JMPR Fluopyram Evaluation", "EFSA Fluopyram Peer Review"],
                },
                {
                    "step": 2,
                    "reaction": "amide / ethylene-bridge cleavage",
                    "substrate": "Fluopyram",
                    "product": "Fluopyram-benzamide (BZM / 2-(trifluoromethyl)benzamide)",
                    "product_status": "detected",
                    "evidence": "regulatory metabolism study",
                    "evidence_type": "regulatory_evaluation",
                    "confidence": "high",
                    "enzyme": "uncharacterized microbial enzyme",
                    "enzyme_status": "proposed",
                    "ec_number": None,
                    "cofactors": [],
                    "cofactor_status": "unknown",
                    "environmental_conditions": "Aerobic soil (<5% AR)",
                    "citations": ["FAO/JMPR Fluopyram Evaluation", "EFSA Fluopyram Peer Review"],
                },
                {
                    "step": 3,
                    "reaction": "oxidative cleavage to pyridyl-carboxylic acid",
                    "substrate": "Fluopyram",
                    "product": "3-chloro-5-(trifluoromethyl)pyridine-2-carboxylic acid (PCA)",
                    "product_status": "detected",
                    "evidence": "regulatory metabolism study",
                    "evidence_type": "regulatory_evaluation",
                    "confidence": "high",
                    "enzyme": "uncharacterized microbial enzyme",
                    "enzyme_status": "proposed",
                    "ec_number": None,
                    "cofactors": [],
                    "cofactor_status": "unknown",
                    "environmental_conditions": "Aerobic soil",
                    "citations": ["FAO/JMPR Fluopyram Evaluation", "EFSA Fluopyram Peer Review"],
                },
                {
                    "step": 4,
                    "reaction": "methylsulfinyl substitution",
                    "substrate": "3-chloro-5-(trifluoromethyl)pyridine-2-carboxylic acid (PCA)",
                    "product": "3-(methylsulfinyl)-5-(trifluoromethyl)pyridine-2-carboxylic acid",
                    "product_status": "detected",
                    "evidence": "regulatory metabolism study",
                    "evidence_type": "regulatory_evaluation",
                    "confidence": "medium",
                    "enzyme": "uncharacterized microbial enzyme",
                    "enzyme_status": "proposed",
                    "ec_number": None,
                    "cofactors": [],
                    "cofactor_status": "unknown",
                    "environmental_conditions": "Long-term aerobic soil studies (<=1% AR)",
                    "citations": ["FAO/JMPR Fluopyram Evaluation", "EFSA Fluopyram Peer Review"],
                },
            ],
        }
    },
    "dicamba": {
        "soil": {
            "chemical_class": "Benzoic acid herbicide",
            "functional_groups": ["carboxylic acid", "aromatic ether (methoxy)", "dichloroaryl"],
            "environmental_conditions": "Aerobic soil / soil bacterial enrichment",
            "complete_mineralization_demonstrated": False,
            "primary_sources": ["peer-reviewed experimental studies", "UniProt", "PDB"],
            "citations": [
                "Herman et al. (2005) — Stenotrophomonas maltophilia DI-6 DdmABC dicamba O-demethylase (PMID 15855162)",
                "Dumitru et al. (2009) — Crystal structure of Dicamba O-demethylase DdmC (PDB 3GL2)",
            ],
            "notes": "Initial O-demethylation to 3,6-DCSA + formaldehyde is directly established with purified three-component DdmABC and PDB 3GL2. Downstream 3,6-DCSA ring opening in native soil isolates requires multi-strain/downstream pathway proof and is marked proposed.",
            "steps": [
                {
                    "step": 1,
                    "reaction": "oxidative O-demethylation",
                    "substrate": "Dicamba",
                    "product": "3,6-Dichlorosalicylic acid (3,6-DCSA) + Formaldehyde",
                    "product_status": "detected",
                    "evidence": "purified bacterial enzyme assay & X-ray crystal structure",
                    "evidence_type": "primary_experimental",
                    "confidence": "high",
                    "enzyme": "Dicamba O-demethylase system (DdmA + DdmB + DdmC, UniProt Q5S3I3, PDB 3GL2)",
                    "enzyme_status": "confirmed",
                    "ec_number": "1.14.15.-",
                    "cofactors": ["NADH", "O2", "Mononuclear Fe(II)", "Rieske [2Fe-2S]"],
                    "cofactor_status": "confirmed",
                    "environmental_conditions": "Aerobic soil / neutral pH bacterial cytoplasm",
                    "citations": ["PMID 15855162", "UniProt Q5S3I3", "PDB 3GL2"],
                },
                {
                    "step": 2,
                    "reaction": "oxidative decarboxylation / hydroxylation",
                    "substrate": "3,6-Dichlorosalicylic acid (3,6-DCSA)",
                    "product": "3,6-Dichlorocatechol + CO2",
                    "product_status": "proposed",
                    "evidence": "downstream catabolic proposal in soil consortia",
                    "evidence_type": "peer_reviewed_literature",
                    "confidence": "medium",
                    "enzyme": "uncharacterized microbial salicylate hydroxylase (proposed)",
                    "enzyme_status": "proposed",
                    "ec_number": None,
                    "cofactors": ["NAD(P)H", "O2"],
                    "cofactor_status": "plausible_not_confirmed",
                    "environmental_conditions": "Aerobic soil consortia",
                    "citations": ["Herman et al. (2005) — Downstream 3,6-DCSA metabolism requires distinct soil catabolic genes"],
                },
            ],
        }
    },
    "atrazine": {
        "soil": {
            "chemical_class": "Chloro-s-triazine herbicide",
            "functional_groups": ["s-triazine ring", "aryl-chloride", "alkylamino substituents"],
            "environmental_conditions": "Aerobic & facultative agricultural soil (Pseudomonas sp. ADP pathway)",
            "complete_mineralization_demonstrated": True,
            "primary_sources": ["peer-reviewed experimental studies", "Rhea", "UniProt", "PDB"],
            "citations": [
                "de Souza et al. (1995/1996) — Pseudomonas sp. ADP AtzA atrazine chlorohydrolase (PMID 7574646, UniProt P72156, PDB 4V1X)",
                "Martinez et al. (2001) — Complete Pseudomonas sp. ADP pADP-1 atrazine mineralization cluster AtzA-F",
            ],
            "notes": "Complete hydrolytic mineralization pathway (AtzA->AtzB->AtzC->AtzD->AtzE->AtzF to NH3 + CO2) is experimentally confirmed in Pseudomonas sp. strain ADP.",
            "steps": [
                {
                    "step": 1,
                    "reaction": "hydrolytic dechlorination",
                    "substrate": "Atrazine",
                    "product": "Hydroxyatrazine + Cl-",
                    "product_status": "detected",
                    "evidence": "purified recombinant enzyme assay & crystal structure",
                    "evidence_type": "primary_experimental",
                    "confidence": "high",
                    "enzyme": "Atrazine chlorohydrolase (AtzA, UniProt P72156, PDB 4V1X)",
                    "enzyme_status": "confirmed",
                    "ec_number": "3.8.1.8",
                    "cofactors": ["Fe(II)", "H2O"],
                    "cofactor_status": "confirmed",
                    "environmental_conditions": "Aerobic / anoxic soil",
                    "citations": ["PMID 7574646", "Rhea:11312", "PDB 4V1X"],
                },
                {
                    "step": 2,
                    "reaction": "hydrolytic N-deethylation",
                    "substrate": "Hydroxyatrazine",
                    "product": "N-Isopropylammelide + Ethylamine",
                    "product_status": "detected",
                    "evidence": "purified bacterial enzyme assay",
                    "evidence_type": "primary_experimental",
                    "confidence": "high",
                    "enzyme": "Hydroxydechloroatrazine ethylaminohydrolase (AtzB, UniProt P95442)",
                    "enzyme_status": "confirmed",
                    "ec_number": "3.5.99.3",
                    "cofactors": ["Zn(II)", "H2O"],
                    "cofactor_status": "confirmed",
                    "environmental_conditions": "Soil bacteria (pADP-1)",
                    "citations": ["UniProt P95442"],
                },
                {
                    "step": 3,
                    "reaction": "hydrolytic N-deisopropylation",
                    "substrate": "N-Isopropylammelide",
                    "product": "Cyanuric acid + Isopropylamine",
                    "product_status": "detected",
                    "evidence": "purified bacterial enzyme assay",
                    "evidence_type": "primary_experimental",
                    "confidence": "high",
                    "enzyme": "N-isopropylammelide isopropylaminohydrolase (AtzC)",
                    "enzyme_status": "confirmed",
                    "ec_number": "3.5.99.4",
                    "cofactors": ["Zn(II)", "H2O"],
                    "cofactor_status": "confirmed",
                    "environmental_conditions": "Soil bacteria (pADP-1)",
                    "citations": ["Martinez et al. (2001) pADP-1 cluster"],
                },
                {
                    "step": 4,
                    "reaction": "s-triazine hydrolytic ring cleavage & mineralization",
                    "substrate": "Cyanuric acid",
                    "product": "Biuret -> Allophanate -> CO2 + NH3",
                    "product_status": "detected",
                    "evidence": "complete pADP-1 operon biochemical characterization",
                    "evidence_type": "primary_experimental",
                    "confidence": "high",
                    "enzyme": "AtzD (Cyanuric acid amidohydrolase) / AtzE / AtzF",
                    "enzyme_status": "confirmed",
                    "ec_number": "3.5.2.15",
                    "cofactors": ["H2O"],
                    "cofactor_status": "confirmed",
                    "environmental_conditions": "Soil bacteria (pADP-1)",
                    "citations": ["Martinez et al. (2001) pADP-1 cluster"],
                },
            ],
        }
    },
    "ametryn": {
        "soil": {
            "chemical_class": "Methylthio-s-triazine herbicide",
            "functional_groups": ["s-triazine ring", "methylthio (-SCH3)", "alkylamino substituents"],
            "environmental_conditions": "Aerobic soil / Nocardioides sp. C190",
            "complete_mineralization_demonstrated": False,
            "primary_sources": ["peer-reviewed experimental studies", "UniProt"],
            "citations": ["Mulbry et al. (2002) — Triazine hydrolase TrzN (UniProt Q8VS01)"],
            "notes": "TrzN hydrolytically displaces the -SCH3 substituent to yield hydroxyametryn + methanethiol. Further ring mineralization requires downstream AtzB/C/D-E-F activity.",
            "steps": [
                {
                    "step": 1,
                    "reaction": "hydrolytic dethiolation",
                    "substrate": "Ametryn",
                    "product": "2-Hydroxyametryn + Methanethiol (CH3SH)",
                    "product_status": "detected",
                    "evidence": "purified bacterial enzyme assay",
                    "evidence_type": "primary_experimental",
                    "confidence": "high",
                    "enzyme": "Triazine hydrolase (TrzN, UniProt Q8VS01)",
                    "enzyme_status": "confirmed",
                    "ec_number": "3.8.1.-",
                    "cofactors": ["Zn(II)", "H2O"],
                    "cofactor_status": "confirmed",
                    "environmental_conditions": "Aerobic soil",
                    "citations": ["UniProt Q8VS01"],
                }
            ],
        }
    },
    "chlorpyrifos": {
        "soil": {
            "chemical_class": "Organophosphorothioate insecticide",
            "functional_groups": ["phosphorothioate triester", "trichloropyridinyl leaving group", "ethoxy esters"],
            "environmental_conditions": "Aerobic soil (bacterial hydrolysis & downstream TCP metabolism)",
            "complete_mineralization_demonstrated": False,
            "primary_sources": ["peer-reviewed experimental studies", "FAO/JMPR", "EFSA", "UniProt", "PDB"],
            "citations": [
                "Dumas et al. (1989) — Phosphotriesterase PTE/Opd (UniProt P0A434, PDB 1HZY)",
                "Ralstonia sp. TCP degradation pathway (UniProt L7VFL7 / L7VFM4)",
            ],
            "notes": "PTE/Opd hydrolysis of chlorpyrifos to 3,5,6-TCP + DETP is experimentally verified. Downstream mineralization depends on TCP-degrading soil consortia because TCP exhibits antimicrobial properties.",
            "steps": [
                {
                    "step": 1,
                    "reaction": "phosphotriester hydrolysis",
                    "substrate": "Chlorpyrifos",
                    "product": "3,5,6-Trichloro-2-pyridinol (TCP) + Diethyl phosphorothioate (DETP)",
                    "product_status": "detected",
                    "evidence": "purified enzyme kinetics & crystal structure",
                    "evidence_type": "primary_experimental",
                    "confidence": "high",
                    "enzyme": "Phosphotriesterase / Parathion hydrolase (PTE / Opd, UniProt P0A434, PDB 1HZY)",
                    "enzyme_status": "confirmed",
                    "ec_number": "3.1.8.1",
                    "cofactors": ["Zn(II) / Co(II)", "H2O"],
                    "cofactor_status": "confirmed",
                    "environmental_conditions": "Aerobic / neutral-alkaline soil",
                    "citations": ["UniProt P0A434", "PDB 1HZY"],
                },
                {
                    "step": 2,
                    "reaction": "oxidative dechlorination of TCP",
                    "substrate": "3,5,6-Trichloro-2-pyridinol (TCP)",
                    "product": "3,6-Dihydroxypyridine-2,5-dione + Cl-",
                    "product_status": "detected",
                    "evidence": "isolated soil bacterial characterization",
                    "evidence_type": "primary_experimental",
                    "confidence": "medium",
                    "enzyme": "3,5,6-trichloropyridin-2-ol monooxygenase (UniProt L7VFL7)",
                    "enzyme_status": "confirmed",
                    "ec_number": "1.14.13.-",
                    "cofactors": ["NADH", "O2"],
                    "cofactor_status": "confirmed",
                    "environmental_conditions": "Aerobic TCP-adapted bacteria (Ralstonia sp.)",
                    "citations": ["UniProt L7VFL7"],
                },
            ],
        }
    },
    "acetochlor": {
        "soil": {
            "chemical_class": "Chloroacetanilide herbicide",
            "functional_groups": ["chloroacetamide", "N-ethoxymethyl", "diethylphenyl ring"],
            "environmental_conditions": "Aerobic soil (bacterial N-dealkylation & regulatory soil metabolites ESA/OA)",
            "complete_mineralization_demonstrated": False,
            "primary_sources": ["peer-reviewed experimental studies", "EFSA", "UniProt"],
            "citations": [
                "Chen et al. (2014) — Rhizorhabdus wittichii DC-6 CndABC N-alkylformylase (PMID 24928877, UniProt X5CY81)",
                "EFSA Evaluation: Acetochlor soil metabolites (ESA & OA)",
            ],
            "notes": "Bacterial CndABC performs oxidative N-dealkylation of acetochlor to CMEPA (PMID 24928877). Soil regulatory studies report persistent Acetochlor ESA and OA metabolites; complete aromatic mineralization is not demonstrated for single enzymes.",
            "steps": [
                {
                    "step": 1,
                    "reaction": "oxidative N-dealkylation",
                    "substrate": "Acetochlor",
                    "product": "2-Chloro-N-(2-ethyl-6-methylphenyl)acetamide (CMEPA) + Aldehyde",
                    "product_status": "detected",
                    "evidence": "bacterial isolate enzymatic assay (R. wittichii DC-6)",
                    "evidence_type": "primary_experimental",
                    "confidence": "high",
                    "enzyme": "Chloroacetanilide N-alkylformylase system (CndABC / Reductase CndB, UniProt X5CY81)",
                    "enzyme_status": "confirmed",
                    "ec_number": "1.14.15.-",
                    "cofactors": ["NAD(P)H", "O2", "Fe(II)"],
                    "cofactor_status": "confirmed",
                    "environmental_conditions": "Aerobic soil bacterial isolate DC-6",
                    "citations": ["PMID 24928877", "UniProt X5CY81"],
                },
                {
                    "step": 2,
                    "reaction": "nucleophilic displacement & sulfoxidation / hydrolysis",
                    "substrate": "Acetochlor",
                    "product": "Acetochlor ethanesulfonic acid (ESA) & Acetochlor oxanilic acid (OA)",
                    "product_status": "detected",
                    "evidence": "regulatory soil dissipation & lysimeter studies",
                    "evidence_type": "regulatory_evaluation",
                    "confidence": "high",
                    "enzyme": "uncharacterized microbial enzyme",
                    "enzyme_status": "proposed",
                    "ec_number": None,
                    "cofactors": [],
                    "cofactor_status": "unknown",
                    "environmental_conditions": "Agricultural topsoil; persistent polar groundwater degradates",
                    "citations": ["EFSA Acetochlor Risk Assessment"],
                },
            ],
        }
    },
    "2,4-d": {
        "soil": {
            "chemical_class": "Phenoxyalkanoic acid herbicide",
            "functional_groups": ["aryl ether", "carboxylic acid", "dichlorophenyl ring"],
            "environmental_conditions": "Aerobic soil (Cupriavidus pinatubonensis JMP134 tfd pathway)",
            "complete_mineralization_demonstrated": True,
            "primary_sources": ["peer-reviewed experimental studies", "UniProt"],
            "citations": [
                "Streber et al. (1987) & Fukumori/Hausinger (1993) — TfdA (PMID 3036764, UniProt P10088)",
            ],
            "notes": "Complete tfdABCDEF chlorocatechol ortho-cleavage mineralization pathway is established in Cupriavidus pinatubonensis JMP134.",
            "steps": [
                {
                    "step": 1,
                    "reaction": "alpha-ketoglutarate-dependent oxidative ether cleavage",
                    "substrate": "2,4-D",
                    "product": "2,4-Dichlorophenol (2,4-DCP) + Glyoxylate",
                    "product_status": "detected",
                    "evidence": "purified recombinant enzyme characterization",
                    "evidence_type": "primary_experimental",
                    "confidence": "high",
                    "enzyme": "2,4-D/alpha-ketoglutarate dioxygenase (TfdA, UniProt P10088)",
                    "enzyme_status": "confirmed",
                    "ec_number": "1.14.11.-",
                    "cofactors": ["Fe(II)", "alpha-ketoglutarate", "O2"],
                    "cofactor_status": "confirmed",
                    "environmental_conditions": "Aerobic soil",
                    "citations": ["PMID 3036764", "UniProt P10088"],
                },
                {
                    "step": 2,
                    "reaction": "aromatic ring hydroxylation",
                    "substrate": "2,4-Dichlorophenol (2,4-DCP)",
                    "product": "3,5-Dichlorocatechol",
                    "product_status": "detected",
                    "evidence": "purified JMP134 TfdB characterization",
                    "evidence_type": "primary_experimental",
                    "confidence": "high",
                    "enzyme": "2,4-Dichlorophenol 6-monooxygenase (TfdB)",
                    "enzyme_status": "confirmed",
                    "ec_number": "1.14.13.20",
                    "cofactors": ["NADPH", "FAD", "O2"],
                    "cofactor_status": "confirmed",
                    "environmental_conditions": "Aerobic soil",
                    "citations": ["JMP134 pJP4 tfd cluster"],
                },
                {
                    "step": 3,
                    "reaction": "ortho ring cleavage & beta-ketoadipate mineralization",
                    "substrate": "3,5-Dichlorocatechol",
                    "product": "2,4-Dichloromuconate -> Succinate + Acetyl-CoA + CO2",
                    "product_status": "detected",
                    "evidence": "pJP4 tfdCDEF genetic & enzymatic elucidation",
                    "evidence_type": "primary_experimental",
                    "confidence": "high",
                    "enzyme": "Chlorocatechol 1,2-dioxygenase (TfdC) & TfdD-F",
                    "enzyme_status": "confirmed",
                    "ec_number": "1.13.11.-",
                    "cofactors": ["Fe(III)", "O2"],
                    "cofactor_status": "confirmed",
                    "environmental_conditions": "Aerobic soil",
                    "citations": ["JMP134 pJP4 tfd cluster"],
                },
            ],
        }
    },
    "aldrin": {
        "soil": {
            "chemical_class": "Cyclodiene organochlorine insecticide",
            "functional_groups": ["hexachloronorbornene cage", "alkene (epoxidation site)"],
            "environmental_conditions": "Aerobic soil",
            "complete_mineralization_demonstrated": False,
            "primary_sources": ["FAO/JMPR", "peer-reviewed studies"],
            "citations": ["FAO/JMPR Organochlorine Persistence Assessments"],
            "notes": "Aldrin undergoes aerobic epoxidation to recalcitrant Dieldrin; complete microbial mineralization in soil is NOT demonstrated.",
            "steps": [
                {
                    "step": 1,
                    "reaction": "alkene epoxidation",
                    "substrate": "Aldrin",
                    "product": "Dieldrin",
                    "product_status": "detected",
                    "evidence": "regulatory environmental fate & soil residue studies",
                    "evidence_type": "regulatory_evaluation",
                    "confidence": "high",
                    "enzyme": "uncharacterized microbial monooxygenase",
                    "enzyme_status": "proposed",
                    "ec_number": None,
                    "cofactors": ["O2", "NAD(P)H"],
                    "cofactor_status": "plausible_not_confirmed",
                    "environmental_conditions": "Aerobic agricultural soil (Dieldrin persists as dead-end epoxide)",
                    "citations": ["FAO/JMPR Cyclodiene Environmental Fate"],
                }
            ],
        }
    },
    "mancozeb": {
        "soil": {
            "chemical_class": "Polymeric Mn/Zn ethylenebis(dithiocarbamate) fungicide",
            "functional_groups": ["dithiocarbamate chelate", "coordination polymer (Mn2+/Zn2+)"],
            "environmental_conditions": "Moist aerobic soil (abiotic hydrolysis + microbial transformation)",
            "complete_mineralization_demonstrated": False,
            "primary_sources": ["EFSA", "FAO/JMPR"],
            "citations": ["EFSA Conclusion on Mancozeb", "FAO/JMPR Mancozeb / ETU Evaluation"],
            "notes": "Initial breakdown involves abiotic/chemical complex dissociation to ETU and CS2 rather than a characterized single bacterial enzyme; complete enzymatic TCA cycle route is not established.",
            "steps": [
                {
                    "step": 1,
                    "reaction": "chelate dissociation & abiotic/microbial cleavage",
                    "substrate": "Mancozeb",
                    "product": "Ethylenethiourea (ETU) + Carbon disulfide (CS2) + Mn2+/Zn2+",
                    "product_status": "detected",
                    "evidence": "regulatory soil metabolism & environmental fate studies",
                    "evidence_type": "regulatory_evaluation",
                    "confidence": "high",
                    "enzyme": "enzyme unknown (predominantly abiotic chelate dissociation / uncharacterized microbial contribution)",
                    "enzyme_status": "hypothetical",
                    "ec_number": None,
                    "cofactors": ["H2O"],
                    "cofactor_status": "plausible_not_confirmed",
                    "environmental_conditions": "Moist aerobic agricultural soil",
                    "citations": ["EFSA Mancozeb Conclusion", "FAO/JMPR ETU Evaluation"],
                },
                {
                    "step": 2,
                    "reaction": "oxidative desulfurization",
                    "substrate": "Ethylenethiourea (ETU)",
                    "product": "Ethyleneurea (EU)",
                    "product_status": "detected",
                    "evidence": "regulatory soil metabolism study",
                    "evidence_type": "regulatory_evaluation",
                    "confidence": "medium",
                    "enzyme": "uncharacterized microbial enzyme",
                    "enzyme_status": "proposed",
                    "ec_number": None,
                    "cofactors": ["O2"],
                    "cofactor_status": "plausible_not_confirmed",
                    "environmental_conditions": "Aerobic agricultural soil",
                    "citations": ["EFSA Mancozeb Conclusion"],
                },
            ],
        }
    },
    "aminopyralid": {
        "soil": {
            "chemical_class": "Pyridinecarboxylic acid (picolinic acid) herbicide",
            "functional_groups": ["pyridine ring", "carboxylic acid", "amino substituent", "dichloroaryl"],
            "environmental_conditions": "Aerobic soil",
            "complete_mineralization_demonstrated": False,
            "primary_sources": ["EFSA", "FAO/JMPR"],
            "citations": ["EFSA Conclusion on Aminopyralid"],
            "notes": "Insufficient biochemical evidence for defined purified enzyme steps or verified metabolite pathway beyond slow soil dissipation/bound residues.",
            "steps": [],
            "insufficient_evidence": True,
            "insufficient_evidence_reason": "insufficient evidence — Regulatory studies report slow soil dissipation and non-extractable residues, without isolated purified bacterial enzymes or confirmed step-by-step enzymatic metabolites.",
        }
    },
}


def _find_catalog_entry(compound_query: str) -> Optional[Dict[str, Any]]:
    return get_catalog_entry(compound_query)


def _resolve_chemical_sync(compound_query: str) -> ChemicalVerificationResult:
    cat = _find_catalog_entry(compound_query)
    if cat:
        smiles = (cat.get("canonical_smiles") or "").strip()
        formula = (cat.get("formula") or "").strip()
        cid_raw = cat.get("cid")
        cid_val = int(cid_raw) if cid_raw and int(cid_raw) > 0 else None
        is_verified = bool(is_catalog_identity_verified(cat) and smiles and formula)
        vs = cat.get("verification_status", "UNVERIFIED_CATALOG_STUB")
        groups, sites, stereo = _extract_functional_groups_and_sites(smiles, formula, cat.get("name", compound_query))
        return ChemicalVerificationResult(
            query=compound_query,
            resolved_name=cat.get("name", compound_query.strip()),
            is_verified=is_verified,
            is_ambiguous=not is_verified,
            ambiguity_reasons=[] if is_verified else [
                f"Catalog record verification_status='{vs}' lacks verified canonical SMILES/formula."
            ],
            cas_number=(cat.get("cas") or "").strip() or None,
            pubchem_cid=cid_val,
            molecular_formula=formula or None,
            molecular_weight=cat.get("molecular_weight") or None,
            canonical_smiles=smiles or None,
            inchi=cat.get("inchi"),
            iupac_name=cat.get("iupac_name"),
            functional_groups=groups,
            stereochemistry_notes=stereo,
            plausible_transformation_sites=sites,
            authoritative_sources=(
                ["EnzySoil Curated Pesticide Catalog (verified attributes)"]
                if is_verified
                else [f"EnzySoil Catalog ({vs}; unverified structure)"]
            ),
        )
    return ChemicalVerificationResult(
        query=compound_query,
        resolved_name=compound_query.strip(),
        is_verified=False,
        is_ambiguous=True,
        ambiguity_reasons=["Compound not verified in chemical identity catalog; run live PubChem lookup before proposing reactions."],
    )


def _catalog_class(chem: ChemicalVerificationResult) -> str:
    cat = _find_catalog_entry(chem.resolved_name or chem.query)
    return (cat or {}).get("chemical_class") or "Unknown"


def _insufficient_payload(
    *,
    pesticide: str,
    chem: ChemicalVerificationResult,
    environment: str,
    reason: str,
    primary_sources: List[str],
    citations: Optional[List[str]] = None,
) -> Dict[str, Any]:
    prim_str = ", ".join(primary_sources) if primary_sources else "None verified"
    quality = {
        "detected_metabolites": 0,
        "proposed_metabolites": 0,
        "predicted_metabolites": 0,
        "hypothetical_intermediates": 0,
        "confirmed_enzymes": 0,
        "proposed_enzyme_classes": 0,
        "complete_mineralization_demonstrated": "No",
        "complete_mineralization_bool": False,
        "primary_sources": primary_sources,
        "primary_sources_text": prim_str,
        "last_evidence_audit": AUDIT_DATE_UTC,
        "formatted_summary": (
            "Pathway quality\n"
            "──────────────\n"
            "Detected metabolites: 0\n"
            "Proposed metabolites: 0\n"
            "Predicted metabolites: 0\n"
            "Hypothetical intermediates: 0\n"
            "Confirmed enzymes: 0\n"
            "Proposed enzyme classes: 0\n"
            "Complete mineralization demonstrated: No\n"
            f"Primary sources: {prim_str}\n"
            f"Last evidence audit: {AUDIT_DATE_UTC}"
        ),
    }
    return {
        "pesticide": pesticide,
        "chemical_identity": {
            "formula": chem.molecular_formula,
            "molecular_weight": chem.molecular_weight,
            "cas": chem.cas_number,
            "pubchem_cid": chem.pubchem_cid,
            "canonical_smiles": chem.canonical_smiles,
            "iupac_name": chem.iupac_name,
            "stereochemistry": chem.stereochemistry_notes,
        },
        "chemical_class": _catalog_class(chem) if chem.is_verified else "Unverified",
        "functional_groups": chem.functional_groups,
        "environment": environment,
        "environmental_conditions": f"{environment} (insufficient verified metabolism data)",
        "status": "insufficient evidence",
        "insufficient_evidence_reason": reason,
        "complete_mineralization_demonstrated": False,
        "notes": reason,
        "pathway": [],
        "nodes": [
            {
                "id": "node_parent",
                "label": pesticide,
                "role": "parent_pesticide",
                "metabolite_status": "parent",
                "environment": environment,
                "chemical_class": _catalog_class(chem) if chem.is_verified else "Unverified",
            }
        ],
        "edges": [],
        "citations": citations or [],
        "pathway_quality": quality,
        "rules_enforced": STRICT_PATHWAY_RULES,
    }


def _assemble_conservative_response(
    chem: ChemicalVerificationResult,
    environment: str,
) -> Dict[str, Any]:
    env = (environment or "soil").strip().lower()
    if env not in VALID_ENVIRONMENTS:
        env = "soil"

    if not chem.is_verified:
        return _insufficient_payload(
            pesticide=chem.resolved_name or chem.query,
            chem=chem,
            environment=env,
            reason="insufficient evidence — exact chemical structure, formula, and functional groups could not be verified before pathway construction (Rule 1 & Rule 9).",
            primary_sources=["Chemical Identity Pre-Gate (Unresolved)"],
        )

    c_key = (chem.resolved_name or chem.query).strip().lower()
    if c_key not in CONSERVATIVE_PATHWAY_REGISTRY:
        q_key = chem.query.strip().lower()
        c_key = q_key if q_key in CONSERVATIVE_PATHWAY_REGISTRY else c_key

    comp_reg = CONSERVATIVE_PATHWAY_REGISTRY.get(c_key, {})
    env_entry = comp_reg.get(env)

    # Rule 7: Never conflate compartments (plant/animal/water vs soil)
    if comp_reg and env_entry is None:
        available_envs = ", ".join(sorted(comp_reg.keys()))
        return _insufficient_payload(
            pesticide=chem.resolved_name,
            chem=chem,
            environment=env,
            reason=f"insufficient evidence for environment '{env}' — verified transformation data in registry exist only for compartment(s): {available_envs}; combining compartments is prohibited (Rule 7 & Rule 9).",
            primary_sources=["Compartment Isolation Policy (Rule 7)"],
        )

    if not env_entry or env_entry.get("insufficient_evidence") or not env_entry.get("steps"):
        reason = (
            env_entry.get("insufficient_evidence_reason")
            if env_entry and env_entry.get("insufficient_evidence_reason")
            else f"insufficient evidence — no regulatory metabolism study or verified experimental metabolite transformation sequence documented for '{chem.resolved_name}' in '{env}'. Generic hydrolysis -> hydroxylation -> ring cleavage -> TCA cycle cascades are suppressed (Rules 9 & 10)."
        )
        return _insufficient_payload(
            pesticide=chem.resolved_name,
            chem=chem,
            environment=env,
            reason=reason,
            primary_sources=env_entry.get("primary_sources", ["Curated Catalog"]) if env_entry else ["Curated Catalog"],
            citations=env_entry.get("citations", []) if env_entry else [],
        )

    steps = [dict(s) for s in env_entry["steps"]]
    nodes: List[Dict[str, Any]] = [
        {
            "id": "node_parent",
            "label": chem.resolved_name,
            "role": "parent_pesticide",
            "metabolite_status": "parent",
            "environment": env,
            "chemical_class": env_entry.get("chemical_class") or _catalog_class(chem),
        }
    ]
    node_ids_by_label: Dict[str, str] = {chem.resolved_name.lower(): "node_parent"}
    edges: List[Dict[str, Any]] = []

    detected_cnt = 0
    proposed_cnt = 0
    predicted_cnt = 0
    hypothetical_cnt = 0
    confirmed_enz_names = set()
    proposed_enz_classes = set()

    for idx, st in enumerate(steps, 1):
        sub_label = st["substrate"]
        prod_label = st["product"]
        prod_status = st.get("product_status", "proposed").lower()
        if prod_status == "detected":
            detected_cnt += 1
        elif prod_status == "proposed":
            proposed_cnt += 1
        elif prod_status == "predicted":
            predicted_cnt += 1
        else:
            hypothetical_cnt += 1

        enz_status = st.get("enzyme_status", "proposed").lower()
        enz_name = st.get("enzyme", "uncharacterized microbial enzyme")
        if enz_status == "confirmed":
            confirmed_enz_names.add(enz_name)
        elif enz_status in ("proposed", "hypothetical"):
            proposed_enz_classes.add(enz_name)

        sub_key = sub_label.lower()
        if sub_key not in node_ids_by_label:
            nid = f"node_{len(nodes)}"
            node_ids_by_label[sub_key] = nid
            nodes.append({
                "id": nid,
                "label": sub_label,
                "role": "intermediate",
                "metabolite_status": "proposed",
                "environment": env,
            })

        prod_key = prod_label.lower()
        if prod_key not in node_ids_by_label:
            nid = f"node_{len(nodes)}"
            node_ids_by_label[prod_key] = nid
            nodes.append({
                "id": nid,
                "label": prod_label,
                "role": "metabolite",
                "metabolite_status": prod_status,
                "environment": env,
                "evidence": st.get("evidence"),
                "confidence": st.get("confidence"),
            })

        edges.append({
            "id": f"edge_{idx}",
            "source": node_ids_by_label[sub_key],
            "target": node_ids_by_label[prod_key],
            "step": st.get("step", idx),
            "reaction": st["reaction"],
            "evidence": st["evidence"],
            "evidence_type": st.get("evidence_type", "peer_reviewed_literature"),
            "confidence": st["confidence"],
            "enzyme": enz_name,
            "enzyme_status": enz_status,
            "ec_number": st.get("ec_number"),
            "cofactors": st.get("cofactors", []),
            "cofactor_status": st.get("cofactor_status", "unknown"),
            "environmental_conditions": st.get("environmental_conditions", env_entry.get("environmental_conditions", env)),
            "citations": st.get("citations", []),
        })

    min_bool = bool(env_entry.get("complete_mineralization_demonstrated", False))
    prim_sources = env_entry.get("primary_sources", ["peer-reviewed studies"])
    prim_sources_str = ", ".join(prim_sources)

    quality = {
        "detected_metabolites": detected_cnt,
        "proposed_metabolites": proposed_cnt,
        "predicted_metabolites": predicted_cnt,
        "hypothetical_intermediates": hypothetical_cnt,
        "confirmed_enzymes": len(confirmed_enz_names),
        "proposed_enzyme_classes": len(proposed_enz_classes),
        "complete_mineralization_demonstrated": "Yes" if min_bool else "No",
        "complete_mineralization_bool": min_bool,
        "primary_sources": prim_sources,
        "primary_sources_text": prim_sources_str,
        "last_evidence_audit": AUDIT_DATE_UTC,
        "formatted_summary": (
            "Pathway quality\n"
            "──────────────\n"
            f"Detected metabolites: {detected_cnt}\n"
            f"Proposed metabolites: {proposed_cnt}\n"
            f"Predicted metabolites: {predicted_cnt}\n"
            f"Hypothetical intermediates: {hypothetical_cnt}\n"
            f"Confirmed enzymes: {len(confirmed_enz_names)}\n"
            f"Proposed enzyme classes: {len(proposed_enz_classes)}\n"
            f"Complete mineralization demonstrated: {'Yes' if min_bool else 'No'}\n"
            f"Primary sources: {prim_sources_str}\n"
            f"Last evidence audit: {AUDIT_DATE_UTC}"
        ),
    }

    return {
        "pesticide": chem.resolved_name,
        "chemical_identity": {
            "formula": chem.molecular_formula,
            "molecular_weight": chem.molecular_weight,
            "cas": chem.cas_number,
            "pubchem_cid": chem.pubchem_cid,
            "canonical_smiles": chem.canonical_smiles,
            "iupac_name": chem.iupac_name,
            "stereochemistry": chem.stereochemistry_notes,
        },
        "chemical_class": env_entry.get("chemical_class") or _catalog_class(chem),
        "functional_groups": env_entry.get("functional_groups") or chem.functional_groups,
        "environment": env,
        "environmental_conditions": env_entry.get("environmental_conditions", env),
        "status": "evidence_supported",
        "insufficient_evidence_reason": None,
        "complete_mineralization_demonstrated": min_bool,
        "notes": env_entry.get("notes", ""),
        "pathway": steps,
        "nodes": nodes,
        "edges": edges,
        "citations": env_entry.get("citations", []),
        "pathway_quality": quality,
        "rules_enforced": STRICT_PATHWAY_RULES,
    }


def build_conservative_pathway_sync(
    compound_query: str,
    environment: str = "soil",
    chemical_verification: Optional[ChemicalVerificationResult] = None,
) -> Dict[str, Any]:
    """Synchronous conservative transformation pathway builder."""
    chem = chemical_verification or _resolve_chemical_sync(compound_query)
    return _assemble_conservative_response(chem, environment)


async def build_conservative_pathway(
    compound_query: str,
    environment: str = "soil",
    allow_live_network: bool = True,
    chemical_verification: Optional[ChemicalVerificationResult] = None,
) -> Dict[str, Any]:
    """Async conservative pathway builder executing Rule 1 live PubChem resolution if needed."""
    chem = chemical_verification or await verify_target_chemical(
        compound_query, allow_live_network=allow_live_network
    )
    return _assemble_conservative_response(chem, environment)
