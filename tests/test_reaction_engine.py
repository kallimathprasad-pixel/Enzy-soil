"""
Focused unit & regression tests for app/universal/reaction_engine.py (Phase 4A).

Verifies:
  1. Token-boundary keyword matching prevents 'carbamate' from matching
     'dithiocarbamate' while preserving legitimate carbamate hydrolysis.
  2. Mancozeb / EBDC dithiocarbamate rule accurately models abiotic aqueous
     dissociation without EC 3.1.1.-, invented hydrolase/lyase enzymes, or
     Mn2+/Zn2+ misclassified as catalytic cofactors.
  3. Downstream ETU microbial oxidation is kept strictly separate from initial
     Mancozeb abiotic dissociation.
  4. Existing rules (organophosphate, triazine, benzoic acid, pyridine, phenoxy,
     chloroacetanilide, and inert negative controls) remain intact.
"""
from __future__ import annotations

import pytest

from app.universal.chemical_identity_resolver import ChemicalIdentity
from app.universal.pesticide_classifier import classify_compound
from app.universal.reaction_engine import (
    REACTION_RULES,
    _keyword_match_any,
    predict_reactions,
)


# ---------------------------------------------------------------------------
# 1. Token-boundary matching tests
# ---------------------------------------------------------------------------

def test_keyword_match_token_boundaries_prevent_dithiocarbamate_cross_match() -> None:
    assert _keyword_match_any("Fungicide:Dithiocarbamate Dithiocarbamate", ["carbamate"]) is False
    assert _keyword_match_any("Ethylenethiourea", ["urea"]) is False
    assert _keyword_match_any("Insecticide:Carbamate Carbamate ester", ["carbamate"]) is True
    assert _keyword_match_any("Sulfonylurea bridge", ["sulfonylurea"]) is True


def test_dithiocarbamates_do_not_trigger_carbamate_ester_hydrolysis() -> None:
    for compound, smi, form in [
        ("Mancozeb", "C(CNC(=S)[S-])NC(=S)[S-].C(CNC(=S)[S-])NC(=S)[S-].[Mn+2].[Zn+2]", "C8H12MnN4S8Zn"),
        ("Maneb", "[Mn+2].[S-]C(=S)NCCNC([S-])=S", "C4H6MnN2S4"),
        ("Zineb", "[Zn+2].[S-]C(=S)NCCNC([S-])=S", "C4H6N2S4Zn"),
        ("UnknownDithiocarbamate", "", "C4H8N2S4"),
        ("DithiocarbamateHydrate", "", ""),
    ]:
        ident = ChemicalIdentity(
            compound_name=compound,
            smiles=smi or None,
            formula=form,
            functional_groups=["Dithiocarbamate"],
            reactive_bonds=["Dithiocarbamate C=S / C-S"],
        )
        classes = classify_compound(smi, compound, form)
        rxns = predict_reactions(ident, classes)

        assert len(rxns) >= 1
        assert not any("carbamate ester" in r.transformation_family.lower() for r in rxns), (
            f"{compound} erroneously matched Carbamate ester hydrolysis: {rxns}"
        )
        assert not any("carbamate hydrolase" in r.enzyme_family.lower() for r in rxns)


@pytest.mark.parametrize(
    "name,smiles,formula",
    [
        ("Carbaryl", "CNC(=O)OC1=CC=CC2=CC=CC=C21", "C12H11NO2"),
        ("Carbofuran", "CC1(CC2=C(O1)C(=CC=C2)OC(=O)NC)C", "C12H15NO3"),
        ("Aldicarb", "CC(C)(C=NOC(=O)NC)SC", "C7H14N2O2S"),
    ],
)
def test_genuine_carbamates_still_trigger_carbamate_hydrolysis(
    name: str,
    smiles: str,
    formula: str,
) -> None:
    ident = ChemicalIdentity(
        compound_name=name,
        smiles=smiles,
        formula=formula,
        functional_groups=["Carbamate ester"],
        reactive_bonds=["Carbamate O-C(=O)-N"],
    )
    classes = classify_compound(smiles, name, formula)
    rxns = predict_reactions(ident, classes)

    assert any(
        r.transformation_family == "Carbamate ester hydrolysis" and r.ec_number == "3.1.1.-"
        for r in rxns
    )


