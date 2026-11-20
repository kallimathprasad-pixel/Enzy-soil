"""
EnzySoil AI — De Novo Enzyme Designer & Conversational Intelligence Test Suite (v4.0)
Tests multi-candidate variant generation, catalytic residue protection,
scoring, scientific verification, autofill resolution, and conversational dialogue.
"""

import pytest
from fastapi.testclient import TestClient
from app.main import app
from app.protein_design.mutation_engine import mutation_engine
from app.protein_design.candidate_generator import candidate_generator
from app.intelligence_bridge import intelligence_bridge
from app.enzysoil_intelligence.design import DesignJob, EnzymeDesignWorkflow, IntegratedScaffoldDesignBackend

client = TestClient(app)

def test_pesticide_autofill_resolution():
    """Verify that chemical metadata is accurately resolved for cataloged pesticides."""
    resp = client.get("/api/pesticides/lookup/chlorpyrifos")
    assert resp.status_code == 200
    data = resp.json()
    assert data["name"] == "Chlorpyrifos"
    assert data["formula"] == "C9H11Cl3NO3PS"
    assert "P(=S)" in data["canonical_smiles"].upper() or "P(=O)" in data["canonical_smiles"].upper()
    assert "Phosphoester" in data["target_bonds"] or "phosphoester" in data["target_bonds"].lower()

def test_multi_candidate_variant_generation():
    """Verify that candidate generator produces 4 distinct engineered variants with unique rationales."""
    variants = candidate_generator.generate_candidate_variants(
        compound_name="Chlorpyrifos",
        parent_sequence="MQTRRDILAKAPATTEAFRLSLADLSGAKKLLDLGVTVTGAHGHAALAGAVETLDGLGFEVVTGSAHLGELPAAVKEAEEVAGKGVVVMSQSHDFGLAGAVKAFEELGLPVIGYCSHYGFLDAAVAEAGKIAGVGVVVMNQSHDFGLAGAVKAFEELGLPVIGYCSHYGFLDAAVAEAGKIAGVGVVVMNQSHDFGLAGAVKAFEELGLP",
        features={"compound_class": "Organophosphorus insecticide"},
        host="Pseudomonas putida"
    )
    assert len(variants) == 4
    strategies = [v["strategy"] for v in variants]
    assert len(set(strategies)) == 4
    assert any("Cavity Expansion" in s for s in strategies)
    assert any("Ingress" in s or "Egress" in s or "Channel" in s or "Vestibule" in s for s in strategies)
    assert any("Thermostability" in s for s in strategies)
    assert any("Soil" in s or "Electrostatics" in s for s in strategies)

    # Lead candidate must have the highest composite score
    assert variants[0]["composite_score"] >= variants[1]["composite_score"]
    assert variants[0]["composite_score"] >= 80.0
    assert "priority_tier" in variants[0]
    assert "mutations" in variants[0]
    assert len(variants[0]["mutations"]) >= 1

def test_catalytic_residue_protection_strict():
    """Verify that mutating an essential catalytic residue is strictly blocked by the MutationEngine."""
    parent = "MQTRRDILAKAPATTEAFRLSLADLSGAKKLLDLGVTVTGAHGHAALAGAVETLDGLGFEVVTGSAHLGELPAAVKEAEEVAGKGVVVMSQSHDFGLAGAVKAFEELGLPVIGYCSH"
    aa_at_55 = parent[54]

    # Attempting to mutate essential catalytic position 55 to Ala
    result = mutation_engine.apply_mutation(
        parent_sequence=parent,
        mutation_notation=f"{aa_at_55}55A",
        catalytic_residues=[55, 57, 169, 201, 230, 301]
    )
    assert result["success"] is False
    assert len(result["errors"]) >= 1
    assert "essential catalytic residue" in result["errors"][0]
    assert result["mutated_sequence"] == parent

