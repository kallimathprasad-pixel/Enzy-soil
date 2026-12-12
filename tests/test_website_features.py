from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)

def test_health():
    res = client.get("/api/health")
    assert res.status_code == 200
    assert res.json()["status"] == "ok"

def test_pesticide_presets():
    res = client.get("/api/pesticides/presets")
    assert res.status_code == 200
    data = res.json()
    assert "atrazine" in data
    assert "chlorpyrifos" in data
    assert "glyphosate" in data
    assert data["atrazine"]["cid"] == 2256

def test_pathways_reference():
    res = client.get("/api/pathways/reference")
    assert res.status_code == 200
    data = res.json()
    assert "enzyme_classes" in data
    assert "pathways" in data
    assert len(data["enzyme_classes"]) >= 6

def test_quality_samples():
    res = client.get("/api/quality/samples")
    assert res.status_code == 200
    data = res.json()
    assert "atzA" in data
    assert "opdA" in data
    assert "tfdA" in data

def test_quality_sequence_biophysical_profiling():
    # Test valid protein (authentic UniProt P72156 AtzA N-terminal segment)
    res = client.post("/api/quality/sequence", json={
        "sequence": ">sp|P72156|ATZA_PSEUD Atrazine chlorohydrolase\nMQTLSIQHGTLVTMDQYRRVLGDSWVHVQDGRIVALGVHAESVPPPADRVIDARGKVVLPGFIN",
        "molecule_type": "protein",
        "target_ph": 7.0
    })
    assert res.status_code == 200
    data = res.json()
    assert data["valid"] is True
    assert data["length"] == 64
    assert "molecular_weight_kda" in data
    assert "isoelectric_point" in data
    assert "net_charge_target_ph" in data
    assert data["header"] == "sp|P72156|ATZA_PSEUD Atrazine chlorohydrolase"

def test_quality_sequence_dna():
    res = client.post("/api/quality/sequence", json={
        "sequence": "ATGCGATCGATCGATCGA",
        "molecule_type": "dna",
        "target_ph": 7.0
    })
    assert res.status_code == 200
    data = res.json()
    assert data["valid"] is True
    assert "gc_content_percent" in data

def test_home_page_serves_html():
    res = client.get("/")
    assert res.status_code == 200
    assert "EnzySoil AI" in res.text
    assert "Research Studio" in res.text
    assert "Sequence QC Lab" in res.text
    assert "De Novo Enzyme Designer" in res.text
    assert "Pesticide Catalog" in res.text
    assert "tab-denovo-lab" in res.text
    assert "tab-catalog" in res.text

def test_catalog_api_endpoint():
    res = client.get("/api/catalog")
    assert res.status_code == 200
    data = res.json()
    assert "catalog" in data
    assert data["total_count"] >= 100
    assert "chlorpyrifos" in data["catalog"]
    assert "atrazine" in data["catalog"]
    assert "acephate" in data["catalog"]
    assert "spinosad" in data["catalog"]

def test_catalog_classes_api_endpoint():
    res = client.get("/api/catalog/classes")
    assert res.status_code == 200
    data = res.json()
    assert "classes" in data
    assert "counts" in data
    assert data["total_pesticides"] >= 100
    assert len(data["classes"]) >= 10

def test_catalog_api_filtering():
    # Test search filter
    res = client.get("/api/catalog?search=chlorpyrifos")
    assert res.status_code == 200
    data = res.json()
    assert "chlorpyrifos" in data["catalog"]
    assert len(data["catalog"]) >= 1

    # Test class filter
    res2 = client.get("/api/catalog?chemical_class=triazine")
    assert res2.status_code == 200
    data2 = res2.json()
    assert "atrazine" in data2["catalog"]
    for item in data2["catalog"].values():
        assert "triazine" in item["chemical_class"].lower()

def test_denovo_design_api_endpoint():
    payload = {
        "compound_name": "Xeno-Phosphorothioate-9",
        "formula": "C11H16NO5PS",
        "smiles": "CCOP(=S)(OCC)Oc1ccc(cc1)C(=O)O",
        "host_organism": "Pseudomonas putida",
        "promoter": "Ptac",
        "assembly_method": "BioBrick",
        "target_ph": 7.2,
        "target_temperature_c": 28.0
    }
    res = client.post("/api/denovo/design", json=payload)
    assert res.status_code == 200
    data = res.json()
    assert data["status"] == "designed"
    assert "dna_construct" in data
    assert "protein_properties" in data
    assert "active_site_architecture" in data
    assert "metabolic_pathway" in data
    assert "ai_thinking_trace" in data
    assert "cloning_primers" in data
    assert "sources_and_acquisition" in data

    # Verify active site details
    active_site = data["active_site_architecture"]
    assert "binding_affinity_kcal_mol" in active_site
    assert "estimated_kd_um" in active_site
    assert len(active_site["subsites"]) >= 4

    # Verify metabolic pathway
    pathway = data["metabolic_pathway"]
    assert pathway["total_steps"] >= 4
    assert len(pathway["steps"]) >= 4

    # Verify AI thinking trace
    trace = data["ai_thinking_trace"]
    assert len(trace) >= 6
    assert any("Chemical Structure" in p["phase"] for p in trace)
    assert any("scissile" in p["thought"].lower() for p in trace)

    # Verify cloning primers
    primers = data["cloning_primers"]
    assert "forward_primer" in primers
    assert "reverse_primer" in primers
    assert "GAATTC" in primers["forward_primer"]["sequence"]
    assert "CTGCAG" in primers["reverse_primer"]["sequence"]

