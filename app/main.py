from __future__ import annotations
import asyncio
import json
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Optional
from fastapi import FastAPI, HTTPException, Query, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, PlainTextResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles

from .config import APP_NAME
from .cloud_guard import (
    CloudServiceUnavailableError,
    LocalComputeBlockedError,
    forward_to_remote_worker,
    get_cloud_posture,
    get_remote_worker_url,
    guard_or_proxy_endpoint,
    is_cloud_worker_runtime,
    reject_local_model_identifier,
)
from .cloud_inference import _default_cloud_model
from .schemas import ResearchRequest, SearchRequest, SequenceFilterRequest, EnzymeDesignRequest
from . import db
from . import science, agent, reasoning, enzyme_designer
from .connectors.ddbj import ddbj
from .pesticide_catalog import CATALOG, COCKTAILS
from .expanded_library import get_all_submitted_pesticides, search_submitted_library, get_library_statistics
from .catalytic_engine import catalytic_engine
from .result_verifier import ResultVerificationLaboratory
from .sve import scientific_verification_engine
from .quality_api import router as quality_router
from .engine_api import router as engine_router
from .intelligence_api import router as intelligence_router
from .eslm.api import router as eslm_router
from .scientific_integrity_engine import MolecularStructureParser
from .universal.universal_pipeline import run_universal_research

BASE_DIR = Path(__file__).resolve().parent

@asynccontextmanager
async def lifespan(app: FastAPI):
    db.init_db()
    db.ensure_discovery_denovo_schema()
    yield

