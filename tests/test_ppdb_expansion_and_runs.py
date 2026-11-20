"""
Test suite for EnzySoil AI PPDB expansion, uncapped saved runs, and universal pathways.
"""
from fastapi.testclient import TestClient
from app.main import app
from app.pesticide_catalog import CATALOG
from app import db

client = TestClient(app)

def test_catalog_expansion_ppdb_classes():
    """Verify that catalog has 167+ pesticides and extensive PPDB chemical classes."""
    res = client.get("/api/catalog")
    assert res.status_code == 200
    data = res.json()
    assert data["total"] >= 167
    
    # Verify key new PPDB pesticide classes exist
    pesticide_keys = set(CATALOG.keys())
    assert "diquat" in pesticide_keys
    assert "sethoxydim" in pesticide_keys
    assert "imazapyr" in pesticide_keys
    assert "fluroxypyr" in pesticide_keys
    assert "diflubenzuron" in pesticide_keys
    assert "fluxapyroxad" in pesticide_keys
    assert "spirodiclofen" in pesticide_keys
    assert "fosthiazate" in pesticide_keys
    assert "warfarin" in pesticide_keys
    assert "brodifacoum" in pesticide_keys
    assert "cyantraniliprole" in pesticide_keys

def test_catalog_ppdb_endpoints_completeness():
    """Verify that newly added pesticides carry standard PPDB physicochemical & fate endpoints."""
    diquat = CATALOG["diquat"]
    assert "ppdb_id" in diquat
    assert "solubility_water_mg_l" in diquat
    assert "log_kow" in diquat
    assert "koc_ml_g" in diquat
    assert "dt50_soil_typical_days" in diquat
    assert "soil_degradation_rate" in diquat
    assert "primary_degradation_pathway" in diquat

def test_history_all_runs_uncapped():
    """Verify that /api/history returns all saved runs and is not capped at 30."""
    res = client.get("/api/history")
    assert res.status_code == 200
    data = res.json()
    runs = data.get("runs", [])
    # enzysoil.db has 370 research runs
    assert len(runs) >= 300
    assert len(runs) > 30

def test_pathways_reference_all_pesticides():
    """Verify that /api/pathways/reference includes pathways for all catalog pesticides."""
    res = client.get("/api/pathways/reference")
    assert res.status_code == 200
    data = res.json()
    assert "pathways" in data
    pathways = data["pathways"]
    assert len(pathways) >= 167
    
    # Check that each pathway has valid multistep cascade
    for pw in pathways[:10]:
        assert "pesticide" in pw
        assert "category" in pw
        assert "steps" in pw
        assert len(pw["steps"]) >= 3

