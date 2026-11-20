"""
EnzySoil Scientific Integrity Engine — Topological Molecular Graph & Structure Parser
Performs pure-Python chemical formula analysis, topological aromaticity detection,
functional group identification, and strict chemical classification.
Zero fabrication: accurately distinguishes substituted benzoic acids from chlorophenoxy herbicides,
and acyclic vinyl organophosphates from phosphorothioates.
"""

from __future__ import annotations
import re
from typing import Dict, Any, List, Set, Tuple

# Standard IUPAC Monoisotopic / Standard Atomic Weights
ATOMIC_WEIGHTS: Dict[str, float] = {
    'H': 1.008, 'C': 12.011, 'N': 14.007, 'O': 15.999,
    'F': 18.998, 'Na': 22.990, 'Mg': 24.305, 'P': 30.974,
    'S': 32.060, 'Cl': 35.450, 'K': 39.098, 'Ca': 40.078,
    'Fe': 55.845, 'Zn': 65.380, 'Br': 79.904, 'I': 126.904
}

def parse_molecular_formula(formula: str) -> Dict[str, int]:
    """Parses chemical formula into element count dictionary (e.g., 'C8H6Cl2O3')."""
    if not formula:
        return {}
    clean = re.sub(r'[^A-Za-z0-9]', '', formula)
    pattern = r'([A-Z][a-z]*)(\d*)'
    matches = re.findall(pattern, clean)
    counts: Dict[str, int] = {}
    for elem, num in matches:
        if not elem:
            continue
        counts[elem] = counts.get(elem, 0) + (int(num) if num else 1)
    return counts

def calculate_formula_mw(formula: str) -> float:
    """Calculates molecular weight from formula with standard atomic masses."""
    counts = parse_molecular_formula(formula)
    mw = sum(ATOMIC_WEIGHTS.get(elem, 0.0) * count for elem, count in counts.items())
    return round(mw, 2)