app = FastAPI(
    title=APP_NAME,
    version="3.0.0",
    description="Evidence-aware pesticide soil biodegradation, de novo enzyme design, and multi-cocktail intelligence platform.",
    lifespan=lifespan
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.mount("/static", StaticFiles(directory=BASE_DIR / "static"), name="static")
app.include_router(quality_router)
app.include_router(engine_router)
app.include_router(intelligence_router)
app.include_router(eslm_router)

PATHWAYS_REFERENCE = {
    "enzyme_classes": [
        {
            "class_name": "Phosphotriesterases & Organophosphorus Hydrolases",
            "ec_number": "EC 3.1.8.1 / EC 3.1.8.2",
            "key_enzymes": ["OpdA", "OPH / PTE", "Methyl parathion hydrolase (MPH)", "PtcA"],
            "target_compounds": "Chlorpyrifos, Diazinon, Parathion, Fenitrothion, Malathion",
            "cofactors": "Binuclear catalytic metal center (Zn2+/Zn2+, Co2+/Co2+, Fe2+/Fe2+)",
            "reaction_mechanism": "Nucleophilic water attack on the phosphorus atom with stereoselective P-O or P-S phosphoester cleavage.",
            "representative_organisms": ["Pseudomonas diminuta", "Cupriavidus necator", "Agrobacterium radiobacter", "Sphingobium sp."]
        },
        {
            "class_name": "Triazine & Haloalkane Hydrolases",
            "ec_number": "EC 3.8.1.5 / EC 3.5.99.1",
            "key_enzymes": ["AtzA (Chlorohydrolase)", "AtzB (Hydroxyatrazine hydrolase)", "AtzC", "TrzN"],
            "target_compounds": "Atrazine, Simazine, Terbuthylazine, Cyanazine",
            "cofactors": "Divalent metal center (Fe2+ / Zn2+)",
            "reaction_mechanism": "Hydrolytic dechlorination replacing chlorine at position 2 with a hydroxyl group without requiring oxygen or external reducing equivalents.",
            "representative_organisms": ["Pseudomonas sp. ADP", "Arthrobacter aurescens TC1", "Nocardioides sp."]
        },
        {
            "class_name": "Non-Heme Fe(II) / alpha-Ketoglutarate-Dependent Dioxygenases (TfdA)",
            "ec_number": "EC 1.14.11.-",
            "key_enzymes": ["TfdA (2,4-D dioxygenase)", "TfdB", "TfdC"],
            "target_compounds": "2,4-D, MCPA, 2,4,5-T, Chlorophenoxyalkanoic acids",
            "cofactors": "Non-heme Fe(II), alpha-ketoglutarate, Ascorbate reducing agent, O2",
            "reaction_mechanism": "Oxidative ether cleavage coupled to alpha-ketoglutarate decarboxylation yielding 2,4-dichlorophenol and glyoxylate.",
            "representative_organisms": ["Cupriavidus necator JMP134", "Burkholderia cepacia", "Sphingomonas sp."]
        },
        {
            "class_name": "Rieske Non-Heme Iron Oxygenases (Dicamba O-Demethylase)",
            "ec_number": "EC 1.14.13.- / EC 1.14.14.-",
            "key_enzymes": ["Dicamba O-demethylase (DMO / Dmt)"],
            "target_compounds": "Dicamba, 3,6-dichloro-2-methoxybenzoic acid, halogenated methoxybenzoates",
            "cofactors": "NADH, Molecular Oxygen (O2), Non-Heme Fe(II), Rieske [2Fe-2S] cluster",
            "reaction_mechanism": "Three-component electron transfer (reductase -> ferredoxin -> oxygenase) activating molecular oxygen at a mononuclear Fe(II) center to catalyze methyl ether O-demethylation producing 3,6-DCSA and formaldehyde.",
            "representative_organisms": ["Stenotrophomonas maltophilia strain DI-6 / DI-42", "Sphingomonas sp."]
        },
        {
            "class_name": "Cytochrome P450 Monooxygenases",
            "ec_number": "EC 1.14.14.1",
            "key_enzymes": ["CYP6G1 homologs", "CYP51", "CYP450 hydroxylases"],
            "target_compounds": "Neonicotinoids (Imidacloprid, Thiamethoxam, Acetamiprid), Pyrethroids, Organophosphates",
            "cofactors": "Heme iron (protoporphyrin IX), NADPH-cytochrome P450 reductase",
            "reaction_mechanism": "Insertion of one oxygen atom into C-H or aromatic bonds with water elimination; drives nitroimino reduction and hydroxylation.",
            "representative_organisms": ["Pseudomonas putida", "Bacillus megaterium", "Streptomyces coelicolor"]
        },
        {
            "class_name": "Carboxylesterases & Carbamate Hydrolases",
            "ec_number": "EC 3.1.1.1 / EC 3.5.1",
            "key_enzymes": ["Carboxylesterase (CES)", "Malathion carboxylesterase (MCE)", "CpnA / MheI (Carbendazim hydrolase)", "PytH (Pyrethroid hydrolase)"],
            "target_compounds": "Malathion, Carbendazim, Cypermethrin, Deltamethrin, Carbofuran",
            "cofactors": "Serine catalytic triad (Ser-His-Asp/Glu)",
            "reaction_mechanism": "Nucleophilic acyl transfer forming a covalent acyl-enzyme intermediate, rapidly hydrolyzed by water to produce non-toxic carboxylates and amines.",
            "representative_organisms": ["Rhodococcus erythropolis", "Pseudomonas sp.", "Sphingobium sp. JZ-2", "Aspergillus niger"]
        },
        {
            "class_name": "Fungal Laccases & Peroxidases",
            "ec_number": "EC 1.10.3.2 / EC 1.11.1.7",
            "key_enzymes": ["Laccase (Multi-copper oxidase)", "Manganese peroxidase (MnP)", "Lignin peroxidase (LiP)"],
            "target_compounds": "Recalcitrant polycyclic pesticides, Endosulfan, Lindane, DDT, Chlorophenols",
            "cofactors": "Four copper atoms (T1, T2, T3 binuclear center) or Heme iron + H2O2",
            "reaction_mechanism": "Single-electron oxidation of aromatic substrates coupled with reduction of molecular oxygen to water, often mediated by synthetic or natural redox mediators.",
            "representative_organisms": ["Phanerochaete chrysosporium", "Pleurotus ostreatus", "Trametes versicolor"]
        }
    ],
    "pathways": [
        {
            "pesticide": "Atrazine",
            "category": "s-Triazine herbicide",
            "steps": [
                {"step": 1, "reaction": "Hydrolytic dechlorination", "enzyme": "AtzA / TrzN", "substrate": "Atrazine", "product": "Hydroxyatrazine + Cl-"},
                {"step": 2, "reaction": "Hydrolytic deethylation", "enzyme": "AtzB", "substrate": "Hydroxyatrazine", "product": "N-Isopropylammelide + Ethylamine"},
                {"step": 3, "reaction": "Hydrolytic deisopropylation", "enzyme": "AtzC", "substrate": "N-Isopropylammelide", "product": "Cyanuric acid + Isopropylamine"},
                {"step": 4, "reaction": "Triazine ring cleavage", "enzyme": "AtzD / TrzD", "substrate": "Cyanuric acid", "product": "Biuret -> Allophanate -> CO2 + NH3 (Full Mineralization)"}
            ]
        },
        {
            "pesticide": "Chlorpyrifos",
            "category": "Organophosphorus insecticide",
            "steps": [
                {"step": 1, "reaction": "Phosphoester hydrolysis", "enzyme": "OpdA / OPH / PTE", "substrate": "Chlorpyrifos", "product": "3,5,6-Trichloro-2-pyridinol (TCP) + Diethyl phosphorothioate (DETP)"},
                {"step": 2, "reaction": "Desulfuration / detoxification", "enzyme": "Phosphatase", "substrate": "DETP", "product": "Diethyl phosphate (DEP) + SO4(2-)"},
                {"step": 3, "reaction": "Pyridine ring hydroxylation & oxidative cleavage", "enzyme": "TCP monooxygenase & ring-cleaving dioxygenases", "substrate": "TCP (antibacterial metabolite)", "product": "Chloromaleic acid -> Succinate -> CO2 (Mineralization)"}
            ]
        },
        {
            "pesticide": "2,4-D",
            "category": "Chlorophenoxy herbicide",
            "steps": [
                {"step": 1, "reaction": "Oxidative ether cleavage", "enzyme": "TfdA (Fe2+ / alpha-ketoglutarate-dependent)", "substrate": "2,4-D", "product": "2,4-Dichlorophenol (2,4-DCP) + Glyoxylate"},
                {"step": 2, "reaction": "Aromatic ring hydroxylation", "enzyme": "TfdB (2,4-DCP hydroxylase)", "substrate": "2,4-DCP", "product": "3,5-Dichlorocatechol"},
                {"step": 3, "reaction": "Ortho-cleavage of aromatic catechol", "enzyme": "TfdC (Chlorocatechol 1,2-dioxygenase)", "substrate": "3,5-Dichlorocatechol", "product": "2,4-Dichloromuconate"},
                {"step": 4, "reaction": "Cycloisomerization & dehalogenation", "enzyme": "TfdD, TfdE, TfdF", "substrate": "2,4-Dichloromuconate", "product": "Succinate & Acetate -> Krebs Cycle"}
            ]
        },
        {
            "pesticide": "Glyphosate",
            "category": "Organophosphonate broad-spectrum herbicide",
            "steps": [
                {"step": 1, "pathway_branch": "Branch A (Oxidoreductase pathway)", "reaction": "C-N bond oxidative cleavage", "enzyme": "Glyphosate oxidoreductase (GOX)", "substrate": "Glyphosate", "product": "Aminomethylphosphonic acid (AMPA) + Glyoxylate"},
                {"step": 2, "pathway_branch": "Branch B (C-P Lyase pathway)", "reaction": "C-P bond cleavage", "enzyme": "C-P Lyase complex (PhnC-PhnM)", "substrate": "Glyphosate", "product": "Sarcosine + Inorganic Phosphate (Pi)"},
                {"step": 3, "reaction": "Downstream mineralization", "enzyme": "Sarcosine oxidase / Phosphatases", "substrate": "Sarcosine / AMPA", "product": "Glycine, Formaldehyde, Pi -> Biomass & CO2"}
            ]
        },
        {
            "pesticide": "Dicamba",
            "category": "Benzoic acid herbicide",
            "steps": [
                {"step": 1, "reaction": "Oxidative O-demethylation", "enzyme": "Dicamba O-demethylase (DMO, EC 1.14.13.-, Rieske oxygenase system)", "substrate": "Dicamba", "product": "3,6-Dichlorosalicylic acid (3,6-DCSA) + Formaldehyde"},
                {"step": 2, "reaction": "Oxidative decarboxylation & hydroxylation", "enzyme": "Salicylate 1-hydroxylase (EC 1.14.13.1)", "substrate": "3,6-Dichlorosalicylic acid (3,6-DCSA)", "product": "3,6-Dichlorocatechol + CO2"},
                {"step": 3, "reaction": "Aromatic intradiol (ortho) ring fission", "enzyme": "Chlorocatechol 1,2-dioxygenase (EC 1.13.11.-)", "substrate": "3,6-Dichlorocatechol", "product": "2,5-Dichloromuconate"},
                {"step": 4, "reaction": "Cycloisomerization & mineralization", "enzyme": "Chloromuconate cycloisomerase / Beta-ketoadipate enzymes", "substrate": "2,5-Dichloromuconate", "product": "Succinate + Acetate + CO2 + 2 Cl-"}
            ]
        },
        {
            "pesticide": "Dichlorvos",
            "category": "Organophosphate insecticide (Acyclic Vinyl Phosphate)",
            "steps": [
                {"step": 1, "reaction": "Vinyl phosphoester hydrolysis", "enzyme": "Organophosphorus hydrolase / esterase (EC 3.1.8.1 / EC 3.1.1.2)", "substrate": "Dichlorvos", "product": "Dimethyl phosphate (DMP) + 2,2-Dichloroacetaldehyde"},
                {"step": 2, "reaction": "Aldehyde oxidation", "enzyme": "Aldehyde dehydrogenase (EC 1.2.1.3)", "substrate": "2,2-Dichloroacetaldehyde", "product": "Dichloroacetic acid"},
                {"step": 3, "reaction": "Haloalkanoate dehalogenation", "enzyme": "Haloalkanoate dehalogenase (EC 3.8.1.3)", "substrate": "Dichloroacetic acid", "product": "Glyoxylic acid + 2 Cl-"},
                {"step": 4, "reaction": "Central assimilation & mineralization", "enzyme": "Glyoxylate transaminase / Phosphatases", "substrate": "Glyoxylic acid & DMP", "product": "Glycine, Formate, CO2, and Inorganic Phosphate (Pi)"}
            ]
        },
        {
            "pesticide": "Fluopyram",
            "category": "Benzamide SDHI fungicide (Aerobic Soil — Regulatory Metabolism)",
            "steps": [
                {"step": 1, "reaction": "Oxidative hydroxylation", "enzyme": "uncharacterized microbial oxidoreductase [proposed]", "substrate": "Fluopyram", "product": "Fluopyram-7-hydroxy (M08) [detected — FAO/JMPR & EFSA]", "confidence": "high", "ec_number": None},
                {"step": 2, "reaction": "Amide / ethylene-bridge cleavage", "enzyme": "uncharacterized microbial enzyme [proposed]", "substrate": "Fluopyram", "product": "Fluopyram-benzamide (BZM) [detected — FAO/JMPR & EFSA]", "confidence": "high", "ec_number": None},
                {"step": 3, "reaction": "Oxidative cleavage to pyridyl-carboxylic acid", "enzyme": "uncharacterized microbial enzyme [proposed]", "substrate": "Fluopyram", "product": "3-chloro-5-(trifluoromethyl)pyridine-2-carboxylic acid (PCA) [detected]", "confidence": "high", "ec_number": None},
                {"step": 4, "reaction": "Methylsulfinyl substitution", "enzyme": "uncharacterized microbial enzyme [proposed]", "substrate": "3-chloro-5-(trifluoromethyl)pyridine-2-carboxylic acid (PCA)", "product": "3-(methylsulfinyl)-5-(trifluoromethyl)pyridine-2-carboxylic acid [detected <=1% AR]", "confidence": "medium", "ec_number": None}
            ]
        },
        {
            "pesticide": "Lindane",
            "category": "Organochlorine hexachlorocyclohexane (Sphingobium indicum UT26)",
            "steps": [
                {"step": 1, "reaction": "Two-step E2 dehydrochlorination", "enzyme": "LinA (Gamma-HCH dehydrochlorinase, UniProt P51697, PDB 3A76)", "substrate": "Gamma-HCH (Lindane)", "product": "1,3,4,6-Tetrachloro-1,4-cyclohexadiene + 2 Cl-"},
                {"step": 2, "reaction": "Two-step hydrolytic dehalogenation", "enzyme": "LinB (Haloalkane dehalogenase, UniProt D4Z2G1, PDB 1CV2)", "substrate": "1,3,4,6-Tetrachloro-1,4-cyclohexadiene", "product": "2,5-Dichloro-2,5-cyclohexadiene-1,4-diol + 2 Cl-"},
                {"step": 3, "reaction": "Dehydrogenation & reductive dechlorination", "enzyme": "LinC / LinD", "substrate": "2,5-Dichloro-2,5-cyclohexadiene-1,4-diol", "product": "Chlorohydroquinone -> Hydroquinone"},
                {"step": 4, "reaction": "Hydroquinone ring cleavage (LinE / LinF)", "enzyme": "LinE (Chlorohydroquinone dioxygenase) / LinF", "substrate": "Hydroquinone", "product": "Maleylacetate -> Beta-ketoadipate -> Succinyl-CoA + Acetyl-CoA"}
            ]
        },
        {
            "pesticide": "Carbaryl",
            "category": "N-methylcarbamate insecticide",
            "steps": [
                {"step": 1, "reaction": "Carbamate ester hydrolysis", "enzyme": "Carbaryl hydrolase (CehA, UniProt Q8RR61, EC 3.1.1.-)", "substrate": "Carbaryl", "product": "1-Naphthol + Methylamine + CO2"},
                {"step": 2, "reaction": "1-Naphthol hydroxylation", "enzyme": "1-Naphthol 2-hydroxylase (EC 1.14.13.-)", "substrate": "1-Naphthol", "product": "1,2-Dihydroxynaphthalene"},
                {"step": 3, "reaction": "Salicylate / gentisate catabolism", "enzyme": "Naphthalene/salicylate ring-cleaving dioxygenases (in adapted bacterial strains)", "substrate": "1,2-Dihydroxynaphthalene", "product": "Salicylate -> Pyruvate + Fumarate"}
            ]
        },
        {
            "pesticide": "Acetochlor",
            "category": "Chloroacetanilide herbicide (Bacterial N-dealkylation & EFSA Soil Degradates)",
            "steps": [
                {"step": 1, "reaction": "Oxidative N-dealkylation (Bacterial isolate DC-6)", "enzyme": "CndABC N-alkylformylase system (UniProt X5CY81, PMID 24928877)", "substrate": "Acetochlor", "product": "2-Chloro-N-(2-ethyl-6-methylphenyl)acetamide (CMEPA) + Aldehyde"},
                {"step": 2, "reaction": "Nucleophilic substitution & sulfoxidation (Soil Regulatory Studies)", "enzyme": "uncharacterized microbial enzyme [proposed]", "substrate": "Acetochlor", "product": "Acetochlor ethanesulfonic acid (ESA) & oxanilic acid (OA)"},
                {"step": 3, "reaction": "Downstream soil mineralization assessment", "enzyme": "insufficient evidence [no single-enzyme complete mineralization pathway verified]", "substrate": "Acetochlor ESA / OA", "product": "insufficient evidence (persistent polar groundwater degradates)"}
            ]
        }
    ]
}

@app.get("/", response_class=HTMLResponse)
def home():
    return (BASE_DIR / "static" / "index.html").read_text(encoding="utf-8")

@app.get("/api/health")
def health():
    posture = get_cloud_posture()
    return {
        "status": "ok",
        "app": APP_NAME,
        "version": "3.0.0",
        "execution_mode": posture["execution_mode"],
        "local_compute_disabled": True,
        "cloud_posture": posture,
    }

@app.get("/api/pesticides/presets")
def get_pesticide_presets():
    return science.CURATED_PESTICIDES

@app.get("/api/catalog")
@app.get("/api/pesticides/catalog")
def get_pesticides_catalog(
    search: Optional[str] = Query(None, description="Search by name, CAS, formula, or enzyme"),
    chemical_class: Optional[str] = Query(None, description="Filter by chemical class")
):
    results = {}
    q = (search or "").strip().lower()
    c_filter = (chemical_class or "").strip().lower()

    for key, item in CATALOG.items():
        if c_filter and c_filter != "all" and c_filter not in item.get("chemical_class", "").lower():
            continue
        if q:
            match_name = q in item.get("name", "").lower()
            match_cas = q in item.get("cas", "").lower()
            match_formula = q in item.get("formula", "").lower()
            match_class = q in item.get("chemical_class", "").lower()
            match_bond = q in item.get("target_bonds", "").lower()
            match_syn = any(q in s.lower() for s in item.get("synonyms", []))
            match_enz = any(q in e.lower() for e in item.get("primary_enzymes", []))
            match_org = any(q in o.lower() for o in item.get("known_organisms", []))
            if not (match_name or match_cas or match_formula or match_class or match_bond or match_syn or match_enz or match_org):
                continue
        results[key] = item
    return {"total": len(results), "total_count": len(results), "catalog": results}

@app.get("/api/catalog/classes")
def get_catalog_classes():
    classes = sorted(set(item.get("chemical_class", "Unknown") for item in CATALOG.values()))
    counts = {}
    for item in CATALOG.values():
        cls = item.get("chemical_class", "Unknown")
        counts[cls] = counts.get(cls, 0) + 1
    return {"classes": classes, "counts": counts, "total_pesticides": len(CATALOG)}

@app.get("/api/pesticides/cocktails")
def get_cocktail_presets():
    return COCKTAILS

@app.post("/api/denovo/design")
@app.post("/api/pesticides/design-enzyme")
async def design_enzyme_endpoint(payload: EnzymeDesignRequest):
    remote = await guard_or_proxy_endpoint(
        "POST",
        "/api/denovo/design",
        operation="de_novo_design",
        json_payload=payload.model_dump(),
    )
    if remote is not None:
        return remote

    return enzyme_designer.design_de_novo_enzyme(
        compound_name=payload.compound_name,
        formula=payload.formula or "",
        smiles=payload.smiles or "",
        iupac=payload.iupac or "",
        host=payload.host_organism or "Pseudomonas putida",
        promoter=payload.promoter or "Ptac",
        assembly_method=payload.assembly_method or "BioBrick (EcoRI/PstI)",
        target_ph=payload.target_ph or 7.0,
        target_temp=payload.target_temperature_c or 25.0
    )

def get_all_pathways():
    """Build scientifically conservative transformation profiles across catalog pesticides without generic TCA templates."""
    from .discovery.conservative_pathway import CONSERVATIVE_PATHWAY_REGISTRY, build_conservative_pathway_sync

    curated_map = {p["pesticide"].strip().lower(): p for p in PATHWAYS_REFERENCE.get("pathways", [])}
    all_pathways = list(PATHWAYS_REFERENCE.get("pathways", []))

    for key, p in CATALOG.items():
        name = p.get("name", key.title())
        if name.strip().lower() in curated_map or key.strip().lower() in curated_map:
            continue

        cpw = build_conservative_pathway_sync(name, environment="soil")
        chem_class = p.get("chemical_class", "Agricultural Xenobiotic")
        metabs = p.get("toxic_metabolites", [])
        bonds = p.get("target_bonds", "Unverified target bond")
        if cpw.get("status") == "evidence_supported" and cpw.get("pathway"):
            steps = [
                {
                    "step": s.get("step"),
                    "reaction": s.get("reaction"),
                    "enzyme": f"{s.get('enzyme')} [{s.get('enzyme_status', 'proposed')}]",
                    "substrate": s.get("substrate"),
                    "product": f"{s.get('product')} [{s.get('product_status', 'detected')}]",
                    "confidence": s.get("confidence"),
                    "evidence": s.get("evidence"),
                }
                for s in cpw["pathway"]
            ]
            summary = cpw.get("notes") or p.get("primary_degradation_pathway", f"Evidence-supported soil transformation for {name}.")
        else:
            primary_prod = metabs[0] if metabs else f"insufficient evidence (experimental metabolite profile unavailable for {name})"
            steps = [
                {
                    "step": 1,
                    "reaction": f"Proposed bond susceptibility: {bonds.split(' (')[0]}" if metabs else "insufficient evidence",
                    "enzyme": "uncharacterized microbial enzyme [proposed]" if metabs else "enzyme unknown [insufficient evidence]",
                    "substrate": name,
                    "product": f"{primary_prod} [{'proposed' if metabs else 'insufficient evidence'}]",
                    "confidence": "low",
                    "evidence": "catalog metadata (regulatory/experimental step confirmation pending)",
                }
            ]
            summary = (
                p.get("primary_degradation_pathway")
                or f"Conservative assessment for {name}: complete mineralization and generic ring-cleavage/TCA cycle steps are NOT inferred without primary experimental or regulatory proof."
            )

        all_pathways.append({
            "pesticide": name,
            "category": chem_class,
            "formula": p.get("formula", ""),
            "smiles": p.get("canonical_smiles", ""),
            "steps": steps,
            "complete_mineralization_demonstrated": bool(cpw.get("complete_mineralization_demonstrated", False)),
            "pathway_quality": cpw.get("pathway_quality"),
            "summary": summary,
        })

    return all_pathways

@app.get("/api/pathways/reference")
async def get_pathways_reference():
    remote = await guard_or_proxy_endpoint(
        "GET",
        "/api/pathways/reference",
        operation="catalog_pathway_batch",
    )
    if remote is not None:
        return remote

    return {
        "enzyme_classes": PATHWAYS_REFERENCE.get("enzyme_classes", []),
        "pathways": get_all_pathways()
    }

@app.post("/api/research")
async def research(payload: ResearchRequest):
    remote = await guard_or_proxy_endpoint(
        "POST",
        "/api/research",
        operation="research_pipeline",
        json_payload=payload.model_dump(),
        timeout=180.0,
    )
    if remote is not None:
        return remote

    pesticide_list = payload.get_pesticide_list()
    is_cocktail = len(pesticide_list) > 1 or payload.analysis_mode == "cocktail"
    request_data = payload.model_dump()
    
    soil = science.soil_interpretation(
        payload.ph,
        payload.temperature_c,
        payload.moisture_percent,
        payload.organic_matter_percent,
        payload.soil_type
    )
    warnings = []

    async def safe_call(label, coro, fallback):
        try:
            return await coro
        except Exception as exc:
            warnings.append(f"{label} unavailable: {type(exc).__name__}. Check network/API connection.")
            return fallback

    # Process each pesticide in the list concurrently
    async def process_single(compound_name: str) -> dict:
        c_name = compound_name.strip()
        pubchem, papers, proteins, ddbj_records = await asyncio.gather(
            safe_call(f"PubChem ({c_name})", science.pubchem_lookup(c_name), {}),
            safe_call(f"PubMed ({c_name})", science.pubmed_search(c_name, 5), []),
            safe_call(f"UniProt ({c_name})", science.uniprot_search(c_name, 5), []),
            safe_call(f"DDBJ ({c_name})", ddbj.search_entries(c_name, 3), [])
        )
        papers, paper_qc = science.filter_records(papers, c_name, ("title", "journal"))
        proteins, protein_qc = science.filter_records(proteins, c_name, ("protein", "organism", "accession"))

        import uuid
        from .discovery import (
            DecisionCase,
            analyze_reaction_rate_improvements,
            evaluate_discovery_decision,
            run_natural_enzyme_discovery,
        )
        from .denovo import run_nine_stage_denovo_design

        disc_bundle = await run_natural_enzyme_discovery(c_name, allow_live_network=True, use_curated_registry=True)
        chem_ver = disc_bundle["chemical_verification"]
        audit_obj = disc_bundle["search_audit"]
        cands = disc_bundle["candidates"]
        rej_cands = disc_bundle["rejected_candidates"]
        decision_obj = evaluate_discovery_decision(chem_ver, audit_obj, cands, rej_cands)
        lead_cand = cands[0] if cands else None
        rate_obj = analyze_reaction_rate_improvements(
            chem_ver.resolved_name or c_name,
            lead_cand,
            soil_env={"ph": body.ph, "temperature_c": body.temperature_c, "organic_matter_percent": body.organic_matter_percent, "concentration": body.concentration} if "body" in locals() else None,
        )

        nine_stage_dnv = None
        if decision_obj.decision_case == DecisionCase.CASE_C_NO_NATURAL_FOUND:
            nine_stage_dnv = await run_nine_stage_denovo_design(
                chem_ver.resolved_name or c_name,
                chemical_verification=chem_ver,
                trigger_case="CASE_C_NO_NATURAL_FOUND",
                discovery_summary=decision_obj.banner_message,
            )

        disc_session_id = f"disc_{uuid.uuid4().hex[:12]}"
        try:
            db.save_discovery_session(
                session_id=disc_session_id,
                compound_query=c_name,
                chemical_verification=chem_ver.to_dict(),
                search_audit=audit_obj.to_dict(),
                decision=decision_obj.to_dict(),
                candidates=[c.to_dict() for c in cands],
                rejected_candidates=[r.to_dict() for r in rej_cands],
                rate_improvement=rate_obj.to_dict(),
            )
            if nine_stage_dnv:
                db.save_denovo_workflow_session(f"dnv_{uuid.uuid4().hex[:12]}", nine_stage_dnv, session_id=disc_session_id)
        except Exception as _db_exc:
            logger.debug("Discovery persistence skipped: %s", _db_exc)

        pubchem["discovery_session_id"] = disc_session_id
        pubchem["natural_enzyme_discovery"] = {
            "session_id": disc_session_id,
            "chemical_verification": chem_ver.to_dict(),
            "search_audit": audit_obj.to_dict(),
            "candidates": [c.to_dict() for c in cands],
            "rejected_candidates": [r.to_dict() for r in rej_cands],
            "literature_records": disc_bundle["literature_records"],
            "rhea_reactions": disc_bundle["rhea_reactions"],
            "kegg_records": disc_bundle["kegg_records"],
            "pdb_hits": disc_bundle["pdb_hits"],
        }
        pubchem["discovery_decision"] = decision_obj.to_dict()
        pubchem["rate_improvement_analysis"] = rate_obj.to_dict()
        pubchem["nine_stage_denovo"] = nine_stage_dnv
        from .discovery.conservative_pathway import build_conservative_pathway_sync
        pubchem["conservative_pathway"] = build_conservative_pathway_sync(
            c_name, environment="soil", chemical_verification=chem_ver
        )

        de_novo = pubchem.get("de_novo_design")
        if not de_novo:
            de_novo = enzyme_designer.design_de_novo_enzyme(
                c_name,
                pubchem.get("formula", "") or (chem_ver.molecular_formula or ""),
                pubchem.get("canonical_smiles", "") or (chem_ver.canonical_smiles or ""),
                pubchem.get("iupac_name", "") or (chem_ver.iupac_name or ""),
            )
            de_novo["trigger_case"] = decision_obj.decision_case.value
            de_novo["auto_triggered"] = decision_obj.auto_open_denovo
            pubchem["de_novo_design"] = de_novo

        curated_meta = pubchem.get("curated_meta") or {}

        u_res = None
        try:
            u_res = run_universal_research(c_name, request_data)
        except Exception as exc:
            warnings.append(f"Universal pipeline note for {c_name}: {exc}")

        orch_res = None
        try:
            from .scientific_reasoning_orchestrator import ScientificReasoningOrchestrator
            orch = ScientificReasoningOrchestrator()
            out = orch.run_cycle({"pesticide": c_name, **request_data})
            orch_res = {
                "cycle_id": out.cycle_id,
                "is_approved": out.is_approved,
                "evidence_tier": out.evidence_tier,
                "integrity_score": out.integrity_score,
                "reasoning_traces": [t.__dict__ for t in out.reasoning_traces],
                "executive_summary": out.report.executive_summary,
                "mandatory_disclaimers": out.report.mandatory_disclaimers
            }
        except Exception as exc:
            warnings.append(f"Reasoning orchestrator note for {c_name}: {exc}")

        multiagent_res = None
        try:
            from .staging_ai_engine.agents.reporting_and_orchestrator import StagingScientificOrchestrator
            stg_orch = StagingScientificOrchestrator()
            stg_out = stg_orch.execute_research_workflow(
                compound_name=c_name,
                smiles=pubchem.get("canonical_smiles", ""),
                soil_ph=payload.ph,
                soil_temp=payload.temperature_c
            )
            multiagent_res = stg_out.model_dump() if hasattr(stg_out, "model_dump") else stg_out.dict()
        except Exception as exc:
            warnings.append(f"Multi-agent reasoning engine note for {c_name}: {exc}")

        return {
            "name": c_name,
            "compound": pubchem,
            "literature": papers,
            "protein_records": proteins,
            "ddbj_records": ddbj_records,
            "data_quality": {"literature": paper_qc, "protein_records": protein_qc},
            "de_novo_design": de_novo,
            "curated_meta": curated_meta,
            "universal_research": u_res,
            "orchestrator_result": orch_res,
            "multiagent_synthesis": multiagent_res
        }

    pesticide_results = await asyncio.gather(*(process_single(p) for p in pesticide_list))

    primary_res = pesticide_results[0]
    primary_compound = primary_res["compound"]

    all_papers = []
    all_proteins = []
    for r in pesticide_results:
        all_papers.extend(r["literature"])
        all_proteins.extend(r["protein_records"])

    # Multi-pesticide cocktail synergy analysis if multiple
    cocktail_analysis = None
    if is_cocktail:
        synergy_items = []
        for r in pesticide_results:
            cm = r["curated_meta"]
            synergy_items.append({
                "name": r["name"],
                "chemical_class": cm.get("chemical_class") or r["de_novo_design"]["chemical_analysis"]["compound_class"]
            })
        cocktail_analysis = enzyme_designer.analyze_cocktail_synergy(synergy_items, soil)

    plan = reasoning.build_plan(request_data)
    critique = reasoning.self_critique(", ".join(pesticide_list), all_papers, all_proteins, primary_compound)
    hypotheses = agent.build_hypotheses(request_data, soil, primary_compound, all_papers, all_proteins)
    ai = await agent.optional_ai_synthesis(request_data, soil, primary_compound, all_papers, all_proteins)

    primary_univ = pesticide_results[0].get("universal_research") if pesticide_results else None

    result = {
        "is_cocktail": is_cocktail,
        "pesticide_list": pesticide_list,
        "pesticide_results": pesticide_results,
        "cocktail_analysis": cocktail_analysis,
        "compound": primary_compound,
        "literature": all_papers,
        "protein_records": all_proteins,
        "soil_interpretation": soil,
        "research_plan": plan,
        "self_critique": critique,
        "hypotheses": hypotheses,
        "ai_synthesis": ai,
        "warnings": warnings,
        "universal_research": primary_univ,
        "evidence_gate_audit": primary_univ.get("evidence_gate_audit") if primary_univ else None,
        "orchestrator_result": primary_res.get("orchestrator_result") if primary_res else None,
        "multiagent_synthesis": primary_res.get("multiagent_synthesis") if primary_res else None,
        "challenger_audit": primary_res.get("multiagent_synthesis", {}).get("challenger_audit") if primary_res and primary_res.get("multiagent_synthesis") else None,
        "scientific_notice": (
            "Predictions, computational similarity, de novo designs, and database records are NOT experimental proof. "
            "Bioremediation claims require direct quantification of parent compound loss, transformation metabolites, "
            "carbon mass balance, and non-target ecotoxicity tests with appropriate sterile/abiotic controls."
        ),
        "catalog_preview": {k: {"name": v["name"], "chemical_class": v["chemical_class"], "half_life_days": v.get("half_life_days", "N/A"), "primary_enzymes": v.get("primary_enzymes", [])} for k, v in list(CATALOG.items())[:20]}
    }

    # Save run under joint name
    request_data["pesticide"] = ", ".join(pesticide_list)
    run_id = db.save_run(request_data, result)
    return {"run_id": run_id, "request": request_data, "result": result}

@app.post("/api/search/pubmed")
async def search_pubmed(payload: SearchRequest):
    try:
        return {"results": await science.pubmed_search(payload.query, payload.limit)}
    except Exception as exc:
        raise HTTPException(502, f"PubMed search failed: {type(exc).__name__}") from exc

@app.post("/api/search/uniprot")
async def search_uniprot(payload: SearchRequest):
    try:
        return {"results": await science.uniprot_search(payload.query, payload.limit)}
    except Exception as exc:
        raise HTTPException(502, f"UniProt search failed: {type(exc).__name__}") from exc

@app.get("/api/history")
def history():
    return {"runs": db.list_runs()}

@app.get("/api/history/{run_id}")
def history_item(run_id: int):
    item = db.get_run(run_id)
    if item is None:
        raise HTTPException(404, "Research run not found")
    return item

@app.delete("/api/history/{run_id}")
def delete_history_item(run_id: int):
    success = db.delete_run(run_id)
    if not success:
        raise HTTPException(404, "Research run not found")
    return {"status": "deleted", "id": run_id}

@app.get("/api/history/{run_id}/export")
def export_run(run_id: int, format: str = Query("markdown", pattern="^(markdown|json)$")):
    item = db.get_run(run_id)
    if item is None:
        raise HTTPException(404, "Research run not found")

    if format == "json":
        content = json.dumps(item, indent=2)
        clean_name = item['pesticide'].replace(' ', '_').replace(',', '-')
        filename = f"enzysoil_run_{run_id}_{clean_name}.json"
        return Response(
            content=content,
            media_type="application/json",
            headers={"Content-Disposition": f'attachment; filename="{filename}"'}
        )

    # Format Markdown
    req = item.get("request", {})
    res = item.get("result", {})
    soil = res.get("soil_interpretation", {})
    indices = soil.get("indices", {})
    is_cocktail = res.get("is_cocktail", False)
    p_results = res.get("pesticide_results", [])
    cocktail = res.get("cocktail_analysis")
    hypotheses = res.get("hypotheses", [])
    critique = res.get("self_critique", {})

    lines = [
        f"# EnzySoil AI — Pesticide Soil Biodegradation Research Report",
        f"**Run ID:** #{run_id} | **Date:** {item.get('created_at')} | **Mode:** {'Multi-Pesticide Cocktail' if is_cocktail else 'Single Contaminant'}",
        f"**Target Contaminant(s):** {item.get('pesticide')}",
        "",
        f"---",
        f"## 1. Contaminant Profiles, Degrading Enzymes & Biological Sources",
    ]

    for p in p_results:
        c = p.get("compound", {})
        cm = p.get("curated_meta", {})
        de = p.get("de_novo_design", {})
        cf = de.get("chemical_analysis", {})
        src = cm.get("sources_available") or de.get("sources_and_acquisition") or {}

        lines.extend([
            f"### Compound: {p.get('name')}",
            f"- **Chemical Class:** {cm.get('chemical_class', cf.get('compound_class', 'N/A'))}",
            f"- **Formula:** {c.get('formula', 'N/A')} | **Molecular Weight:** {c.get('molecular_weight', 'N/A')} g/mol",
            f"- **PubChem CID:** {c.get('cid', 'N/A')}",
            f"- **Target Scissile Bond:** {cm.get('target_bonds', cf.get('scissile_bond', 'N/A'))}",
            f"- **Primary Degrading Enzymes:** {', '.join(cm.get('primary_enzymes', [cf.get('enzyme_superfamily', 'Hydrolase')]))}",
            f"- **Degrading Microbial Strains:** {', '.join(cm.get('known_organisms', ['Pseudomonas putida']))}",
            f"- **Repository Sources:** {src.get('culture_collections', 'ATCC, DSMZ')}",
            f"- **Environmental Niche:** {src.get('environmental_niche') or src.get('environmental_bioprospecting', 'Contaminated agricultural soil')}",
            "",
            f"#### De Novo Designed Catalytic Enzyme & DNA Sequence",
            f"- **Engineered Enzyme Code:** `{de.get('designed_enzyme_name', 'Syn-Enz')}` ({cf.get('fold_architecture', 'N/A')})",
            f"- **Catalytic Residues:** {cf.get('catalytic_residues', 'N/A')}",
            f"- **Host Chassis:** {de.get('dna_construct', {}).get('host_organism', 'Pseudomonas putida KT2440')}",
            f"- **Cloning Vector:** {de.get('dna_construct', {}).get('cloning_vector_backbone', 'pBBR1MCS-5')}",
            f"- **Promoter / RBS:** {de.get('dna_construct', {}).get('promoter', 'Ptac')} / {de.get('dna_construct', {}).get('rbs', 'AGGAGG')}",
            f"- **Codon-Optimized Synthetic DNA Construct (5'-3'):**",
            f"```text",
            f"{de.get('dna_construct', {}).get('full_dna_sequence', 'ATGGCC...')}",
            f"```",
            ""
        ])

    if is_cocktail and cocktail:
        lines.extend([
            f"---",
            f"## 2. Multi-Pesticide Cocktail Synergy & Interference Analysis",
            f"### Cross-Inhibitions & Metabolic Bottlenecks",
        ])
        for inh in cocktail.get("metabolic_cross_inhibitions", []):
            lines.append(f"- {inh}")

        lines.extend([
            "",
            f"### Formulated Multi-Strain Bioremediation Consortium",
        ])
        for strain in cocktail.get("formulated_consortium", []):
            lines.append(f"- **{strain.get('role')}:** *{strain.get('recommended_strain')}* (Targets: {strain.get('target_substrates')})")

        lines.extend([
            "",
            f"### Multi-Enzyme Cocktail Formulation",
        ])
        for enz in cocktail.get("enzyme_cocktail_recipe", []):
            lines.append(f"- **{enz.get('enzyme')}:** {enz.get('target')} (Dosage: {enz.get('dosage_ratio')})")

        lines.append(f"\n*Application Advice:* {cocktail.get('consortium_application_advice', 'N/A')}\n")

    lines.extend([
        f"---",
        f"## 3. Soil Microenvironment Assessment",
        f"- **Soil Type:** {req.get('soil_type')} | **pH:** {req.get('ph')} | **Temp:** {req.get('temperature_c')}°C | **Moisture:** {req.get('moisture_percent')}%",
        f"- **Organic Matter:** {req.get('organic_matter_percent') if req.get('organic_matter_percent') is not None else 'Not recorded'}%",
        f"- **Composite Feasibility Score:** {indices.get('composite_score', 'N/A')}/100 ({indices.get('outlook', 'N/A')})",
        "",
        f"### Observations & Ecological Cautions",
    ])
    for obs in soil.get("observations", []):
        lines.append(f"- **Observation:** {obs}")
    for cau in soil.get("cautions", []):
        lines.append(f"- **Caution:** {cau}")

    lines.extend([
        "",
        f"---",
        f"## 4. Testable Scientific Hypotheses",
    ])
    for h in hypotheses:
        lines.append(f"### {h.get('title')} [{h.get('confidence')}]")
        lines.append(f"**Hypothesis:** {h.get('statement')}")
        lines.append(f"- **Basis:** {h.get('basis')}")
        lines.append(f"- **Suggested Laboratory Test:** {h.get('test')}")
        lines.append("")

    lines.extend([
        f"---",
        f"## 5. Critical Self-Critique & Mandatory Stop Rule",
        f"**Critique:** {critique.get('critique', 'N/A')}",
        "",
        f"### Evidence Gaps Identified",
    ])
    for gap in critique.get("evidence_gaps", []):
        lines.append(f"- {gap}")

    lines.extend([
        "",
        f"**Stop Rule:** {critique.get('stop_rule', 'N/A')}",
        "",
        f"---",
        f"## 6. Mandatory Scientific Notice",
        f"{res.get('scientific_notice', 'N/A')}",
        "",
        f"---",
        f"*Report generated by EnzySoil AI v3.0*"
    ])

    clean_name = item['pesticide'].replace(' ', '_').replace(',', '-')
    filename = f"enzysoil_report_run_{run_id}_{clean_name}.md"
    return Response(
        content="\n".join(lines),
        media_type="text/markdown",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'}
    )

@app.post("/api/filter-sequence")
def filter_sequence(payload: SequenceFilterRequest):
    result = science.filter_sequence(
        payload.sequence,
        payload.sequence_type,
        payload.min_length,
        payload.max_ambiguous_percent
    )
    if result.get("accepted"):
        result.pop("sequence", None)
    return result

# --- Result Verification Laboratory & Catalytic Residue Endpoints ---
verifier_lab = ResultVerificationLaboratory()

@app.get("/api/catalog/submitted")
def get_submitted_pesticides(
    query: Optional[str] = Query(None, description="Search name, CAS, or class"),
    section: Optional[str] = Query(None, description="Alphabetical section (Numbers, A-Z)"),
    category: Optional[str] = Query(None, description="Scientific category")
):
    results = search_submitted_library(query=query, section=section, category=category)
    return {"total": len(results), "pesticides": results}

@app.get("/api/catalog/statistics")
def get_catalog_stats():
    return get_library_statistics()

@app.get("/api/catalytic/report/{ec_number}")
def get_catalytic_report(ec_number: str):
    report_md = catalytic_engine.generate_catalytic_report(ec_number)
    profile = catalytic_engine.get_reference_profile(ec_number)
    return {
        "ec_number": ec_number,
        "profile": profile,
        "report_markdown": report_md
    }

@app.post("/api/catalytic/validate")
def validate_catalytic_residues(payload: dict):
    seq = payload.get("sequence", "")
    ec = payload.get("ec_number", "")
    proposed = payload.get("proposed_residues", [])
    result = catalytic_engine.validate_active_site_residues(seq, ec, proposed)
    return result

@app.post("/api/verification/verify")
def verify_claim_endpoint(payload: dict):
    claim_text = payload.get("claim_text", "")
    if not claim_text or not claim_text.strip():
        raise HTTPException(status_code=400, detail="Claim text is required")
    structured = payload.get("structured_data") or {}
    audit = verifier_lab.verify_claim(claim_text, structured)
    db.save_result_verification(audit)

    # Attach ES-SVE 10 Quality Gates & 7 Evidence Tiers
    compound_name = structured.get("pesticide_name") or structured.get("compound_name") or "Unknown"
    sve_audit = scientific_verification_engine.verify_claim(
        claim_text=claim_text,
        compound_name=compound_name,
        enzyme_name=structured.get("enzyme_name"),
        ec_number=structured.get("ec_number"),
        context=structured,
        persist=True
    )
    audit["sve_audit"] = sve_audit
    audit["evidence_tier"] = sve_audit.get("evidence_tier")
    audit["quality_gates"] = sve_audit.get("quality_gates")
    return audit

@app.get("/api/verification/history")
def get_verification_history(limit: int = 30):
    return {"verifications": db.list_result_verifications(limit)}

# --- ES-SVE Scientific Verification Engine Endpoints ---

@app.post("/api/sve/verify")
def sve_verify_endpoint(payload: dict):
    claim_text = payload.get("claim_text", "")
    compound_name = payload.get("compound_name") or payload.get("pesticide_name") or "Unknown"
    if not claim_text:
        claim_text = f"Scientific verification for {compound_name}"
    audit = scientific_verification_engine.verify_claim(
        claim_text=claim_text,
        compound_name=compound_name,
        enzyme_name=payload.get("enzyme_name"),
        ec_number=payload.get("ec_number"),
        context=payload.get("context", payload),
        persist=payload.get("persist", True)
    )
    return audit

@app.get("/api/sve/audits")
def sve_list_audits_endpoint(
    compound_name: Optional[str] = None,
    evidence_tier: Optional[str] = None,
    limit: int = 50
):
    return {"audits": scientific_verification_engine.list_audits(compound_name=compound_name, evidence_tier=evidence_tier, limit=limit)}

@app.get("/api/sve/audits/{claim_id}")
def sve_get_audit_endpoint(claim_id: str):
    record = scientific_verification_engine.get_audit_record(claim_id)
    if not record:
        raise HTTPException(status_code=404, detail="Audit record not found")
    return record

@app.post("/api/sve/pathway/verify")
def sve_verify_pathway_endpoint(payload: dict):
    compound_name = payload.get("compound_name", "")
    steps = payload.get("steps", [])
    if not compound_name:
        raise HTTPException(status_code=400, detail="compound_name is required")
    return scientific_verification_engine.verify_metabolic_pathway(
        compound_name=compound_name,
        steps=steps,
        substrate_formula=payload.get("formula")
    )

# --- Top-Level Conversational AI & Autofill Routes ---

@app.post("/api/chat/message")
async def main_chat_message(payload: dict):
    from .conversational_agent import conversational_agent
    msg = payload.get("message", "")
    conv_id = payload.get("conversation_id")
    ctx = payload.get("active_context")
    if not msg or not msg.strip():
        raise HTTPException(status_code=400, detail="Message content is required")
    return await conversational_agent.process_message(msg, conv_id, ctx)

@app.get("/api/chat/history")
def main_chat_history(conversation_id: str):
    return {"messages": db.list_chat_messages(conversation_id)}

@app.post("/api/chat/clear")
def main_chat_clear(payload: dict):
    conv_id = payload.get("conversation_id", "")
    cleared = db.clear_chat_messages(conv_id) if conv_id else 0
    return {"status": "cleared", "messages_removed": cleared}

@app.get("/api/pesticides/lookup/{name_or_id}")
def main_pesticide_lookup(name_or_id: str):
    from .intelligence_bridge import intelligence_bridge
    return intelligence_bridge.resolve_pesticide_intelligence(name_or_id)

@app.post("/api/denovo/design-multivariant")
async def main_design_multivariant(payload: dict):
    remote = await guard_or_proxy_endpoint(
        "POST",
        "/api/denovo/design-multivariant",
        operation="denovo_design_multivariant",
        json_payload=payload,
    )
    if remote is not None:
        return remote

    from .intelligence_bridge import intelligence_bridge
    target = payload.get("compound_name", "")
    if not target:
        raise HTTPException(status_code=400, detail="Compound name is required")
    return intelligence_bridge.design_candidate_enzymes(
        compound_name=target,
        host=payload.get("host_organism", "Pseudomonas putida"),
        promoter=payload.get("promoter", "Ptac"),
        assembly_method=payload.get("assembly_method", "BioBrick (EcoRI/PstI)"),
        target_ph=float(payload.get("target_ph", 7.0)),
        target_temperature_c=float(payload.get("target_temperature_c", 25.0)),
        engineering_objectives=payload.get("engineering_objectives")
    )

# ===========================================================================
# ENZYSOIL AUTONOMOUS INTELLIGENCE ENGINE (EAIE) ENDPOINTS
# ===========================================================================

@app.post("/api/eaie/chat/stream")
async def eaie_chat_stream_endpoint(payload: dict):
    """
    Primary real-time SSE streaming endpoint for EAIE reasoning turns.
    Consumes {conversation_id, message, model, research_mode, user_preferences}
    Emits Server-Sent Events (SSE) strictly via remote cloud worker / Cloud AI APIs.
    """
    from .eaie import eaie_engine
    conv_id = payload.get("conversation_id")
    msg = payload.get("message", "")
    raw_model = payload.get("model") or _default_cloud_model()
    try:
        model = reject_local_model_identifier(raw_model)
    except LocalComputeBlockedError as exc:
        raise HTTPException(status_code=410, detail=str(exc)) from exc
    mode = payload.get("research_mode", "autonomous_research")
    prefs = payload.get("user_preferences")
    if not conv_id or not conv_id.strip():
        raise HTTPException(status_code=400, detail="conversation_id is required")
    if not msg or not msg.strip():
        raise HTTPException(status_code=400, detail="message content is required")

    return StreamingResponse(
        eaie_engine.stream_turn(
            conversation_id=conv_id,
            message=msg,
            model=model,
            research_mode=mode,
            user_preferences=prefs
        ),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no"
        }
    )

