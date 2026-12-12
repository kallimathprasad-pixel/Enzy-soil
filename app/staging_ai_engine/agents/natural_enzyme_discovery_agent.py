"""
EnzySoil AI — Natural Enzyme Discovery Agent
=============================================
Discovers wild-type enzymes with experimentally demonstrated or high-homology
activity, enforcing strict substrate matching and biochemical accuracy.
"""
from typing import Dict, Any, List, Optional
from app.staging_ai_engine.base_agent import StagingBaseAgent
from app.staging_ai_engine.schemas.evidence import (
    NaturalEnzymeCandidate, ProvenanceType, EvidenceStatus, LiteratureEvidenceRecord
)


_SUBSTRATE_SYNONYMS: Dict[str, tuple[str, ...]] = {
    "atrazine": ("atrazine", "2-chloro-4-ethylamino-6-isopropylamino-s-triazine"),
    "chlorpyrifos": ("chlorpyrifos", "dursban", "lorsban"),
    "2,4-d": ("2,4-d", "2,4-dichlorophenoxyacetic acid"),
    "carbaryl": ("carbaryl", "1-naphthyl methylcarbamate", "sevin"),
    "dicamba": ("dicamba", "3,6-dichloro-2-methoxybenzoic acid"),
    "acetochlor": ("acetochlor", "2-chloro-n-(ethoxymethyl)-n-(2-ethyl-6-methylphenyl)acetamide"),
}


