from app.enzyme_designer import (
    analyze_chemical_structure,
    design_de_novo_enzyme,
    analyze_cocktail_synergy
)
from app.pesticide_catalog import CATALOG, COCKTAILS

def test_catalog_has_extensive_pesticides():
    assert len(CATALOG) >= 100
    assert "chlorpyrifos" in CATALOG
    assert "paraquat" in CATALOG
    assert "pendimethalin" in CATALOG
    assert "endosulfan" in CATALOG
    assert "acephate" in CATALOG
    assert "spinosad" in CATALOG
    assert "chlorantraniliprole" in CATALOG
    assert "fipronil" in CATALOG
    assert "boscalid" in CATALOG
    assert "clethodim" in CATALOG
    assert "sources_available" in CATALOG["chlorpyrifos"]

def test_analyze_chemical_structure_organophosphate():
    res = analyze_chemical_structure("Fenitrothion", formula="C9H12NO5PS", smiles="CCOP(=S)(OCC)OC1=CC=C(C=C1C)[N+](=O)[O-]")
    assert "Organophosphorus" in res["compound_class"]
    assert "Phosphotriesterase" in res["enzyme_superfamily"]

def test_analyze_chemical_structure_novel_compound():
    # Even completely fabricated or novel pesticide
    res = analyze_chemical_structure("XenoPest-99", formula="C15H10Cl3NO2", smiles="ClC1=CC=C(C=C1)C(=O)OC2=CC=C(Cl)C(Cl)=C2")
    assert res["compound_class"]
    assert res["scissile_bond"]
    assert res["enzyme_superfamily"]

def test_design_de_novo_enzyme():
    res = design_de_novo_enzyme("NovelPesticideX", formula="C10H8Cl2O3")
    assert res["status"] == "designed"
    assert "dna_construct" in res
    assert "dna_sequence" in res
    assert "mrna_sequence" in res
    assert "rna_sequence" in res
    assert "protein_sequence" in res
    assert res["dna_construct"]["host_organism"] == "Pseudomonas putida"
    assert "GAATTC" in res["dna_construct"]["full_dna_sequence"] # EcoRI site
    assert "CTGCAG" in res["dna_construct"]["full_dna_sequence"] # PstI site
    assert "U" in res["mrna_sequence"] # Verified Uracil in RNA
    assert "T" not in res["mrna_sequence"]
    assert len(res["protein_properties"]["fasta_sequence"]) > 100
    assert "sources_and_acquisition" in res

def test_analyze_cocktail_synergy():
    items = [
        {"name": "Chlorpyrifos", "chemical_class": "Organophosphorus insecticide"},
        {"name": "Cypermethrin", "chemical_class": "Synthetic type II pyrethroid insecticide"}
    ]
    res = analyze_cocktail_synergy(items, {})
    assert res["mode"] == "cocktail"
    assert len(res["metabolic_cross_inhibitions"]) > 0
    assert any("inhibiting" in x.lower() for x in res["metabolic_cross_inhibitions"])
    assert len(res["formulated_consortium"]) >= 3
    assert len(res["enzyme_cocktail_recipe"]) >= 4