@app.get("/api/eaie/conversations")
def eaie_list_conversations_endpoint(
    search: Optional[str] = None,
    include_archived: bool = False,
    limit: int = 50
):
    from .eaie import eaie_engine
    return {"conversations": eaie_engine.list_conversations(search=search, include_archived=include_archived, limit=limit)}

@app.post("/api/eaie/conversations")
def eaie_create_conversation_endpoint(payload: dict):
    from .eaie import eaie_engine
    import uuid
    conv_id = payload.get("conversation_id") or f"conv-{uuid.uuid4().hex[:12]}"
    title = payload.get("title", "New Scientific Consultation")
    raw_model = payload.get("model") or _default_cloud_model()
    try:
        model = reject_local_model_identifier(raw_model)
    except LocalComputeBlockedError as exc:
        raise HTTPException(status_code=410, detail=str(exc)) from exc
    mode = payload.get("research_mode", "autonomous_research")
    return eaie_engine.create_conversation(conv_id, title=title, model=model, research_mode=mode)

@app.get("/api/eaie/conversations/{conv_id}")
def eaie_get_conversation_endpoint(conv_id: str):
    from .eaie import eaie_engine
    conv = eaie_engine.get_conversation(conv_id)
    if not conv:
        raise HTTPException(status_code=404, detail="Conversation not found")
    messages = eaie_engine.list_messages(conv_id)
    return {"conversation": conv, "messages": messages}

