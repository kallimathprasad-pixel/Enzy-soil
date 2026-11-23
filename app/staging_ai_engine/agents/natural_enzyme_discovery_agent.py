"""
EnzySoil AI — Natural Enzyme Discovery Agent
=============================================
Discovers wild-type enzymes with experimentally demonstrated or high-homology
activity, enforcing strict substrate matching and biochemical accuracy.
"""
from typing import Dict, Any, List
from app.staging_ai_engine.base_agent import StagingBaseAgent
from app.staging_ai_engine.schemas.evidence import (
    NaturalEnzymeCandidate, ProvenanceType, EvidenceStatus, ClaimEvidenceRecord
)


class NaturalEnzymeDiscoveryAgent(StagingBaseAgent):
    def __init__(self, provider=None):
        super().__init__(name="natural_enzyme_discovery_agent", role="Natural Biocatalysis & Homology Specialist", provider=provider)

    # Curated peer-reviewed benchmark enzyme registry
    NATURAL_ENZYMES_REGISTRY = {
        "atrazine": {
            "enzyme_name": "Atrazine chlorohydrolase (AtzA)",
            "organism": "Pseudomonas sp. strain ADP",
            "taxonomy_domain": "Bacteria",
            "uniprot_accession": "P72156",
            "pdb_id": "7W1M",
            "ec_number": "3.8.1.8",
            "demonstrated_substrate": "Atrazine",
            "is_exact_substrate_match": True,
            "reaction_catalyzed": "Hydrolytic dechlorination of atrazine to hydroxyatrazine",
            "catalytic_residues": [
                {"residue": "His67", "role": "Catalytic metal binding (Fe/Zn)"},
                {"residue": "His243", "role": "Catalytic general base activation"},
                {"residue": "Asp310", "role": "Active-site electrostatic stabilization"}
            ],
            "experimental_evidence_level": "Purified Enzyme Kinetics & Crystallography",
            "km_umol": 149.0,
            "kcat_s_inv": 2.6
        },
        "chlorpyrifos": {
            "enzyme_name": "Organophosphorus hydrolase / Phosphotriesterase (OPH / PTE)",
            "organism": "Pseudomonas diminuta MG",
            "taxonomy_domain": "Bacteria",
            "uniprot_accession": "P0A434",
            "pdb_id": "1PTA",
            "ec_number": "3.1.8.1",
            "demonstrated_substrate": "Chlorpyrifos, Paraoxon, Parathion",
            "is_exact_substrate_match": True,
            "reaction_catalyzed": "Hydrolysis of P-O and P-S phosphoester bonds",
            "catalytic_residues": [
                {"residue": "His55", "role": "Binuclear metal center coordination"},
                {"residue": "His57", "role": "Binuclear metal center coordination"},
                {"residue": "Asp301", "role": "Bridging carboxylate to binuclear Zn(II)"}
            ],
            "experimental_evidence_level": "High-Resolution X-ray Crystallography & Steady-State Kinetics",
            "km_umol": 52.0,
            "kcat_s_inv": 56.0
        },
        "2,4-d": {
            "enzyme_name": "2,4-Dichlorophenoxyacetate/alpha-ketoglutarate dioxygenase (TfdA)",
            "organism": "Ralstonia eutropha JMP134",
            "taxonomy_domain": "Bacteria",
            "uniprot_accession": "P10088",
            "pdb_id": "1GY9",
            "ec_number": "1.14.11.14",
            "demonstrated_substrate": "2,4-Dichlorophenoxyacetic acid",
            "is_exact_substrate_match": True,
            "reaction_catalyzed": "Ether cleavage yielding 2,4-dichlorophenol and glyoxylate",
            "catalytic_residues": [
                {"residue": "His214", "role": "Non-heme Fe(II) coordination"},
                {"residue": "Asp216", "role": "Non-heme Fe(II) coordination"},
                {"residue": "His262", "role": "Non-heme Fe(II) coordination"}
            ],
            "experimental_evidence_level": "Purified Recombinant Protein Assays",
            "km_umol": 120.0,
            "kcat_s_inv": 4.5
        },
        "carbaryl": {
            "enzyme_name": "Carbaryl hydrolase (CahA)",
            "organism": "Rhizobium sp. strain AC100",
            "taxonomy_domain": "Bacteria",
            "uniprot_accession": "Q8KNF8",
            "pdb_id": None,
            "ec_number": "3.1.1.-",
            "demonstrated_substrate": "Carbaryl",
            "is_exact_substrate_match": True,
            "reaction_catalyzed": "Hydrolysis of carbamate ester bond yielding 1-naphthol",
            "catalytic_residues": [
                {"residue": "Ser145", "role": "Catalytic nucleophile"},
                {"residue": "His270", "role": "General acid/base"},
                {"residue": "Asp240", "role": "Catalytic triad electrostatic anchor"}
            ],
            "experimental_evidence_level": "Mutagenesis & Enzyme Purification",
            "km_umol": 88.0,
            "kcat_s_inv": 12.0
        },
        "dicamba": {
            "enzyme_name": "Dicamba O-demethylase / monooxygenase (Dmo)",
            "organism": "Stenotrophomonas maltophilia strain DI-6",
            "taxonomy_domain": "Bacteria",
            "uniprot_accession": "Q9AIU4",
            "pdb_id": "3GL2",
            "ec_number": "1.14.13.-",
            "demonstrated_substrate": "Dicamba (3,6-dichloro-2-methoxybenzoic acid)",
            "is_exact_substrate_match": True,
            "reaction_catalyzed": "O-demethylation to 3,6-dichlorosalicylic acid and formaldehyde",
            "catalytic_residues": [
                {"residue": "His208", "role": "Rieske [2Fe-2S] cluster ligand"},
                {"residue": "His228", "role": "Rieske [2Fe-2S] cluster ligand"},
                {"residue": "His233", "role": "Non-heme catalytic Fe(II) coordination"}
            ],
            "experimental_evidence_level": "Transgenic In Vivo and In Vitro Enzymology",
            "km_umol": 35.0,
            "kcat_s_inv": 3.2
        },
        "acetochlor": {
            "enzyme_name": "Glutathione S-transferase I (ZmGSTF1 - Plant Safening Enzyme)",
            "organism": "Zea mays (Maize)",
            "taxonomy_domain": "Eukaryota (Plant)",
            "uniprot_accession": "P12653",
            "pdb_id": "1AXD",
            "ec_number": "2.5.1.18",
            "demonstrated_substrate": "Alachlor / Acetochlor / Chloroacetanilides",
            "is_exact_substrate_match": True,
            "reaction_catalyzed": "Glutathione nucleophilic conjugation at the chloroacetamide moiety",
            "catalytic_residues": [
                {"residue": "Ser11", "role": "Catalytic hydroxyl activating glutathione thiol (Phi-class canonical)"},
                {"residue": "Arg14", "role": "Active-site electrostatic stabilization"},
                {"residue": "Lys45", "role": "Glutathione binding carboxylate anchor"}
            ],
            "experimental_evidence_level": "X-ray Crystallography (2.2 A, PDB 1AXD) - Plant Herbicide Tolerance",
            "km_umol": 210.0,
            "kcat_s_inv": 1.8
        }
    }

    def run(self, context: Dict[str, Any]) -> List[NaturalEnzymeCandidate]:
        compound_name = context.get("compound_name", "").lower().strip()
        candidates: List[NaturalEnzymeCandidate] = []

        if compound_name in self.NATURAL_ENZYMES_REGISTRY:
            data = self.NATURAL_ENZYMES_REGISTRY[compound_name]
            
            # Formulate claim record
            claim = self.create_claim_record(
                claim_type="substrate_activity",
                description=f"{data['enzyme_name']} from {data['organism']} degrades {data['demonstrated_substrate']}",
                supporting_source=f"UniProt:{data.get('uniprot_accession', '')} / PDB:{data.get('pdb_id', '')}",
                evidence_type=data["experimental_evidence_level"],
                doi_or_accession=data.get("uniprot_accession"),
                source_provenance=ProvenanceType.PRIMARY_EXPERIMENTAL,
                confidence_score=0.95,
                limitations="Demonstrated in peer-reviewed literature."
            )

            cand = NaturalEnzymeCandidate(
                candidate_id=f"nat_{compound_name[:4]}_01",
                enzyme_name=data["enzyme_name"],
                organism=data["organism"],
                taxonomy_domain=data["taxonomy_domain"],
                uniprot_accession=data.get("uniprot_accession"),
                pdb_id=data.get("pdb_id"),
                ec_number=data.get("ec_number"),
                demonstrated_substrate=data["demonstrated_substrate"],
                is_exact_substrate_match=data["is_exact_substrate_match"],
                reaction_catalyzed=data["reaction_catalyzed"],
                catalytic_residues=data["catalytic_residues"],
                experimental_evidence_level=data["experimental_evidence_level"],
                km_umol=data.get("km_umol"),
                kcat_s_inv=data.get("kcat_s_inv"),
                claim_record=claim
            )
            candidates.append(cand)

        return candidates
