from __future__ import annotations

import shutil
from dataclasses import asdict, dataclass

from app.cloud_guard import is_cloud_worker_runtime


@dataclass
class ToolStatus:
    name: str
    executable: str
    available: bool
    path: str | None
    note: str


DEFAULT_TOOLS = {
    "blastp": ("blastp", "Sequence similarity search; runs in remote Cloud Batch/Run Jobs worker."),
    "mmseqs": ("mmseqs", "Fast sequence search and clustering; runs in remote Cloud Batch/Run Jobs worker."),
    "vina": ("vina", "Molecular docking; runs in remote Cloud Batch/Run Jobs worker."),
    "gromacs": ("gmx", "Molecular dynamics; runs in remote Cloud Batch GPU worker."),
    "rosetta": ("rosetta_scripts", "Rosetta macromolecular modeling; runs in remote Cloud Batch worker."),
}


def inspect_tools() -> list[dict]:
    cloud_worker = is_cloud_worker_runtime()
    results = []
    for name, (executable, note) in DEFAULT_TOOLS.items():
        if not cloud_worker:
            results.append(
                asdict(
                    ToolStatus(
                        name=name,
                        executable=executable,
                        available=False,
                        path=None,
                        note=f"Local execution disabled on workstation. {note}",
                    )
                )
            )
        else:
            path = shutil.which(executable)
            results.append(asdict(ToolStatus(name, executable, bool(path), path, note)))
    return results