@app.put("/api/eaie/conversations/{conv_id}")
def eaie_update_conversation_endpoint(conv_id: str, payload: dict):
    from .eaie import eaie_engine
    updated = eaie_engine.update_conversation(
        conv_id,
        title=payload.get("title"),
        pinned=payload.get("pinned"),
        archived=payload.get("archived"),
        model=payload.get("model"),
        research_mode=payload.get("research_mode")
    )
    if not updated:
        raise HTTPException(status_code=404, detail="Conversation not found")
    return updated

@app.delete("/api/eaie/conversations/{conv_id}")
def eaie_delete_conversation_endpoint(conv_id: str):
    from .eaie import eaie_engine
    success = eaie_engine.delete_conversation(conv_id)
    return {"status": "deleted" if success else "not_found", "conversation_id": conv_id}

@app.post("/api/eaie/conversations/{conv_id}/cancel")
def eaie_cancel_conversation_turn_endpoint(conv_id: str):
    from .eaie import eaie_engine
    cancelled = eaie_engine.cancel_active_turn(conv_id)
    return {"status": "cancelled" if cancelled else "no_active_turn", "conversation_id": conv_id}

@app.get("/api/eaie/tools/catalog")
def eaie_tools_catalog_endpoint():
    from .eaie import eaie_engine
    return {"tools": eaie_engine.list_tools()}

