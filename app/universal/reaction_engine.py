"""
Chemistry-Aware Reaction Engine
Predicts microbial degradation reactions for any pesticide compound using
a rules-based REACTION_RULES registry keyed on functional group patterns.
RDKit is used for SMARTS matching when available; keyword fallback otherwise.
"""
from __future__ import annotations

import logging
import re
import uuid
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from .chemical_identity_resolver import ChemicalIdentity

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Optional RDKit
# ---------------------------------------------------------------------------
try:
    from rdkit import Chem  # type: ignore
    _RDKIT_AVAILABLE = True
except ImportError:
    _RDKIT_AVAILABLE = False


# ---------------------------------------------------------------------------
# Data model
# ---------------------------------------------------------------------------

@dataclass
class ReactionPrediction:
    """A single predicted enzymatic degradation reaction."""
    reaction_id: str
    substrate_smiles: Optional[str]
    product_smiles: Optional[str]           # None if not determined
    reaction_type: str
    transformation_family: str
    enzyme_family: str
    ec_number: str
    cofactors: List[str]
    bond_broken: str
    bond_formed: str
    atom_mapping_description: Optional[str]
    chemical_balance_check: bool            # True if products balance substrate
    evidence_sources: List[str]
    confidence: float                       # 0.0–1.0
    uncertainty: str


# ---------------------------------------------------------------------------
# REACTION_RULES registry
# Maps rule_id → {smarts (list), keywords (list), and reaction metadata}
# ---------------------------------------------------------------------------