def test_denovo_design_multivariant_endpoint():
    """Test full multi-candidate design pipeline via /api/denovo/design-multivariant."""
    payload = {
        "compound_name": "Atrazine",
        "host_organism": "Pseudomonas putida",
        "promoter": "Ptac",
        "assembly_method": "BioBrick (EcoRI/PstI)",
        "target_ph": 7.0,
        "target_temperature_c": 25.0,
        "engineering_objectives": ["pocket_expansion", "thermostability"]
    }
    resp = client.post("/api/denovo/design-multivariant", json=payload)
    assert resp.status_code == 200
    data = resp.json()
    assert data["target_pesticide"] == "Atrazine"
    assert data["total_variants_generated"] == 4
    assert len(data["candidate_variants"]) == 4

    # Lead candidate verification
    lead = data["lead_candidate"]
    assert lead is not None
    assert lead["variant_id"] == "VAR-01"
    assert lead["composite_score"] >= 80.0

    # Scientific verification
    verif = data["scientific_verification"]
    assert "overall_verdict" in verif
    assert verif["overall_verdict"] == "SUPPORTED BY EVIDENCE"

def test_conversational_mutation_explanation():
    """Test conversational assistant answering questions about mutation rationale."""
    payload = {
        "message": "Why was L106A chosen for pocket expansion in chlorpyrifos?",
        "conversation_id": "test_conv_1",
        "active_context": {"current_pesticide": "Chlorpyrifos"}
    }
    resp = client.post("/api/chat/message", json=payload)
    assert resp.status_code == 200
    data = resp.json()
    assert data["intent"] == "mutation_explanation"
    assert "70 Å³" in data["response"] or "pocket" in data["response"].lower()
    assert "chlorpyrifos" in data["response"].lower() or "substrate" in data["response"].lower()

def test_conversational_design_triggering():
    """Test conversational assistant triggering enzyme design upon user request."""
    payload = {
        "message": "Design an enzyme for atrazine",
        "conversation_id": "test_conv_2",
        "active_context": {}
    }
    resp = client.post("/api/chat/message", json=payload)
    assert resp.status_code == 200
    data = resp.json()
    assert data["intent"] == "enzyme_design"
    assert "De Novo Enzyme Design Generated for Atrazine" in data["response"]
    action = data.get("action_triggered")
    assert action is not None
    assert action["type"] == "de_novo_design_completed"
    assert action["target_pesticide"] == "Atrazine"
    assert action["total_variants"] == 4

def test_chat_history_and_clear_flow():
    """Test message persistence and clearing in conversational memory."""
    conv_id = "test_persistence_flow_123"
    # Post a message
    client.post("/api/chat/message", json={
        "message": "What is the best chassis for soil bioremediation?",
        "conversation_id": conv_id
    })

    # Retrieve history
    hist_resp = client.get(f"/api/chat/history?conversation_id={conv_id}")
    assert hist_resp.status_code == 200
    msgs = hist_resp.json().get("messages", [])
    assert len(msgs) >= 2 # 1 user + 1 assistant
    assert any(m["sender"] == "user" for m in msgs)
    assert any(m["sender"] == "assistant" for m in msgs)

    # Clear history
    clear_resp = client.post("/api/chat/clear", json={"conversation_id": conv_id})
    assert clear_resp.status_code == 200
    assert clear_resp.json().get("status") == "cleared"

    # Confirm cleared
    hist_after = client.get(f"/api/chat/history?conversation_id={conv_id}").json().get("messages", [])
    assert len(hist_after) == 0

def test_integrated_scaffold_design_backend():
    """Verify that IntegratedScaffoldDesignBackend integrates with EnzymeDesignWorkflow."""
    workflow = EnzymeDesignWorkflow(backend=IntegratedScaffoldDesignBackend())
    job = DesignJob(target_name="Chlorpyrifos", design_strategy="scaffold_based")
    proposal = workflow.propose(job)
    assert proposal.status == "proposal_generated_requires_validation"
    assert proposal.sequence is not None
    assert len(proposal.sequence) >= 50
    assert proposal.provenance["backend_name"] == "EnzySoil Integrated Scaffold Engine (v4.0)"
    assert len(proposal.mutations) >= 1