@app.get("/api/eaie/user/preferences")
def eaie_get_preferences_endpoint():
    from .eaie import eaie_engine
    return eaie_engine.get_user_preferences()

@app.put("/api/eaie/user/preferences")
def eaie_set_preference_endpoint(payload: dict):
    from .eaie import eaie_engine
    for k, v in payload.items():
        eaie_engine.set_user_preference(k, v)
    return {"status": "updated", "preferences": eaie_engine.get_user_preferences()}

# ==============================================================================
# Multi-Agent Scientific AI Engine Endpoints (v3.0)
# ==============================================================================

@app.post("/api/engine/multiagent/research")
async def multiagent_research_endpoint(payload: dict):
    """
    Executes the 10-Agent Multi-Agent Scientific Reasoning Workflow in Cloud Worker runtime.
    """
    remote = await guard_or_proxy_endpoint(
        "POST",
        "/api/engine/multiagent/research",
        operation="multiagent_research",
        json_payload=payload,
        timeout=180.0,
    )
    if remote is not None:
        return remote

    from .staging_ai_engine.agents.reporting_and_orchestrator import StagingScientificOrchestrator
    orchestrator = StagingScientificOrchestrator()
    compound_name = payload.get("compound_name") or payload.get("pesticide") or "Atrazine"
    smiles = payload.get("smiles", "")
    soil_ph = float(payload.get("ph", 7.0))
    soil_temp = float(payload.get("temperature_c", 25.0))

    res = orchestrator.execute_research_workflow(
        compound_name=compound_name,
        smiles=smiles,
        soil_ph=soil_ph,
        soil_temp=soil_temp
    )
    return res.model_dump() if hasattr(res, "model_dump") else res.dict()