REACTION_RULES: Dict[str, Dict[str, Any]] = {

    # 1. Organophosphate P-O ester hydrolysis
    "OP_HYDROLYSIS": {
        "smarts": ["[P](=O)(OC)(OC)", "[P](=S)(OC)(OC)"],
        "keywords": ["organophosphate", "phosphate ester", "thiophosphate", "phosphotriester",
                     "chlorpyrifos", "malathion", "parathion", "diazinon", "acephate"],
        "functional_group_trigger": "Phosphate ester",
        "reaction_type": "Hydrolysis",
        "transformation_family": "P-O ester hydrolysis",
        "enzyme_family": "Phosphotriesterase / OPH",
        "ec_number": "3.1.8.1",
        "cofactors": ["Zn2+", "Co2+"],
        "bond_broken": "P-O ester",
        "bond_formed": "P-OH, R-OH (alcohol/phenol)",
        "product_smarts": None,
        "confidence_base": 0.92,
        "uncertainty": "Substrate scope depends on leaving-group pKa; thioates may require P450 desulfurization first",
    },

    # 2. Aryl ether oxidative cleavage
    "ARYL_ETHER_CLEAVAGE": {
        "smarts": ["cOC"],
        "keywords": ["aryl ether", "phenoxy", "diphenyl ether", "2,4-d", "clopyralid", "acifluorfen"],
        "functional_group_trigger": "Aryl ether",
        "reaction_type": "Oxidation",
        "transformation_family": "Oxidative aryl-ether cleavage",
        "enzyme_family": "Dioxygenase",
        "ec_number": "1.14.11.-",
        "cofactors": ["Fe2+", "2-Oxoglutarate", "O2"],
        "bond_broken": "Ar-O-C ether bond",
        "bond_formed": "Phenol, Carboxylate",
        "product_smarts": None,
        "confidence_base": 0.88,
        "uncertainty": "May require prior ring activation by monooxygenase",
    },

    # 3. Methyl aryl ether O-demethylation
    "O_DEMETHYLATION": {
        "smarts": ["cOC", "COc", "c1ccccc1OC"],
        "keywords": ["methyl ether", "o-demethylation", "methoxy", "anisole", "veratrole",
                     "fenamiphos", "chlorfenvinphos", "dicamba", "chloramben", "benzoic", "dmo"],
        "functional_group_trigger": "Aryl ether",
        "reaction_type": "Oxidation",
        "transformation_family": "O-demethylation",
        "enzyme_family": "Rieske oxygenase (Dicamba O-demethylase)",
        "ec_number": "1.14.13.-",
        "cofactors": ["FAD", "NADH", "Fe-S cluster", "Non-heme Fe(II)", "O2"],
        "bond_broken": "Ar-O-CH3 methyl ether bond",
        "bond_formed": "Ar-OH (3,6-dichlorosalicylic acid), Formaldehyde",
        "product_smarts": None,
        "confidence_base": 0.88,
        "uncertainty": "Rieske non-heme iron oxygenase requires electron-transfer partner (ferredoxin/reductase)",
    },

    # 4. s-Triazine C-Cl hydrolytic dechlorination
    "TRIAZINE_DECHLORINATION": {
        "smarts": ["nCl", "c1ncncn1"],
        "keywords": ["triazine", "atrazine", "simazine", "cyanazine", "propazine",
                     "terbuthylazine", "chlorotriazine"],
        "functional_group_trigger": "s-Triazine ring",
        "reaction_type": "Hydrolysis",
        "transformation_family": "Hydrolytic dechlorination",
        "enzyme_family": "Chlorohydrolase (AtzA/TrzN)",
        "ec_number": "3.8.1.5",
        "cofactors": ["H2O"],
        "bond_broken": "Ar-Cl bond (triazine C-Cl)",
        "bond_formed": "Ar-OH (hydroxyatrazine), HCl",
        "product_smarts": None,
        "confidence_base": 0.95,
        "uncertainty": "TrzN and AtzA have overlapping but distinct substrate ranges",
    },

    # 5. Carbamate ester hydrolysis
    "CARBAMATE_HYDROLYSIS": {
        "smarts": ["OC(=O)N", "NC(=O)O"],
        "keywords": ["carbamate", "carbaryl", "carbofuran", "aldicarb", "bendiocarb",
                     "methomyl", "oxamyl", "pirimicarb"],
        "functional_group_trigger": "Carbamate ester",
        "reaction_type": "Hydrolysis",
        "transformation_family": "Carbamate ester hydrolysis",
        "enzyme_family": "Carbamate hydrolase",
        "ec_number": "3.1.1.-",
        "cofactors": ["H2O"],
        "bond_broken": "O-C(=O)-N bond",
        "bond_formed": "Alcohol, Carbamic acid → CO2 + amine",
        "product_smarts": None,
        "confidence_base": 0.91,
        "uncertainty": "Products may retain acute toxicity (e.g. aldicarb sulfoxide)",
    },

    # 6. Aromatic ring cleavage (catechol intermediate)
    "RING_CLEAVAGE": {
        "smarts": ["c1ccccc1O", "c1cc(O)ccc1O"],
        "keywords": ["aromatic", "ring cleavage", "catechol", "phenol", "benzene",
                     "chlorobenzene", "chlorophenol", "catechol dioxygenase"],
        "functional_group_trigger": "Phenol",
        "reaction_type": "Oxidation",
        "transformation_family": "Aromatic ring cleavage",
        "enzyme_family": "Catechol dioxygenase",
        "ec_number": "1.13.11.-",
        "cofactors": ["Fe3+", "O2"],
        "bond_broken": "Aromatic C-C bond (ortho or meta)",
        "bond_formed": "Muconate / 2-hydroxymuconate",
        "product_smarts": None,
        "confidence_base": 0.85,
        "uncertainty": "Requires prior hydroxylation to catechol; ortho vs. meta cleavage pathway depends on organism",
    },

    # 7. C-halogen reductive/hydrolytic dehalogenation
    "DEHALOGENATION": {
        "smarts": ["[CX4]Cl", "cCl", "[CX4]Br", "cBr", "nCl"],
        "keywords": ["dehalogenation", "organochlorine", "chlorinated", "lindane", "ddt",
                     "dieldrin", "heptachlor", "chlordane", "reductive dehalogenase",
                     "aminopyralid", "clopyralid", "picloram", "dicamba", "chlorfenapyr"],
        "functional_group_trigger": "Halogen (C-Cl)",
        "reaction_type": "Reductive/Hydrolytic",
        "transformation_family": "Dehalogenation",
        "enzyme_family": "Reductive dehalogenase / Haloalkane dehalogenase",
        "ec_number": "3.8.1.-",
        "cofactors": ["Cobalamin (B12)", "Fe-S cluster", "H2O"],
        "bond_broken": "C-Cl or C-Br bond",
        "bond_formed": "C-H (reductive) or C-OH (hydrolytic), HCl/HBr",
        "product_smarts": None,
        "confidence_base": 0.84,
        "uncertainty": "Reductive pathway requires anoxic conditions; hydrolytic pathway aerobic",
    },

    # 7b. Pyridinecarboxylic acid degradation (Aminopyralid, Picloram, Clopyralid)
    "PYRIDINE_DEGRADATION": {
        "smarts": ["n1c(Cl)c(N)cc1C(=O)O", "n1ccccc1C(=O)O", "c1ccncc1"],
        "keywords": ["pyridine", "pyridinecarboxylic", "aminopyralid", "picloram", "clopyralid", "fluroxypyr"],
        "functional_group_trigger": "Pyridine ring",
        "reaction_type": "Oxidative/Dehalogenation",
        "transformation_family": "Pyridine ring dehalogenation & cleavage",
        "enzyme_family": "Pyridine dioxygenase / Halopyridine dehalogenase",
        "ec_number": "1.14.12.-",
        "cofactors": ["Fe2+", "NADH", "O2"],
        "bond_broken": "Pyridine C-Cl and C-C/C-N ring bonds",
        "bond_formed": "Hydroxy-pyridine intermediates -> aliphatic semialdehyde",
        "product_smarts": None,
        "confidence_base": 0.81,
        "uncertainty": "Persistent auxinic herbicide; degradation proceeds via slow aerobic co-metabolism",
    },

    # 7c. Polymeric dithiocarbamate abiotic coordination-complex dissociation (Mancozeb, Maneb, Zineb)
    # Kept strictly separate from downstream ETU secondary microbial oxidation.
    "DITHIOCARBAMATE_ABIOTIC_DISSOCIATION": {
        "smarts": ["SC(=S)N", "NC(=S)[S-]", "C(=S)S"],
        "keywords": ["dithiocarbamate", "mancozeb", "maneb", "zineb", "thiram", "ferbam",
                     "metiram", "propineb", "ziram", "ebdc"],
        "functional_group_trigger": "Dithiocarbamate",
        "reaction_type": "Abiotic Transformation",
        "transformation_family": "Abiotic dithiocarbamate complex dissociation & CS2 release",
        "enzyme_family": "None (abiotic aqueous chelate dissociation; no characterized parent-complex enzyme)",
        "ec_number": "",
        "cofactors": ["H2O"],
        "bond_broken": "Metal-ligand coordination bonds and dithiocarbamate C-S / C=S linkages",
        "bond_formed": "Ethylenethiourea (ETU), Carbon disulfide (CS2), and released Mn2+/Zn2+ ions (aqueous dissociation)",
        "product_smarts": None,
        "confidence_base": 0.78,
        "uncertainty": (
            "Initial transformation is predominantly abiotic aqueous coordination-complex dissociation "
            "(not an experimentally established enzymatic hydrolysis); Mn2+ and Zn2+ are released structural ions, "
            "not catalytic enzyme cofactors. Any downstream microbial oxidation of ETU is a separate subsequent step."
        ),
    },

    # 7d. Downstream ETU metabolite oxidative desulfurization (separate from parent EBDC dissociation)
    "ETU_MICROBIAL_OXIDATION": {
        "smarts": ["C1CNC(=S)N1", "N1CCNC1=S"],
        "keywords": ["ethylenethiourea", "etu", "imidazolidine-2-thione"],
        "functional_group_trigger": "",
        "reaction_type": "Oxidation",
        "transformation_family": "Secondary microbial ETU oxidative desulfurization",
        "enzyme_family": "Uncharacterized microbial enzyme (downstream ETU oxidation; proposed)",
        "ec_number": "",
        "cofactors": [],
        "bond_broken": "ETU thiourea C=S bond (downstream metabolite step)",
        "bond_formed": "Ethyleneurea (EU)",
        "product_smarts": None,
        "confidence_base": 0.55,
        "uncertainty": (
            "Secondary transformation applies only to liberated ethylenethiourea (ETU), separate from initial "
            "Mancozeb/EBDC abiotic dissociation; responsible microbial enzymes and cofactors are uncharacterized."
        ),
    },

    # 8. Nitrile hydrolysis
    "NITRILE_HYDROLYSIS": {
        "smarts": ["C#N"],
        "keywords": ["nitrile", "cyano", "acetamiprid", "chlorothalonil", "bromoxynil",
                     "ioxynil", "nitrilase", "nitrile hydratase"],
        "functional_group_trigger": "Nitrile",
        "reaction_type": "Hydrolysis",
        "transformation_family": "Nitrile hydrolysis",
        "enzyme_family": "Nitrilase / Nitrile hydratase + Amidase",
        "ec_number": "3.5.5.1",
        "cofactors": ["H2O"],
        "bond_broken": "C≡N triple bond",
        "bond_formed": "Carboxylic acid (nitrilase) or Amide then acid (nitrile hydratase+amidase)",
        "product_smarts": None,
        "confidence_base": 0.87,
        "uncertainty": "Nitrilase gives direct acid; nitrile hydratase gives amide intermediate",
    },

    # 9. Amide bond hydrolysis
    "AMIDE_HYDROLYSIS": {
        "smarts": ["C(=O)N"],
        "keywords": ["amide", "amidase", "acetamide", "chloroacetanilide", "propanil",
                     "diflubenzuron", "boscalid"],
        "functional_group_trigger": "Amide bond",
        "reaction_type": "Hydrolysis",
        "transformation_family": "Amide bond hydrolysis",
        "enzyme_family": "Amidase",
        "ec_number": "3.5.1.4",
        "cofactors": ["H2O"],
        "bond_broken": "C(=O)-N amide bond",
        "bond_formed": "Carboxylic acid + Amine",
        "product_smarts": None,
        "confidence_base": 0.84,
        "uncertainty": "Rate depends on N-substitution; N-aryl amides more resistant",
    },

    # 10. Pyrethroid ester hydrolysis
    "PYRETHROID_ESTER_HYDROLYSIS": {
        "smarts": ["CC1(C)C(C=C)C1C(=O)OC", "C(=O)OCC"],
        "keywords": ["pyrethroid", "pyrethrin", "permethrin", "cypermethrin", "deltamethrin",
                     "bifenthrin", "lambda-cyhalothrin", "esfenvalerate", "pyrethroid esterase"],
        "functional_group_trigger": "Ester bond",
        "reaction_type": "Hydrolysis",
        "transformation_family": "Pyrethroid ester hydrolysis",
        "enzyme_family": "Pyrethroid esterase (PytH/PytZ/CarE)",
        "ec_number": "3.1.1.-",
        "cofactors": ["H2O"],
        "bond_broken": "Central ester C(=O)-O bond",
        "bond_formed": "Cyclopropane carboxylic acid + Alcohol/cyanohydrin",
        "product_smarts": None,
        "confidence_base": 0.90,
        "uncertainty": "Cyanohydrin product decomposes to aldehyde + HCN; stereochemistry affects rate",
    },

    # 11. Neonicotinoid nitro/nitroimino reduction
    "NEONICOTINOID_REDUCTION": {
        "smarts": ["[N+](=O)[O-]", "N=C\\[N+](=O)[O-]", "NC(=N[N+](=O)[O-])"],
        "keywords": ["neonicotinoid", "imidacloprid", "thiamethoxam", "clothianidin",
                     "dinotefuran", "nitenpyram", "nitroimine", "nitroguanidine",
                     "nitroreductase"],
        "functional_group_trigger": "Nitro group",
        "reaction_type": "Reduction",
        "transformation_family": "Nitro/nitroimino reduction",
        "enzyme_family": "Nitroreductase / CYP450",
        "ec_number": "1.6.6.-",
        "cofactors": ["NADH", "NADPH", "FMN"],
        "bond_broken": "N-NO2 / N=NO2 bond",
        "bond_formed": "N-NH2 (amine) or N-NHOH (hydroxylamine)",
        "product_smarts": None,
        "confidence_base": 0.83,
        "uncertainty": "Hydroxylamine intermediate can be more toxic; full reduction to amine requires further steps",
    },

    # 12. Sulfonylurea bridge hydrolysis
    "SULFONYLUREA_HYDROLYSIS": {
        "smarts": ["S(=O)(=O)NC(=O)N"],
        "keywords": ["sulfonylurea", "metsulfuron", "chlorsulfuron", "tribenuron",
                     "nicosulfuron", "rimsulfuron", "sulfonylurea hydrolase"],
        "functional_group_trigger": "Sulfonylurea bridge",
        "reaction_type": "Hydrolysis",
        "transformation_family": "Sulfonylurea bridge hydrolysis",
        "enzyme_family": "Sulfonylurea hydrolase",
        "ec_number": "3.5.1.-",
        "cofactors": ["H2O"],
        "bond_broken": "SO2-NH or NH-CO bond in sulfonylurea bridge",
        "bond_formed": "Sulfonamide + Amino triazine/pyrimidine",
        "product_smarts": None,
        "confidence_base": 0.86,
        "uncertainty": "pH-dependent abiotic hydrolysis competes with enzymatic pathway",
    },

    # 13. Triazole ring hydroxylation (CYP450)
    "TRIAZOLE_HYDROXYLATION": {
        "smarts": ["c1cnn[nH]1", "n1ccnn1", "C1=NC=NN=C1"],
        "keywords": ["triazole", "tebuconazole", "propiconazole", "epoxiconazole",
                     "cyproconazole", "flusilazole", "hexaconazole", "cyp450", "dmi fungicide"],
        "functional_group_trigger": "Triazole ring",
        "reaction_type": "Oxidation",
        "transformation_family": "Triazole ring hydroxylation",
        "enzyme_family": "Cytochrome P450 monooxygenase (CYP)",
        "ec_number": "1.14.14.-",
        "cofactors": ["NADPH", "O2", "CYP reductase"],
        "bond_broken": "C-H bond adjacent to triazole",
        "bond_formed": "C-OH (hydroxylated metabolite)",
        "product_smarts": None,
        "confidence_base": 0.81,
        "uncertainty": "Triazole metabolites may still inhibit CYP51; complete ring opening rare",
    },

    # 14. Strobilurin methoxy acrylate / ester cleavage
    "STROBILURIN_ESTER_CLEAVAGE": {
        "smarts": ["C=C(C(=O)OC)c1ccccc1O", "C(=O)OC"],
        "keywords": ["strobilurin", "azoxystrobin", "pyraclostrobin", "trifloxystrobin",
                     "picoxystrobin", "kresoxim-methyl", "strobilurin esterase", "qoi fungicide"],
        "functional_group_trigger": "Methoxy acrylate",
        "reaction_type": "Hydrolysis",
        "transformation_family": "Strobilurin acrylate/ether ester cleavage",
        "enzyme_family": "Carboxylesterase / Strobilurin esterase",
        "ec_number": "3.1.1.-",
        "cofactors": ["H2O"],
        "bond_broken": "Acrylate C(=O)-O ester or aryl-O ether",
        "bond_formed": "Free acid + alcohol/phenol",
        "product_smarts": None,
        "confidence_base": 0.85,
        "uncertainty": "Methoxy-acrylate isomerization (E→Z) can precede or follow ester cleavage",
    },

    # 15. Chloroacetanilide glutathione conjugation / dehalogenation
    "CHLOROACETANILIDE_CONJUGATION": {
        "smarts": ["ClCC(=O)N", "ClCC(=O)N(C)c1ccccc1", "CCC1=C(C(=CC=C1)C)N(COCC)C(=O)CCl"],
        "keywords": ["chloroacetanilide", "acetochlor", "alachlor", "metolachlor", "butachlor",
                     "propachlor", "glutathione s-transferase", "gst", "acetanilide"],
        "functional_group_trigger": "Alpha-chloroacetamide",
        "reaction_type": "Substitution / Conjugation",
        "transformation_family": "Glutathione S-transferase conjugation / C-Cl displacement",
        "enzyme_family": "Glutathione S-transferase (GST) / Dehalogenase",
        "ec_number": "2.5.1.18",
        "cofactors": ["Glutathione (GSH)"],
        "bond_broken": "C-Cl alpha-chloroacetamide covalent bond",
        "bond_formed": "C-S glutathione thioether bond (Acetochlor-GSH) + Chloride ion",
        "product_smarts": None,
        "confidence_base": 0.94,
        "uncertainty": "Secondary peptidase/oxidase catabolism forms ESA and OA metabolites",
    },
}


