"""
Universal Pesticide Classification Registry
Classifies any pesticide compound into one or more chemical classes using
SMARTS-based pattern matching (RDKit, if available) with a text-based fallback.
Registry is fully extensible: add a new entry to PESTICIDE_CLASS_REGISTRY only.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

# ---------------------------------------------------------------------------
# Data model
# ---------------------------------------------------------------------------

@dataclass
class PesticideClassification:
    """Canonical classification record for a single pesticide chemical class."""
    name: str
    cas: Optional[str] = None
    formula: Optional[str] = None
    molecular_weight: Optional[float] = None
    smiles: Optional[str] = None
    inchi: Optional[str] = None
    iupac_name: Optional[str] = None
    chemical_classes: List[str] = field(default_factory=list)
    functional_groups: List[str] = field(default_factory=list)
    mode_of_action: Optional[str] = None
    target_site: Optional[str] = None
    chemical_subclass: Optional[str] = None
    ionisation_at_pH7: Optional[str] = None
    physicochemical_properties: Dict[str, Any] = field(default_factory=dict)
    evidence_level: str = "PREDICTED"  # EXPERIMENTAL | PREDICTED | INFERRED


# ---------------------------------------------------------------------------
# Registry — maps class name → {smarts, reaction_families, keywords, ...}
# Add a new class by appending to this dict only. No other changes required.
# ---------------------------------------------------------------------------

PESTICIDE_CLASS_REGISTRY: Dict[str, Dict[str, Any]] = {

    # ── Herbicides ────────────────────────────────────────────────────────
    "Herbicide:Glyphosate/Phosphonate": {
        "category": "Herbicide",
        "smarts": ["[P](=O)(O)(O)CN"],           # phosphono-methyl-amino core
        "keywords": ["glyphosate", "phosphonate", "aminomethyl phosphonic", "ampa"],
        "reaction_families": ["C-P bond cleavage", "C-N bond hydrolysis", "EPSP synthase inhibition"],
        "functional_groups": ["Phosphonate", "Aminomethyl"],
        "mode_of_action": "EPSP synthase inhibitor (HRAC Group 9)",
        "target_site": "5-enolpyruvylshikimate-3-phosphate synthase",
    },
    "Herbicide:Phenoxy": {
        "category": "Herbicide",
        "smarts": ["c1ccc(OCC(=O)O)cc1", "c1cc(OCC(=O)O)ccc1"],
        "keywords": ["phenoxy", "phenoxyacetic", "2,4-d", "mcpa", "mecoprop", "dichlorprop"],
        "reaction_families": ["Ether bond cleavage", "Oxidative dechlorination", "Ring hydroxylation"],
        "functional_groups": ["Aryl ether", "Carboxylic acid"],
        "mode_of_action": "Synthetic auxin (HRAC Group 4)",
        "target_site": "Auxin receptor",
    },
    "Herbicide:BenzoicAcid": {
        "category": "Herbicide",
        "smarts": ["c1ccccc1C(=O)O"],
        "keywords": ["benzoic acid", "dicamba", "chloramben", "chlorthal"],
        "reaction_families": ["Decarboxylation", "Ring hydroxylation", "Dehalogenation"],
        "functional_groups": ["Aryl carboxylic acid"],
        "mode_of_action": "Synthetic auxin (HRAC Group 4)",
        "target_site": "Auxin receptor",
    },
    "Herbicide:PyridineCarboxylic": {
        "category": "Herbicide",
        "smarts": ["n1ccccc1C(=O)O", "c1ccncc1C(=O)O"],
        "keywords": ["pyridine", "picloram", "clopyralid", "aminopyralid", "fluroxypyr"],
        "reaction_families": ["Dehalogenation", "Deamination", "Ring dioxygenation"],
        "functional_groups": ["Pyridine", "Carboxylic acid"],
        "mode_of_action": "Synthetic auxin (HRAC Group 4)",
        "target_site": "Auxin receptor",
    },
    "Herbicide:Triazine": {
        "category": "Herbicide",
        "smarts": ["c1ncncn1", "C1=NC=NC=N1"],
        "keywords": ["triazine", "atrazine", "simazine", "cyanazine", "propazine", "terbuthylazine", "ametryn"],
        "reaction_families": ["Hydrolytic dechlorination (AtzA/TrzN)", "Side-chain dealkylation", "Ring cleavage"],
        "functional_groups": ["s-Triazine ring", "Chloro substituent", "Alkylamino"],
        "mode_of_action": "Photosynthesis inhibitor at PSII (HRAC Group 5)",
        "target_site": "D1 protein of PSII",
    },
    "Herbicide:Chloroacetanilide": {
        "category": "Herbicide",
        "smarts": ["NC(=O)CCl", "N(C(=O)CCl)"],
        "keywords": ["chloroacetanilide", "alachlor", "metolachlor", "acetochlor", "butachlor", "propachlor"],
        "reaction_families": ["C-Cl displacement (GST)", "Ether cleavage", "Amide hydrolysis"],
        "functional_groups": ["Chloroacetamide", "Aryl amine"],
        "mode_of_action": "Very long chain fatty acid inhibitor (HRAC Group 15)",
        "target_site": "VLCFA elongase",
    },
    "Herbicide:Sulfonylurea": {
        "category": "Herbicide",
        "smarts": ["S(=O)(=O)NC(=O)N"],
        "keywords": ["sulfonylurea", "metsulfuron", "chlorsulfuron", "tribenuron", "nicosulfuron", "rimsulfuron"],
        "reaction_families": ["Sulfonylurea bridge hydrolysis", "Ester hydrolysis", "Decarboxylation"],
        "functional_groups": ["Sulfonyl urea bridge"],
        "mode_of_action": "ALS inhibitor (HRAC Group 2)",
        "target_site": "Acetohydroxyacid synthase (AHAS/ALS)",
    },
    "Herbicide:Imidazolinone": {
        "category": "Herbicide",
        "smarts": ["C1NC(=O)C(=N1)"],
        "keywords": ["imidazolinone", "imazapyr", "imazethapyr", "imazamox", "imazaquin"],
        "reaction_families": ["Ring hydrolysis", "Decarboxylation"],
        "functional_groups": ["Imidazolinone ring", "Carboxylic acid"],
        "mode_of_action": "ALS inhibitor (HRAC Group 2)",
        "target_site": "Acetohydroxyacid synthase (AHAS/ALS)",
    },
    "Herbicide:Dinitroaniline": {
        "category": "Herbicide",
        "smarts": ["c1cc([N+](=O)[O-])cc([N+](=O)[O-])c1N"],
        "keywords": ["dinitroaniline", "trifluralin", "pendimethalin", "oryzalin", "benefin"],
        "reaction_families": ["Nitro reduction", "Dealkylation", "Cyclization"],
        "functional_groups": ["Dinitro aryl", "Aniline"],
        "mode_of_action": "Microtubule assembly inhibitor (HRAC Group 3)",
        "target_site": "Alpha-tubulin",
    },
    "Herbicide:Bipyridyl": {
        "category": "Herbicide",
        "smarts": ["c1ccnc2ncccc12", "c1cccc(c1)-c2ccccn2"],
        "keywords": ["bipyridyl", "paraquat", "diquat"],
        "reaction_families": ["Redox cycling", "Radical generation"],
        "functional_groups": ["Quaternary bipyridyl"],
        "mode_of_action": "PSI electron diverter (HRAC Group 22)",
        "target_site": "Photosystem I",
    },
    "Herbicide:Urea": {
        "category": "Herbicide",
        "smarts": ["NC(=O)Nc1ccccc1"],
        "keywords": ["phenylurea", "diuron", "linuron", "chlortoluron", "isoproturon", "methabenzthiazuron"],
        "reaction_families": ["N-demethylation", "Ring hydroxylation", "Urea hydrolysis"],
        "functional_groups": ["Phenylurea"],
        "mode_of_action": "Photosynthesis inhibitor at PSII (HRAC Group 7)",
        "target_site": "D1 protein of PSII",
    },

    # ── Insecticides ──────────────────────────────────────────────────────
    "Insecticide:Organophosphorus": {
        "category": "Insecticide",
        "smarts": ["[P](=O)(OCC)(OCC)", "P(=S)(OCC)(OCC)", "[P](=O)(OC)(OC)"],
        "keywords": ["organophosphate", "organophosphorus", "chlorpyrifos", "malathion", "parathion",
                     "diazinon", "acephate", "dimethoate", "methyl parathion", "phorate"],
        "reaction_families": ["P-O ester hydrolysis (phosphotriesterase)", "P-S thioester hydrolysis",
                               "Oxidative desulfurization"],
        "functional_groups": ["Phosphate ester", "Thiophosphate"],
        "mode_of_action": "AChE inhibitor (IRAC Group 1B)",
        "target_site": "Acetylcholinesterase",
    },
    "Insecticide:Carbamate": {
        "category": "Insecticide",
        "smarts": ["OC(=O)N", "NC(=O)O"],
        "keywords": ["carbamate", "carbaryl", "carbofuran", "aldicarb", "bendiocarb", "methomyl",
                     "oxamyl", "pirimicarb", "thiodicarb"],
        "reaction_families": ["Carbamate ester hydrolysis", "N-methyl hydroxylation"],
        "functional_groups": ["Carbamate ester"],
        "mode_of_action": "Reversible AChE carbamylation (IRAC Group 1A)",
        "target_site": "Acetylcholinesterase",
    },
    "Insecticide:Pyrethroid": {
        "category": "Insecticide",
        "smarts": ["C(=O)OCC", "CC1(C)C(C=C(Cl)Cl)C1C(=O)"],
        "keywords": ["pyrethroid", "pyrethrin", "permethrin", "cypermethrin", "deltamethrin",
                     "lambda-cyhalothrin", "bifenthrin", "esfenvalerate", "cyfluthrin", "fenvalerate",
                     "fenpropathrin", "tefluthrin", "zeta-cypermethrin"],
        "reaction_families": ["Ester hydrolysis (pyrethroid esterase)", "Epoxide hydrolysis",
                               "Hydroxylation"],
        "functional_groups": ["Cyclopropane carboxylate ester", "Halogenated vinyl"],
        "mode_of_action": "Sodium channel modulator (IRAC Group 3)",
        "target_site": "Voltage-gated sodium channels",
    },
    "Insecticide:Neonicotinoid": {
        "category": "Insecticide",
        "smarts": ["[N+](=O)[O-]", "N=C\\[N+](=O)[O-]", "C1=CN=C(C=C1)Cl"],
        "keywords": ["neonicotinoid", "imidacloprid", "thiamethoxam", "clothianidin", "acetamiprid",
                     "thiacloprid", "dinotefuran", "nitenpyram", "flupyradifurone"],
        "reaction_families": ["Nitro/nitroimino reduction (nitroreductase)", "N-demethylation",
                               "Hydroxylation (CYP450)", "Nitrile hydration"],
        "functional_groups": ["Nitroguanidine", "Nitroimine", "Cyanoamidine", "Chloropyridine"],
        "mode_of_action": "nAChR agonist (IRAC Group 4)",
        "target_site": "Nicotinic acetylcholine receptors",
    },
    "Insecticide:Organochlorine": {
        "category": "Insecticide",
        "smarts": ["C(Cl)(Cl)(Cl)", "ClC1=CC=CC=C1"],
        "keywords": ["organochlorine", "ddt", "lindane", "endrin", "dieldrin", "aldrin", "heptachlor",
                     "chlordane", "endosulfan", "toxaphene", "hexachlorobenzene", "mirex"],
        "reaction_families": ["Reductive dechlorination", "Epoxide formation/hydrolysis", "Dehydrochlorination"],
        "functional_groups": ["Polychlorinated aliphatic/aromatic"],
        "mode_of_action": "Sodium channel or GABA antagonist (IRAC Group 2)",
        "target_site": "Voltage-gated sodium channels / GABA-gated chloride channel",
    },
    "Insecticide:Phenylpyrazole": {
        "category": "Insecticide",
        "smarts": ["c1cc(-c2cc[nH]n2)cc(c1)"],
        "keywords": ["phenylpyrazole", "fipronil", "ethiprole"],
        "reaction_families": ["Sulfoxide oxidation", "Thioether oxidation", "Denitrilation"],
        "functional_groups": ["Phenylpyrazole", "Sulfinyl"],
        "mode_of_action": "GABA-gated chloride channel antagonist (IRAC Group 2B)",
        "target_site": "GABA-gated chloride channels",
    },
    "Insecticide:Diamide": {
        "category": "Insecticide",
        "smarts": ["NC(=O)c1ccccc1NC(=O)"],
        "keywords": ["diamide", "chlorantraniliprole", "cyantraniliprole", "flubendiamide", "rynaxypyr"],
        "reaction_families": ["Amide hydrolysis", "Hydroxylation"],
        "functional_groups": ["Anthranilic diamide"],
        "mode_of_action": "Ryanodine receptor modulator (IRAC Group 28)",
        "target_site": "Ryanodine receptors",
    },
    "Insecticide:Avermectin": {
        "category": "Insecticide",
        "smarts": ["C1OC(=O)"],           # macrolactone ring
        "keywords": ["avermectin", "abamectin", "emamectin", "ivermectin", "spinosad", "milbemectin"],
        "reaction_families": ["Macrolactone hydrolysis", "Glycoside cleavage", "Oxidative ring opening"],
        "functional_groups": ["Macrolactone", "Glycoside"],
        "mode_of_action": "Glutamate-gated chloride channel agonist (IRAC Group 6)",
        "target_site": "Glutamate-gated chloride channels",
    },

    # ── Fungicides ────────────────────────────────────────────────────────
    "Fungicide:Triazole": {
        "category": "Fungicide",
        "smarts": ["c1cn[nH]n1", "C1=CN=NN=C1", "n1ccnn1"],
        "keywords": ["triazole", "tebuconazole", "propiconazole", "epoxiconazole", "cyproconazole",
                     "triadimenol", "triadimefon", "myclobutanil", "flusilazole", "hexaconazole",
                     "penconazole", "bromuconazole", "ipconazole", "metconazole", "prothioconazole"],
        "reaction_families": ["Triazole ring hydroxylation (CYP450)", "Epoxide hydrolysis",
                               "Side-chain oxidation"],
        "functional_groups": ["1,2,4-Triazole ring", "Alcohol/epoxide"],
        "mode_of_action": "DMI fungicide – CYP51 (sterol 14α-demethylase) inhibitor (FRAC Group 3)",
        "target_site": "Sterol 14α-demethylase (CYP51)",
    },
    "Fungicide:Strobilurin": {
        "category": "Fungicide",
        "smarts": ["C=C(C(=O)OC)c1ccccc1O"],
        "keywords": ["strobilurin", "azoxystrobin", "pyraclostrobin", "trifloxystrobin",
                     "picoxystrobin", "kresoxim-methyl", "metominostrobin", "dimoxystrobin", "fluoxastrobin"],
        "reaction_families": ["Methyl ester hydrolysis", "Methoxy acrylate cleavage",
                               "Ether bridge cleavage (esterase)"],
        "functional_groups": ["Methoxy acrylate", "Aryl ether", "Methyl ester"],
        "mode_of_action": "QoI – Complex III inhibitor (FRAC Group 11)",
        "target_site": "Cytochrome bc1 complex (Complex III)",
    },
    "Fungicide:Benzimidazole": {
        "category": "Fungicide",
        "smarts": ["c1ccc2[nH]cnc2c1", "c1cnc2ccccc2n1"],
        "keywords": ["benzimidazole", "carbendazim", "benomyl", "thiabendazole", "thiophanate",
                     "fuberidazole", "debacarb"],
        "reaction_families": ["Carbamate hydrolysis", "N-demethylation", "Ring hydroxylation"],
        "functional_groups": ["Benzimidazole ring", "Carbamate"],
        "mode_of_action": "Beta-tubulin assembly inhibitor (FRAC Group 1)",
        "target_site": "Beta-tubulin",
    },
    "Fungicide:Dithiocarbamate": {
        "category": "Fungicide",
        "smarts": ["NC(=S)S", "[S-]C(=S)N", "SC(=S)"],
        "keywords": ["dithiocarbamate", "mancozeb", "maneb", "zineb", "thiram", "ferbam",
                     "ziram", "metiram", "propineb"],
        "reaction_families": ["CS bond cleavage", "Chelation/metal release", "Thiol oxidation"],
        "functional_groups": ["Dithiocarbamate"],
        "mode_of_action": "Multi-site thiol reactant (FRAC Group M3)",
        "target_site": "Multiple thiol-containing enzymes",
    },
    "Fungicide:Anilinopyrimidine": {
        "category": "Fungicide",
        "smarts": ["Nc1ncnc(N)n1", "c1cnc(N)nc1"],
        "keywords": ["anilinopyrimidine", "cyprodinil", "mepanipyrim", "pyrimethanil"],
        "reaction_families": ["N-demethylation", "Ring hydroxylation", "Methionine synthesis disruption"],
        "functional_groups": ["Aminopyrimidine", "Aniline"],
        "mode_of_action": "Methionine biosynthesis inhibitor (FRAC Group 9)",
        "target_site": "Methionine biosynthesis (cystathionine beta-lyase)",
    },
    "Fungicide:Chloronitrile": {
        "category": "Fungicide",
        "smarts": ["c1cc(Cl)cc(C#N)c1Cl"],
        "keywords": ["chloronitrile", "chlorothalonil", "dichloran"],
        "reaction_families": ["Glutathione conjugation", "Dehalogenation", "Nitrile hydration"],
        "functional_groups": ["Polychlorinated arene", "Nitrile"],
        "mode_of_action": "Multi-site thiol reactant (FRAC Group M5)",
        "target_site": "Multiple thiol-containing enzymes",
    },
    "Fungicide:Carboxamide": {
        "category": "Fungicide",
        "smarts": ["NC(=O)c1ccccc1", "C(=O)Nc1ccccc1"],
        "keywords": ["carboxamide", "sdhi", "boscalid", "bixafen", "fluxapyroxad", "isopyrazam",
                     "penthiopyrad", "sedaxane", "thifluzamide", "benzovindiflupyr",
                     "pydiflumetofen", "inpyrfluxam", "fluopyram"],
        "reaction_families": ["Amide hydrolysis (amidase)", "Biphenyl dioxygenation",
                               "Dehalogenation"],
        "functional_groups": ["Carboxamide", "Biaryl"],
        "mode_of_action": "Succinate dehydrogenase inhibitor (FRAC Group 7)",
        "target_site": "Succinate dehydrogenase (Complex II, SDHI)",
    },

    # ── Others ────────────────────────────────────────────────────────────
    "Acaricide": {
        "category": "Acaricide",
        "smarts": [],
        "keywords": ["acaricide", "miticide", "abamectin", "bifenazate", "clofentezine",
                     "hexythiazox", "spiromesifen", "acrinathrin"],
        "reaction_families": ["Ester hydrolysis", "Oxidation"],
        "functional_groups": [],
        "mode_of_action": "Various — GABA, mitochondria, acetylcholine",
        "target_site": "Various mite-specific targets",
    },
    "Nematicide": {
        "category": "Nematicide",
        "smarts": [],
        "keywords": ["nematicide", "aldicarb", "oxamyl", "fluensulfone", "fluopyram", "fosthiazate"],
        "reaction_families": ["Carbamate hydrolysis", "Thioether oxidation"],
        "functional_groups": [],
        "mode_of_action": "AChE inhibition or nematode-specific",
        "target_site": "Acetylcholinesterase / cuticle",
    },
    "Rodenticide": {
        "category": "Rodenticide",
        "smarts": ["C1OC2=CC=CC=C2C(=O)C1"],   # coumarin lactone
        "keywords": ["rodenticide", "warfarin", "brodifacoum", "bromadiolone", "difenacoum",
                     "flocoumafen", "coumatetralyl", "diphacinone"],
        "reaction_families": ["Coumarin lactonase cleavage", "Hydroxylation", "Glucuronidation"],
        "functional_groups": ["Hydroxycoumarin"],
        "mode_of_action": "Vitamin K epoxide reductase inhibitor",
        "target_site": "VKOR enzyme",
    },
    "Molluscicide": {
        "category": "Molluscicide",
        "smarts": [],
        "keywords": ["molluscicide", "metaldehyde", "niclosamide"],
        "reaction_families": ["Acetaldehyde release", "Nitro reduction"],
        "functional_groups": [],
        "mode_of_action": "Mucus disruption / ATPase inhibition",
        "target_site": "Mollusk nervous system / gut epithelium",
    },
    "Fumigant": {
        "category": "Fumigant",
        "smarts": ["BrC", "ClC", "P(=O)"],
        "keywords": ["fumigant", "methyl bromide", "1,3-dichloropropene", "chloropicrin",
                     "phosphine", "sulfuryl fluoride", "metam sodium"],
        "reaction_families": ["Dehalogenation", "Oxidative detoxification", "Glutathione conjugation"],
        "functional_groups": ["Alkyl halide"],
        "mode_of_action": "Non-specific cell toxicant",
        "target_site": "Broad cellular targets",
    },
    "PGR": {
        "category": "Plant Growth Regulator",
        "smarts": [],
        "keywords": ["pgr", "plant growth regulator", "ethephon", "mepiquat", "chlormequat",
                     "trinexapac", "prohexadione", "paclobutrazol", "uniconazole"],
        "reaction_families": ["Gibberellin biosynthesis inhibition", "Ethylene release"],
        "functional_groups": [],
        "mode_of_action": "Hormone pathway modulation",
        "target_site": "Various plant hormone receptors",
    },
}

# ---------------------------------------------------------------------------
# Optional RDKit import
# ---------------------------------------------------------------------------
try:
    from rdkit import Chem  # type: ignore
    _RDKIT_AVAILABLE = True
except ImportError:
    _RDKIT_AVAILABLE = False


# ---------------------------------------------------------------------------
# Core classifier
# ---------------------------------------------------------------------------

def _smarts_match(smiles: str, smarts_list: List[str]) -> bool:
    """Return True if any SMARTS in smarts_list matches the molecule."""
    if not _RDKIT_AVAILABLE or not smiles:
        return False
    mol = Chem.MolFromSmiles(smiles)
    if mol is None:
        return False
    for smt in smarts_list:
        patt = Chem.MolFromSmarts(smt)
        if patt is not None and mol.HasSubstructMatch(patt):
            return True
    return False


def _keyword_match(text: str, keywords: List[str]) -> bool:
    """Case-insensitive substring match against combined name/formula text."""
    text_lower = text.lower()
    return any(kw.lower() in text_lower for kw in keywords)


def classify_compound(
    smiles: str,
    name: str,
    formula: str,
) -> List[PesticideClassification]:
    """
    Classify a compound using the PESTICIDE_CLASS_REGISTRY.

    Strategy:
    1. If RDKit is available, attempt SMARTS substructure matching.
    2. Fall back (or supplement) with keyword matching on name + formula.
    3. Return a list of all matching PesticideClassification objects ordered by
       confidence (SMARTS hits first, then keyword-only hits).

    Parameters
    ----------
    smiles : str
        Canonical SMILES string (may be empty string if unknown).
    name : str
        Compound name or synonym.
    formula : str
        Molecular formula string (e.g. "C8H14ClN5").

    Returns
    -------
    List[PesticideClassification]
        One entry per matched chemical class. Empty list if nothing matches.
    """
    combined_text = f"{name} {formula}".strip()
    results: List[PesticideClassification] = []

    for class_name, meta in PESTICIDE_CLASS_REGISTRY.items():
        smarts_hit = _smarts_match(smiles, meta.get("smarts", []))
        keyword_hit = _keyword_match(combined_text, meta.get("keywords", []))

        if not (smarts_hit or keyword_hit):
            continue

        evidence = "EXPERIMENTAL" if smarts_hit else "INFERRED"

        classification = PesticideClassification(
            name=name or "NOT DETERMINED",
            smiles=smiles or None,
            formula=formula or None,
            chemical_classes=[meta.get("category", class_name), class_name],
            functional_groups=list(meta.get("functional_groups", [])),
            mode_of_action=meta.get("mode_of_action"),
            target_site=meta.get("target_site"),
            chemical_subclass=class_name,
            evidence_level=evidence,
            physicochemical_properties={
                "reaction_families": meta.get("reaction_families", []),
                "smarts_match": smarts_hit,
                "keyword_match": keyword_hit,
            },
        )
        # SMARTS-confirmed hits come first
        if smarts_hit:
            results.insert(0, classification)
        else:
            results.append(classification)

    return results


@dataclass
class SingleClassificationResult:
    primary_class: str
    subclass: str
    target_site: str
    mode_of_action: Optional[str] = None
    hrac_code: Optional[str] = None
    irac_code: Optional[str] = None
    frac_code: Optional[str] = None
    confidence: float = 0.85


def classify_pesticide(smiles: str = "", name: str = "", formula: str = "") -> SingleClassificationResult:
    """Classifies a pesticide into a single canonical classification result."""
    results = classify_compound(smiles=smiles, name=name, formula=formula)
    if results:
        top = results[0]
        hrac = None
        irac = None
        frac = None
        for cls_name in top.chemical_classes:
            if "HRAC" in cls_name:
                hrac = cls_name
            if "IRAC" in cls_name:
                irac = cls_name
            if "FRAC" in cls_name:
                frac = cls_name
        category = top.chemical_classes[0] if top.chemical_classes else "Synthetic Xenobiotic"
        sub = top.chemical_subclass or (top.chemical_classes[-1] if top.chemical_classes else "Unknown")
        chem_family = sub.split(":", 1)[1] if ":" in sub else sub
        return SingleClassificationResult(
            primary_class=chem_family,
            subclass=sub,
            target_site=top.target_site or "Unspecified",
            mode_of_action=top.mode_of_action,
            hrac_code=hrac,
            irac_code=irac,
            frac_code=frac,
            confidence=0.95 if top.evidence_level == "EXPERIMENTAL" else 0.85
        )
    return SingleClassificationResult(
        primary_class="Synthetic Xenobiotic",
        subclass="Unclassified Xenobiotic",
        target_site="Unknown",
        confidence=0.3
    )