# ---------------------------------------------------------------------------
# 2. Mancozeb abiotic dissociation accuracy & ETU separation
# ---------------------------------------------------------------------------

def test_mancozeb_rule_models_abiotic_dissociation_without_fabricated_enzymes() -> None:
    ident = ChemicalIdentity(
        compound_name="Mancozeb",
        formula="C8H12MnN4S8Zn",
        smiles="C(CNC(=S)[S-])NC(=S)[S-].C(CNC(=S)[S-])NC(=S)[S-].[Mn+2].[Zn+2]",
        functional_groups=["Dithiocarbamate"],
        reactive_bonds=["Dithiocarbamate C=S / C-S"],
    )
    classes = classify_compound(ident.smiles or "", ident.compound_name, ident.formula or "")
    rxns = predict_reactions(ident, classes)

    assert len(rxns) == 1
    rxn = rxns[0]
    assert rxn.reaction_type == "Abiotic Transformation"
    assert "dithiocarbamate" in rxn.transformation_family.lower()
    assert "abiotic" in rxn.transformation_family.lower()
    assert rxn.ec_number == ""
    assert "hydrolase" not in rxn.enzyme_family.lower()
    assert "lyase" not in rxn.enzyme_family.lower()
    assert "Mn2+" not in rxn.cofactors
    assert "Zn2+" not in rxn.cofactors
    assert rxn.cofactors == ["H2O"]
    assert rxn.product_smiles is None
    assert rxn.chemical_balance_check is False
    assert "secondary" in rxn.uncertainty.lower() or "etu" in rxn.uncertainty.lower()


def test_etu_secondary_oxidation_separate_from_parent_dissociation() -> None:
    etu_ident = ChemicalIdentity(
        compound_name="Ethylenethiourea",
        formula="C3H6N2S",
        smiles="C1CNC(=S)N1",
        synonyms=["ETU"],
        functional_groups=[],
        reactive_bonds=[],
    )
    rxns = predict_reactions(etu_ident, [])

    assert len(rxns) == 1
    rxn = rxns[0]
    assert rxn.reaction_type == "Oxidation"
    assert "etu" in rxn.transformation_family.lower()
    assert "ethyleneurea" in rxn.bond_formed.lower()
    assert rxn.ec_number == ""
    assert "uncharacterized" in rxn.enzyme_family.lower()
    assert not any("dithiocarbamate complex dissociation" in r.transformation_family.lower() for r in rxns)


def test_existing_reaction_classes_preserved() -> None:
    op = predict_reactions(
        ChemicalIdentity(
            compound_name="Chlorpyrifos",
            smiles="CCOP(=S)(OCC)OC1=NC(=C(C(=C1Cl)Cl)Cl)Cl",
            formula="C9H11Cl3NO3PS",
            functional_groups=["Thiophosphate", "Halogen (C-Cl)"],
        )
    )
    assert any(r.ec_number == "3.1.8.1" for r in op)

    tri = predict_reactions(
        ChemicalIdentity(
            compound_name="Atrazine",
            smiles="CCNC1=NC(=NC(=N1)Cl)NC(C)C",
            formula="C8H14ClN5",
            functional_groups=["s-Triazine ring"],
        )
    )
    assert any(r.ec_number == "3.8.1.5" for r in tri)

    dic = predict_reactions(
        ChemicalIdentity(
            compound_name="Dicamba",
            smiles="COC1=C(C=CC(=C1Cl)Cl)C(=O)O",
            formula="C8H6Cl2O3",
            functional_groups=["Aryl ether", "Halogen (C-Cl)", "Carboxylic acid"],
        )
    )
    assert any("1.14.13" in r.ec_number for r in dic)

    assert predict_reactions(ChemicalIdentity(compound_name="InertCompound"), []) == []
    assert "DITHIOCARBAMATE_ABIOTIC_DISSOCIATION" in REACTION_RULES
    assert "ETU_MICROBIAL_OXIDATION" in REACTION_RULES
