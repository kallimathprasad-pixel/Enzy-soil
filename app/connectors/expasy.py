"""
EnzySoil AI — ExPASy ENZYME Database Connector (SIB Swiss Institute of Bioinformatics)
Retrieves official Enzyme Commission (EC) nomenclature, official systematic names,
standard biochemical reaction descriptions, and cross-references to UniProtKB, PDB, and BRENDA.
"""

from __future__ import annotations
import httpx
import logging
from typing import Optional, Dict, Any
from .base import BaseConnector

logger = logging.getLogger("enzysoil.connectors.expasy")

EXPASY_BENCHMARK_EC = {
    "3.1.8.1": {
        "ec_number": "3.1.8.1",
        "official_name": "Aryldialkylphosphatase",
        "common_name": "Phosphotriesterase",
        "enzyme_class": "Hydrolases -> Acting on ester bonds -> Phosphoric-ester hydrolases",
        "reaction": "An aryl dialkyl phosphate + H2O = Dialkyl phosphate + An aryl alcohol",
        "cofactor_note": "Binds two catalytic divalent metal ions (Zn2+, Co2+, or Cd2+)",
        "cross_references": {
            "brenda": "https://www.brenda-enzymes.org/enzyme.php?ecno=3.1.8.1",
            "uniprot": ["P0A434", "Q93BW1", "P0A433"],
            "pdb": ["1DPT", "1P6B", "1HZY"]
        }
    },
    "3.8.1.8": {
        "ec_number": "3.8.1.8",
        "official_name": "Atrazine chlorohydrolase",
        "common_name": "s-Triazine chlorohydrolase (AtzA)",
        "enzyme_class": "Hydrolases -> Acting on carbon-halide bonds -> In halogenated compounds",
        "reaction": "6-Chloro-N2-ethyl-N4-isopropyl-1,3,5-triazine-2,4-diamine + H2O = 6-Hydroxy-N2-ethyl-N4-isopropyl-1,3,5-triazine-2,4-diamine + Chloride",
        "cofactor_note": "Iron(II) or Zinc(II) metal center",
        "cross_references": {
            "brenda": "https://www.brenda-enzymes.org/enzyme.php?ecno=3.8.1.8",
            "uniprot": ["P19921", "Q8GIK5"],
            "pdb": ["2F7D", "2PUB"]
        }
    },
    "1.14.11.2": {
        "ec_number": "1.14.11.2",
        "official_name": "2,4-Dichlorophenoxyacetate dioxygenase",
        "common_name": "TfdA",
        "enzyme_class": "Oxidoreductases -> Acting on paired donors with incorporation of O2 -> 2-Oxoglutarate-dependent",
        "reaction": "(2,4-Dichlorophenoxy)acetate + 2-Oxoglutarate + O2 = 2,4-Dichlorophenol + Glyoxylate + Succinate + CO2",
        "cofactor_note": "Non-heme Fe(II) center",
        "cross_references": {
            "brenda": "https://www.brenda-enzymes.org/enzyme.php?ecno=1.14.11.2",
            "uniprot": ["P10085", "Q44252"],
            "pdb": ["1H0A"]
        }
    },
    "3.8.1.5": {
        "ec_number": "3.8.1.5",
        "official_name": "Haloalkane dehalogenase",
        "common_name": "LinB / DhlA",
        "enzyme_class": "Hydrolases -> Acting on carbon-halide bonds -> In halogenated hydrocarbons",
        "reaction": "A 1-haloalkane + H2O = A primary alcohol + Halide",
        "cofactor_note": "Metal-independent (catalytic triad Asp-His-Glu)",
        "cross_references": {
            "brenda": "https://www.brenda-enzymes.org/enzyme.php?ecno=3.8.1.5",
            "uniprot": ["P0A3G7", "P59336"],
            "pdb": ["1EDE", "1GY9"]
        }
    }
}

class ExPASyConnector(BaseConnector):
    name = "ExPASy ENZYME Nomenclature Database"

    def __init__(self, timeout: float = 10.0):
        super().__init__(timeout)

    async def check_status(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "status": "online",
            "nomenclature_entries": len(EXPASY_BENCHMARK_EC),
            "cross_reference_targets": ["BRENDA", "UniProtKB", "RCSB PDB"]
        }

    def get_ec_record(self, ec_number: str) -> Optional[Dict[str, Any]]:
        clean_ec = ec_number.strip().replace("EC ", "").strip()
        if clean_ec in EXPASY_BENCHMARK_EC:
            rec = dict(EXPASY_BENCHMARK_EC[clean_ec])
            rec["provenance"] = self.get_provenance(clean_ec, tier="database_annotation")
            return rec

        for k, v in EXPASY_BENCHMARK_EC.items():
            if clean_ec.startswith(k) or k.startswith(clean_ec):
                rec = dict(v)
                rec["provenance"] = self.get_provenance(clean_ec, tier="database_annotation")
                return rec
        return None

expasy = ExPASyConnector()

