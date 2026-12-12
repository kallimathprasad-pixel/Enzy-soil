"""
EnzySoil AI v4.0 — Test Suite for Autonomous Biotechnology Research Engine
Tests the 9-Agent AI Brain, Scientific Database Connectors (PPDB, ChemSpider, RCSB PDB,
BRENDA, KEGG, M-CSA, ExPASy, AlphaFold), Mutation Engine, Multi-Criteria Scoring, and Reports.
"""

import pytest
from fastapi.testclient import TestClient
from app.main import app
from app.protein_design.mutation_engine import mutation_engine
from app.protein_design.scoring import scoring_engine
from app.protein_design.tool_adapters import tool_registry
from app.connectors.ppdb import ppdb
from app.connectors.mcsa import mcsa
from app.connectors.brenda import brenda
from app.connectors.expasy import expasy

client = TestClient(app)

def test_engine_connectors_status():
    res = client.get("/api/engine/connectors/status")
    assert res.status_code == 200
    data = res.json()
    assert "connectors" in data
    connector_names = [c["name"] for c in data["connectors"]]
    assert "Pesticide Properties Database (PPDB)" in connector_names
    assert "RSC ChemSpider" in connector_names
    assert "RCSB Protein Data Bank (PDB)" in connector_names
    assert "BRENDA Enzyme Database" in connector_names
    assert "KEGG Pathway Database" in connector_names
    assert "Mechanism and Catalytic Site Atlas (M-CSA)" in connector_names
    assert "AlphaFold Protein Structure Database" in connector_names

def test_ppdb_connector():
    rec = ppdb.search_pesticide("atrazine")
    assert rec is not None
    assert rec["name"] == "Atrazine"
    assert rec["cas"] == "1912-24-9"
    assert "soil_degradation_dt50_typical_days" in rec
    assert len(rec.get("known_metabolites", [])) >= 3
    assert rec["provenance"]["source_database"] == "Pesticide Properties Database (PPDB)"

def test_brenda_kinetics():
    kinetics = brenda.get_kinetics("3.1.8.1")
    assert kinetics is not None
    assert kinetics["recommended_name"] == "Phosphotriesterase"
    assert len(kinetics["kinetic_parameters"]) >= 3
    # Verify Paraoxon near diffusion limit
    paraoxon = next(p for p in kinetics["kinetic_parameters"] if p["substrate"] == "Paraoxon")
    assert paraoxon["km_mM"] == 0.05
    assert paraoxon["kcat_s_minus_1"] == 2100.0

def test_mcsa_catalytic_mechanisms():
    mech = mcsa.get_mechanism("3.8.1.8")
    assert mech is not None
    assert mech["mcsa_id"] == "M-CSA 0290"
    assert "Glu169" in [r["residue"] for r in mech["catalytic_residues"]]
    assert len(mech["mechanism_steps"]) >= 3
    assert "curly_arrow_summary" in mech

def test_expasy_enzyme_nomenclature():
    record = expasy.get_ec_record("3.1.8.1")
    assert record is not None
    assert record["official_name"] == "Aryldialkylphosphatase"
    assert "cross_references" in record
    assert "brenda" in record["cross_references"]

def test_mutation_engine_valid_mutation():
    sample_seq = "MKWVTFISLLFLFSSAYSRGVKRSTDFVQFVLDFVTSRLSDQVKGVLDKGIRVLSVGGQPLTEVLSGATDFQLLFEAL"
    # Mutate position 1 (M1A)
    res = mutation_engine.apply_mutation(sample_seq, "M1A")
    assert res["success"] is True
    assert res["mutated_sequence"].startswith("AKWVT")
    assert res["mutation_count"] == 1
    assert "biophysical_comparison" in res
    assert "estimated_fold_stability_ddg_kcal_mol" in res["biophysical_comparison"]

def test_mutation_engine_protects_catalytic_residues():
    sample_seq = "MKWVTFISLLFLFSSAYSRGVKRSTDFVQFVLDFVTSRLSDQVKGVLDKGIRVLSVGGQPLTEVLSGATDFQLLFEAL"
    # Position 5 is marked as catalytic residue
    res = mutation_engine.apply_mutation(sample_seq, "T5A", catalytic_residues=[5])
    assert res["success"] is False
    assert any("catalytic residue" in err.lower() for err in res["errors"])