# ---------------------------------------------------------------------------
# SMARTS matching helpers
# ---------------------------------------------------------------------------

def _smarts_match_any(smiles: str, smarts_list: List[str]) -> bool:
    if not _RDKIT_AVAILABLE or not smiles:
        return False
    mol = Chem.MolFromSmiles(smiles)
    if mol is None:
        return False
    for smt in smarts_list:
        patt = Chem.MolFromSmarts(smt)
        if patt and mol.HasSubstructMatch(patt):
            return True
    return False


def _keyword_match_any(text: str, keywords: List[str]) -> bool:
    """
    Match keywords on alphanumeric token boundaries so unrelated chemical terms
    do not cross-match as substrings (e.g., 'carbamate' never matches 'dithiocarbamate').
    """
    text_lower = (text or "").lower()
    for kw in keywords:
        kw_l = (kw or "").strip().lower()
        if not kw_l:
            continue
        if re.search(rf"(?<![a-z0-9]){re.escape(kw_l)}(?![a-z0-9])", text_lower):
            return True
    return False


def _fg_trigger_present(functional_groups: List[str], trigger: str) -> bool:
    """Match functional-group trigger on token boundaries rather than raw substrings."""
    if not trigger:
        return False
    trig_l = trigger.strip().lower()
    pattern = rf"(?<![a-z0-9]){re.escape(trig_l)}(?![a-z0-9])"
    return any(bool(re.search(pattern, str(fg).lower())) for fg in functional_groups)


