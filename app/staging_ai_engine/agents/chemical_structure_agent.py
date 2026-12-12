"""
EnzySoil AI — Chemical Structure Analysis Agent
================================================
Performs cheminformatics analysis on pesticide chemical structures,
identifying scissile bonds, functional groups, and molecular properties.
"""
from typing import Dict, Any, List
from app.staging_ai_engine.base_agent import StagingBaseAgent
from app.staging_ai_engine.schemas.evidence import ChemicalStructureRecord, ProvenanceType
from app.staging_ai_engine.connectors.database_hub import StagingDatabaseHub


class ChemicalStructureAgent(StagingBaseAgent):
    def __init__(self, provider=None):
        super().__init__(name="chemical_structure_agent", role="Cheminformatics & Molecular Structure Specialist", provider=provider)

    def analyze_scissile_bonds(self, compound_name: str, smiles: str) -> List[Dict[str, Any]]:
        """
        Identifies vulnerable scissile bonds based on structural patterns.
        """
        bonds = []
        name_lower = compound_name.lower()
        smiles_clean = smiles or ""

        # Organophosphate P-O / P-S ester bonds
        if "P(=O)" in smiles_clean or "P(=S)" in smiles_clean or "P(O)" in smiles_clean:
            bonds.append({
                "bond_name": "Phosphoester / Phosphorothioate Bond",
                "atoms": "P-O-C or P-S-C",
                "cleavage_type": "Hydrolysis / Phosphotriesterase (EC 3.1.8.1)",
                "vulnerability": "HIGH",
                "notes": "Target for metallo-phosphotriesterases (PTE / OPH)"
            })

        # s-Triazine aromatic C-Cl bond
        if "nc(Cl)nc" in smiles_clean.lower() or "c1nc(nc(n1)cl)" in smiles_clean.lower() or "atrazine" in name_lower or "simazine" in name_lower:
            bonds.append({
                "bond_name": "s-Triazine Aromatic C-Cl Bond",
                "atoms": "C(sp2)-Cl",
                "cleavage_type": "Hydrolytic Dehalogenation (EC 3.8.1.8)",
                "vulnerability": "HIGH",
                "notes": "Target for triazine chlorohydrolases (AtzA)"
            })

        # Carbamate ester/amide bond
        if "OC(=O)N" in smiles_clean or "carbamate" in name_lower or "carbaryl" in name_lower:
            bonds.append({
                "bond_name": "Carbamate Ester Bond",
                "atoms": "O-C(=O)-N",
                "cleavage_type": "Carbamate Ester Hydrolysis (EC 3.1.1.-)",
                "vulnerability": "HIGH",
                "notes": "Target for carbaryl hydrolases (CahA / Mcd)"
            })

        # Chlorophenoxy ether bond (e.g. 2,4-D, MCPA)
        if ("c1cc(Cl)c" in smiles_clean.lower() and "OCC(=O)O" in smiles_clean) or "2,4-d" in name_lower:
            bonds.append({
                "bond_name": "Aryloxyalkanoate Ether Bond",
                "atoms": "Ar-O-CH2",
                "cleavage_type": "Alpha-Ketoglutarate-Dependent Dioxygenation (EC 1.14.11.14)",
                "vulnerability": "HIGH",
                "notes": "Target for TfdA dioxygenases forming 2,4-dichlorophenol and glyoxylate"
            })

        # Chloroacetanilide amide and aliphatic C-Cl (e.g. Acetochlor, Metolachlor)
        if "N(C(=O)CCl)" in smiles_clean or "acetochlor" in name_lower or "metolachlor" in name_lower:
            bonds.append({
                "bond_name": "Aliphatic C-Cl Bond (Haloacetamide)",
                "atoms": "C(sp3)-Cl",
                "cleavage_type": "Nucleophilic Dehalogenation / Glutathione Conjugation",
                "vulnerability": "HIGH",
                "notes": "Target for bacterial haloalkane dehalogenases or glutathione transferases"
            })

        # Dithiocarbamate polymeric linkage (Mancozeb)
        if "mancozeb" in name_lower or "NC(=S)S" in smiles_clean:
            bonds.append({
                "bond_name": "Polymeric Ethylenebisdithiocarbamate Coordination",
                "atoms": "[-Mn/Zn-S2CNH(CH2)2NHCS2-]",
                "cleavage_type": "Abiotic Aqueous Dissociation & Ligand Exchange",
                "vulnerability": "HIGH",
                "notes": "Abiotic spontaneous dissociation to ETU and CS2; microbial catabolism acts on downstream ETU"
            })

        # Cyclodiene double bond (Aldrin)
        if "aldrin" in name_lower:
            bonds.append({
                "bond_name": "Unchlorinated Bridgehead Alkene",
                "atoms": "C=C (norbornene ring)",
                "cleavage_type": "Cytochrome P450 Monooxygenase Epoxidation",
                "vulnerability": "MODERATE",
                "notes": "Biotransformation yields Dieldrin (epoxide); no sulfite ester or catechol pathway exists"
            })

        if not bonds:
            bonds.append({
                "bond_name": "Xenobiotic Skeletal Bond",
                "atoms": "C-C / C-Heteroatom",
                "cleavage_type": "Oxidative Cleavage / Cytochrome P450",
                "vulnerability": "MODERATE",
                "notes": "Requires de novo or broad-substrate oxygenase profiling"
            })

        return bonds

    def run(self, context: Dict[str, Any]) -> ChemicalStructureRecord:
        compound_name = context.get("compound_name", "").strip()
        smiles = context.get("smiles", "").strip()

        # Try PubChem lookup first
        pubchem_res = StagingDatabaseHub.resolve_pubchem_compound(compound_name)
        formula = pubchem_res.get("molecular_formula") or context.get("molecular_formula", "")
        resolved_smiles = smiles or pubchem_res.get("smiles", "")
        inchikey = pubchem_res.get("inchikey") or context.get("inchikey", "")
        iupac_name = pubchem_res.get("iupac_name") or context.get("iupac_name", "")
        mw = pubchem_res.get("molecular_weight") or float(context.get("molecular_weight", 0.0))

        # If PubChem did not return formula or SMILES, check local curated CATALOG (only verified structures)
        if not formula or not resolved_smiles:
            try:
                from app.pesticide_catalog import get_catalog_entry, is_catalog_identity_verified
                cat_entry = get_catalog_entry(compound_name)
                if cat_entry and is_catalog_identity_verified(cat_entry):
                    formula = formula or cat_entry.get("formula", "")
                    resolved_smiles = resolved_smiles or cat_entry.get("canonical_smiles", "")
                    iupac_name = iupac_name or cat_entry.get("iupac_name", "")
                    try:
                        mw = mw or float(cat_entry.get("molecular_weight", 0.0))
                    except Exception:
                        pass
            except Exception:
                pass

        if not formula:
            formula = "Unknown"

        scissile_bonds = self.analyze_scissile_bonds(compound_name, resolved_smiles)

        # Enforce chemical sanity
        validation_errors = []
        if compound_name.lower() == "aldrin" and ("s" in formula.lower() or "S" in resolved_smiles):
            validation_errors.append("Invalid chemical attribution: Aldrin contains no sulfur.")

        return ChemicalStructureRecord(
            compound_name=compound_name,
            molecular_formula=formula,
            smiles=resolved_smiles,
            inchikey=inchikey,
            iupac_name=iupac_name,
            molecular_weight=mw,
            scissile_bonds=scissile_bonds,
            functional_groups=[b["bond_name"] for b in scissile_bonds],
            is_chemically_valid=len(validation_errors) == 0,
            validation_errors=validation_errors
        )