class NaturalEnzymeDiscoveryAgent(StagingBaseAgent):
    def __init__(self, provider=None):
        super().__init__(
            name="natural_enzyme_discovery_agent",
            role="Natural Biocatalysis & Homology Specialist",
            provider=provider,
        )

    # Curated peer-reviewed benchmark enzyme registry (multi-entry per compound supported)
    NATURAL_ENZYMES_REGISTRY: Dict[str, List[Dict[str, Any]]] = {
        "atrazine": [
            {
                "enzyme_name": "Atrazine chlorohydrolase (AtzA)",
                "organism": "Pseudomonas sp. strain ADP",
                "taxonomy_domain": "Bacteria",
                "is_bacterial_soil_degrader": True,
                "uniprot_accession": "P72156",
                "pdb_id": "4V1X",
                "ec_number": "3.8.1.8",
                "demonstrated_substrate": "Atrazine",
                "canonical_substrates": ["atrazine"],
                "is_exact_substrate_match": True,
                "reaction_catalyzed": "Hydrolytic dechlorination of atrazine to hydroxyatrazine",
                "degradation_scope": "Initial hydrolytic dechlorination step only (complete s-triazine ring mineralisation requires downstream AtzB/AtzC/AtzDEF).",
                "catalytic_residues": [
                    {"residue": "His66", "role": "Catalytic metal binding (Fe/Zn)"},
                    {"residue": "His68", "role": "Catalytic metal binding (Fe/Zn)"},
                    {"residue": "His276", "role": "Catalytic metal coordination"},
                    {"residue": "Asp327", "role": "Active-site metal binding & general acid/base"},
                ],
                "experimental_evidence_level": "Purified Enzyme Kinetics & Crystallography (PDB 4V1X, PMID 8759853, 25760618)",
                "doi": "10.1128/jb.178.17.5015-5020.1996",
                "publication_title": "Characterization of atrazine chlorohydrolase (AtzA) from Pseudomonas sp. strain ADP",
                "provenance": ProvenanceType.PRIMARY_EXPERIMENTAL,
                "status": EvidenceStatus.EVIDENCE_SUPPORTED,
                "confidence_score": 0.90,
                "limitations": "AtzA catalyzes only the initial dechlorination step to hydroxyatrazine; complete ring mineralisation requires AtzB-AtzF.",
                "km_umol": None,
                "kcat_s_inv": None,
            }
        ],
        "chlorpyrifos": [
            {
                "enzyme_name": "Organophosphorus hydrolase / Phosphotriesterase (OPH / PTE)",
                "organism": "Brevundimonas diminuta",
                "taxonomy_domain": "Bacteria",
                "is_bacterial_soil_degrader": True,
                "uniprot_accession": "P0A434",
                "pdb_id": "1HZY",
                "ec_number": "3.1.8.1",
                "demonstrated_substrate": "Paraoxon, Parathion, Chlorpyrifos (organophosphate substrates)",
                "canonical_substrates": ["chlorpyrifos", "paraoxon", "parathion"],
                "is_exact_substrate_match": True,
                "reaction_catalyzed": "Hydrolysis of P-O / P-S phosphotriester bonds",
                "degradation_scope": "Initial phosphotriester hydrolysis step only yielding diethyl phosphorothioate and TCPy; complete mineralisation is not demonstrated by OPH alone.",
                "catalytic_residues": [
                    {"residue": "His55", "role": "Binuclear metal center coordination"},
                    {"residue": "His57", "role": "Binuclear metal center coordination"},
                    {"residue": "Lys169", "role": "Carbamylated lysine bridging Zn1/Zn2"},
                    {"residue": "Asp301", "role": "Bridging carboxylate to binuclear Zn(II)"},
                ],
                "experimental_evidence_level": "High-Resolution X-ray Crystallography & Steady-State Kinetics (PDB 1HZY, PMID 2834339)",
                "doi": "10.1021/bi00433a022",
                "publication_title": "Crystal structure and catalytic mechanism of bacterial phosphotriesterase (PDB 1HZY)",
                "provenance": ProvenanceType.PRIMARY_EXPERIMENTAL,
                "status": EvidenceStatus.EVIDENCE_SUPPORTED,
                "confidence_score": 0.88,
                "limitations": "Hydrolyzes P-O ester bond releasing TCPy; subsequent TCPy ring cleavage requires additional bacterial enzymes.",
                "km_umol": None,
                "kcat_s_inv": None,
            }
        ],
        "2,4-d": [
            {
                "enzyme_name": "2,4-Dichlorophenoxyacetate/alpha-ketoglutarate dioxygenase (TfdA)",
                "organism": "Cupriavidus pinatubonensis (strain JMP134)",
                "taxonomy_domain": "Bacteria",
                "is_bacterial_soil_degrader": True,
                "uniprot_accession": "P10088",
                "pdb_id": None,
                "ec_number": "1.14.11.-",
                "demonstrated_substrate": "2,4-Dichlorophenoxyacetic acid",
                "canonical_substrates": ["2,4-d", "2,4-dichlorophenoxyacetic acid"],
                "is_exact_substrate_match": True,
                "reaction_catalyzed": "Ether cleavage yielding 2,4-dichlorophenol and glyoxylate",
                "degradation_scope": "Initial oxidative ether cleavage step only yielding 2,4-dichlorophenol and glyoxylate; complete mineralisation requires the downstream tfdBCDEF pathway.",
                "catalytic_residues": [
                    {"residue": "His114", "role": "Non-heme Fe(II) coordination"},
                    {"residue": "Asp116", "role": "Non-heme Fe(II) coordination"},
                    {"residue": "His263", "role": "Non-heme Fe(II) coordination"},
                ],
                "experimental_evidence_level": "Purified Recombinant Protein Assays (UniProt P10088, PMID 3036764; no experimental PDB)",
                "doi": "10.1128/jb.171.6.3401-3406.1989",
                "publication_title": "2,4-Dichlorophenoxyacetate/alpha-ketoglutarate dioxygenase TfdA from strain JMP134",
                "provenance": ProvenanceType.PRIMARY_EXPERIMENTAL,
                "status": EvidenceStatus.EVIDENCE_SUPPORTED,
                "confidence_score": 0.86,
                "limitations": "Catalyzes only the initial ether cleavage; no experimental crystal structure available for JMP134 TfdA.",
                "km_umol": None,
                "kcat_s_inv": None,
            }
        ],
        "carbaryl": [
            {
                "enzyme_name": "Carbaryl hydrolase (CehA)",
                "organism": "Rhizobium sp. strain AC100",
                "taxonomy_domain": "Bacteria",
                "is_bacterial_soil_degrader": True,
                "uniprot_accession": "Q8RR61",
                "pdb_id": None,
                "ec_number": "3.1.1.-",
                "demonstrated_substrate": "Carbaryl",
                "canonical_substrates": ["carbaryl"],
                "is_exact_substrate_match": True,
                "reaction_catalyzed": "Hydrolysis of carbamate ester bond yielding 1-naphthol",
                "degradation_scope": "Initial carbamate ester hydrolysis to 1-naphthol only; complete mineralisation is not demonstrated by CehA alone.",
                "catalytic_residues": [],
                "experimental_evidence_level": "GenBank / UniProt Q8RR61 Enzyme Characterization (catalytic residues unannotated)",
                "doi": "10.1128/AEM.68.8.4017-4024.2002",
                "publication_title": "Cloning and characterization of carbaryl hydrolase gene cehA from Rhizobium sp. strain AC100",
                "provenance": ProvenanceType.PRIMARY_EXPERIMENTAL,
                "status": EvidenceStatus.EVIDENCE_SUPPORTED,
                "confidence_score": 0.82,
                "limitations": "Catalyzes initial hydrolysis to 1-naphthol only; catalytic active-site residues are not yet experimentally annotated in UniProt Q8RR61.",
                "km_umol": None,
                "kcat_s_inv": None,
            }
        ],
        "dicamba": [
            {
                "enzyme_name": "Dicamba O-demethylase / monooxygenase (Dmo / DdmC)",
                "organism": "Stenotrophomonas maltophilia strain DI-6",
                "taxonomy_domain": "Bacteria",
                "is_bacterial_soil_degrader": True,
                "uniprot_accession": "Q5S3I3",
                "pdb_id": "3GL2",
                "ec_number": "1.14.15.-",
                "demonstrated_substrate": "Dicamba (3,6-dichloro-2-methoxybenzoic acid)",
                "canonical_substrates": ["dicamba", "3,6-dichloro-2-methoxybenzoic acid"],
                "is_exact_substrate_match": True,
                "reaction_catalyzed": "O-demethylation to 3,6-dichlorosalicylic acid and formaldehyde",
                "degradation_scope": "Initial Rieske O-demethylation step to 3,6-DCSA only; complete aromatic ring mineralisation requires downstream enzymes.",
                "catalytic_residues": [
                    {"residue": "Cys48, His50, Cys67, His70", "role": "Rieske [2Fe-2S] cluster ligands"},
                    {"residue": "His159, His164, Asp293", "role": "Non-heme catalytic Fe(II) 2-His-1-carboxylate coordination"},
                ],
                "experimental_evidence_level": "In Vitro Enzymology & Crystal Structure (PDB 3GL2, UniProt Q5S3I3, PMID 15855162)",
                "doi": "10.1073/pnas.0906247106",
                "publication_title": "Crystal structure and catalytic mechanism of dicamba monooxygenase DdmC (PDB 3GL2)",
                "provenance": ProvenanceType.PRIMARY_EXPERIMENTAL,
                "status": EvidenceStatus.EVIDENCE_SUPPORTED,
                "confidence_score": 0.90,
                "limitations": "Catalyzes initial O-demethylation to 3,6-DCSA only; complete mineralisation is not demonstrated by DdmC alone.",
                "km_umol": None,
                "kcat_s_inv": None,
            }
        ],
        "acetochlor": [
            {
                "enzyme_name": "Glutathione S-transferase I (ZmGSTF1 - Plant Safening Enzyme)",
                "organism": "Zea mays (Maize)",
                "taxonomy_domain": "Eukaryota (Plant)",
                "is_bacterial_soil_degrader": False,
                "uniprot_accession": "P12653",
                "pdb_id": "1AXD",
                "ec_number": "2.5.1.18",
                "demonstrated_substrate": "Alachlor / lactoylglutathione-complexed crop tolerance GST (not bacterial soil degradation)",
                "canonical_substrates": ["alachlor"],
                "is_exact_substrate_match": False,
                "reaction_catalyzed": "Plant glutathione conjugation; note bacterial soil acetochlor catabolism proceeds via CndABC (UniProt X5CY81)",
                "degradation_scope": "Plant herbicide safening GST conjugation only; NOT bacterial soil catabolism or mineralisation.",
                "catalytic_residues": [
                    {"residue": "Ser11", "role": "Catalytic hydroxyl activating glutathione thiol (Phi-class canonical, precursor Ser12)"},
                    {"residue": "His40", "role": "GSH binding site"},
                    {"residue": "Gln53", "role": "Glutathione binding backbone anchor"},
                ],
                "experimental_evidence_level": "X-ray Crystallography (PDB 1AXD) — Plant Herbicide Tolerance (non-bacterial; non-exact Acetochlor match)",
                "doi": "10.1006/jmbi.1997.1052",
                "publication_title": "Crystal structure of maize glutathione S-transferase I complexed with lactoylglutathione (PDB 1AXD)",
                "provenance": ProvenanceType.DATABASE_CURATED,
                "status": EvidenceStatus.UNVERIFIED,
                "confidence_score": 0.35,
                "limitations": (
                    "Plant crop-tolerance safener enzyme (Eukaryota: Zea mays); NOT a bacterial soil-degrading enzyme "
                    "and NOT direct experimental proof of Acetochlor degradation or complete mineralisation."
                ),
                "km_umol": None,
                "kcat_s_inv": None,
            },
            {
                "enzyme_name": "Chloroacetanilide N-dealkylase oxygenase (CndABC)",
                "organism": "Rhizorhabdus wittichii strain DC-6",
                "taxonomy_domain": "Bacteria",
                "is_bacterial_soil_degrader": True,
                "uniprot_accession": "X5CY81",
                "pdb_id": None,
                "ec_number": "1.14.15.-",
                "demonstrated_substrate": "Acetochlor",
                "canonical_substrates": ["acetochlor", "alachlor", "butachlor"],
                "is_exact_substrate_match": True,
                "reaction_catalyzed": "Initial Rieske non-heme iron N-dealkylation of acetochlor",
                "degradation_scope": "Initial N-dealkylation step only — downstream amidase/degradation pathway required; complete mineralisation not demonstrated by CndABC alone.",
                "catalytic_residues": [],
                "experimental_evidence_level": "Bacterial enzyme purification & heterologous assay (UniProt X5CY81, PMID 24928877; no experimental PDB)",
                "doi": "10.1128/AEM.01219-14",
                "publication_title": "Characterization of chloroacetanilide N-dealkylase CndABC from Rhizorhabdus wittichii DC-6",
                "provenance": ProvenanceType.PRIMARY_EXPERIMENTAL,
                "status": EvidenceStatus.EVIDENCE_SUPPORTED,
                "confidence_score": 0.85,
                "limitations": "Catalyzes initial N-dealkylation step only; crystallographic structure and kinetic constants (Km/kcat) are unrecorded in local registry.",
                "km_umol": None,
                "kcat_s_inv": None,
            },
        ],
    }

    @staticmethod
    def _matches_target_substrate(target_name: str, entry: Dict[str, Any]) -> bool:
        target = (target_name or "").strip().lower()
        if not target or not entry.get("is_exact_substrate_match", False):
            return False
        canon = {s.lower() for s in entry.get("canonical_substrates", [])}
        if target in canon:
            return True
        for group_key, synonyms in _SUBSTRATE_SYNONYMS.items():
            if target in synonyms and group_key in canon:
                return True
        demo = str(entry.get("demonstrated_substrate", "")).strip().lower()
        return target == demo

    @staticmethod
    def _build_citation(entry: Dict[str, Any]) -> List[LiteratureEvidenceRecord]:
        doi = (entry.get("doi") or "").strip()
        if not doi:
            return []
        return [
            LiteratureEvidenceRecord(
                doi=doi,
                title=entry.get("publication_title") or f"Biochemical characterization of {entry['enzyme_name']}",
                relevance_score=0.9 if entry.get("is_exact_substrate_match") else 0.4,
                is_primary_source=entry.get("provenance") == ProvenanceType.PRIMARY_EXPERIMENTAL,
                verified_online=False,
                citation_validity_note="Curated registry reference; live Crossref/PubMed confirmation separate.",
            )
        ]

    def _build_homology_candidate(self, idx: int, compound_name: str, raw: Dict[str, Any]) -> NaturalEnzymeCandidate:
        name = str(raw.get("enzyme_name") or raw.get("name") or f"Homology Candidate {idx + 1}")
        org = str(raw.get("organism") or "Unknown organism")
        tax = str(raw.get("taxonomy_domain") or "Bacteria")
        acc = raw.get("uniprot_accession") or raw.get("accession")
        demo_sub = str(raw.get("demonstrated_substrate") or "Related structural analogue (unverified for target)")
        try:
            sim = float(raw.get("similarity_score", 0.4))
        except (TypeError, ValueError):
            sim = 0.4
        capped_conf = max(0.0, min(0.55, sim))

        claim = self.create_claim_record(
            claim_type="substrate_activity",
            description=f"Sequence-homology candidate {name} from {org} for {compound_name or 'target'}",
            supporting_source=str(acc or raw.get("source") or "Sequence Homology Alignment"),
            evidence_type="Sequence Homology Prediction (In Silico)",
            doi_or_accession=acc,
            source_provenance=ProvenanceType.COMPUTATIONAL_PREDICTION,
            status=EvidenceStatus.COMPUTATIONALLY_EVALUATED,
            confidence_score=capped_conf,
            limitations=(
                "Computational homology match only; enzymatic activity against target pesticide "
                "and complete degradation are NOT experimentally validated."
            ),
        )
        return NaturalEnzymeCandidate(
            candidate_id=f"hom_{(compound_name or 'unk')[:4]}_{idx + 1:02d}",
            enzyme_name=name,
            organism=org,
            taxonomy_domain=tax,
            uniprot_accession=acc,
            pdb_id=raw.get("pdb_id"),
            ec_number=raw.get("ec_number"),
            demonstrated_substrate=demo_sub,
            is_exact_substrate_match=False,
            reaction_catalyzed=str(raw.get("reaction_catalyzed") or "Hypothesized homologous transformation (unverified)"),
            degradation_scope="Hypothesized initial transformation only (homology prediction; experimental assay required).",
            catalytic_residues=[],
            experimental_evidence_level="Sequence Homology Prediction (Not Experimentally Validated)",
            status=EvidenceStatus.COMPUTATIONALLY_EVALUATED,
            km_umol=None,
            kcat_s_inv=None,
            literature_citations=[],
            claim_record=claim,
        )

    def run(self, context: Optional[Dict[str, Any]]) -> List[NaturalEnzymeCandidate]:
        ctx = context if isinstance(context, dict) else {}
        pesticide_obj = ctx.get("pesticide")
        raw_name = ctx.get("compound_name") or getattr(pesticide_obj, "compound_name", "") or ""
        compound_name = str(raw_name).lower().strip()
        target_substrate = str(ctx.get("target_substrate") or compound_name).lower().strip()
        require_bacterial = bool(ctx.get("require_bacterial_soil_degrader", False))

        candidates: List[NaturalEnzymeCandidate] = []
        if compound_name and compound_name in self.NATURAL_ENZYMES_REGISTRY:
            for idx, data in enumerate(self.NATURAL_ENZYMES_REGISTRY[compound_name], start=1):
                if require_bacterial and not data.get("is_bacterial_soil_degrader", False):
                    continue

                exact_match = self._matches_target_substrate(target_substrate, data)
                is_bacterial = bool(data.get("is_bacterial_soil_degrader", False))

                if exact_match and is_bacterial:
                    prov = data.get("provenance", ProvenanceType.PRIMARY_EXPERIMENTAL)
                    status = data.get("status", EvidenceStatus.EVIDENCE_SUPPORTED)
                    conf = float(data.get("confidence_score", 0.85))
                    limitations = data.get("limitations") or data.get("degradation_scope", "")
                elif not exact_match:
                    prov = ProvenanceType.DATABASE_CURATED if not is_bacterial else ProvenanceType.COMPUTATIONAL_PREDICTION
                    status = EvidenceStatus.UNVERIFIED
                    conf = min(float(data.get("confidence_score", 0.4)), 0.45)
                    limitations = (
                        data.get("limitations")
                        or f"Target substrate '{target_substrate}' does not exactly match demonstrated substrate '{data['demonstrated_substrate']}'."
                    )
                else:
                    prov = data.get("provenance", ProvenanceType.DATABASE_CURATED)
                    status = EvidenceStatus.UNVERIFIED
                    conf = 0.45
                    limitations = data.get("limitations", "Non-bacterial enzyme context only.")

                supporting_parts = []
                if data.get("uniprot_accession"):
                    supporting_parts.append(f"UniProt:{data['uniprot_accession']}")
                if data.get("pdb_id"):
                    supporting_parts.append(f"PDB:{data['pdb_id']}")
                supporting_src = " / ".join(supporting_parts) or (data.get("doi") or "Curated Literature")

                claim = self.create_claim_record(
                    claim_type="substrate_activity",
                    description=f"{data['enzyme_name']} from {data['organism']} acts on {data['demonstrated_substrate']}",
                    supporting_source=supporting_src,
                    evidence_type=data["experimental_evidence_level"],
                    doi_or_accession=data.get("uniprot_accession") or data.get("pdb_id"),
                    source_provenance=prov,
                    status=status,
                    confidence_score=conf,
                    limitations=limitations,
                )

                cand = NaturalEnzymeCandidate(
                    candidate_id=f"nat_{compound_name[:4]}_{idx:02d}",
                    enzyme_name=data["enzyme_name"],
                    organism=data["organism"],
                    taxonomy_domain=data["taxonomy_domain"],
                    is_bacterial_soil_degrader=is_bacterial,
                    uniprot_accession=data.get("uniprot_accession"),
                    pdb_id=data.get("pdb_id"),
                    ec_number=data.get("ec_number"),
                    demonstrated_substrate=data["demonstrated_substrate"],
                    is_exact_substrate_match=exact_match,
                    reaction_catalyzed=data["reaction_catalyzed"],
                    degradation_scope=data.get(
                        "degradation_scope",
                        "Initial biotransformation step only (complete mineralisation not established).",
                    ),
                    catalytic_residues=data.get("catalytic_residues", []),
                    experimental_evidence_level=data["experimental_evidence_level"],
                    status=status,
                    km_umol=data.get("km_umol"),
                    kcat_s_inv=data.get("kcat_s_inv"),
                    literature_citations=self._build_citation(data),
                    claim_record=claim,
                )
                candidates.append(cand)

        homology_inputs = ctx.get("homology_candidates")
        if isinstance(homology_inputs, list):
            for idx, hc in enumerate(homology_inputs):
                if isinstance(hc, dict):
                    candidates.append(self._build_homology_candidate(idx, compound_name, hc))

        return candidates