def _passes_elemental_prerequisite(rule_id: str, formula: str) -> bool:
    """Reject rules requiring elements explicitly absent from a known molecular formula."""
    if not formula or formula.strip() in ("Unknown", "N/A", ""):
        return True
    try:
        from .chemical_balance import parse_formula
        elem = parse_formula(formula)
    except Exception:
        return True
    if not elem.to_dict():
        return True

    if rule_id == "CARBAMATE_HYDROLYSIS":
        # Carbamate O-C(=O)-N requires >=2 O atoms and >=1 N atom
        return elem.O >= 2 and elem.N >= 1
    if rule_id in ("PYRETHROID_ESTER_HYDROLYSIS", "STROBILURIN_ESTER_CLEAVAGE", "ARYL_ETHER_CLEAVAGE", "O_DEMETHYLATION"):
        return elem.O >= 1
    if rule_id == "OP_HYDROLYSIS":
        return elem.P >= 1 and (elem.O >= 1 or elem.S >= 1)
    if rule_id == "DITHIOCARBAMATE_ABIOTIC_DISSOCIATION":
        return elem.S >= 2 and elem.N >= 1
    if rule_id == "ETU_MICROBIAL_OXIDATION":
        return elem.S >= 1 and elem.N >= 2
    if rule_id == "DEHALOGENATION":
        return (elem.Cl + elem.Br + elem.F + elem.I) >= 1
    return True


