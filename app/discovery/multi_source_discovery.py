"""
EnzySoil AI v3 — Multi-Source Evidence-Driven Natural Enzyme Discovery (Part 1 & Part 2)

Implements:
  A. Pre-discovery Chemical Verification Gate (with PubChem live verification + catalog cross-check)
  B. Real async multi-source queries across PubMed, Europe PMC, UniProt, Rhea, M-CSA, KEGG, RCSB PDB,
     honest BRENDA auth reporting, and verified anchor curation (strictly tracking coverage & outages).
  C. Strict 7-tier evidence filtering rejecting secondary-review-as-experimental, plant safener-as-bacterial,
     organism-as-enzyme conflations, and analogue-as-direct target substrate errors.
  D. Strict 6-class candidate classification + 15-field Natural Enzyme Card generation with kinetic separation.
"""

from __future__ import annotations

import asyncio
import logging
import os
import re
import time
import urllib.parse
from datetime import datetime, timezone
from typing import Any, Callable, Dict, List, Optional, Tuple

import httpx

from .evidence_models import (
    ProvenanceLabel,
    EvidenceTier7,
    CandidateClass6,
    ReactionOutcomeType,
    ChemicalVerificationResult,
    SourceQueryRecord,
    DiscoverySearchAudit,
    KineticMeasurement,
    NaturalEnzyme15FieldCard,
)
from ..catalytic_engine import CURATED_CATALYTIC_RESIDUES
from ..scientific_integrity_engine.citation_validator import VERIFIED_LITERATURE_REGISTRY
from ..universal.chemical_identity_resolver import resolve_identity

logger = logging.getLogger("enzysoil.discovery.multi_source")

HTTP_HEADERS = {"User-Agent": "EnzySoil-AI/3.0 (scientific-evidence-discovery)"}