@app.post("/api/engine/challenger/verify")
def challenger_verify_endpoint(payload: dict):
    """
    Direct adversarial challenger verification on arbitrary pesticide hypotheses.
    """
    from .staging_ai_engine.agents.independent_challenger_agent import IndependentChallengerAgent
    challenger = IndependentChallengerAgent()
    audit = challenger.run(payload)
    return audit.model_dump() if hasattr(audit, "model_dump") else audit.dict()


@app.post("/api/engine/citations/verify")
def verify_citation_endpoint(payload: dict):
    """
    Validates DOI format, Crossref registry existence, and detects fabricated citations.
    """
    from .staging_ai_engine.verification.verifiers import StagingFalseInformationFilter
    from .staging_ai_engine.schemas.evidence import LiteratureEvidenceRecord
    doi = payload.get("doi", "")
    title = payload.get("title", "")
    check_online = payload.get("check_online", True) is not False
    rec = LiteratureEvidenceRecord(doi=doi, title=title)
    is_valid, note = StagingFalseInformationFilter.verify_citation(rec, check_online=check_online)
    return {
        "doi": doi,
        "is_valid": is_valid,
        "verification_note": note,
        "status": "METADATA_MATCHED" if is_valid else "UNVERIFIED",
        "claim_verified": False
    }


