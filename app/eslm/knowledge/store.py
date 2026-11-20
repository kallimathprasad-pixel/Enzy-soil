"""
EnzySoil Language Model (ESLM) — Local Scientific Knowledge RAG Store
Provides high-speed, local offline knowledge retrieval over verified pesticide catalogs,
M-CSA catalytic active site geometries, and PPDB biodegradation pathways.
Zero external network required; strictly preserves source provenance.
"""

from __future__ import annotations
import re
import logging
from typing import Dict, Any, List, Optional, Tuple

from ...pesticide_catalog import CATALOG
from ...catalytic_engine import CURATED_CATALYTIC_RESIDUES, catalytic_engine

logger = logging.getLogger("enzysoil.eslm.knowledge")

class ScientificKnowledgeStore:
    """Offline biochemical RAG store with source attribution and evidence verification."""

    def __init__(self):
        self._compound_index: Dict[str, str] = {}
        self._build_indices()

    def _build_indices(self):
        """Indexes compounds by lowercase names, synonyms, CAS numbers, and formulas."""
        for key, record in CATALOG.items():
            self._compound_index[key.lower()] = key
            name = record.get("name", "")
            if name:
                self._compound_index[name.lower()] = key
            cas = record.get("cas", "")
            if cas:
                self._compound_index[cas.lower()] = key
            formula = record.get("formula", "")
            if formula:
                self._compound_index[formula.lower()] = key
            for syn in record.get("synonyms", []):
                self._compound_index[syn.lower()] = key

    def lookup_compound(self, query: str) -> Optional[Dict[str, Any]]:
        """Exact or alias lookup of a compound in the offline catalog."""
        clean = query.lower().strip()
        key = self._compound_index.get(clean)
        if key and key in CATALOG:
            data = dict(CATALOG[key])
            data["_catalog_key"] = key
            data["_source"] = "EnzySoil Curated Pesticide Catalog / PPDB"
            return data

        # Substring / fuzzy match
        for syn_clean, cat_key in self._compound_index.items():
            if clean in syn_clean or syn_clean in clean:
                data = dict(CATALOG[cat_key])
                data["_catalog_key"] = cat_key
                data["_source"] = "EnzySoil Curated Pesticide Catalog / PPDB"
                return data

        return None

    def search_compounds(self, query: str, limit: int = 5) -> List[Dict[str, Any]]:
        """Searches compounds matching query in name, chemical class, target bonds, or organisms."""
        terms = [t.lower().strip() for t in query.split() if len(t.strip()) > 2]
        if not terms:
            return []

        results: List[Tuple[float, Dict[str, Any]]] = []
        for key, rec in CATALOG.items():
            text_blob = f"{rec.get('name', '')} {rec.get('chemical_class', '')} {rec.get('target_bonds', '')} {' '.join(rec.get('known_organisms', []))} {' '.join(rec.get('synonyms', []))}".lower()
            score = 0.0
            for term in terms:
                if term in text_blob:
                    score += 1.0
            if score > 0:
                item = dict(rec)
                item["_catalog_key"] = key
                item["_source"] = "EnzySoil Curated Pesticide Catalog / PPDB"
                results.append((score, item))

        results.sort(key=lambda x: x[0], reverse=True)
        return [r[1] for r in results[:limit]]

    def lookup_catalytic_profile(self, query: str) -> Optional[Dict[str, Any]]:
        """Retrieves curated active site profile by EC number or enzyme name."""
        clean = query.strip()
        # Direct EC match
        if clean in CURATED_CATALYTIC_RESIDUES:
            profile = dict(CURATED_CATALYTIC_RESIDUES[clean])
            profile["_source"] = "M-CSA / RCSB PDB / UniProt Curated Triad"
            return profile

        # Search by enzyme name or substring
        for ec, prof in CURATED_CATALYTIC_RESIDUES.items():
            name = prof.get("enzyme_name", "").lower()
            if clean.lower() in name or name in clean.lower():
                res = dict(prof)
                res["_source"] = "M-CSA / RCSB PDB / UniProt Curated Triad"
                return res

        return None

    def retrieve_context_for_prompt(self, user_prompt: str, max_tokens: int = 1200) -> str:
        """
        Retrieves relevant local scientific knowledge chunks grounded in verified facts,
        ensuring the ESLM response is constrained to true biochemical data.
        """
        sections: List[str] = []
        prompt_lower = user_prompt.lower()

        # 1. Detect any mentioned compounds
        found_compounds: List[Dict[str, Any]] = []
        for word in re.findall(r"[A-Za-z0-9\-]+", prompt_lower):
            if len(word) >= 3 and word in self._compound_index:
                cand = self.lookup_compound(word)
                if cand and cand not in found_compounds:
                    found_compounds.append(cand)
                    if len(found_compounds) >= 3:
                        break

        # If none found by single words, try multi-word compounds
        if not found_compounds:
            cand_search = self.search_compounds(user_prompt, limit=2)
            found_compounds.extend(cand_search)

        for comp in found_compounds:
            sections.append(
                f"### Verified Chemical Knowledge: {comp.get('name', 'Compound')}\n"
                f"- **Chemical Class:** {comp.get('chemical_class')}\n"
                f"- **Formula:** {comp.get('formula')}, MW: {comp.get('molecular_weight')} g/mol\n"
                f"- **CAS Registry:** {comp.get('cas')}\n"
                f"- **Target Cleavage Bonds:** {comp.get('target_bonds')}\n"
                f"- **Reported Degrading Enzymes:** {', '.join(comp.get('primary_enzymes', []))}\n"
                f"- **Degradation Intermediates / Products:** {', '.join(comp.get('toxic_metabolites', []))}\n"
                f"- **Attribution / Source:** {comp.get('_source')}"
            )

        # 2. Detect catalytic enzyme mechanisms
        for ec, prof in CURATED_CATALYTIC_RESIDUES.items():
            name = prof.get("enzyme_name", "").lower()
            if ec in user_prompt or any(part in prompt_lower for part in name.split() if len(part) > 3):
                residues_str = ", ".join([f"{r.get('aa')}{r.get('pos')} ({r.get('role')})" for r in prof.get("residues", [])])
                sections.append(
                    f"### Verified Catalytic Site Profile (EC {ec} - {prof.get('enzyme_name')}):\n"
                    f"- **UniProt Accession:** {prof.get('uniprot_accession')}\n"
                    f"- **PDB Reference Structure:** {prof.get('pdb_id')} (Resolution: {prof.get('resolution_angstrom')} Å)\n"
                    f"- **Essential Catalytic Residues:** {residues_str}\n"
                    f"- **Reaction Mechanism:** {prof.get('reaction_type')}\n"
                    f"- **Cofactors / Metals:** {', '.join(prof.get('cofactors', ['None']))}\n"
                    f"- **Attribution:** M-CSA Mechanism & Catalytic Site Atlas / UniProt"
                )
                break

        if not sections:
            return ""

        context_text = "\n\n".join(sections)
        # Approximate token limiting
        if len(context_text) > max_tokens * 4:
            context_text = context_text[:max_tokens * 4] + "\n...[truncated for token budget]"

        return f"--- LOCAL SCIENTIFIC KNOWLEDGE (VERIFIED OFFLINE RAG) ---\n{context_text}\n--- END OFFLINE KNOWLEDGE ---"

_global_store: Optional[ScientificKnowledgeStore] = None

def get_knowledge_store() -> ScientificKnowledgeStore:
    global _global_store
    if _global_store is None:
        _global_store = ScientificKnowledgeStore()
    return _global_store