# Verified primary-evidence anchor enzymes ONLY where identity, UniProt accession, EC,
# catalytic residues, and primary literature were verified against live authoritative DBs.
# NOTE: Acetochlor ZmGSTF1 (P12653 / PDB 1AXD) is tagged explicitly as PLANT_TOLERANCE_CONJUGATION
# (Eukaryota / Plantae) and NEVER classified as DIRECTLY_VERIFIED bacterial catabolism.
VERIFIED_CURATED_ANCHORS: Dict[str, List[Dict[str, Any]]] = {
    "dicamba": [
        {
            "enzyme_name": "Dicamba O-demethylase (DdmC / DMO three-component Rieske oxygenase)",
            "ec_number": "1.14.15.-",
            "uniprot_accession": "Q5S3I3",
            "organism_and_strain": "Stenotrophomonas maltophilia strain DI-6",
            "taxonomy_domain": "Bacteria",
            "experimentally_verified_substrate": "Dicamba (3,6-dichloro-2-methoxybenzoic acid)",
            "is_exact_target_substrate": True,
            "reaction_equation": "Dicamba + NADH + H+ + O2 -> 3,6-dichlorosalicylic acid (3,6-DCSA) + formaldehyde + NAD+ + H2O",
            "products": ["3,6-Dichlorosalicylic acid (3,6-DCSA)", "Formaldehyde"],
            "catalytic_mechanism": "Three-component Rieske [2Fe-2S] non-heme mononuclear Fe(II) oxidative O-demethylation (reductase DdmA + ferredoxin DdmB + oxygenase trimer DdmC).",
            "cofactors_and_metal_ions": ["Mononuclear Fe(II)", "Rieske [2Fe-2S] cluster", "NADH", "O2", "FAD (reductase)"],
            "pdb_structure": {"pdb_id": "3GL2", "resolution_angstrom": 1.75, "method": "X-RAY DIFFRACTION", "bound_ligand": "Dicamba", "also": ["3GKE", "3GOB"]},
            "catalytic_residues": [
                {"residue": "Cys48", "position": 48, "role": "Rieske [2Fe-2S] cluster ligand", "source": "UniProt Q5S3I3 / PDB 3GL2"},
                {"residue": "His50", "position": 50, "role": "Rieske [2Fe-2S] cluster ligand", "source": "UniProt Q5S3I3 / PDB 3GL2"},
                {"residue": "Cys67", "position": 67, "role": "Rieske [2Fe-2S] cluster ligand", "source": "UniProt Q5S3I3 / PDB 3GL2"},
                {"residue": "His70", "position": 70, "role": "Rieske [2Fe-2S] cluster ligand", "source": "UniProt Q5S3I3 / PDB 3GL2"},
                {"residue": "His159", "position": 159, "role": "Mononuclear Fe(II) 2-His-1-carboxylate ligand", "source": "UniProt Q5S3I3 / PDB 3GL2"},
                {"residue": "His164", "position": 164, "role": "Mononuclear Fe(II) 2-His-1-carboxylate ligand", "source": "UniProt Q5S3I3 / PDB 3GL2"},
                {"residue": "Asp293", "position": 293, "role": "Mononuclear Fe(II) 2-His-1-carboxylate ligand", "source": "UniProt Q5S3I3 / PDB 3GL2"},
            ],
            "reaction_outcome_type": ReactionOutcomeType.DETOXIFICATION,
            "limitations": [
                "Requires three-component electron transfer chain (DdmA + DdmB + DdmC) and continuous NADH regeneration.",
                "Releases formaldehyde byproduct requiring cellular detoxification (formaldehyde dehydrogenase).",
                "Specific kinetic parameters (Km/kcat) depend on DdmA/DdmB molar ratio in vitro and must be pulled from primary assays."
            ],
            "evidence_tier": EvidenceTier7.TIER_1_PRIMARY_EXPERIMENTAL,
        }
    ],
    "atrazine": [
        {
            "enzyme_name": "Atrazine chlorohydrolase (AtzA)",
            "ec_number": "3.8.1.8",
            "uniprot_accession": "P72156",
            "organism_and_strain": "Pseudomonas sp. strain ADP",
            "taxonomy_domain": "Bacteria",
            "experimentally_verified_substrate": "Atrazine (2-chloro-4-ethylamino-6-isopropylamino-s-triazine)",
            "is_exact_target_substrate": True,
            "reaction_equation": "Atrazine + H2O -> Hydroxyatrazine + Cl- + H+ (Rhea:11312)",
            "products": ["Hydroxyatrazine", "Chloride (Cl-)"],
            "catalytic_mechanism": "Mononuclear Fe(II) metallo-amidohydrolase hydrolytic aromatic nucleophilic substitution (SNAr) dechlorination; no exogenous redox cofactor required.",
            "cofactors_and_metal_ions": ["Mononuclear Fe(II) (or Co2+/Mn2+ reconstituted)", "H2O"],
            "pdb_structure": {"pdb_id": "4V1X", "resolution_angstrom": 2.20, "method": "X-RAY DIFFRACTION", "bound_ligand": "Fe(II) center", "also": ["4V1Y"]},
            "catalytic_residues": [
                {"residue": "His66", "position": 66, "role": "Mononuclear metal coordination", "source": "UniProt P72156 / PDB 4V1X"},
                {"residue": "His68", "position": 68, "role": "Mononuclear metal coordination", "source": "UniProt P72156 / PDB 4V1X"},
                {"residue": "His276", "position": 276, "role": "Mononuclear metal coordination", "source": "UniProt P72156 / PDB 4V1X"},
                {"residue": "Asp327", "position": 327, "role": "Metal ligand & acid/base catalyst", "source": "UniProt P72156 / PDB 4V1X"},
                {"residue": "Phe84, Asn328, Ser331", "position": 84, "role": "Substrate specificity pocket determinants", "source": "UniProt P72156"},
            ],
            "reaction_outcome_type": ReactionOutcomeType.DETOXIFICATION,
            "limitations": [
                "Catalyzes dechlorination only to hydroxyatrazine; complete s-triazine ring mineralisation requires downstream AtzB, AtzC, TrzD/AtzDEF.",
                "Inactive on methylthio-triazines such as ametryn (unlike TrzN, EC 3.8.1.-)."
            ],
            "evidence_tier": EvidenceTier7.TIER_1_PRIMARY_EXPERIMENTAL,
        }
    ],
    "ametryn": [
        {
            "enzyme_name": "Triazine hydrolase (TrzN)",
            "ec_number": "3.8.1.-",
            "uniprot_accession": "Q8VS01",
            "organism_and_strain": "Nocardioides sp. strain C190",
            "taxonomy_domain": "Bacteria",
            "experimentally_verified_substrate": "Methylthio- and chloro-s-triazines (ametryn / atrazine family)",
            "is_exact_target_substrate": True,
            "reaction_equation": "Ametryn + H2O -> 2-Hydroxyametryn (ammelide precursor / N-ethyl-N'-isopropyl-6-hydroxy-1,3,5-triazine-2,4-diamine) + methanethiol (CH3SH)",
            "products": ["2-Hydroxy-4-(ethylamino)-6-(isopropylamino)-1,3,5-triazine", "Methanethiol (CH3SH)"],
            "catalytic_mechanism": "Zinc-dependent amidohydrolase hydrolytic displacement of methylthio (-SCH3) leaving group (unlike AtzA, which only cleaves Cl substituents).",
            "cofactors_and_metal_ions": ["Mononuclear Zn(II)", "H2O"],
            "pdb_structure": None,
            "catalytic_residues": [
                {"residue": "His-x-His-Asp amidohydrolase motif", "position": None, "role": "Conserved Zn(II) binding core (verify alignment on Q8VS01 / Nocardioides C190 structure)", "source": "UniProt Q8VS01"}
            ],
            "reaction_outcome_type": ReactionOutcomeType.PRIMARY_BIOTRANSFORMATION,
            "limitations": [
                "AtzA (P72156) is practically inactive toward methylthio-s-triazines like ametryn; TrzN (Q8VS01) is required instead.",
                "Downstream complete ring mineralisation requires AtzB/AtzC pathway enzymes."
            ],
            "evidence_tier": EvidenceTier7.TIER_1_PRIMARY_EXPERIMENTAL,
        }
    ],
    "2,4-d": [
        {
            "enzyme_name": "2,4-Dichlorophenoxyacetate/alpha-ketoglutarate dioxygenase (TfdA)",
            "ec_number": "1.14.11.-",
            "uniprot_accession": "P10088",
            "organism_and_strain": "Cupriavidus pinatubonensis (strain JMP 134 / LMG 1197)",
            "taxonomy_domain": "Bacteria",
            "experimentally_verified_substrate": "2,4-Dichlorophenoxyacetic acid (2,4-D)",
            "is_exact_target_substrate": True,
            "reaction_equation": "2,4-D + alpha-ketoglutarate + O2 -> 2,4-dichlorophenol + glyoxylate + succinate + CO2",
            "products": ["2,4-Dichlorophenol", "Glyoxylate", "Succinate", "CO2"],
            "catalytic_mechanism": "Fe(II)/alpha-ketoglutarate-dependent non-heme dioxygenase oxidative O-dealkylation of phenoxyacetate side chain.",
            "cofactors_and_metal_ions": ["Fe(II)", "alpha-Ketoglutarate", "O2", "Ascorbate (in vitro reducing protection)"],
            "pdb_structure": None,
            "catalytic_residues": [
                {"residue": "His114", "position": 114, "role": "Fe(II) 2-His-1-carboxylate facial triad", "source": "UniProt P10088"},
                {"residue": "Asp116", "position": 116, "role": "Fe(II) 2-His-1-carboxylate facial triad", "source": "UniProt P10088"},
                {"residue": "His263", "position": 263, "role": "Fe(II) 2-His-1-carboxylate facial triad", "source": "UniProt P10088"},
                {"residue": "Arg274, Arg278", "position": 278, "role": "alpha-Ketoglutarate / substrate carboxylate stabilization", "source": "UniProt P10088"},
            ],
            "reaction_outcome_type": ReactionOutcomeType.DETOXIFICATION,
            "limitations": [
                "No experimental crystal structure exists in RCSB PDB for UniProt P10088 itself.",
                "Product 2,4-dichlorophenol remains chlorinated and toxic; complete mineralisation requires downstream TfdB/TfdCDEF."
            ],
            "evidence_tier": EvidenceTier7.TIER_1_PRIMARY_EXPERIMENTAL,
        }
    ],
    "chlorpyrifos": [
        {
            "enzyme_name": "Phosphotriesterase / Parathion hydrolase (PTE / Opd)",
            "ec_number": "3.1.8.1",
            "uniprot_accession": "P0A434",
            "organism_and_strain": "Brevundimonas diminuta (and Agrobacterium radiobacter OpdA, PDB 2D2G)",
            "taxonomy_domain": "Bacteria",
            "experimentally_verified_substrate": "Organophosphorothioates (paraoxon, parathion, chlorpyrifos — chlorpyrifos typically has lower kcat/Km than paraoxon)",
            "is_exact_target_substrate": True,
            "reaction_equation": "Chlorpyrifos + H2O -> 3,5,6-trichloro-2-pyridinol (TCP) + O,O-diethyl phosphorothioate",
            "products": ["3,5,6-Trichloro-2-pyridinol (TCP)", "Diethyl thiophosphate"],
            "catalytic_mechanism": "Binuclear Zn2+/Zn2+ (or Co2+) hydroxide-bridged nucleophilic attack at phosphorus cleaving P-O-aryl ester linkage.",
            "cofactors_and_metal_ions": ["Binuclear Zn2+/Zn2+ or Co2+/Co2+", "Carbamylated Lys169 bridge (CO2)", "H2O"],
            "pdb_structure": {"pdb_id": "1HZY", "resolution_angstrom": 1.30, "method": "X-RAY DIFFRACTION", "bound_ligand": "Zn2+/Zn2+", "also": ["1PTA", "1I0D", "2D2G"]},
            "catalytic_residues": [
                {"residue": "His55", "position": 55, "role": "Metal site alpha coordination", "source": "UniProt P0A434 / PDB 1HZY"},
                {"residue": "His57", "position": 57, "role": "Metal site alpha coordination", "source": "UniProt P0A434 / PDB 1HZY"},
                {"residue": "Lys169", "position": 169, "role": "Carbamylated lysine bridging Zn1-Zn2", "source": "UniProt P0A434 / PDB 1HZY"},
                {"residue": "His201", "position": 201, "role": "Metal site beta coordination", "source": "UniProt P0A434 / PDB 1HZY"},
                {"residue": "His230", "position": 230, "role": "Metal site beta coordination", "source": "UniProt P0A434 / PDB 1HZY"},
                {"residue": "Asp301", "position": 301, "role": "Metal bridge & proton shuttle", "source": "UniProt P0A434 / PDB 1HZY"},
            ],
            "reaction_outcome_type": ReactionOutcomeType.DETOXIFICATION,
            "limitations": [
                "Hydrolytic cleavage yields TCP (3,5,6-trichloro-2-pyridinol), which is antimicrobial and persists unless degraded by downstream TCP-degrading bacteria.",
                "Catalytic efficiency toward chlorpyrifos (P=S phosphorothioate) is markedly lower than toward paraoxon (P=O phosphate)."
            ],
            "evidence_tier": EvidenceTier7.TIER_1_PRIMARY_EXPERIMENTAL,
        }
    ],
    "acetochlor": [
        {
            "enzyme_name": "Chloroacetanilide N-dealkylase system (CndABC — Reductase CndB / Oxygenase CndA)",
            "ec_number": "1.14.12.-",
            "uniprot_accession": "X5CY81",
            "organism_and_strain": "Rhizorhabdus wittichii (strain DC-6 / KACC 16600)",
            "taxonomy_domain": "Bacteria",
            "experimentally_verified_substrate": "Acetochlor / alachlor / butachlor (Rieske three-component N-dealkylase system CndABC)",
            "is_exact_target_substrate": True,
            "reaction_equation": "Acetochlor + NADH + O2 + H+ -> 2-chloro-N-(2-ethyl-6-methylphenyl)acetamide (CMEPA) + ethanol/acetaldehyde + NAD+ + H2O",
            "products": ["2-Chloro-N-(2-ethyl-6-methylphenyl)acetamide (CMEPA)", "Acetaldehyde / ethoxymethyl leaving fragment"],
            "catalytic_mechanism": "Three-component Rieske non-heme iron oxygenase N-dealkylation of N-ethoxymethyl group (PMID 24928877); NOT plant GST conjugation.",
            "cofactors_and_metal_ions": ["Rieske [2Fe-2S]", "Non-heme Fe(II)", "NADH", "FAD"],
            "pdb_structure": None,
            "catalytic_residues": [
                {"residue": "Rieske [2Fe-2S] + FAD reductase architecture (X5CY81)", "position": None, "role": "Inter-component electron transfer for chloroacetanilide N-dealkylation (no experimental PDB solved yet)", "source": "UniProt X5CY81 / PMID 24928877"}
            ],
            "reaction_outcome_type": ReactionOutcomeType.PRIMARY_BIOTRANSFORMATION,
            "limitations": [
                "No experimental crystal structure exists in RCSB PDB for X5CY81 / CndABC.",
                "Initial N-dealkylation requires downstream amidase (CmeH) and dehalogenase steps for full mineralisation.",
                "Important: Maize ZmGSTF1 (UniProt P12653 / PDB 1AXD) is a PLANT safening transferase, NOT a bacterial soil catabolic enzyme."
            ],
            "evidence_tier": EvidenceTier7.TIER_1_PRIMARY_EXPERIMENTAL,
        },
        {
            "enzyme_name": "Glutathione S-transferase I (ZmGSTF1 — PLANT Herbicide Tolerance Enzyme)",
            "ec_number": "2.5.1.18",
            "uniprot_accession": "P12653",
            "organism_and_strain": "Zea mays (Maize — Eukaryota/Plantae, NOT soil bacterium)",
            "taxonomy_domain": "Eukaryota (Plantae)",
            "experimentally_verified_substrate": "Alachlor / lactoylglutathione ligand in PDB 1AXD (crop herbicide safening; related chloroacetanilide analogue)",
            "is_exact_target_substrate": False,
            "reaction_equation": "Chloroacetanilide + GSH -> Chloroacetanilide-SG conjugate + Cl- + H+ (sequestered in plant vacuole)",
            "products": ["S-Conjugated glutathione thioether", "Cl-"],
            "catalytic_mechanism": "Phi-class plant GST Ser11 (precursor Ser12) stabilizes thiolate on GSH for nucleophilic displacement.",
            "cofactors_and_metal_ions": ["Glutathione (GSH)"],
            "pdb_structure": {"pdb_id": "1AXD", "resolution_angstrom": 2.20, "method": "X-RAY DIFFRACTION", "bound_ligand": "S-D-lactoylglutathione"},
            "catalytic_residues": [
                {"residue": "Ser11 (precursor Ser12)", "position": 11, "role": "Phi-class catalytic hydroxyl activating GSH thiol", "source": "UniProt P12653 / PDB 1AXD"},
                {"residue": "His40", "position": 40, "role": "GSH binding site", "source": "PDB 1AXD"},
            ],
            "reaction_outcome_type": ReactionOutcomeType.PLANT_TOLERANCE_CONJUGATION,
            "limitations": [
                "REJECTED as bacterial soil degradation proof: PDB 1AXD is a Zea mays plant crop-tolerance GST, NOT bacterial catabolism.",
                "Conjugation yields recalcitrant GS-conjugates rather than soil mineralisation."
            ],
            "evidence_tier": EvidenceTier7.TIER_4_EXPERIMENTAL_STRUCTURE,
            "downgrade_reason": "Plant tolerance enzyme (Zea mays PDB 1AXD) non-transferable to bacterial soil mineralisation; related chloroacetanilide tolerance only.",
        }
    ],
    "alachlor": [
        {
            "enzyme_name": "Chloroacetanilide N-dealkylase system (CndABC — Rhizorhabdus wittichii DC-6)",
            "ec_number": "1.14.12.-",
            "uniprot_accession": "X5CY81",
            "organism_and_strain": "Rhizorhabdus wittichii (strain DC-6)",
            "taxonomy_domain": "Bacteria",
            "experimentally_verified_substrate": "Alachlor / Acetochlor / Butachlor chloroacetanilides",
            "is_exact_target_substrate": True,
            "reaction_equation": "Alachlor + NADH + H+ + O2 -> CMEPA + formaldehyde + methanol + NAD+ + H2O",
            "products": ["2-Chloro-N-(2,6-diethylphenyl)acetamide (CDEPA)", "Formaldehyde"],
            "catalytic_mechanism": "Three-component Rieske non-heme iron oxygenase N-dealkylation.",
            "cofactors_and_metal_ions": ["Rieske [2Fe-2S]", "Fe(II)", "NADH", "FAD"],
            "pdb_structure": None,
            "catalytic_residues": [{"residue": "X5CY81 CndB FAD/NADH reductase + Rieske CndA", "position": None, "role": "Electron delivery & N-dealkylation", "source": "PMID 24928877"}],
            "reaction_outcome_type": ReactionOutcomeType.PRIMARY_BIOTRANSFORMATION,
            "limitations": ["No experimental PDB crystal structure available; plant GST PDB 1AXD must not be misattributed as bacterial."],
            "evidence_tier": EvidenceTier7.TIER_1_PRIMARY_EXPERIMENTAL,
        }
    ],
    "carbaryl": [
        {
            "enzyme_name": "Carbaryl hydrolase (CehA)",
            "ec_number": "3.1.1.-",
            "uniprot_accession": "Q8RR61",
            "organism_and_strain": "Rhizobium sp. strain AC100",
            "taxonomy_domain": "Bacteria",
            "experimentally_verified_substrate": "Carbaryl (1-naphthyl N-methylcarbamate)",
            "is_exact_target_substrate": True,
            "reaction_equation": "Carbaryl + H2O -> 1-naphthol + methylamine + CO2",
            "products": ["1-Naphthol", "Methylamine", "CO2"],
            "catalytic_mechanism": "Carbamate ester hydrolysis cleaving the aryl-OC(=O)NHCH3 bond.",
            "cofactors_and_metal_ions": ["Divalent metal / H2O (verify active-site cofactors)"],
            "pdb_structure": None,
            "catalytic_residues": [{"residue": "UniProt Q8RR61 (794 aa)", "position": None, "role": "Active-site residue annotations require crystallographic validation", "source": "UniProt Q8RR61"}],
            "reaction_outcome_type": ReactionOutcomeType.PRIMARY_BIOTRANSFORMATION,
            "limitations": ["Releases 1-naphthol, requiring downstream salicylate/gentisate pathway for mineralisation."],
            "evidence_tier": EvidenceTier7.TIER_1_PRIMARY_EXPERIMENTAL,
        }
    ],
    "lindane": [
        {
            "enzyme_name": "Gamma-hexachlorocyclohexane dehydrochlorinase (LinA) & Haloalkane dehalogenase (LinB)",
            "ec_number": "4.5.1.- / 3.8.1.5",
            "uniprot_accession": "P51697 / D4Z2G1",
            "organism_and_strain": "Sphingobium indicum strain UT26",
            "taxonomy_domain": "Bacteria",
            "experimentally_verified_substrate": "Gamma-hexachlorocyclohexane (Lindane)",
            "is_exact_target_substrate": True,
            "reaction_equation": "Gamma-HCH -> PCCH -> 1,3,4,6-tetrachloro-1,4-cyclohexadiene -> 2,5-DDOL (via LinA + LinB)",
            "products": ["Pentachlorocyclohexene (PCCH)", "2,5-Dichloro-2,5-cyclohexadiene-1,4-diol", "Cl-"],
            "catalytic_mechanism": "LinA cofactor-free Asp25/His73 E2 anti-elimination dehydrochlorination followed by LinB Asp108-Glu132-His272 hydrolytic dehalogenation.",
            "cofactors_and_metal_ions": ["Cofactor-free (LinA); H2O + halide-binding Trp109 (LinB)"],
            "pdb_structure": {"pdb_id": "1CV2", "resolution_angstrom": 1.60, "method": "X-RAY DIFFRACTION", "bound_ligand": "Cl-", "also": ["3A76"]},
            "catalytic_residues": [
                {"residue": "Asp25 / His73 (LinA P51697)", "position": 73, "role": "Proton acceptor dyad for HCH dehydrochlorination", "source": "UniProt P51697 / PDB 3A76"},
                {"residue": "Asp108 / Glu132 / His272 (LinB D4Z2G1)", "position": 108, "role": "Alpha/beta-hydrolase catalytic triad", "source": "UniProt D4Z2G1 / PDB 1CV2"},
            ],
            "reaction_outcome_type": ReactionOutcomeType.COMPLETE_MINERALISATION,
            "limitations": ["Multi-enzyme pathway (LinA-LinF) required for complete ring cleavage."],
            "evidence_tier": EvidenceTier7.TIER_1_PRIMARY_EXPERIMENTAL,
        }
    ],
    # Note: Aminopyralid & Aldrin intentionally have NO verified purified enzyme entry with complete kinetics:
    # - Aminopyralid has microbial consortium/soil degradation studies without an isolated, purified halopyridine enzyme structure -> triggers CASE B or CASE C depending on live literature findings.
    # - Aldrin undergoes abiotic/CYP epoxidation to recalcitrant dieldrin in many hosts -> no high-efficiency purified bacterial mineralising enzyme; related oxidative monooxygenases only.
}

