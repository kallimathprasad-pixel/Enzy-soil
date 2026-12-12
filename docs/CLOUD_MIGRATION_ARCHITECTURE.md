# EnzySoil AI — Cloud-Only Google Cloud Architecture

## 1. MacBook Local Compute Removal Guarantees

EnzySoil AI enforces a strict split between the developer MacBook (`thin_client`) and remote cloud infrastructure (`cloud_worker`):

- **Blocked on Workstation Hardware (`app/cloud_guard.py`):**
  - `LocalMetalEngine`, `llama-cpp-python`, GGUF loading, MLX LoRA training (`train_lora.py`), `sysctl`/`vm_stat`/`ps` OS telemetry (`app/eslm/diagnostics.py`), and `ESLMInferenceEngine` are permanently disabled (`LocalComputeBlockedError` / HTTP `410`).
  - Loopback/local model URLs (`localhost`, `127.0.0.1`, `0.0.0.0`, `::1`, `*.local`, e.g., Ollama on `:11434`) are rejected by `validate_remote_url`.
  - Cloud-to-local and cloud-to-rule-based fallbacks (`RuleBasedProvider`, `DeterministicScientificEngine`, `fallback_data_generator`, `except Exception: pass` AI fallbacks) are removed; unavailable cloud AI services fail explicitly with `CloudServiceUnavailableError` / HTTP `503`.
  - Async job submissions (`app/jobs.py`) never launch heavy `asyncio.create_task` compute on macOS; without `ENZYSOIL_REMOTE_WORKER_URL`, jobs record `status: "queued_cloud_unavailable"` (`executed_locally: false`).

## 2. Recommended Google Cloud Service Mapping

| Workload | Google Cloud Service | Notes |
| :--- | :--- | :--- |
| FastAPI Web API & Thin UI | **Google Cloud Run** (`Dockerfile.api`) | Scale-to-zero HTTP API with `ENZYSOIL_RUNTIME_ROLE=cloud_worker` |
| Cloud LLM Reasoning | **Vertex AI (Gemini)** / OpenAI / Anthropic | Keys and tokens managed in **Secret Manager** |
| Async Job Queueing | **Cloud Tasks** | Dispatches long-running analyses and retry policies |
| CPU Batch Chemistry & Validation | **Cloud Run Jobs** (`Dockerfile.worker`) | Runs RDKit, Biopython, BLAST+, MMseqs2, and 889-pesticide sweeps |
| De Novo GPU Design & Docking | **Google Cloud Batch** (NVIDIA L4 GPU) | Isolated GPU containers for RFdiffusion, ProteinMPNN, ESMFold, GROMACS |
| Database & Run Persistence | **Cloud SQL for PostgreSQL** | Loaded via `scripts/migrate_sqlite_to_cloud_sql.py` from `data/enzysoil.db` |
| Scientific Artifacts & Backups | **Google Cloud Storage (GCS)** | PDB/CIF structures, FASTA exports, and SQLite snapshots |
| Automated Test Runners (CI/CD) | **Cloud Build** (`cloudbuild.yaml`) / **GitHub Actions** | Executes full `pytest` regression suites off the MacBook |