# ---------------------------------------------------------------------------
# Atom-mapping attempt (RDKit, simple cases only)
# ---------------------------------------------------------------------------

def _attempt_atom_mapping(substrate_smiles: str, bond_broken: str) -> Optional[str]:
    """Very lightweight atom mapping description — not a full AAM algorithm."""
    if not _RDKIT_AVAILABLE or not substrate_smiles:
        return None
    mol = Chem.MolFromSmiles(substrate_smiles)
    if mol is None:
        return None
    n_atoms = mol.GetNumAtoms()
    return (
        f"Substrate has {n_atoms} heavy atoms. "
        f"Primary scissile bond: '{bond_broken}'. "
        "Full atom-atom mapping requires RXN-mapper or Rxn-SMARTS tooling."
    )


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def predict_reactions(
    chemical_identity: "ChemicalIdentity",
    classification: Optional[Any] = None,
) -> List[ReactionPrediction]:
    """
    Predict microbial degradation reactions for a compound.

    Selection logic:
    1. For each rule in REACTION_RULES, test:
       a. SMARTS match on substrate SMILES (if RDKit available)
       b. Keyword match on compound name + classification labels
       c. Functional group trigger present in ChemicalIdentity.functional_groups
    2. Rule is included if any of the above match.
    3. Confidence is boosted +0.05 for SMARTS match, +0.03 for FG trigger.
    4. Results are sorted descending by confidence.

    Parameters
    ----------
    chemical_identity : ChemicalIdentity
        Resolved identity from chemical_identity_resolver.resolve_identity().
    classification : List[PesticideClassification], optional
        Classifications from pesticide_classifier.classify_compound().

    Returns
    -------
    List[ReactionPrediction]
        Ordered list of predictions (highest confidence first).
    """
    smiles = getattr(chemical_identity, "smiles", "") or ""
    compound_name = getattr(chemical_identity, "compound_name", "") or ""
    formula = getattr(chemical_identity, "formula", "") or ""
    fgs = getattr(chemical_identity, "functional_groups", []) or []
    rbs = getattr(chemical_identity, "reactive_bonds", []) or []

    if classification is None:
        from .pesticide_classifier import classify_compound
        classification = classify_compound(
            smiles,
            compound_name,
            formula,
        )
    elif not isinstance(classification, (list, tuple)):
        classification = [classification]

    has_dithiocarbamate_marker = (
        "dithiocarbamate" in compound_name.lower()
        or any("dithiocarbamate" in str(x).lower() for x in (fgs + rbs))
    )

    # Build class label text for keyword matching
    class_tokens = []
    for c in classification:
        sub_l = str(getattr(c, "chemical_subclass", "") or "").lower()
        props = getattr(c, "physicochemical_properties", None) or {}
        smarts_ok = bool(props.get("smarts_match")) if isinstance(props, dict) else False
        # Do not propagate unconfirmed classifier substring 'carbamate' hit on dithiocarbamate compounds
        if has_dithiocarbamate_marker and sub_l == "insecticide:carbamate" and not smarts_ok:
            continue
        if hasattr(c, "chemical_classes"):
            class_tokens.extend(c.chemical_classes)
        if hasattr(c, "functional_groups"):
            class_tokens.extend(c.functional_groups)
        if hasattr(c, "primary_class"):
            class_tokens.append(c.primary_class)
        if hasattr(c, "subclass"):
            class_tokens.append(c.subclass)
        if isinstance(c, str):
            class_tokens.append(c)
    class_labels = " ".join(class_tokens)
    search_text = f"{compound_name} {class_labels} {' '.join(fgs)} {' '.join(rbs)}"

    predictions: List[ReactionPrediction] = []

    for rule_id, rule in REACTION_RULES.items():
        if not _passes_elemental_prerequisite(rule_id, formula):
            continue
        smarts_hit = _smarts_match_any(smiles, rule.get("smarts", []))
        keyword_hit = _keyword_match_any(search_text, rule.get("keywords", []))
        fg_hit = _fg_trigger_present(fgs + rbs, rule.get("functional_group_trigger", ""))

        if not (smarts_hit or keyword_hit or fg_hit):
            continue

        confidence = rule["confidence_base"]
        if smarts_hit:
            confidence = min(1.0, confidence + 0.05)
        if fg_hit:
            confidence = min(1.0, confidence + 0.03)

        # Simple chemical balance check: if no product SMARTS, mark False
        balance_check = False   # Requires product SMARTS + atom-count verification

        atom_map = _attempt_atom_mapping(smiles, rule["bond_broken"])

        pred = ReactionPrediction(
            reaction_id=f"{rule_id}_{uuid.uuid4().hex[:8]}",
            substrate_smiles=smiles or None,
            product_smiles=None,  # Determined experimentally or via RetroRules
            reaction_type=rule["reaction_type"],
            transformation_family=rule["transformation_family"],
            enzyme_family=rule["enzyme_family"],
            ec_number=rule["ec_number"],
            cofactors=list(rule.get("cofactors", [])),
            bond_broken=rule["bond_broken"],
            bond_formed=rule["bond_formed"],
            atom_mapping_description=atom_map,
            chemical_balance_check=balance_check,
            evidence_sources=["REACTION_RULES registry (EnzySoil v3)", "SMARTS substructure match"]
                              if smarts_hit else ["REACTION_RULES registry (EnzySoil v3)", "Keyword/FG inference"],
            confidence=round(confidence, 3),
            uncertainty=rule["uncertainty"],
        )
        predictions.append(pred)

    # Sort by confidence descending
    predictions.sort(key=lambda p: p.confidence, reverse=True)
    return predictions