# Known non-degrading or organism-level review terms used for 7-tier filtering
_REVIEW_INDICATORS = ("review", "overview", "perspective", "trends in", "mini-review", "current opinion")
_COMPUTATIONAL_INDICATORS = ("in silico", "molecular docking", "predicted", "putative", "hypothetical", "AlphaFold", "alphafold", "machine learning")
_CONSORTIUM_INDICATORS = ("consortium", "microbial community", "rhizosphere microbiome", "soil disappearance", "half-life in soil", "dt50")


def _extract_functional_groups_and_sites(smiles: str, formula: str, name: str) -> Tuple[List[str], List[str], str]:
    """Identify chemically plausible transformation sites and stereochemistry from verified SMILES/formula."""
    s = (smiles or "").strip()
    f = (formula or "").strip()
    n = (name or "").lower()

    groups: List[str] = []
    sites: List[str] = []

    if not s and not f:
        return [], [], "Structure missing — transformation sites cannot be inferred."

    if "P(=S)" in s or "P(=O)" in s:
        groups.append("Organophosphorus / phosphotriester P-O or P-S ester" if "P(=S)" in s or "O" in s else "Phosphonate")
        sites.append("Phosphotriester P-O-aryl / P-O-alkyl bond hydrolysis" if "O" in s and "CP(=O)" not in s else "Phosphonate C-P bond (or C-N cleavage in glyphosate)")
    if "NC(=O)CCl" in s or ("CCl" in s and "N(" in s and "C(=O)" in s):
        groups.append("Chloroacetanilide N-alkoxymethyl & alpha-chloroamide")
        sites.append("N-alkoxymethyl oxidative N-dealkylation or alpha-C-Cl displacement")
    if "OC1=" in s or "COC1" in s or "OCC(=O)O" in s:
        if "COC" in s and "C(=O)O" in s:
            groups.append("Aryl methoxy ether + chlorinated benzoic acid")
            sites.append("Oxidative O-demethylation of aryl methoxy ether (-OCH3 -> -OH + HCHO)")
        elif "OCC(=O)O" in s:
            groups.append("Phenoxyacetic acid ether + chlorinated aryl ring")
            sites.append("Oxidative phenoxyacetate ether cleavage (-OCH2COOH -> phenol + glyoxylate)")
    if "N=C(N=" in s or ("n1" in s.lower() and "Cl" in f):
        groups.append("Chlorinated s-triazine / pyridine heterocycle")
        sites.append("Heterocyclic C-Cl hydrolytic or oxidative dechlorination / alkylamino N-dealkylation")
    if "SC" in s and ("n1" in s.lower() or "N=" in s):
        groups.append("Methylthio-substituted s-triazine")
        sites.append("Hydrolytic displacement of methylthio (-SCH3) group yielding hydroxy-triazine + CH3SH")
    if ("C1=CC(=O)O" in s or "C(=O)O" in s) and ("N" in s and "Cl" in f) and "c2" in s.lower() or ("n" in s and "Cl" in f and "C(=O)O" in s):
        if "Heterocyclic picolinic acid / halopyridine" not in groups:
            groups.append("Chlorinated aminopicolinic / halopyridine core")
            sites.append("Recalcitrant aryl C-Cl bond or decarboxylation (high steric/electronic stability)")
    if "Mn" in f or "Zn" in f:
        groups.append("Polymeric coordination dithiocarbamate complex (Mn/Zn EBDC)")
        sites.append("Spontaneous aqueous ligand dissociation to ETU + CS2 (abiotic primary step)")
    if "OC(=O)NC" in s:
        groups.append("Aryl N-methylcarbamate ester")
        sites.append("Carbamate ester hydrolysis yielding aryl alcohol + CH3NH2 + CO2")
    if re.search(r"F.*F.*F", s):
        groups.append("Poly-/perfluorinated C-F bonds")
        sites.append("High-BDE C-F bond (thermodynamically recalcitrant, reductive defluorination target)")
    if not groups and "Cl" in f:
        groups.append("Organochlorine moiety")
        sites.append("C-Cl dechlorination or oxidative hydroxylation")

    stereo = "Isomeric / stereocenters present (@/@@ or E/Z markers)" if ("@" in s or "/" in s or "\\" in s) else "No explicit tetrahedral stereocenters specified in canonical SMILES"
    if not sites:
        sites.append("Functional group inspection required via explicit structural informatics (RDKit not installed)")
    return groups, sites, stereo


