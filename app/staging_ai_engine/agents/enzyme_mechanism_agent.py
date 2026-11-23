"""
EnzySoil AI — Enzyme Mechanism Agent
======================================
Models the catalytic step-by-step mechanism, electron flow,
cofactor requirements, and intermediate/terminal metabolites.
"""
from typing import Dict, Any, List
from app.staging_ai_engine.base_agent import StagingBaseAgent
from app.staging_ai_engine.schemas.evidence import CatalyticMechanismRecord, ProvenanceType


class EnzymeMechanismAgent(StagingBaseAgent):
    def __init__(self, provider=None):
        super().__init__(name="enzyme_mechanism_agent", role="Biochemical Catalytic Mechanism Specialist", provider=provider)

    MECHANISM_REGISTRY = {
        "atrazine": {
            "target_bond": "Aromatic C-Cl",
            "reaction_type": "Hydrolytic Dechlorination",
            "catalytic_residues": [
                {"residue": "His67", "role": "Catalytic metal coordination"},
                {"residue": "His243", "role": "Water molecule activation (general base)"},
                {"residue": "Asp310", "role": "Oxyanion hole stabilization"}
            ],
            "electron_flow": [
                "Catalytic metal activates active-site water molecule to hydroxide ion.",
                "Hydroxide executes nucleophilic attack on aromatic C-Cl carbon (C2).",
                "Tetrahedral Meisenheimer-type intermediate formed.",
                "Chloride ion departs as leaving group, yielding hydroxyatrazine."
            ],
            "cofactors": ["Fe(II) or Zn(II)"],
            "intermediates": ["Hydroxyatrazine", "N-Isopropylammelide"],
            "terminal_products": ["Cyanuric acid", "CO2", "NH3"],
            "is_experimental": True
        },
        "chlorpyrifos": {
            "target_bond": "Phosphoester (P-O)",
            "reaction_type": "Metallo-Phosphotriesterase Hydrolysis",
            "catalytic_residues": [
                {"residue": "His55", "role": "Binuclear Zn(II)/Co(II) coordination"},
                {"residue": "His57", "role": "Binuclear metal coordination"},
                {"residue": "Asp301", "role": "Bridging carboxylate"}
            ],
            "electron_flow": [
                "Bridging water/hydroxide coordinated between binuclear Zn atoms.",
                "Substrate phosphoryl oxygen coordinates to more polar Zn(A).",
                "Activated hydroxide attacks phosphorus center via SN2 mechanism with inversion.",
                "3,5,6-trichloro-2-pyridinol (TCPy) departs as leaving group."
            ],
            "cofactors": ["Binuclear Zn(II) / Co(II)"],
            "intermediates": ["Diethyl phosphorothioate", "3,5,6-trichloro-2-pyridinol (TCPy)"],
            "terminal_products": ["Phosphoric acid", "Sulfate", "CO2", "H2O"],
            "is_experimental": True
        },
        "2,4-d": {
            "target_bond": "Aryloxyalkanoate Ether (Ar-O-CH2)",
            "reaction_type": "Alpha-Ketoglutarate-Dependent Hydroxylation/Cleavage",
            "catalytic_residues": [
                {"residue": "His214", "role": "Non-heme Fe(II) coordination"},
                {"residue": "Asp216", "role": "Non-heme Fe(II) coordination"},
                {"residue": "His262", "role": "Non-heme Fe(II) coordination"}
            ],
            "electron_flow": [
                "Fe(II) binds O2 and alpha-ketoglutarate, decarboxylating to succinate and ferryl [Fe(IV)=O].",
                "Ferryl species abstracts hydrogen from methylene carbon of ether linkage.",
                "Hydroxyl radical rebound produces hemiacetal intermediate.",
                "Hemiacetal collapses spontaneously to 2,4-dichlorophenol and glyoxylate."
            ],
            "cofactors": ["Non-heme Fe(II)", "Alpha-ketoglutarate", "O2", "Ascorbate"],
            "intermediates": ["2,4-Dichlorophenol", "Glyoxylate", "Succinate"],
            "terminal_products": ["Chlorocatechol", "Beta-ketoadipate", "CO2", "H2O"],
            "is_experimental": True
        }
    }

    def run(self, context: Dict[str, Any]) -> List[CatalyticMechanismRecord]:
        compound_name = context.get("compound_name", "").lower().strip()
        mechanisms = []

        if compound_name in self.MECHANISM_REGISTRY:
            m = self.MECHANISM_REGISTRY[compound_name]
            claim = self.create_claim_record(
                claim_type="catalytic_mechanism",
                description=f"{m['reaction_type']} mechanism acting on {m['target_bond']}",
                supporting_source="Biochemical Crystallographic & Kinetic Literature",
                evidence_type="Enzymatic Mechanism",
                source_provenance=ProvenanceType.PRIMARY_EXPERIMENTAL,
                confidence_score=0.92,
                limitations="Demonstrated reaction mechanism."
            )

            rec = CatalyticMechanismRecord(
                mechanism_id=f"mech_{compound_name[:4]}_01",
                target_bond=m["target_bond"],
                reaction_type=m["reaction_type"],
                catalytic_residues_with_roles=m["catalytic_residues"],
                electron_flow_steps=m["electron_flow"],
                cofactors=m["cofactors"],
                predicted_intermediates=m["intermediates"],
                terminal_products=m["terminal_products"],
                is_experimentally_supported=m["is_experimental"],
                claim_record=claim
            )
            mechanisms.append(rec)
        else:
            # Generic oxidative/hydrolytic transformation
            rec = CatalyticMechanismRecord(
                mechanism_id=f"mech_{compound_name[:4]}_gen",
                target_bond="Xenobiotic functional bond",
                reaction_type="Oxidative / Hydrolytic Cleavage",
                catalytic_residues_with_roles=[{"residue": "Predicted triad/dyad", "role": "Nucleophile/Acid-Base"}],
                electron_flow_steps=["Substrate binding", "Activation of nucleophile", "Bond fission", "Product release"],
                cofactors=["NADPH", "O2"],
                predicted_intermediates=["Hydroxylated intermediate"],
                terminal_products=["CO2", "H2O"],
                is_experimentally_supported=False
            )
            mechanisms.append(rec)

        return mechanisms
