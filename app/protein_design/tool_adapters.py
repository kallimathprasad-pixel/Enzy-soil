"""
EnzySoil AI — Computational Protein Design Tool Adapters
Provides an extensible adapter architecture for established structural biology and molecular modeling tools:
BLAST+, MMseqs2, AlphaFold, ColabFold, ESMFold, ProteinMPNN, RFdiffusion, Rosetta, AutoDock Vina, GROMACS, RDKit.
Accurately reports environment availability, licenses, required binaries, and fallback computational models.
"""

from __future__ import annotations
import shutil
import importlib.util
from typing import Dict, Any, List
from ..cloud_guard import is_cloud_worker_runtime

class ToolAdapterRegistry:
    """Manages external and integrated computational protein design tools."""

    TOOLS_CONFIG = [
        {
            "tool_id": "rdkit",
            "name": "RDKit Cheminformatics",
            "category": "Cheminformatics & Molecular Descriptors",
            "binary": None,
            "python_module": "rdkit",
            "license": "BSD-3-Clause (Open Source)",
            "purpose": "Molecular sanitization, 2D/3D conformation generation, substructure search, and scissile bond determination."
        },
        {
            "tool_id": "blast_plus",
            "name": "NCBI BLAST+",
            "category": "Sequence Homology & Alignment",
            "binary": "blastp",
            "python_module": None,
            "license": "Public Domain (US Government)",
            "purpose": "Local sequence similarity alignment against curated pesticide hydrolase databases."
        },
        {
            "tool_id": "mmseqs2",
            "name": "MMseqs2",
            "category": "Ultra-fast Sequence Search & Clustering",
            "binary": "mmseqs",
            "python_module": None,
            "license": "GPLv3",
            "purpose": "High-throughput environmental metagenomic sequence clustering and homolog identification."
        },
        {
            "tool_id": "esmfold",
            "name": "ESMFold (Meta AI)",
            "category": "Fast Protein Structure Prediction",
            "binary": None,
            "python_module": "esm",
            "license": "MIT (Open Weights)",
            "purpose": "Atomic-level 3D tertiary structure prediction directly from engineered amino acid sequences."
        },
        {
            "tool_id": "alphafold",
            "name": "AlphaFold2 / ColabFold",
            "category": "High-Accuracy Structure Prediction",
            "binary": "colabfold_batch",
            "python_module": None,
            "license": "Apache 2.0 (Model parameters: CC-BY-4.0)",
            "purpose": "De novo high-precision protein fold prediction with residue-level pLDDT confidence scoring."
        },
        {
            "tool_id": "protein_mpnn",
            "name": "ProteinMPNN",
            "category": "Deep Learning Inverse Protein Folding",
            "binary": None,
            "python_module": "protein_mpnn",
            "license": "MIT (Open Source)",
            "purpose": "Inverse folding sequence generation conditioned on target catalytic active-site backbones."
        },
        {
            "tool_id": "rfdiffusion",
            "name": "RFdiffusion",
            "category": "Generative De Novo Backbone Design",
            "binary": "rfdiffusion",
            "python_module": None,
            "license": "BSD-3-Clause",
            "purpose": "Generative diffusion modeling of bespoke de novo protein backbones around catalytic coordinates."
        },
        {
            "tool_id": "rosetta",
            "name": "Rosetta Macromolecular Modeling",
            "category": "All-Atom Energy Minimization & Mutagenesis",
            "binary": "rosetta_scripts",
            "python_module": None,
            "license": "Rosetta Commons Academic / Commercial License",
            "purpose": "All-atom energy refinement, ddG stability prediction, and rotamer packing."
        },
        {
            "tool_id": "autodock_vina",
            "name": "AutoDock Vina",
            "category": "Molecular Docking & Affinity Scoring",
            "binary": "vina",
            "python_module": None,
            "license": "Apache 2.0",
            "purpose": "Grid-based molecular docking of xenobiotic pesticide ligands into catalytic pockets."
        },
        {
            "tool_id": "gromacs",
            "name": "GROMACS Molecular Dynamics",
            "category": "All-Atom Molecular Dynamics Simulation",
            "binary": "gmx",
            "python_module": None,
            "license": "LGPLv2.1",
            "purpose": "Nanosecond-scale all-atom explicit solvent molecular dynamics to confirm active-site loop flexibility."
        },
        {
            "tool_id": "foldx",
            "name": "FoldX Empirical Force Field",
            "category": "Thermodynamic Mutational ddG Profiling",
            "binary": "foldx",
            "python_module": None,
            "license": "FoldX Academic / Commercial License",
            "purpose": "All-atom thermodynamic DeltaDeltaG free energy calculation of candidate amino acid substitutions."
        },
        {
            "tool_id": "clustal_omega",
            "name": "Clustal Omega / MSA",
            "category": "Multiple Sequence Alignment & Conservation",
            "binary": "clustalo",
            "python_module": None,
            "license": "GPLv2 (Open Source)",
            "purpose": "Multiple sequence alignment to map catalytic residue conservation across homologous enzyme families."
        },
        {
            "tool_id": "hmmer",
            "name": "HMMER Sequence Domain Analysis",
            "category": "Hidden Markov Model Profile Search",
            "binary": "hmmscan",
            "python_module": None,
            "license": "BSD-3-Clause",
            "purpose": "Pfam domain mapping to verify amidohydrolase, TIM-barrel, and metallo-beta-lactamase core signatures."
        },
        {
            "tool_id": "orca_qmmm",
            "name": "ORCA Quantum Chemistry & QM/MM",
            "category": "Transition-State Barrier & Electronic Structure",
            "binary": "orca",
            "python_module": None,
            "license": "Academic Free License (Max Planck Institute)",
            "purpose": "Density Functional Theory (DFT) and hybrid QM/MM modeling of nucleophilic attack transition-state activation energy."
        }
    ]

    def get_tool_statuses(self) -> List[Dict[str, Any]]:
        """Report computational tool status truthfully; probe only inside cloud worker containers."""
        cloud_worker = is_cloud_worker_runtime()
        statuses = []
        for t in self.TOOLS_CONFIG:
            is_installed = False
            details = ""

            if not cloud_worker:
                is_installed = False
                details = (
                    "Local MacBook execution disabled. Runs exclusively inside Google Cloud Batch / "
                    "Cloud Run Jobs worker containers."
                )
            elif t["python_module"]:
                spec = importlib.util.find_spec(t["python_module"])
                if spec is not None:
                    is_installed = True
                    details = f"Python package '{t['python_module']}' detected in remote cloud worker."
                else:
                    details = f"Python package '{t['python_module']}' not installed in worker container."
            elif t["binary"]:
                which_bin = shutil.which(t["binary"])
                if which_bin:
                    is_installed = True
                    details = f"Executable found at {which_bin} in remote cloud worker."
                else:
                    details = f"Binary '{t['binary']}' not found in remote worker PATH."

            statuses.append({
                "tool_id": t["tool_id"],
                "name": t["name"],
                "category": t["category"],
                "operational": is_installed,
                "local_execution_blocked": not cloud_worker,
                "status": (
                    "Ready (Cloud Worker)"
                    if is_installed
                    else ("Disabled Locally (Cloud Worker Required)" if not cloud_worker else "Not Installed in Cloud Worker")
                ),
                "license": t["license"],
                "purpose": t["purpose"],
                "environment_details": details,
                "fallback_available": False,
                "activation_instructions": (
                    "Deploy Dockerfile.worker to Cloud Run Jobs / Cloud Batch and configure ENZYSOIL_REMOTE_WORKER_URL."
                    if not cloud_worker
                    else (
                        "Operational."
                        if is_installed
                        else f"Include {t['python_module'] or t['binary']} in cloud worker container image."
                    )
                ),
            })
        return statuses

tool_registry = ToolAdapterRegistry()