async def verify_target_chemical(
    compound_query: str,
    allow_live_network: bool = True,
    transport_override: Optional[Any] = None,
) -> ChemicalVerificationResult:
    """
    Part 1A: Mandatory pre-discovery chemical verification.
    Resolves formula, MW, CAS, PubChem CID, canonical SMILES, InChI, stereochemistry,
    and plausible transformation sites. Flags ambiguity immediately if unresolved.
    """
    raw_q = (compound_query or "").strip()
    if not raw_q or len(raw_q) < 2:
        return ChemicalVerificationResult(
            query=compound_query or "",
            resolved_name=raw_q or "Empty",
            is_verified=False,
            is_ambiguous=True,
            ambiguity_reasons=["Empty or malformed compound query."],
            provenance_label=ProvenanceLabel.UNKNOWN.value,
        )

    ident = resolve_identity(raw_q)
    sources = list(getattr(ident, "evidence_sources", []) or [])
    formula = getattr(ident, "formula", None)
    mw = getattr(ident, "molecular_weight", None)
    smiles = getattr(ident, "smiles", None)
    inchi = getattr(ident, "inchi", None)
    inchikey = getattr(ident, "inchikey", None)
    cid = getattr(ident, "pubchem_cid", None)
    cas = getattr(ident, "cas_number", None)
    iupac = getattr(ident, "iupac_name", None)
    isomeric = getattr(ident, "isomeric_smiles", None) or smiles

    pubchem_ok = False
    if allow_live_network:
        try:
            url = (
                f"https://pubchem.ncbi.nlm.nih.gov/rest/pug/compound/name/{urllib.parse.quote(raw_q)}/property/"
                "MolecularFormula,MolecularWeight,CanonicalSMILES,ConnectivitySMILES,IsomericSMILES,InChI,InChIKey,IUPACName/JSON"
            )
            async with httpx.AsyncClient(timeout=8.0, headers=HTTP_HEADERS, transport=transport_override) as client:
                resp = await client.get(url)
                if resp.status_code == 200:
                    props = (resp.json().get("PropertyTable", {}).get("Properties") or [])
                    if props:
                        p = props[0]
                        pubchem_ok = True
                        cid = cid or p.get("CID")
                        formula = p.get("MolecularFormula") or formula
                        mw_raw = p.get("MolecularWeight")
                        if mw_raw is not None:
                            try:
                                mw = float(mw_raw)
                            except Exception:
                                pass
                        smiles = p.get("CanonicalSMILES") or p.get("ConnectivitySMILES") or p.get("SMILES") or smiles
                        isomeric = p.get("IsomericSMILES") or isomeric or smiles
                        inchi = p.get("InChI") or inchi
                        inchikey = p.get("InChIKey") or inchikey
                        iupac = p.get("IUPACName") or iupac
                        if "PubChem PUG REST (Live)" not in sources:
                            sources.append("PubChem PUG REST (Live)")
        except Exception as exc:
            logger.debug("Live PubChem verification skipped/failed for %s: %s", raw_q, exc)

    ambiguity: List[str] = list(getattr(ident, "uncertainty_flags", []) or [])
    if not formula or formula.lower() == "unknown":
        ambiguity.append("Molecular formula could not be verified.")
    if not smiles:
        ambiguity.append("Canonical SMILES structure could not be verified.")
    if not getattr(ident, "is_valid", True) and not pubchem_ok:
        ambiguity.append("Input compound did not pass chemical identity resolver.")

    is_verified = bool(formula and formula.lower() != "unknown" and smiles and len(ambiguity) == 0)
    # Note: missing CID/CAS on a synthetic SMILES input isn't a structure error if SMILES + formula are valid
    if formula and smiles and not any("unknown" in a.lower() or "unresolved" in a.lower() or "could not" in a.lower() for a in ambiguity):
        is_verified = True

    fgroups, sites, stereo = _extract_functional_groups_and_sites(smiles or "", formula or "", raw_q)

    return ChemicalVerificationResult(
        query=raw_q,
        resolved_name=getattr(ident, "compound_name", None) or raw_q,
        is_verified=is_verified,
        is_ambiguous=not is_verified,
        ambiguity_reasons=ambiguity,
        cas_number=cas,
        pubchem_cid=cid,
        molecular_formula=formula,
        molecular_weight=mw,
        canonical_smiles=smiles,
        isomeric_smiles=isomeric,
        inchi=inchi,
        inchikey=inchikey,
        iupac_name=iupac,
        stereochemistry_notes=stereo,
        functional_groups=fgroups,
        plausible_transformation_sites=sites,
        authoritative_sources=sources or ["Local Chemical Identity Registry"],
        provenance_label=(
            ProvenanceLabel.CURATED_DATABASE_EVIDENCE.value if (pubchem_ok or cid)
            else ProvenanceLabel.COMPUTATIONAL_PREDICTION.value
        ),
    )


def classify_evidence_tier(
    *,
    is_review: bool = False,
    is_computational_only: bool = False,
    has_purified_enzyme_assay: bool = False,
    has_reproducible_stoichiometry: bool = False,
    has_curated_db_link: bool = False,
    has_experimental_pdb: bool = False,
    is_unverified: bool = False,
) -> EvidenceTier7:
    """Part 1C: Deterministic 7-tier classification."""
    if is_unverified:
        return EvidenceTier7.TIER_7_UNVERIFIED_ASSERTION
    if is_computational_only:
        return EvidenceTier7.TIER_6_COMPUTATIONAL_PREDICTION
    if is_review:
        return EvidenceTier7.TIER_5_SECONDARY_REVIEW
    if has_purified_enzyme_assay:
        return EvidenceTier7.TIER_1_PRIMARY_EXPERIMENTAL
    if has_reproducible_stoichiometry:
        return EvidenceTier7.TIER_2_REPRODUCIBLE_BIOCHEMICAL
    if has_experimental_pdb:
        return EvidenceTier7.TIER_4_EXPERIMENTAL_STRUCTURE
    if has_curated_db_link:
        return EvidenceTier7.TIER_3_CURATED_ENZYME_DB
    return EvidenceTier7.TIER_7_UNVERIFIED_ASSERTION


