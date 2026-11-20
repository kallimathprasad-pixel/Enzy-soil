"""
EnzySoil AI — Scientific Database Connectors Package
Unified interfaces for PPDB, ChemSpider, RCSB PDB, BRENDA, KEGG, M-CSA, ExPASy, and AlphaFold.
"""

from .ppdb import ppdb
from .chemspider import chemspider
from .rcsb_pdb import rcsb_pdb
from .brenda import brenda
from .kegg import kegg
from .mcsa import mcsa
from .expasy import expasy
from .alphafold import alphafold
from .registry import get_all_connector_statuses, query_cross_database

__all__ = [
    "ppdb",
    "chemspider",
    "rcsb_pdb",
    "brenda",
    "kegg",
    "mcsa",
    "expasy",
    "alphafold",
    "get_all_connector_statuses",
    "query_cross_database"
]