def test_candidate_scoring_engine():
    scores = {
        "substrate_compatibility": 90.0,
        "catalytic_mechanism_compatibility": 95.0,
        "active_site_suitability": 88.0,
        "protein_structural_confidence": 92.0,
        "sequence_integrity": 100.0,
        "predicted_stability": 85.0,
        "experimental_literature_support": 80.0,
        "pathway_compatibility": 90.0,
        "evidence_completeness": 85.0
    }
    result = scoring_engine.score_candidate(scores, ecotoxicity_bottleneck=False)
    assert result["composite_score"] >= 80.0
    assert result["priority_tier"].startswith("HIGH PRIORITY")
    assert "scientific_disclaimer" in result

    # When bottleneck is present, penalty is applied
    result_with_penalty = scoring_engine.score_candidate(scores, ecotoxicity_bottleneck=True)
    assert result_with_penalty["composite_score"] < result["composite_score"]
    assert result_with_penalty["toxicity_penalty_applied"] > 0

def test_tool_adapters_operational_truthfulness():
    statuses = tool_registry.get_tool_statuses()
    assert len(statuses) >= 9
    tools_by_id = {t["tool_id"]: t for t in statuses}
    assert "rdkit" in tools_by_id
    assert "esmfold" in tools_by_id
    assert "autodock_vina" in tools_by_id
    # Every tool reports operational boolean without fabricated false claims
    for t in statuses:
        assert isinstance(t["operational"], bool)
        assert "license" in t
        assert "purpose" in t

def test_autonomous_orchestrator_api():
    payload = {
        "pesticide_name": "Chlorpyrifos",
        "soil_ph": 7.5,
        "temperature_c": 28.0,
        "soil_type": "clay_loam",
        "max_critique_cycles": 1
    }
    res = client.post("/api/engine/orchestrator/run", json=payload)
    assert res.status_code == 200
    data = res.json()
    assert data["pesticide_name"] == "Chlorpyrifos"
    assert len(data["agents_deployed"]) >= 9
    assert "Catalytic Residue Intelligence Agent" in data["agents_deployed"]
    assert "chief_intelligence" in data["agent_outputs"]
    assert "independent_critic" in data["agent_outputs"]
    assert "research_decision" in data["agent_outputs"]
    assert len(data["prioritized_candidates"]) >= 1
    assert "scientific_provenance" in data

def test_chemistry_analyze_api():
    res = client.post("/api/engine/chemistry/analyze", json={"compound_name": "atrazine"})
    assert res.status_code == 200
    data = res.json()
    assert "molecular_formula" in data
    assert "susceptible_bonds" in data
    assert len(data["susceptible_bonds"]) >= 1

def test_discovery_search_api():
    res = client.post("/api/engine/discovery/search", json={"pesticide_query": "atrazine"})
    assert res.status_code == 200
    data = res.json()
    assert "candidates" in data
    assert len(data["candidates"]) >= 1
    assert "AtzA" in data["candidates"][0]["candidate_name"]

def test_structure_pdb_api():
    res = client.post("/api/engine/structure/pdb", json={"pdb_id": "4V1X"})
    assert res.status_code == 200
    data = res.json()
    assert data["pdb_id"] == "4V1X"
    assert "active_site_residues" in data
    assert len(data["active_site_residues"]) >= 3

def test_literature_search_api():
    res = client.get("/api/engine/literature/search?query=atrazine")
    assert res.status_code == 200
    data = res.json()
    assert "articles" in data
    assert len(data["articles"]) >= 1

def test_report_generation_markdown():
    res = client.post("/api/engine/reports/generate", json={"pesticide_id": "atrazine", "format": "markdown"})
    assert res.status_code == 200
    assert "text/markdown" in res.headers["content-type"]
    assert len(res.text) > 100

def test_frontend_16_modules_served():
    res = client.get("/")
    assert res.status_code == 200
    html = res.text
    # Check that module tab panes + integrated Natural Discovery in Research Studio are present
    module_tabs = [
        "tab-studio", "tab-catalog", "tab-chemistry-lab",
        "tab-denovo-lab", "tab-sequence-lab", "tab-structure-viewer",
        "tab-mechanism-explorer", "tab-pathways", "tab-literature",
        "tab-hypothesis-lab", "tab-comparison", "tab-history",
        "tab-report-generator", "tab-databases", "tab-settings"
    ]
    for tab in module_tabs:
        assert f'id="{tab}"' in html, f"Missing tab pane: {tab}"
    assert 'id="studioNaturalDiscoverySection"' in html
    # Check that 16-module bar is present
    assert "all-modules-bar" in html
    # Check that system ready is not in header
    assert "• System Ready" not in html