def classify_candidate_6(
    *,
    tier: EvidenceTier7,
    is_exact_target_substrate: bool,
    is_plant_or_noncatabolic: bool = False,
    is_consortium_only: bool = False,
    is_rejected: bool = False,
) -> CandidateClass6:
    """Part 1D: Strict 6-class assignment."""
    if is_rejected or tier == EvidenceTier7.TIER_7_UNVERIFIED_ASSERTION:
        return CandidateClass6.REJECTED
    if is_plant_or_noncatabolic:
        return CandidateClass6.EXPERIMENTALLY_VERIFIED_FOR_RELATED_SUBSTRATE
    if tier in (
        EvidenceTier7.TIER_1_PRIMARY_EXPERIMENTAL,
        EvidenceTier7.TIER_2_REPRODUCIBLE_BIOCHEMICAL,
        EvidenceTier7.TIER_3_CURATED_ENZYME_DB,
        EvidenceTier7.TIER_4_EXPERIMENTAL_STRUCTURE,
    ):
        if is_exact_target_substrate and not is_consortium_only and tier in (
            EvidenceTier7.TIER_1_PRIMARY_EXPERIMENTAL,
            EvidenceTier7.TIER_2_REPRODUCIBLE_BIOCHEMICAL,
        ):
            return CandidateClass6.DIRECTLY_VERIFIED_FOR_TARGET_SUBSTRATE
        if not is_exact_target_substrate:
            return CandidateClass6.EXPERIMENTALLY_VERIFIED_FOR_RELATED_SUBSTRATE
        return CandidateClass6.BIOLOGICALLY_PLAUSIBLE_CANDIDATE
    if tier == EvidenceTier7.TIER_5_SECONDARY_REVIEW:
        return CandidateClass6.BIOLOGICALLY_PLAUSIBLE_CANDIDATE
    if tier == EvidenceTier7.TIER_6_COMPUTATIONAL_PREDICTION:
        return CandidateClass6.COMPUTATIONAL_ONLY
    return CandidateClass6.UNVERIFIED


# ---------------------------------------------------------------------------
# Async External Scientific Source Connectors
# ---------------------------------------------------------------------------

async def _fetch_pubmed(
    client: httpx.AsyncClient, compound: str, terms: List[str]
) -> Tuple[SourceQueryRecord, List[Dict[str, Any]]]:
    t0 = time.monotonic()
    q = f'"{compound}" AND (enzyme OR hydrolase OR oxygenase OR dehalogenase OR demethylase OR esterase OR purified OR degradation)'
    try:
        r = await client.get(
            "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esearch.fcgi",
            params={"db": "pubmed", "term": q, "retmax": 6, "retmode": "json"},
        )
        if r.status_code != 200:
            return SourceQueryRecord("PubMed", True, [q], "ERROR", r.status_code, error_detail=f"HTTP {r.status_code}"), []
        pmids = r.json().get("esearchresult", {}).get("idlist", [])
        articles: List[Dict[str, Any]] = []
        if pmids:
            sr = await client.get(
                "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esummary.fcgi",
                params={"db": "pubmed", "id": ",".join(pmids), "retmode": "json"},
            )
            res = sr.json().get("result", {}) if sr.status_code == 200 else {}
            for pmid in pmids:
                it = res.get(pmid, {})
                title = (it.get("title") or "").strip()
                if title:
                    articles.append({
                        "pmid": str(pmid),
                        "title": title,
                        "journal": it.get("fulljournalname") or it.get("source", ""),
                        "year": (it.get("pubdate") or "")[:4],
                        "pubtype": it.get("pubtype") or [],
                        "source": "PubMed",
                    })
        rec = SourceQueryRecord(
            "PubMed", True, [q],
            "SUCCESS" if articles else "EMPTY",
            http_status=r.status_code,
            records_retrieved=len(articles),
            latency_ms=round((time.monotonic() - t0) * 1000, 1),
        )
        return rec, articles
    except httpx.TimeoutException as exc:
        return SourceQueryRecord("PubMed", True, [q], "TIMEOUT", error_detail=str(exc)), []
    except Exception as exc:
        return SourceQueryRecord("PubMed", True, [q], "OFFLINE" if "nodename" in str(exc) or "ConnectError" in type(exc).__name__ else "ERROR", error_detail=str(exc)), []


async def _fetch_europe_pmc(
    client: httpx.AsyncClient, compound: str
) -> Tuple[SourceQueryRecord, List[Dict[str, Any]]]:
    t0 = time.monotonic()
    q = f'"{compound}" AND (enzyme OR degradation OR biotransformation)'
    try:
        try:
            r = await client.get(
                "https://www.ebi.ac.uk/europepmc/webservices/rest/search",
                params={"query": q, "format": "json", "pageSize": 6},
                timeout=15.0,
            )
        except httpx.TimeoutException:
            # Retry once with simpler unquoted compound query if Boolean phrase search stalls on Europe PMC
            r = await client.get(
                "https://www.ebi.ac.uk/europepmc/webservices/rest/search",
                params={"query": compound, "format": "json", "pageSize": 6},
                timeout=15.0,
            )
        if r.status_code != 200:
            return SourceQueryRecord("Europe PMC", True, [q], "ERROR", r.status_code, error_detail=f"HTTP {r.status_code}"), []
        items = r.json().get("resultList", {}).get("result", [])
        articles = [
            {
                "pmid": it.get("pmid"),
                "pmcid": it.get("pmcid"),
                "doi": it.get("doi"),
                "title": it.get("title", ""),
                "journal": it.get("journalTitle", ""),
                "year": it.get("pubYear", ""),
                "pubtype": it.get("pubType", ""),
                "source": "Europe PMC",
            }
            for it in items
            if it.get("title")
        ]
        return SourceQueryRecord(
            "Europe PMC", True, [q],
            "SUCCESS" if articles else "EMPTY",
            r.status_code, len(articles),
            latency_ms=round((time.monotonic() - t0) * 1000, 1),
        ), articles
    except httpx.TimeoutException as exc:
        return SourceQueryRecord("Europe PMC", True, [q], "TIMEOUT", error_detail=str(exc) or "Europe PMC request timed out"), []
    except Exception as exc:
        return SourceQueryRecord("Europe PMC", True, [q], "OFFLINE" if "nodename" in str(exc) else "ERROR", error_detail=str(exc)), []


async def _fetch_uniprot(
    client: httpx.AsyncClient, compound: str
) -> Tuple[SourceQueryRecord, List[Dict[str, Any]]]:
    t0 = time.monotonic()
    q = f'"{compound}" AND (degradation OR hydrolase OR oxygenase OR dehalogenase OR demethylase)'
    try:
        r = await client.get(
            "https://rest.uniprot.org/uniprotkb/search",
            params={
                "query": q,
                "format": "json",
                "size": 5,
                "fields": "accession,organism_name,protein_name,ec,sequence,cc_function,cc_catalytic_activity,xref_pdb,reviewed",
            },
        )
        if r.status_code != 200:
            return SourceQueryRecord("UniProt", True, [q], "ERROR", r.status_code, error_detail=f"HTTP {r.status_code}"), []
        entries = r.json().get("results", [])
        parsed = []
        for it in entries:
            pname = (
                it.get("proteinDescription", {}).get("recommendedName", {}).get("fullName", {}).get("value")
                or (it.get("proteinDescription", {}).get("submissionNames") or [{}])[0].get("fullName", {}).get("value")
                or "Uncharacterized protein"
            )
            ecs = [e.get("value") for e in it.get("proteinDescription", {}).get("recommendedName", {}).get("ecNumbers", [])]
            pdbs = [x.get("id") for x in it.get("uniProtKBCrossReferences", []) if x.get("database") == "PDB"]
            funcs = [
                " ".join(t.get("value", "") for t in c.get("texts", []))
                for c in it.get("comments", [])
                if c.get("commentType") == "FUNCTION"
            ]
            cat_acts = [
                c.get("reaction", {}).get("name", "")
                for c in it.get("comments", [])
                if c.get("commentType") == "CATALYTIC ACTIVITY" and c.get("reaction", {}).get("name")
            ]
            parsed.append({
                "accession": it.get("primaryAccession"),
                "reviewed": "Swiss-Prot" in str(it.get("entryType", "")),
                "organism": it.get("organism", {}).get("scientificName", "Unknown organism"),
                "enzyme_name": pname,
                "ec_number": ecs[0] if ecs else "",
                "sequence": it.get("sequence", {}).get("value"),
                "pdb_ids": pdbs,
                "annotation_text": " ".join(funcs + cat_acts),
                "catalytic_activity_text": " ".join(cat_acts),
            })
        return SourceQueryRecord(
            "UniProt", True, [q],
            "SUCCESS" if parsed else "EMPTY",
            r.status_code, len(parsed),
            latency_ms=round((time.monotonic() - t0) * 1000, 1),
        ), parsed
    except httpx.TimeoutException as exc:
        return SourceQueryRecord("UniProt", True, [q], "TIMEOUT", error_detail=str(exc)), []
    except Exception as exc:
        return SourceQueryRecord("UniProt", True, [q], "OFFLINE" if "nodename" in str(exc) else "ERROR", error_detail=str(exc)), []


