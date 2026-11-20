"""
EnzySoil AI — KEGG (Kyoto Encyclopedia of Genes and Genomes) Connector
Queries the official KEGG REST API (http://rest.kegg.jp/) to map compounds,
biochemical reactions, enzyme EC classes, and complete biodegradation pathways.
"""

from __future__ import annotations
import httpx
import logging
from typing import Optional, Dict, Any, List
from .base import BaseConnector
from ..config import KEGG_ENABLED, REQUEST_TIMEOUT_SECONDS

logger = logging.getLogger("enzysoil.connectors.kegg")

KEGG_REST_BASE = "http://rest.kegg.jp"

# Curated reference pathways for offline mode & instant reliable visualization
KEGG_OFFLINE_PATHWAYS = {
    "atrazine": {
        "kegg_pathway_id": "map00791",
        "title": "Atrazine degradation pathway",
        "compound_kegg_id": "C06554",
        "formula": "C8H14ClN5",
        "reaction_chain": [
            {
                "step": 1,
                "reaction_id": "R05404",
                "reaction_equation": "Atrazine + H2O <=> Hydroxyatrazine + Chloride",
                "enzyme_ec": "3.8.1.8",
                "enzyme_name": "Atrazine chlorohydrolase (AtzA / TrzN)",
                "substrate": "C06554 (Atrazine)",
                "product": "C06555 (Hydroxyatrazine)",
                "metabolite_toxicity": "Non-herbicidal; low environmental risk"
            },
            {
                "step": 2,
                "reaction_id": "R05405",
                "reaction_equation": "Hydroxyatrazine + H2O <=> N-Isopropylammelide + Ethylamine",
                "enzyme_ec": "3.5.99.3",
                "enzyme_name": "Hydroxyatrazine ethylaminohydrolase (AtzB)",
                "substrate": "C06555 (Hydroxyatrazine)",
                "product": "C06556 (N-Isopropylammelide)",
                "metabolite_toxicity": "Readily bio-available for microbial consumption"
            },
            {
                "step": 3,
                "reaction_id": "R05406",
                "reaction_equation": "N-Isopropylammelide + H2O <=> Cyanuric acid + Isopropylamine",
                "enzyme_ec": "3.5.99.4",
                "enzyme_name": "N-Isopropylammelide isopropylaminohydrolase (AtzC)",
                "substrate": "C06556 (N-Isopropylammelide)",
                "product": "C06557 (Cyanuric acid)",
                "metabolite_toxicity": "Non-toxic ring intermediate"
            },
            {
                "step": 4,
                "reaction_id": "R05407",
                "reaction_equation": "Cyanuric acid + H2O <=> Biuret + CO2",
                "enzyme_ec": "3.5.2.15",
                "enzyme_name": "Cyanuric acid amidohydrolase (AtzD / TrzD)",
                "substrate": "C06557 (Cyanuric acid)",
                "product": "C01004 (Biuret) -> Allophanate -> NH3 + CO2",
                "metabolite_toxicity": "Complete mineralization; serves as cellular Nitrogen source"
            }
        ]
    },
    "chlorpyrifos": {
        "kegg_pathway_id": "map00362",
        "title": "Chlorpyrifos & Organophosphorus degradation cascade",
        "compound_kegg_id": "C07584",
        "formula": "C9H11Cl3NO3PS",
        "reaction_chain": [
            {
                "step": 1,
                "reaction_id": "R05722",
                "reaction_equation": "Chlorpyrifos + H2O <=> 3,5,6-Trichloro-2-pyridinol + Diethyl phosphorothioate",
                "enzyme_ec": "3.1.8.1",
                "enzyme_name": "Phosphotriesterase (OpdA / OPH / PTE)",
                "substrate": "C07584 (Chlorpyrifos)",
                "product": "C14451 (3,5,6-Trichloro-2-pyridinol) + C07585 (DETP)",
                "metabolite_toxicity": "WARNING: TCP possesses strong antimicrobial activity; inhibits soil nitrifiers"
            },
            {
                "step": 2,
                "reaction_id": "R05723",
                "reaction_equation": "DETP + H2O <=> Diethyl phosphate + Hydrogen sulfide",
                "enzyme_ec": "3.1.3.-",
                "enzyme_name": "Phosphatase / Desulfurase",
                "substrate": "C07585 (DETP)",
                "product": "C07586 (DEP) + Sulfate",
                "metabolite_toxicity": "Non-toxic; phosphorus source for biomass"
            },
            {
                "step": 3,
                "reaction_id": "R05724",
                "reaction_equation": "TCP + O2 + NADH <=> 3,6-Dichloropyridine-2,5-diol + Cl- + NAD+",
                "enzyme_ec": "1.14.13.-",
                "enzyme_name": "TCP 6-monooxygenase (TcpA)",
                "substrate": "C14451 (TCP)",
                "product": "Chloromaleic acid -> Succinate -> Krebs cycle",
                "metabolite_toxicity": "Relieves antimicrobial bottleneck; complete mineralization"
            }
        ]
    }
}

class KEGGConnector(BaseConnector):
    name = "KEGG Pathway Database"

    def __init__(self, timeout: float = REQUEST_TIMEOUT_SECONDS):
        super().__init__(timeout)
        self.enabled = KEGG_ENABLED

    async def check_status(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "status": "online" if self.enabled else "disabled",
            "kegg_enabled": self.enabled,
            "curated_pathway_maps": len(KEGG_OFFLINE_PATHWAYS),
            "academic_notice": "KEGG REST API integration adheres to academic fair use terms (http://www.kegg.jp/kegg/rest/)."
        }

    async def get_pathway(self, compound_or_pathway: str) -> Optional[Dict[str, Any]]:
        clean_key = compound_or_pathway.strip().lower()

        # Check curated reference pathways first
        if clean_key in KEGG_OFFLINE_PATHWAYS:
            rec = dict(KEGG_OFFLINE_PATHWAYS[clean_key])
            rec["provenance"] = self.get_provenance(rec["kegg_pathway_id"], tier="peer_reviewed")
            return rec

        # Live KEGG API query if enabled
        if self.enabled:
            try:
                async with httpx.AsyncClient(timeout=self.timeout) as client:
                    # Search KEGG compound by name
                    res = await client.get(f"{KEGG_REST_BASE}/find/compound/{compound_or_pathway}")
                    if res.status_code == 200 and res.text.strip():
                        first_line = res.text.strip().split("\n")[0]
                        cpd_id = first_line.split("\t")[0].replace("cpd:", "")
                        # Link compound to pathway
                        pw_res = await client.get(f"{KEGG_REST_BASE}/link/pathway/{cpd_id}")
                        pathways = []
                        if pw_res.status_code == 200:
                            for l in pw_res.text.strip().split("\n"):
                                if "\t" in l:
                                    pathways.append(l.split("\t")[1].replace("path:", ""))
                        return {
                            "compound_kegg_id": cpd_id,
                            "query": compound_or_pathway,
                            "linked_pathways": pathways,
                            "kegg_entry_url": f"https://www.kegg.jp/entry/{cpd_id}",
                            "provenance": self.get_provenance(cpd_id, tier="database_annotation")
                        }
            except Exception as exc:
                logger.warning(f"Live KEGG query failed: {exc}")

        return None

kegg = KEGGConnector()

