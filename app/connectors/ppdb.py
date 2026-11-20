"""
EnzySoil AI — Pesticide Properties Database (PPDB) Connector
Manages pesticide physicochemical properties, environmental fate, soil degradation (DT50),
known transformation products/metabolites, and ecotoxicology ratings.
Respects University of Hertfordshire PPDB licensing terms and supports local licensed data file loading.
"""

from __future__ import annotations
import csv
import json
import logging
from pathlib import Path
from typing import Optional, Dict, Any, List
from .base import BaseConnector
from ..config import PPDB_LICENSED_DATA, PPDB_DATA_FILE

logger = logging.getLogger("enzysoil.connectors.ppdb")

# Curated scientific baseline records matching peer-reviewed literature and published regulatory benchmarks
CURATED_PPDB_BENCHMARKS = {
    "atrazine": {
        "ppdb_id": "PPDB-0043",
        "name": "Atrazine",
        "cas": "1912-24-9",
        "chemical_class": "s-Triazine",
        "formula": "C8H14ClN5",
        "molecular_weight": 215.68,
        "soil_degradation_dt50_typical_days": 75.0,
        "soil_degradation_dt50_field_days": "16 - 261",
        "aqueous_hydrolysis_dt50_days": 180.0,
        "photolysis_dt50_days": 168.0,
        "solubility_mg_l": 33.0,
        "koc_ml_g": 100.0,
        "bioaccumulation_factor": 2.6,
        "ecotoxicity": {
            "honeybees_contact_ld50_ug": "> 100 (Low toxicity)",
            "earthworms_14d_lc50_mg_kg": "> 1000 (Low toxicity)",
            "aquatic_daphnia_48h_ec50_mg_l": 6.9,
            "mammalian_oral_ld50_mg_kg": 1869.0
        },
        "known_metabolites": [
            {"name": "Deethylatrazine (DEA)", "toxicity_relative": "Comparable to parent", "enzyme_target": "AtzB / TrzN"},
            {"name": "Deisopropylatrazine (DIA)", "toxicity_relative": "Comparable to parent", "enzyme_target": "AtzB / TrzN"},
            {"name": "Hydroxyatrazine (HA)", "toxicity_relative": "Non-herbicidal / Low toxicity", "enzyme_target": "AtzB"},
            {"name": "Cyanuric acid", "toxicity_relative": "Non-toxic / Readily mineralized", "enzyme_target": "AtzD (TrzD)"}
        ],
        "primary_degradation_pathway": "Aerobic hydrolytic dechlorination to hydroxyatrazine, followed by dealkylation and ring cleavage to cyanuric acid.",
        "environmental_fate_summary": "Moderately persistent in agricultural soils. Low sorption allows moderate leaching risk in sandy soils with low organic matter."
    },
    "chlorpyrifos": {
        "ppdb_id": "PPDB-0138",
        "name": "Chlorpyrifos",
        "cas": "2921-88-2",
        "chemical_class": "Organophosphate",
        "formula": "C9H11Cl3NO3PS",
        "molecular_weight": 350.59,
        "soil_degradation_dt50_typical_days": 30.0,
        "soil_degradation_dt50_field_days": "11 - 140",
        "aqueous_hydrolysis_dt50_days": 25.0,
        "photolysis_dt50_days": 30.0,
        "solubility_mg_l": 1.4,
        "koc_ml_g": 8500.0,
        "bioaccumulation_factor": 1374.0,
        "ecotoxicity": {
            "honeybees_contact_ld50_ug": "0.07 (Highly toxic)",
            "earthworms_14d_lc50_mg_kg": 129.0,
            "aquatic_daphnia_48h_ec50_mg_l": 0.0001,
            "mammalian_oral_ld50_mg_kg": 135.0
        },
        "known_metabolites": [
            {"name": "3,5,6-Trichloro-2-pyridinol (TCP)", "toxicity_relative": "Antimicrobial / Inhibits soil microflora", "enzyme_target": "TCP monooxygenase"},
            {"name": "Diethyl phosphorothioate (DETP)", "toxicity_relative": "Low mammalian toxicity", "enzyme_target": "Phosphatase"},
            {"name": "Chlorpyrifos-oxon", "toxicity_relative": "Extremely neurotoxic acetylcholinesterase inhibitor", "enzyme_target": "Organophosphorus hydrolase"}
        ],
        "primary_degradation_pathway": "Phosphoester bond hydrolysis yielding TCP and DETP; TCP acts as a persistent metabolic bottleneck due to antibiotic activity.",
        "environmental_fate_summary": "Strongly sorbed to soil organic matter (Koc > 5000); low leaching risk but high aquatic toxicity from surface runoff."
    },
    "2,4-d": {
        "ppdb_id": "PPDB-0182",
        "name": "2,4-D",
        "cas": "94-75-7",
        "chemical_class": "Chlorophenoxy herbicide",
        "formula": "C8H6Cl2O3",
        "molecular_weight": 221.04,
        "soil_degradation_dt50_typical_days": 6.2,
        "soil_degradation_dt50_field_days": "4 - 29",
        "aqueous_hydrolysis_dt50_days": 180.0,
        "photolysis_dt50_days": 13.0,
        "solubility_mg_l": 311.0,
        "koc_ml_g": 60.0,
        "bioaccumulation_factor": 10.0,
        "ecotoxicity": {
            "honeybees_contact_ld50_ug": "> 100 (Non-toxic)",
            "earthworms_14d_lc50_mg_kg": 350.0,
            "aquatic_daphnia_48h_ec50_mg_l": 25.0,
            "mammalian_oral_ld50_mg_kg": 639.0
        },
        "known_metabolites": [
            {"name": "2,4-Dichlorophenol (2,4-DCP)", "toxicity_relative": "Phytotoxic & ecotoxic intermediate", "enzyme_target": "TfdB (2,4-DCP hydroxylase)"},
            {"name": "3,5-Dichlorocatechol", "toxicity_relative": "Labile intermediate", "enzyme_target": "TfdC (Chlorocatechol 1,2-dioxygenase)"},
            {"name": "Glyoxylate", "toxicity_relative": "Natural metabolite / Krebs cycle intermediate", "enzyme_target": "Endogenous central metabolism"}
        ],
        "primary_degradation_pathway": "Alpha-ketoglutarate-dependent ether bond cleavage by TfdA, followed by successive ring hydroxylation and ortho-cleavage.",
        "environmental_fate_summary": "Rapidly degraded by adapted microbial communities in moist, warm agricultural soils."
    },
    "glyphosate": {
        "ppdb_id": "PPDB-0361",
        "name": "Glyphosate",
        "cas": "1071-83-6",
        "chemical_class": "Organophosphonate",
        "formula": "C3H8NO5P",
        "molecular_weight": 169.07,
        "soil_degradation_dt50_typical_days": 12.0,
        "soil_degradation_dt50_field_days": "3 - 174",
        "aqueous_hydrolysis_dt50_days": 365.0,
        "photolysis_dt50_days": 33.0,
        "solubility_mg_l": 10500.0,
        "koc_ml_g": 2170.0,
        "bioaccumulation_factor": 0.5,
        "ecotoxicity": {
            "honeybees_contact_ld50_ug": "> 100 (Low toxicity)",
            "earthworms_14d_lc50_mg_kg": "> 1000 (Low toxicity)",
            "aquatic_daphnia_48h_ec50_mg_l": 40.0,
            "mammalian_oral_ld50_mg_kg": 5000.0
        },
        "known_metabolites": [
            {"name": "Aminomethylphosphonic acid (AMPA)", "toxicity_relative": "Persistent in soil; strong mineral binding", "enzyme_target": "C-P Lyase / Transaminase"},
            {"name": "Glyoxylate", "toxicity_relative": "Benign central metabolite", "enzyme_target": "Glyoxylate pathway"},
            {"name": "Sarcosine", "toxicity_relative": "Benign natural amino acid derivative", "enzyme_target": "Sarcosine oxidase"}
        ],
        "primary_degradation_pathway": "Dual enzymatic routes: C-N cleavage via glyphosate oxidoreductase (GOX) yielding AMPA, or C-P cleavage via C-P lyase complex yielding sarcosine.",
        "environmental_fate_summary": "Extremely high water solubility yet strongly bound to soil minerals and metal oxides, reducing immediate bioavailability."
    },
    "malathion": {
        "ppdb_id": "PPDB-0428",
        "name": "Malathion",
        "cas": "121-75-5",
        "chemical_class": "Organophosphate",
        "formula": "C10H19O6PS2",
        "molecular_weight": 330.36,
        "soil_degradation_dt50_typical_days": 1.0,
        "soil_degradation_dt50_field_days": "0.5 - 5",
        "aqueous_hydrolysis_dt50_days": 10.0,
        "photolysis_dt50_days": 1.0,
        "solubility_mg_l": 145.0,
        "koc_ml_g": 180.0,
        "bioaccumulation_factor": 4.2,
        "ecotoxicity": {
            "honeybees_contact_ld50_ug": "0.38 (Highly toxic)",
            "earthworms_14d_lc50_mg_kg": 613.0,
            "aquatic_daphnia_48h_ec50_mg_l": 0.0007,
            "mammalian_oral_ld50_mg_kg": 1778.0
        },
        "known_metabolites": [
            {"name": "Malathion monocarboxylic acid (MCA)", "toxicity_relative": "Non-toxic carboxylate", "enzyme_target": "Carboxylesterase"},
            {"name": "Malathion dicarboxylic acid (DCA)", "toxicity_relative": "Non-toxic", "enzyme_target": "Carboxylesterase"},
            {"name": "Malaoxon", "toxicity_relative": "Potent anticholinesterase metabolite", "enzyme_target": "Phosphotriesterase"}
        ],
        "primary_degradation_pathway": "Carboxylesterase-mediated ester hydrolysis rapidly detoxifies to mono- and dicarboxylic acids.",
        "environmental_fate_summary": "Very short persistence in aerobic agricultural soils."
    },
    "carbendazim": {
        "ppdb_id": "PPDB-0105",
        "name": "Carbendazim",
        "cas": "10605-21-7",
        "chemical_class": "Benzimidazole carbamate",
        "formula": "C9H9N3O2",
        "molecular_weight": 191.19,
        "soil_degradation_dt50_typical_days": 40.0,
        "soil_degradation_dt50_field_days": "8 - 120",
        "aqueous_hydrolysis_dt50_days": 350.0,
        "photolysis_dt50_days": 25.0,
        "solubility_mg_l": 8.0,
        "koc_ml_g": 250.0,
        "bioaccumulation_factor": 3.1,
        "ecotoxicity": {
            "honeybees_contact_ld50_ug": "> 50 (Low toxicity)",
            "earthworms_14d_lc50_mg_kg": "5.4 (Toxic to earthworms)",
            "aquatic_daphnia_48h_ec50_mg_l": 0.15,
            "mammalian_oral_ld50_mg_kg": 6400.0
        },
        "known_metabolites": [
            {"name": "2-Aminobenzimidazole (2-AB)", "toxicity_relative": "Moderate persistence", "enzyme_target": "Carbamate hydrolase (CpnA)"},
            {"name": "5-Hydroxy-2-aminobenzimidazole", "toxicity_relative": "Low toxicity", "enzyme_target": "Dioxygenase"}
        ],
        "primary_degradation_pathway": "Hydrolytic cleavage of the methyl carbamate ester linkage to 2-aminobenzimidazole.",
        "environmental_fate_summary": "Moderately persistent; displays potent toxicity toward earthworm Eisenia fetida microfauna."
    },
    "imidacloprid": {
        "ppdb_id": "PPDB-0394",
        "name": "Imidacloprid",
        "cas": "138261-41-3",
        "chemical_class": "Neonicotinoid",
        "formula": "C9H10ClN5O2",
        "molecular_weight": 255.66,
        "soil_degradation_dt50_typical_days": 156.0,
        "soil_degradation_dt50_field_days": "28 - 250",
        "aqueous_hydrolysis_dt50_days": 365.0,
        "photolysis_dt50_days": 0.17,
        "solubility_mg_l": 610.0,
        "koc_ml_g": 247.0,
        "bioaccumulation_factor": 0.61,
        "ecotoxicity": {
            "honeybees_contact_ld50_ug": "0.081 (Extremely toxic to pollinator species)",
            "earthworms_14d_lc50_mg_kg": 10.7,
            "aquatic_daphnia_48h_ec50_mg_l": 85.2,
            "mammalian_oral_ld50_mg_kg": 450.0
        },
        "known_metabolites": [
            {"name": "6-Chloronicotinic acid (6-CNA)", "toxicity_relative": "Persistent aromatic metabolite", "enzyme_target": "CYP450 / Dioxygenase"},
            {"name": "Imidacloprid-olefin", "toxicity_relative": "Retains high insecticidal toxicity", "enzyme_target": "Monooxygenase"},
            {"name": "5-Hydroxy-imidacloprid", "toxicity_relative": "Active metabolite", "enzyme_target": "CYP6G1"}
        ],
        "primary_degradation_pathway": "Nitro reduction, imidazolidine ring hydroxylation, and cleavage of the chloropyridinyl methylene bridge.",
        "environmental_fate_summary": "Highly persistent in covered agricultural soil; systemic uptake poses sustained threat to pollinators."
    }
}