async def _fetch_rhea(
    client: httpx.AsyncClient, compound: str
) -> Tuple[SourceQueryRecord, List[Dict[str, Any]]]:
    t0 = time.monotonic()
    q = compound
    try:
        r = await client.get(
            "https://www.rhea-db.org/rhea/",
            params={"query": q, "format": "json", "limit": 5},
        )
        if r.status_code != 200:
            return SourceQueryRecord("Rhea", True, [q], "ERROR", r.status_code, error_detail=f"HTTP {r.status_code}"), []
        results = r.json().get("results", [])
        return SourceQueryRecord(
            "Rhea", True, [q],
            "SUCCESS" if results else "EMPTY",
            r.status_code, len(results),
            latency_ms=round((time.monotonic() - t0) * 1000, 1),
        ), results
    except httpx.TimeoutException as exc:
        return SourceQueryRecord("Rhea", True, [q], "TIMEOUT", error_detail=str(exc)), []
    except Exception as exc:
        return SourceQueryRecord("Rhea", True, [q], "OFFLINE" if "nodename" in str(exc) else "ERROR", error_detail=str(exc)), []


async def _fetch_mcsa(
    client: httpx.AsyncClient, compound: str
) -> Tuple[SourceQueryRecord, List[Dict[str, Any]]]:
    t0 = time.monotonic()
    q = compound
    try:
        r = await client.get(
            "https://www.ebi.ac.uk/thornton-srv/m-csa/api/entries/",
            params={"format": "json", "search": q, "limit": 5},
        )
        if r.status_code != 200:
            return SourceQueryRecord("M-CSA", False, [q], "ERROR", r.status_code, error_detail=f"HTTP {r.status_code}"), []
        results = r.json().get("results", [])
        return SourceQueryRecord(
            "M-CSA", False, [q],
            "SUCCESS" if results else "EMPTY",
            r.status_code, len(results),
            latency_ms=round((time.monotonic() - t0) * 1000, 1),
        ), results
    except httpx.TimeoutException as exc:
        return SourceQueryRecord("M-CSA", False, [q], "TIMEOUT", error_detail=str(exc)), []
    except Exception as exc:
        return SourceQueryRecord("M-CSA", False, [q], "OFFLINE" if "nodename" in str(exc) else "ERROR", error_detail=str(exc)), []


async def _fetch_kegg(
    client: httpx.AsyncClient, compound: str
) -> Tuple[SourceQueryRecord, List[Dict[str, Any]]]:
    t0 = time.monotonic()
    q = compound
    try:
        r = await client.get(f"https://rest.kegg.jp/find/compound/{urllib.parse.quote(q)}")
        if r.status_code != 200:
            return SourceQueryRecord("KEGG", False, [q], "ERROR", r.status_code, error_detail=f"HTTP {r.status_code}"), []
        lines = [ln.strip() for ln in r.text.splitlines() if ln.strip()][:5]
        entries = []
        for ln in lines:
            parts = ln.split("\t", 1)
            entries.append({"kegg_id": parts[0], "names": parts[1] if len(parts) > 1 else ""})
        return SourceQueryRecord(
            "KEGG", False, [q],
            "SUCCESS" if entries else "EMPTY",
            r.status_code, len(entries),
            latency_ms=round((time.monotonic() - t0) * 1000, 1),
        ), entries
    except httpx.TimeoutException as exc:
        return SourceQueryRecord("KEGG", False, [q], "TIMEOUT", error_detail=str(exc)), []
    except Exception as exc:
        return SourceQueryRecord("KEGG", False, [q], "OFFLINE" if "nodename" in str(exc) else "ERROR", error_detail=str(exc)), []


async def _fetch_rcsb_pdb(
    client: httpx.AsyncClient, compound: str
) -> Tuple[SourceQueryRecord, List[Dict[str, Any]]]:
    t0 = time.monotonic()
    q = compound
    try:
        r = await client.post(
            "https://search.rcsb.org/rcsbsearch/v2/query",
            json={
                "query": {"type": "terminal", "service": "full_text", "parameters": {"value": q}},
                "return_type": "entry",
                "request_options": {"paginate": {"start": 0, "rows": 3}},
            },
        )
        if r.status_code == 204:
            return SourceQueryRecord("RCSB PDB", False, [q], "EMPTY", 204, 0, latency_ms=round((time.monotonic() - t0) * 1000, 1)), []
        if r.status_code != 200:
            return SourceQueryRecord("RCSB PDB", False, [q], "ERROR", r.status_code, error_detail=f"HTTP {r.status_code}"), []
        rset = r.json().get("result_set", [])
        structs = [{"pdb_id": it.get("identifier"), "score": it.get("score")} for it in rset if it.get("identifier")]
        return SourceQueryRecord(
            "RCSB PDB", False, [q],
            "SUCCESS" if structs else "EMPTY",
            r.status_code, len(structs),
            latency_ms=round((time.monotonic() - t0) * 1000, 1),
        ), structs
    except httpx.TimeoutException as exc:
        return SourceQueryRecord("RCSB PDB", False, [q], "TIMEOUT", error_detail=str(exc)), []
    except Exception as exc:
        return SourceQueryRecord("RCSB PDB", False, [q], "OFFLINE" if "nodename" in str(exc) else "ERROR", error_detail=str(exc)), []


async def _fetch_brenda_status(compound: str) -> SourceQueryRecord:
    has_creds = bool(os.getenv("BRENDA_EMAIL") and os.getenv("BRENDA_PASSWORD"))
    if not has_creds:
        return SourceQueryRecord(
            source_name="BRENDA",
            is_critical=False,
            search_terms=[compound],
            retrieval_status="AUTH_REQUIRED",
            error_detail="BRENDA SOAP API credentials (BRENDA_EMAIL / BRENDA_PASSWORD) not configured; kinetic constants cannot be pulled automatically from BRENDA.",
        )
    return SourceQueryRecord(
        source_name="BRENDA",
        is_critical=False,
        search_terms=[compound],
        retrieval_status="UNCONFIGURED_WSDL",
        error_detail="Live BRENDA SOAP WSDL execution not invoked; verify kinetic parameters directly on brenda-enzymes.org.",
    )