@app.get("/api/engine/status")
def engine_status_endpoint():
    """
    Reports multi-provider AI model status, database persistence backend, and agent versions.
    """
    from .staging_ai_engine.provider import StagingAIProvider
    from .staging_ai_engine.database.persistence_manager import StagingPersistenceManager
    provider = StagingAIProvider()
    pm = StagingPersistenceManager()
    return {
        "engine_version": "3.0.0-multiagent",
        "agents_count": 10,
        "ai_provider": provider.get_provider_metadata(),
        "database_persistence": pm.get_database_status(),
        "cloud_posture": get_cloud_posture(),
        "local_compute_disabled": True,
        "status": "operational" if is_cloud_worker_runtime() or bool(get_remote_worker_url()) else "thin_client_awaiting_cloud_worker",
    }


# --- Evidence-Driven Natural Enzyme Discovery, Rate Improvement & 9-Stage De Novo APIs ---
from typing import Any, Dict, Optional
from pydantic import BaseModel, Field

class DiscoveryResearchRequest(BaseModel):
    compound_query: str = Field(min_length=1, max_length=200)
    allow_live_network: bool = True
    use_curated_registry: bool = True
    soil_env: Optional[Dict[str, Any]] = None
    host_organism: str = "Pseudomonas putida"


class RateImprovementRequest(BaseModel):
    target_compound: str = Field(min_length=1, max_length=200)
    enzyme_name: Optional[str] = None
    ec_number: Optional[str] = None
    soil_env: Optional[Dict[str, Any]] = None


