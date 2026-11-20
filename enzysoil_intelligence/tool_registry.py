from __future__ import annotations
from dataclasses import dataclass, asdict
import shutil

@dataclass
class ToolStatus:
    name: str
    executable: str
    available: bool
    path: str | None
    note: str

DEFAULT_TOOLS = {
    "blastp": ("blastp", "Sequence similarity search; requires a suitable database."),
    "mmseqs": ("mmseqs", "Fast sequence search and clustering; requires configured databases."),
    "vina": ("vina", "Molecular docking; requires prepared receptor and ligand files."),
    "gromacs": ("gmx", "Molecular dynamics; requires validated input topologies."),
    "rosetta": ("rosetta_scripts", "Rosetta availability varies by installation and licence."),
}

def inspect_tools() -> list[dict]:
    results = []
    for name, (executable, note) in DEFAULT_TOOLS.items():
        path = shutil.which(executable)
        results.append(asdict(ToolStatus(name, executable, bool(path), path, note)))
    return results