async def run_natural_enzyme_discovery(
    compound_query: str,
    allow_live_network: bool = True,
    use_curated_registry: bool = True,
    transport_override: Optional[Any] = None,
) -> Dict[str, Any]:
    """
    Executes Part 1 (A, B, C, D) and Part 2 completely and returns:
      - chemical_verification
      - search_audit
      - candidates (sorted NaturalEnzyme15FieldCard list)
      - rejected_candidates
      - literature_records
      - rhea_reactions
      - kegg_records
      - pdb_hits
    """
    chem = await verify_target_chemical(
        compound_query,
        allow_live_network=allow_live_network,
        transport_override=transport_override,
    )
    now_iso = datetime.now(timezone.utc).isoformat()
    audit = DiscoverySearchAudit(
        compound_name=chem.resolved_name,
        timestamp_utc=now_iso,
    )

    # Part 1A halt check if chemical identity cannot be verified
    if not chem.is_verified:
        audit.sources_queried.append(
            SourceQueryRecord(
                source_name="Chemical Identity Gate (Part 1A)",
                is_critical=True,
                search_terms=[compound_query],
                retrieval_status="ERROR",
                error_detail="; ".join(chem.ambiguity_reasons) or "Unresolved chemical identity",
            )
        )
        audit.total_sources = 1
        audit.failed_sources = 1
        audit.critical_failures = ["Chemical Identity Gate (Part 1A)"]
        audit.search_complete_enough_for_negative_claim = False
        return {
            "chemical_verification": chem,
            "search_audit": audit,
            "candidates": [],
            "rejected_candidates": [],
            "literature_records": [],
            "rhea_reactions": [],
            "kegg_records": [],
            "pdb_hits": [],
        }

    search_name = chem.resolved_name
    pm_articles: List[Dict[str, Any]] = []
    epmc_articles: List[Dict[str, Any]] = []
    uniprot_hits: List[Dict[str, Any]] = []
    rhea_hits: List[Dict[str, Any]] = []
    mcsa_hits: List[Dict[str, Any]] = []
    kegg_hits: List[Dict[str, Any]] = []
    pdb_hits: List[Dict[str, Any]] = []

    if allow_live_network:
        async with httpx.AsyncClient(timeout=10.0, headers=HTTP_HEADERS, transport=transport_override) as client:
            (
                (pm_rec, pm_articles),
                (epmc_rec, epmc_articles),
                (up_rec, uniprot_hits),
                (rhea_rec, rhea_hits),
                (mcsa_rec, mcsa_hits),
                (kegg_rec, kegg_hits),
                (pdb_rec, pdb_hits),
            ) = await asyncio.gather(
                _fetch_pubmed(client, search_name, [search_name]),
                _fetch_europe_pmc(client, search_name),
                _fetch_uniprot(client, search_name),
                _fetch_rhea(client, search_name),
                _fetch_mcsa(client, search_name),
                _fetch_kegg(client, search_name),
                _fetch_rcsb_pdb(client, search_name),
            )
            brenda_rec = await _fetch_brenda_status(search_name)
            audit.sources_queried.extend([pm_rec, epmc_rec, up_rec, rhea_rec, mcsa_rec, kegg_rec, pdb_rec, brenda_rec])
    else:
        for s_name, crit in [
            ("PubMed", True), ("Europe PMC", True), ("UniProt", True),
            ("Rhea", True), ("M-CSA", False), ("KEGG", False), ("RCSB PDB", False),
        ]:
            audit.sources_queried.append(
                SourceQueryRecord(
                    source_name=s_name,
                    is_critical=crit,
                    search_terms=[search_name],
                    retrieval_status="OFFLINE",
                    error_detail="Live network disabled for offline call.",
                )
            )
        audit.sources_queried.append(await _fetch_brenda_status(search_name))

    # Merge & filter literature (detect reviews vs primary experimental articles)
    all_lit: List[Dict[str, Any]] = []
    seen_titles = set()
    for art in pm_articles + epmc_articles:
        t_key = re.sub(r"\W+", "", (art.get("title") or "").lower())
        if not t_key or t_key in seen_titles:
            continue
        seen_titles.add(t_key)
        title_low = (art.get("title") or "").lower()
        is_rev = any(r in title_low for r in _REVIEW_INDICATORS) or "review" in str(art.get("pubtype", "")).lower()
        is_consort = any(c in title_low for c in _CONSORTIUM_INDICATORS)
        art["is_review"] = is_rev
        art["is_consortium_or_disappearance"] = is_consort
        art["evidence_tier"] = (
            EvidenceTier7.TIER_5_SECONDARY_REVIEW.value if is_rev
            else (EvidenceTier7.TIER_7_UNVERIFIED_ASSERTION.value if is_consort else EvidenceTier7.TIER_2_REPRODUCIBLE_BIOCHEMICAL.value)
        )
        all_lit.append(art)

    c_low = search_name.lower().strip()
    if use_curated_registry and c_low in VERIFIED_LITERATURE_REGISTRY:
        for reg in VERIFIED_LITERATURE_REGISTRY[c_low]:
            t_key = re.sub(r"\W+", "", (reg.get("title") or "").lower())
            if t_key not in seen_titles:
                seen_titles.add(t_key)
                all_lit.append({**reg, "source": "Verified Literature Registry", "is_review": False})

    candidates: List[NaturalEnzyme15FieldCard] = []
    rejected_candidates: List[NaturalEnzyme15FieldCard] = []
    seen_accessions = set()

    # 1. Verified curated biodegradation anchors
    curated_key = None
    if use_curated_registry:
        for k in VERIFIED_CURATED_ANCHORS:
            if k == c_low or k in c_low:
                curated_key = k
                break

    curated_source_rec = SourceQueryRecord(
        source_name="Curated Biodegradation Registry",
        is_critical=False,
        search_terms=[search_name],
        retrieval_status="SUCCESS" if curated_key else "EMPTY",
        records_retrieved=len(VERIFIED_CURATED_ANCHORS.get(curated_key, [])) if curated_key else 0,
    )
    audit.sources_queried.append(curated_source_rec)

    if curated_key:
        for idx, item in enumerate(VERIFIED_CURATED_ANCHORS[curated_key]):
            acc = item.get("uniprot_accession") or f"CUR_{curated_key}_{idx}"
            seen_accessions.add(acc)
            is_plant = "plant" in item.get("taxonomy_domain", "").lower() or "zea mays" in item.get("organism_and_strain", "").lower()
            tier = item.get("evidence_tier", EvidenceTier7.TIER_1_PRIMARY_EXPERIMENTAL)
            c6 = classify_candidate_6(
                tier=tier,
                is_exact_target_substrate=bool(item.get("is_exact_target_substrate", False)),
                is_plant_or_noncatabolic=is_plant,
                is_rejected=False,
            )
            if is_plant:
                c6 = CandidateClass6.REJECTED
                audit.excluded_items.append({
                    "item": item["enzyme_name"],
                    "reason": item.get("downgrade_reason", "Plant herbicide tolerance enzyme cannot be substituted for bacterial soil degradation."),
                })

            lit_for_cand = [a for a in all_lit if not a.get("is_review")] or all_lit[:2]
            card = NaturalEnzyme15FieldCard(
                candidate_id=f"NAT-{curated_key.upper()}-{idx + 1}",
                classification_6=c6,
                evidence_tier_7=tier,
                provenance_label=(
                    ProvenanceLabel.CONTRADICTED if is_plant
                    else ProvenanceLabel.EXPERIMENTAL_EVIDENCE
                ),
                enzyme_name=item["enzyme_name"],
                ec_number=item["ec_number"],
                uniprot_accession=item.get("uniprot_accession"),
                protein_sequence=None,
                organism_and_strain=item["organism_and_strain"],
                experimentally_verified_substrate=item["experimentally_verified_substrate"],
                reaction_equation=item["reaction_equation"],
                products=list(item.get("products", [])),
                catalytic_mechanism=item["catalytic_mechanism"],
                catalytic_residues=list(item.get("catalytic_residues", [])),
                cofactors_and_metal_ions=list(item.get("cofactors_and_metal_ions", [])),
                pdb_structure=item.get("pdb_structure"),
                experimental_literature=lit_for_cand[:5],
                published_kinetic_measurements=KineticMeasurement(
                    substrate=item["experimentally_verified_substrate"],
                    evidence_provenance=ProvenanceLabel.UNKNOWN.value,
                    notes=(
                        "Measured Km/kcat constants require direct primary-assay or BRENDA retrieval; "
                        "EnzySoil refuses to fabricate placeholder kinetics."
                    ),
                ),
                limitations_and_uncertainties=list(item.get("limitations", [])),
                taxonomy_domain=item.get("taxonomy_domain", "Bacteria"),
                reaction_outcome_type=item.get("reaction_outcome_type", ReactionOutcomeType.PRIMARY_BIOTRANSFORMATION),
                is_exact_target_substrate=bool(item.get("is_exact_target_substrate", False)) and not is_plant,
                rejection_or_downgrade_reason=item.get("downgrade_reason"),
                evidence_gap=item.get("downgrade_reason"),
            )
            if c6 == CandidateClass6.REJECTED:
                rejected_candidates.append(card)
            else:
                candidates.append(card)

    # 2. Live UniProt candidates (applying strict 7-tier & 6-class filtering)
    up_retained = 0
    up_rejected = 0
    _non_degradative_machinery = ("ubiquitin", "deubiquitin", "otu domain", "proteasome", "e3 ubiquitin", "histone", "kinase", "transcription factor")
    _downstream_metabolite_cues = (
        "hydroxydechloro", "cyanuric acid", "biuret", "allophanate",
        "trichloropyridin", "dihydroxypyridine", "downstream", "further degrades",
        "step 2", "step 3", "second step", "third step", "catabolism of intermediate",
    )
    for idx, u in enumerate(uniprot_hits):
        acc = u.get("accession") or ""
        if acc in seen_accessions:
            continue
        seen_accessions.add(acc)
        org = u.get("organism", "Unknown organism")
        pname = u.get("enzyme_name") or "UniProt Entry"
        ann = (u.get("annotation_text") or "") + " " + pname
        ann_low = ann.lower()
        pname_low = pname.lower()
        cat_act_low = (u.get("catalytic_activity_text") or "").lower()
        is_plant = any(p in org.lower() for p in ("zea mays", "arabidopsis", "glycine max", "oryza", "triticum", "nicotiana"))

        # Guard against full-text author/citation false matches (e.g. Aldrin author name on human ubiquitin enzymes)
        compound_in_functional_ann = c_low in ann_low
        if not compound_in_functional_ann and (
            any(k in ann_low for k in _non_degradative_machinery)
            or not any(k in ann_low for k in ("pesticide", "herbicide", "fungicide", "insecticide", "xenobiotic", "dehalogen", "organophosph", "triazine", "biodegrad"))
        ):
            card_rej = NaturalEnzyme15FieldCard(
                candidate_id=f"UP-{acc}",
                classification_6=CandidateClass6.REJECTED,
                evidence_tier_7=EvidenceTier7.TIER_7_UNVERIFIED_ASSERTION,
                provenance_label=ProvenanceLabel.UNVERIFIED if hasattr(ProvenanceLabel, "UNVERIFIED") else ProvenanceLabel.UNKNOWN,
                enzyme_name=pname,
                ec_number=u.get("ec_number") or "EC unannotated",
                uniprot_accession=acc,
                protein_sequence=u.get("sequence"),
                organism_and_strain=org,
                experimentally_verified_substrate="Unverified (target pesticide absent from FUNCTION / CATALYTIC ACTIVITY annotation)",
                reaction_equation=ann[:240] if ann.strip() else "Reaction equation unannotated in UniProt hit",
                products=["Unverified"],
                catalytic_mechanism="Full-text UniProt hit lacked target pesticide substrate or xenobiotic biodegradation evidence in functional annotations.",
                catalytic_residues=[],
                cofactors_and_metal_ions=[],
                pdb_structure={"pdb_id": u["pdb_ids"][0], "all_pdb_ids": u["pdb_ids"]} if u.get("pdb_ids") else None,
                experimental_literature=all_lit[:2],
                published_kinetic_measurements=KineticMeasurement(substrate=search_name),
                limitations_and_uncertainties=["Rejected: UniProt text match without functional or catalytic substrate support for target compound."],
                taxonomy_domain="Eukaryota" if "homo sapiens" in org.lower() or "mus musculus" in org.lower() or is_plant else "Unknown / UniProt Taxonomy",
                is_exact_target_substrate=False,
                rejection_or_downgrade_reason="False-positive UniProt text match: target compound absent from FUNCTION / CATALYTIC ACTIVITY annotation (e.g. bibliography/author match).",
            )
            up_rejected += 1
            rejected_candidates.append(card_rej)
            audit.excluded_items.append({"item": f"{acc} ({pname} — {org})", "reason": card_rej.rejection_or_downgrade_reason})
            continue

        # Guard against promoting downstream metabolite enzymes (e.g. AtzB/AtzD/Biuret hydrolase or TCP monooxygenase)
        # as parent-pesticide cleaving enzymes unless catalytic activity/protein name directly targets parent compound.
        is_downstream_metabolite = (
            any(m in pname_low or m in cat_act_low for m in _downstream_metabolite_cues)
            or (cat_act_low and c_low not in cat_act_low and c_low not in pname_low)
        )
        exact_match = (
            compound_in_functional_ann
            and not is_downstream_metabolite
            and not any(c in ann_low for c in _COMPUTATIONAL_INDICATORS)
        )
        reviewed = bool(u.get("reviewed", False))
        has_pdb = bool(u.get("pdb_ids"))

        tier = classify_evidence_tier(
            is_computational_only=(not reviewed and not exact_match and any(k in ann_low for k in _COMPUTATIONAL_INDICATORS)),
            has_purified_enzyme_assay=(reviewed and exact_match),
            has_reproducible_stoichiometry=exact_match,
            has_curated_db_link=reviewed or bool(u.get("ec_number")),
            has_experimental_pdb=has_pdb,
            is_unverified=(not reviewed and not compound_in_functional_ann),
        )
        c6 = classify_candidate_6(
            tier=tier,
            is_exact_target_substrate=exact_match,
            is_plant_or_noncatabolic=is_plant,
            is_rejected=(tier == EvidenceTier7.TIER_7_UNVERIFIED_ASSERTION),
        )
        pdb_dict = {"pdb_id": u["pdb_ids"][0], "all_pdb_ids": u["pdb_ids"]} if has_pdb else None
        card = NaturalEnzyme15FieldCard(
            candidate_id=f"UP-{acc}",
            classification_6=c6,
            evidence_tier_7=tier,
            provenance_label=(
                ProvenanceLabel.EXPERIMENTAL_EVIDENCE if c6 == CandidateClass6.DIRECTLY_VERIFIED_FOR_TARGET_SUBSTRATE
                else ProvenanceLabel.CURATED_DATABASE_EVIDENCE
            ),
            enzyme_name=pname,
            ec_number=u.get("ec_number") or "EC unannotated",
            uniprot_accession=acc,
            protein_sequence=u.get("sequence"),
            organism_and_strain=org,
            experimentally_verified_substrate=(
                search_name if exact_match
                else ("Downstream metabolite in pathway (not parent target)" if is_downstream_metabolite else "See UniProt functional annotation (substrate specificity unverified)")
            ),
            reaction_equation=ann[:240] if ann.strip() else "Reaction equation unannotated in UniProt hit",
            products=["Unverified without primary biochemical product assay"],
            catalytic_mechanism="Retrieved from live UniProtKB functional annotation; verify primary experimental study before assuming catalysis.",
            catalytic_residues=[],
            cofactors_and_metal_ions=[],
            pdb_structure=pdb_dict,
            experimental_literature=all_lit[:4],
            published_kinetic_measurements=KineticMeasurement(substrate=search_name),
            limitations_and_uncertainties=[
                "Downstream metabolite-degrading enzyme rather than initial parent-pesticide cleaving enzyme." if is_downstream_metabolite
                else (
                    "UniProt entry retrieved live; confirm purified enzyme kinetics for exact target pesticide." if not exact_match
                    else "Verify kinetic parameters (Km, kcat) directly from linked primary papers."
                )
            ],
            taxonomy_domain="Eukaryota (Plantae)" if is_plant else "Unknown / UniProt Taxonomy",
            reaction_outcome_type=(
                ReactionOutcomeType.METABOLITE_DEGRADATION if is_downstream_metabolite
                else ReactionOutcomeType.PRIMARY_BIOTRANSFORMATION
            ),
            is_exact_target_substrate=exact_match,
            rejection_or_downgrade_reason=(
                "Downstream pathway metabolite enzyme (does not directly cleave parent substrate)" if is_downstream_metabolite
                else ("Unverified annotation transfer or plant homolog" if c6 in (CandidateClass6.REJECTED, CandidateClass6.UNVERIFIED) else None)
            ),
            evidence_gap="Downstream pathway / metabolite-degrading enzyme rather than primary parent-pesticide cleavage." if is_downstream_metabolite else None,
        )
        if c6 == CandidateClass6.REJECTED:
            up_rejected += 1
            rejected_candidates.append(card)
            audit.excluded_items.append({"item": f"{acc} ({org})", "reason": "Insufficient substrate-specific evidence in UniProt annotation."})
        else:
            up_retained += 1
            candidates.append(card)

    # Enrich candidate protein sequence from UniProt match when curated anchor exists
    up_seq_map = {u.get("accession"): u.get("sequence") for u in uniprot_hits if u.get("accession") and u.get("sequence")}
    for c in candidates:
        if c.uniprot_accession and not c.protein_sequence and c.uniprot_accession in up_seq_map:
            c.protein_sequence = up_seq_map[c.uniprot_accession]

    # Update search audit summary metrics
    for sr in audit.sources_queried:
        if sr.source_name == "UniProt":
            sr.records_retained = up_retained
            sr.records_rejected = up_rejected
        elif sr.source_name in ("PubMed", "Europe PMC"):
            sr.records_retained = sum(1 for a in all_lit if a.get("source") == sr.source_name and not a.get("is_review"))
            sr.records_rejected = sum(1 for a in all_lit if a.get("source") == sr.source_name and a.get("is_review"))

    audit.total_sources = len(audit.sources_queried)
    ok_statuses = {"SUCCESS", "EMPTY"}
    audit.successful_sources = sum(1 for s in audit.sources_queried if s.retrieval_status in ok_statuses)
    audit.failed_sources = sum(1 for s in audit.sources_queried if s.retrieval_status in ("ERROR", "TIMEOUT", "OFFLINE"))
    audit.critical_failures = [
        s.source_name for s in audit.sources_queried if s.is_critical and s.retrieval_status not in ok_statuses
    ]
    critical_total = sum(1 for s in audit.sources_queried if s.is_critical)
    critical_ok = sum(1 for s in audit.sources_queried if s.is_critical and s.retrieval_status in ok_statuses)
    audit.source_coverage_ratio = round(critical_ok / critical_total, 2) if critical_total else 0.0
    # Can only conclude "no natural enzyme exists" (Case C) if ALL critical databases succeeded
    # (or at least 3 of 4 critical DBs including PubMed/EuropePMC + UniProt + Rhea succeeded cleanly).
    audit.search_complete_enough_for_negative_claim = (
        len(audit.critical_failures) == 0 and critical_ok >= 3
    )

    # Rank candidates strictly by 6-class tier (DIRECTLY_VERIFIED first)
    priority_order = {
        CandidateClass6.DIRECTLY_VERIFIED_FOR_TARGET_SUBSTRATE: 0,
        CandidateClass6.EXPERIMENTALLY_VERIFIED_FOR_RELATED_SUBSTRATE: 1,
        CandidateClass6.BIOLOGICALLY_PLAUSIBLE_CANDIDATE: 2,
        CandidateClass6.COMPUTATIONAL_ONLY: 3,
        CandidateClass6.UNVERIFIED: 4,
        CandidateClass6.REJECTED: 5,
    }
    candidates.sort(key=lambda c: priority_order.get(c.classification_6, 9))

    return {
        "chemical_verification": chem,
        "search_audit": audit,
        "candidates": candidates,
        "rejected_candidates": rejected_candidates,
        "literature_records": all_lit,
        "rhea_reactions": rhea_hits,
        "mcsa_hits": mcsa_hits,
        "kegg_records": kegg_hits,
        "pdb_hits": pdb_hits,
    }