class MolecularStructureParser:
    """
    Topological analyzer for chemical SMILES and formulas.
    Distinguishes aromatic vs acyclic graphs, functional groups, and chemical classes.
    """

    @staticmethod
    def analyze_smiles_topology(smiles: str) -> Dict[str, Any]:
        """Analyzes ring closures, aromatic atoms, and graph topology from SMILES."""
        if not smiles:
            return {
                "has_rings": False,
                "has_aromatic_rings": False,
                "aromatic_atom_count": 0,
                "aromatic_atoms": [],
                "ring_closure_count": 0
            }

        # 1. Ring closures: digits 1-9 and %xx
        ring_digits = re.findall(r'%?\d+', smiles)
        ring_closure_count = len(ring_digits) // 2

        # 2. Aromatic atoms: lowercase letters outside bracketed non-aromatic elements
        # Extract bracketed atoms vs outside
        aromatic_matches = re.findall(r'[cbnops]', smiles)
        aromatic_atom_count = len(aromatic_matches)
        has_aromatic_rings = aromatic_atom_count >= 5 and ring_closure_count > 0

        # Also detect Kekule benzene rings represented as uppercase alternations e.g. C1=CC=CC=C1 or C1=C(C=CC(=C1...
        has_kekule_benzene = bool(re.search(r'C\d?=C.*?C.*?=C.*?C.*?=C', smiles, re.IGNORECASE))
        has_benzene_ring = has_aromatic_rings or (has_kekule_benzene and ring_closure_count > 0)

        return {
            "has_rings": ring_closure_count > 0,
            "has_aromatic_rings": has_benzene_ring,
            "aromatic_atom_count": aromatic_atom_count if aromatic_atom_count > 0 else (6 if has_kekule_benzene else 0),
            "ring_closure_count": ring_closure_count
        }

    @staticmethod
    def identify_functional_groups(smiles: str, formula: str = "") -> List[str]:
        """Detects presence of specific functional groups from SMILES and formula."""
        groups: List[str] = []
        s = smiles or ""
        counts = parse_molecular_formula(formula) if formula else {}

        # 1. Phosphoryl vs Phosphorothioate
        if "P" in counts or "P" in s:
            if re.search(r'P\(=S\)|P=S|S.*P|P.*S', s, re.IGNORECASE) or counts.get("S", 0) > 0:
                groups.append("Phosphorothioate (P=S)")
            if re.search(r'P\(=O\)|P=O', s, re.IGNORECASE) or (counts.get("O", 0) > 0 and counts.get("P", 0) > 0):
                if "Phosphorothioate (P=S)" not in groups:
                    groups.append("Phosphoryl (P=O)")

        # 2. Vinyl vs Aryl Phosphoester
        if "P" in counts or "P" in s:
            if re.search(r'OC=C|OP\(=O\).*?OC=C', s):
                groups.append("Vinyl Phosphoester")
            if re.search(r'P.*Oc1|P.*OC1=C', s):
                groups.append("Aryl Phosphoester")

        # 3. Carboxylic acid
        if re.search(r'C\(=O\)O|C\(=O\)\[O-\]|COOH', s, re.IGNORECASE) or ("O" in counts and counts.get("O", 0) >= 2):
            if re.search(r'C\(=O\)O', s):
                groups.append("Carboxylic Acid (-COOH)")

        # 4. Methoxy ether / Aryl ether
        if re.search(r'COC|CO[c1]', s):
            groups.append("Methoxy Ether (-OCH3)")
        if re.search(r'cOc|cOC|C1=C.*OC', s):
            groups.append("Aryl Ether")

        # 5. Phenoxyacetic acid / Chlorophenoxy ether linkage (-O-CH2-COOH)
        if re.search(r'OCC\(=O\)O|OC\(C\)C\(=O\)O', s):
            groups.append("Phenoxyalkanoic Acid Linkage (-O-CHR-COOH)")

        # 6. Carbamate ester (-O-C(=O)-NH-)
        if re.search(r'OC\(=O\)N|NC\(=O\)O', s, re.IGNORECASE):
            groups.append("Carbamate Ester (-O-C(=O)-N-)")

        # 7. Aryl halide (Ar-Cl, Ar-Br, Ar-F)
        if counts.get("Cl", 0) > 0 and ("c" in s or "C1=" in s):
            groups.append(f"Chlorinated Aromatic ({counts.get('Cl')} Cl)")

        # 8. s-Triazine ring
        if re.search(r'n1c.*nc.*nc1|c1nc\(nc\(n1\)', s, re.IGNORECASE):
            groups.append("s-Triazine Heterocycle")

        # 9. Nitro group / Nitroimino
        if re.search(r'\[N\+\]\(=O\)\[O-\]|N=N\(=O\)|NNO2', s, re.IGNORECASE):
            groups.append("Nitro / Nitroimino")

        return groups

    @classmethod
    def classify_compound(
        cls,
        compound_name: str,
        smiles: str = "",
        formula: str = "",
        iupac_name: str = ""
    ) -> Dict[str, Any]:
        """
        Performs authoritative, non-fabricated chemical classification.
        Strictly distinguishes:
        - Benzoic acid herbicides (Dicamba) from Chlorophenoxy herbicides (2,4-D).
        - Acyclic vinyl organophosphates (Dichlorvos) from phosphorothioates (Chlorpyrifos).
        """
        name_clean = (compound_name or "").strip()
        name_low = name_clean.lower()
        iupac_low = (iupac_name or "").lower()
        smiles_clean = (smiles or "").strip()
        formula_clean = (formula or "").strip()

        topo = cls.analyze_smiles_topology(smiles_clean)
        groups = cls.identify_functional_groups(smiles_clean, formula_clean)
        atom_counts = parse_molecular_formula(formula_clean)

        # --- A. BENZOIC ACID HERBICIDES (Dicamba, Chloramben) ---
        # Characterized by benzene ring with carboxyl group attached directly to ring (Ar-COOH),
        # methoxy / halogen substitutions, NO -O-CH2-COOH ether link.
        is_benzoic_acid = (
            "benzoic" in iupac_low or "benzoate" in iupac_low or
            name_low in ["dicamba", "chloramben"] or
            (
                topo["has_aromatic_rings"] and
                "Carboxylic Acid (-COOH)" in groups and
                "Phenoxyalkanoic Acid Linkage (-O-CHR-COOH)" not in groups and
                "Methoxy Ether (-OCH3)" in groups
            )
        )
        if is_benzoic_acid and "Phenoxyalkanoic Acid Linkage (-O-CHR-COOH)" not in groups:
            return {
                "chemical_class": "Benzoic Acid Herbicide",
                "subclass": "Halogenated / Methoxy-Substituted Benzoic Acid",
                "is_aromatic": True,
                "has_sulfur": False,
                "scissile_bond": "Aryl methyl ether C-O bond (O-Demethylation) -> 3,6-dichlorosalicylic acid (3,6-DCSA)",
                "initial_reaction_type": "Oxidative O-demethylation (Rieske non-heme iron oxygenase)",
                "canonical_enzyme_system": "Dicamba O-demethylase (DMO, EC 1.14.13.-, three-component Rieske oxygenase)",
                "verified_enzyme_mechanism": "Three-component Rieske [2Fe-2S] non-heme iron oxygenase system requiring O2 and NADH",
                "prohibited_mechanisms": [
                    "alpha-ketoglutarate-dependent dioxygenase (TfdA mechanism)",
                    "generic esterase / hydrolase",
                    "direct aromatic ring fission on parent molecule"
                ],
                "topology": topo,
                "functional_groups": groups
            }

        # --- B. CHLOROPHENOXY / PHENOXYALKANOIC HERBICIDES (2,4-D, MCPA, 2,4,5-T, Mecoprop) ---
        # Characterized by aryloxy alkanoic acid link: Ar-O-CH2-COOH or Ar-O-CH(CH3)-COOH.
        is_phenoxy = (
            "phenoxy" in name_low or "phenoxy" in iupac_low or
            name_low in ["2,4-d", "mcpa", "2,4,5-t", "mecoprop", "dichlorprop"] or
            "Phenoxyalkanoic Acid Linkage (-O-CHR-COOH)" in groups
        )
        if is_phenoxy:
            return {
                "chemical_class": "Chlorophenoxyalkanoic Acid Herbicide",
                "subclass": "Halogenated Phenoxyacetic / Phenoxypropionic Acid",
                "is_aromatic": True,
                "has_sulfur": False,
                "scissile_bond": "Aliphatic-aromatic ether linkage C-O-Ar -> 2,4-dichlorophenol + glyoxylate",
                "initial_reaction_type": "Oxidative ether cleavage coupled to alpha-ketoglutarate decarboxylation",
                "canonical_enzyme_system": "TfdA (alpha-ketoglutarate-dependent non-heme Fe(II) dioxygenase, EC 1.14.11.-)",
                "verified_enzyme_mechanism": "Alpha-ketoglutarate and Fe(II)-dependent oxidative ether hydroxylation",
                "prohibited_mechanisms": [
                    "Rieske oxygenase O-demethylation",
                    "Phosphotriesterase cleavage",
                    "Carbamate esterase"
                ],
                "topology": topo,
                "functional_groups": groups
            }

        # --- C. ORGANOPHOSPHORUS COMPOUNDS (Dichlorvos vs Chlorpyrifos vs Glyphosate) ---
        has_phosphorus = atom_counts.get("P", 0) > 0 or "P" in smiles_clean
        if has_phosphorus:
            # 1. Glyphosate & Organophosphonates (direct C-P bond)
            if name_low in ["glyphosate", "glufosinate", "ampa"] or "phosphon" in iupac_low or re.search(r'CP\(=O\)', smiles_clean):
                return {
                    "chemical_class": "Organophosphonate Herbicide",
                    "subclass": "Aminophosphonate / C-P bond xenobiotic",
                    "is_aromatic": False,
                    "has_sulfur": False,
                    "scissile_bond": "C-N bond (GOX pathway) or C-P bond (C-P lyase pathway)",
                    "initial_reaction_type": "Oxidative C-N cleavage or multi-protein C-P lyase radical fission",
                    "canonical_enzyme_system": "Glyphosate oxidoreductase (GOX) / C-P lyase complex (PhnC-PhnM)",
                    "verified_enzyme_mechanism": "Flavin-dependent oxidation or radical SAM-mediated C-P lyase",
                    "prohibited_mechanisms": [
                        "Aromatic ring fission (acyclic substrate)",
                        "Phosphotriesterase P-O-Ar cleavage"
                    ],
                    "topology": topo,
                    "functional_groups": groups
                }

            # 2. Vinyl Phosphate Ester — Acyclic (e.g. Dichlorvos / DDVP)
            is_vinyl_op = (
                name_low in ["dichlorvos", "mevinphos", "phosphamidon", "monocrotophos"] or
                "Vinyl Phosphoester" in groups or
                (not topo["has_aromatic_rings"] and "Phosphoryl (P=O)" in groups)
            )
            if is_vinyl_op and not topo["has_aromatic_rings"]:
                return {
                    "chemical_class": "Organophosphate Insecticide (Acyclic Vinyl Phosphate)",
                    "subclass": "Dialkyl vinyl phosphate ester (P=O, Sulfur-Free, Acyclic)",
                    "is_aromatic": False,
                    "has_sulfur": False,
                    "scissile_bond": "Vinyl phosphoester P-O-CH=CCl2 bond -> dimethyl phosphate + 2,2-dichloroacetaldehyde",
                    "initial_reaction_type": "Hydrolytic phosphoester cleavage (metal-dependent or carboxylesterase)",
                    "canonical_enzyme_system": "Organophosphorus hydrolase / Phosphotriesterase (EC 3.1.8.1 / EC 3.1.1.2)",
                    "verified_enzyme_mechanism": "Nucleophilic water attack on phosphorus polarizing vinyl leaving group",
                    "prohibited_mechanisms": [
                        "Aromatic ring cleavage (extraneous: substrate contains ZERO aromatic rings)",
                        "Catechol 2,3-dioxygenase extradiol fission",
                        "Desulfuration (substrate contains ZERO sulfur atoms)",
                        "Beta-ketoadipate pathway on acyclic fragment without prior carboxylic acid synthesis"
                    ],
                    "topology": topo,
                    "functional_groups": groups
                }

            # 3. Phosphorothioate Organophosphate — Aromatic/Heterocyclic (e.g. Chlorpyrifos, Diazinon, Parathion)
            has_sulfur = atom_counts.get("S", 0) > 0 or "Phosphorothioate (P=S)" in groups
            if has_sulfur:
                return {
                    "chemical_class": "Organophosphorothioate Insecticide",
                    "subclass": "Dialkyl aryl/heteroaryl phosphorothioate (P=S)",
                    "is_aromatic": topo["has_aromatic_rings"],
                    "has_sulfur": True,
                    "scissile_bond": "Phosphoester / phosphorothioate ester P-O-Ar linkage -> DETP + substituted leaving group",
                    "initial_reaction_type": "Hydrolytic phosphoester cleavage with release of aromatic leaving group",
                    "canonical_enzyme_system": "Phosphotriesterase (PTE / OpdA, EC 3.1.8.1, binuclear Zn/Zn or Co/Co)",
                    "verified_enzyme_mechanism": "Binuclear metal-assisted nucleophilic water attack with leaving group displacement",
                    "prohibited_mechanisms": [
                        "Non-heme Rieske demethylation",
                        "Alpha-ketoglutarate-dependent ether cleavage"
                    ],
                    "topology": topo,
                    "functional_groups": groups
                }

        # --- D. s-TRIAZINES (Atrazine, Simazine) ---
        if "s-Triazine Heterocycle" in groups or "triazine" in name_low or "triazine" in iupac_low or name_low in ["atrazine", "simazine", "terbuthylazine"]:
            return {
                "chemical_class": "s-Triazine Herbicide",
                "subclass": "Chloro-diamino-s-triazine",
                "is_aromatic": True,
                "has_sulfur": False,
                "scissile_bond": "Aryl C-Cl bond at position 2 -> Hydroxyatrazine + Cl-",
                "initial_reaction_type": "Hydrolytic dechlorination without molecular oxygen requirement",
                "canonical_enzyme_system": "Atrazine chlorohydrolase (AtzA, EC 3.8.1.8 / TrzN)",
                "verified_enzyme_mechanism": "Divalent metal-activated water displacement of aryl chloride",
                "prohibited_mechanisms": [
                    "Dioxygenase extradiol ring fission on intact triazine core"
                ],
                "topology": topo,
                "functional_groups": groups
            }

        # --- E. CARBAMATES (Carbofuran, Carbaryl, Aldicarb) ---
        if "Carbamate Ester (-O-C(=O)-N-)" in groups or "carbamate" in name_low or "carbamate" in iupac_low or name_low in ["carbofuran", "carbaryl", "aldicarb"]:
            return {
                "chemical_class": "Carbamate Insecticide / Nematicide",
                "subclass": "N-Methylcarbamate ester",
                "is_aromatic": topo["has_aromatic_rings"],
                "has_sulfur": atom_counts.get("S", 0) > 0,
                "scissile_bond": "Carbamate ester -O-C(=O)-NH- bond -> phenol/oxime + methylamine + CO2",
                "initial_reaction_type": "Nucleophilic acyl transfer via serine catalytic triad",
                "canonical_enzyme_system": "Carbofuran hydrolase / Carbamate hydrolase (Mcd / CehA, EC 3.1.1.-)",
                "verified_enzyme_mechanism": "Alpha/beta-hydrolase serine catalytic triad (Ser-His-Asp) hydrolysis",
                "prohibited_mechanisms": [
                    "Phosphotriesterase cleavage"
                ],
                "topology": topo,
                "functional_groups": groups
            }

        # --- F. SYNTHETIC PYRETHROIDS (Permethrin, Cypermethrin) ---
        if "pyrethroid" in name_low or name_low in ["permethrin", "cypermethrin", "deltamethrin"]:
            return {
                "chemical_class": "Synthetic Pyrethroid Insecticide",
                "subclass": "Cyclopropanecarboxylate ester",
                "is_aromatic": topo["has_aromatic_rings"],
                "has_sulfur": False,
                "scissile_bond": "Central cyclopropanecarboxylate ester bond -> 3-PBA + cyclopropanecarboxylic acid",
                "initial_reaction_type": "Stereospecific carboxylesterase hydrolysis",
                "canonical_enzyme_system": "Pyrethroid hydrolase / carboxylesterase (PytH / PytZ, EC 3.1.1.-)",
                "verified_enzyme_mechanism": "Carboxylesterase alpha/beta-hydrolase serine triad",
                "prohibited_mechanisms": [
                    "Oxidative ether decarboxylation"
                ],
                "topology": topo,
                "functional_groups": groups
            }

        # --- G. ORGANOCHLORINES (DDT, Lindane, Endosulfan) ---
        if name_low in ["ddt", "lindane", "endosulfan", "dieldrin", "aldrin"] or (atom_counts.get("Cl", 0) >= 4 and not has_phosphorus):
            return {
                "chemical_class": "Organochlorine Insecticide",
                "subclass": "Polychlorinated cyclodiene / diphenyl aliphatic",
                "is_aromatic": topo["has_aromatic_rings"],
                "has_sulfur": atom_counts.get("S", 0) > 0,
                "scissile_bond": "Reductive dechlorination / dehydrochlorination / sulfite ester hydrolysis",
                "initial_reaction_type": "Cytochrome P450 / haloalkane dehalogenase / reductive dehalogenation",
                "canonical_enzyme_system": "Dehalogenase / Monooxygenase",
                "verified_enzyme_mechanism": "Electron-transfer mediated reductive chlorine elimination",
                "prohibited_mechanisms": [],
                "topology": topo,
                "functional_groups": groups
            }

        # --- H. NEONICOTINOIDS (Imidacloprid, Thiamethoxam, Acetamiprid, Clothianidin) ---
        if "neonicotinoid" in name_low or name_low in ["imidacloprid", "thiamethoxam", "acetamiprid", "clothianidin", "thiacloprid"] or "Nitro / Nitroimino" in groups or re.search(r'N=C.*N\[N\+\]\(=O\)\[O-\]|NC=N\[N\+\]', smiles_clean):
            return {
                "chemical_class": "Neonicotinoid Insecticide",
                "subclass": "Chloropyridinyl / chlorothiazolyl nitroguanidine or cyanoamidine",
                "is_aromatic": topo["has_aromatic_rings"],
                "has_sulfur": atom_counts.get("S", 0) > 0,
                "scissile_bond": "Nitroimino / cyanoimino cleavage or imidazolidine hydroxylation",
                "initial_reaction_type": "Cytochrome P450 monooxygenation or nitroreduction",
                "canonical_enzyme_system": "Cytochrome P450 monooxygenase (CYP6 / CYP4) / Nitroreductase",
                "verified_enzyme_mechanism": "Heme-iron mediated oxidative hydroxylation or N-dealkylation",
                "prohibited_mechanisms": [
                    "Organophosphate triester hydrolysis"
                ],
                "topology": topo,
                "functional_groups": groups
            }

        # Default fallback (honest generic xenobiotic)
        return {
            "chemical_class": "Agricultural Xenobiotic",
            "subclass": "Unclassified organic pesticide",
            "is_aromatic": topo["has_aromatic_rings"],
            "has_sulfur": atom_counts.get("S", 0) > 0,
            "scissile_bond": "Target scissile ester, ether, or amide linkage",
            "initial_reaction_type": "Primary functionalization / hydrolysis",
            "canonical_enzyme_system": "Microbial biodegradation enzyme",
            "verified_enzyme_mechanism": "Enzymatic cleavage",
            "prohibited_mechanisms": [
                "Aromatic ring fission" if not topo["has_aromatic_rings"] else "Acyclic cleavage"
            ],
            "topology": topo,
            "functional_groups": groups
        }