class DeNovoWorkflowRequest(BaseModel):
    compound_name: str = Field(min_length=1, max_length=200)
    host_organism: str = "Pseudomonas putida"
    trigger_case: str = "MANUAL"
    discovery_summary: Optional[str] = None


DiscoveryResearchRequest.model_rebuild()
RateImprovementRequest.model_rebuild()
DeNovoWorkflowRequest.model_rebuild()


@app.post("/api/discovery/research")
async def evidence_driven_discovery_research(req: DiscoveryResearchRequest):
    """
    Executes Part 1 (A-D) Chemical Verification + Multi-Source Discovery + 7-Tier Filtering +
    6-Class Classification + Part 2 (15 Fields) + Part 3 (14-Factor Rate Improvement) +
    Part 4 (Cases A-D Decision Controller) + conditional Part 5 (Automatic Case C 9-Stage De Novo Workflow) +
    Part 7 Provenance Persistence strictly inside remote cloud worker runtime.
    """
    remote = await guard_or_proxy_endpoint(
        "POST",
        "/api/discovery/research",
        operation="discovery_research",
        json_payload=req.model_dump(),
        timeout=180.0,
    )
    if remote is not None:
        return remote

    import uuid
    from .discovery import (
        DecisionCase,
        analyze_reaction_rate_improvements,
        evaluate_discovery_decision,
        run_natural_enzyme_discovery,
    )
    from .denovo import run_nine_stage_denovo_design

    bundle = await run_natural_enzyme_discovery(
        req.compound_query.strip(),
        allow_live_network=req.allow_live_network,
        use_curated_registry=req.use_curated_registry,
    )
    chem = bundle["chemical_verification"]
    audit = bundle["search_audit"]
    candidates = bundle["candidates"]
    rejected = bundle["rejected_candidates"]

    decision = evaluate_discovery_decision(chem, audit, candidates, rejected)
    lead = candidates[0] if candidates else None
    rate_analysis = analyze_reaction_rate_improvements(
        chem.resolved_name or req.compound_query,
        lead,
        soil_env=req.soil_env,
    )

    denovo_workflow = None
    if decision.auto_open_denovo:
        denovo_workflow = await run_nine_stage_denovo_design(
            chem.resolved_name or req.compound_query,
            chemical_verification=chem,
            host_organism=req.host_organism,
            trigger_case=decision.decision_case.value,
            discovery_summary=decision.banner_message,
        )

    session_id = f"disc_{uuid.uuid4().hex[:12]}"
    db.save_discovery_session(
        session_id=session_id,
        compound_query=req.compound_query.strip(),
        chemical_verification=chem.to_dict(),
        search_audit=audit.to_dict(),
        decision=decision.to_dict(),
        candidates=[c.to_dict() for c in candidates],
        rejected_candidates=[r.to_dict() for r in rejected],
        rate_improvement=rate_analysis.to_dict(),
    )
    if denovo_workflow:
        db.save_denovo_workflow_session(
            f"dnv_{uuid.uuid4().hex[:12]}",
            denovo_workflow,
            session_id=session_id,
        )

    return {
        "session_id": session_id,
        "chemical_verification": chem.to_dict(),
        "search_audit": audit.to_dict(),
        "candidates": [c.to_dict() for c in candidates],
        "rejected_candidates": [r.to_dict() for r in rejected],
        "literature_records": bundle["literature_records"],
        "rhea_reactions": bundle["rhea_reactions"],
        "kegg_records": bundle["kegg_records"],
        "pdb_hits": bundle["pdb_hits"],
        "decision": decision.to_dict(),
        "rate_improvement_analysis": rate_analysis.to_dict(),
        "denovo_workflow": denovo_workflow,
    }


@app.get("/api/discovery/history")
def list_discovery_history(limit: int = 30):
    return {"sessions": db.list_discovery_sessions(limit=limit)}


@app.get("/api/discovery/history/{session_id}")
def get_discovery_history_detail(session_id: str):
    session = db.get_discovery_session(session_id)
    if not session:
        raise HTTPException(404, f"Discovery session '{session_id}' not found.")
    return session


@app.post("/api/rate-improvement/analyze")
async def analyze_rate_improvement_endpoint(req: RateImprovementRequest):
    remote = await guard_or_proxy_endpoint(
        "POST",
        "/api/rate-improvement/analyze",
        operation="rate_improvement_analysis",
        json_payload=req.model_dump(),
    )
    if remote is not None:
        return remote

    from .discovery import analyze_reaction_rate_improvements
    from .discovery.evidence_models import NaturalEnzyme15FieldCard, CandidateClass6, EvidenceTier7, ProvenanceLabel, KineticMeasurement

    dummy_card = None
    if req.enzyme_name or req.ec_number:
        dummy_card = NaturalEnzyme15FieldCard(
            candidate_id="MANUAL-RATE-CHECK",
            classification_6=CandidateClass6.BIOLOGICALLY_PLAUSIBLE_CANDIDATE,
            evidence_tier_7=EvidenceTier7.TIER_3_CURATED_ENZYME_DB,
            provenance_label=ProvenanceLabel.CURATED_DATABASE_EVIDENCE,
            enzyme_name=req.enzyme_name or "Specified Enzyme",
            ec_number=req.ec_number or "Unassigned",
            uniprot_accession=None,
            protein_sequence=None,
            organism_and_strain="User specified",
            experimentally_verified_substrate=req.target_compound,
            reaction_equation="See primary enzyme characterization",
            products=[],
            catalytic_mechanism="Assessed from target EC/class",
            catalytic_residues=[],
            cofactors_and_metal_ions=[],
            pdb_structure=None,
            experimental_literature=[],
            published_kinetic_measurements=KineticMeasurement(substrate=req.target_compound),
            limitations_and_uncertainties=[],
        )
    res = analyze_reaction_rate_improvements(
        req.target_compound,
        candidate=dummy_card,
        soil_env=req.soil_env,
    )
    return res.to_dict()


@app.post("/api/denovo/workflow")
async def run_denovo_nine_stage_endpoint(req: DeNovoWorkflowRequest):
    """Executes genuine Part 5 Nine-Stage De Novo Design Workflow in remote cloud worker runtime."""
    remote = await guard_or_proxy_endpoint(
        "POST",
        "/api/denovo/workflow",
        operation="denovo_nine_stage_workflow",
        json_payload=req.model_dump(),
        timeout=180.0,
    )
    if remote is not None:
        return remote

    import uuid
    from .denovo import run_nine_stage_denovo_design

    wf = await run_nine_stage_denovo_design(
        compound_name=req.compound_name.strip(),
        host_organism=req.host_organism,
        trigger_case=req.trigger_case,
        discovery_summary=req.discovery_summary,
    )
    design_run_id = f"dnv_{uuid.uuid4().hex[:12]}"
    db.save_denovo_workflow_session(design_run_id, wf)
    wf["design_run_id"] = design_run_id
    return wf


class ConservativePathwayRequest(BaseModel):
    pesticide: str = Field(min_length=1, max_length=200)
    environment: str = "soil"
    allow_live_network: bool = True


ConservativePathwayRequest.model_rebuild()


@app.post("/api/pathways/conservative")
async def build_conservative_pathway_endpoint(req: ConservativePathwayRequest):
    """Build scientifically conservative transformation pathway strictly in remote cloud worker runtime."""
    remote = await guard_or_proxy_endpoint(
        "POST",
        "/api/pathways/conservative",
        operation="conservative_pathway",
        json_payload=req.model_dump(),
    )
    if remote is not None:
        return remote

    from .discovery.conservative_pathway import build_conservative_pathway

    return await build_conservative_pathway(
        compound_query=req.pesticide.strip(),
        environment=req.environment.strip().lower(),
        allow_live_network=req.allow_live_network,
    )


@app.get("/api/pathways/conservative/{pesticide}")
async def get_conservative_pathway_endpoint(pesticide: str, environment: str = "soil", allow_live_network: bool = True):
    """GET variant returning conservative nodes/edges/quality pathway assessment via remote cloud worker."""
    remote = await guard_or_proxy_endpoint(
        "GET",
        f"/api/pathways/conservative/{pesticide}",
        operation="conservative_pathway",
        params={"environment": environment, "allow_live_network": allow_live_network},
    )
    if remote is not None:
        return remote

    from .discovery.conservative_pathway import build_conservative_pathway

    return await build_conservative_pathway(
        compound_query=pesticide.strip(),
        environment=environment.strip().lower(),
        allow_live_network=allow_live_network,
    )