class PPDBConnector(BaseConnector):
    name = "Pesticide Properties Database (PPDB)"
    requires_license = True

    def __init__(self, timeout: float = 12.0):
        super().__init__(timeout)
        self.licensed_data_enabled = PPDB_LICENSED_DATA
        self.data_file_path = PPDB_DATA_FILE
        self._custom_records: Dict[str, Any] = {}
        if self.licensed_data_enabled and self.data_file_path:
            self._load_licensed_file()

    def _load_licensed_file(self):
        p = Path(self.data_file_path)
        if not p.exists():
            logger.warning(f"PPDB data file not found at: {self.data_file_path}")
            return
        try:
            if p.suffix.lower() == ".json":
                data = json.loads(p.read_text(encoding="utf-8"))
                if isinstance(data, dict):
                    self._custom_records = {k.lower(): v for k, v in data.items()}
            elif p.suffix.lower() in [".csv", ".tsv"]:
                delim = "\t" if p.suffix.lower() == ".tsv" else ","
                with open(p, mode="r", encoding="utf-8", errors="ignore") as f:
                    reader = csv.DictReader(f, delimiter=delim)
                    for row in reader:
                        name = row.get("name") or row.get("Name") or row.get("Chemical")
                        if name:
                            self._custom_records[name.strip().lower()] = row
            logger.info(f"Loaded {len(self._custom_records)} records from licensed PPDB dataset.")
        except Exception as exc:
            logger.error(f"Failed to load PPDB dataset: {exc}")

    async def check_status(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "status": "online",
            "licensed_data_loaded": self.licensed_data_enabled and bool(self._custom_records),
            "custom_record_count": len(self._custom_records),
            "benchmark_record_count": len(CURATED_PPDB_BENCHMARKS),
            "mode": "Licensed Dataset Mode" if (self.licensed_data_enabled and self._custom_records) else "Curated Scientific Benchmark Mode",
            "license_attribution": "University of Hertfordshire Pesticide Properties Database (PPDB) / AERU"
        }

    def search_pesticide(self, query: str) -> Optional[Dict[str, Any]]:
        q = query.strip().lower()
        # 1. Check custom licensed records first
        if q in self._custom_records:
            rec = self._custom_records[q]
            rec["provenance"] = self.get_provenance(rec.get("ppdb_id", q), tier="database_annotation")
            return rec

        # 2. Check curated benchmarks
        if q in CURATED_PPDB_BENCHMARKS:
            rec = dict(CURATED_PPDB_BENCHMARKS[q])
            rec["provenance"] = self.get_provenance(rec["ppdb_id"], tier="peer_reviewed")
            return rec

        # 3. Substring match
        for k, v in CURATED_PPDB_BENCHMARKS.items():
            if q in k or q in v.get("cas", "").lower() or q in v.get("formula", "").lower():
                rec = dict(v)
                rec["provenance"] = self.get_provenance(rec["ppdb_id"], tier="peer_reviewed")
                return rec

        return None

    def list_all_benchmarks(self) -> List[Dict[str, Any]]:
        records = []
        for k, v in CURATED_PPDB_BENCHMARKS.items():
            rec = dict(v)
            rec["provenance"] = self.get_provenance(rec["ppdb_id"], tier="peer_reviewed")
            records.append(rec)
        return records

ppdb = PPDBConnector()

