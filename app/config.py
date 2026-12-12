from pathlib import Path
import os
from dotenv import load_dotenv

load_dotenv()

BASE_DIR = Path(__file__).resolve().parent

APP_NAME = os.getenv("APP_NAME", "EnzySoil AI")
DATABASE_PATH = Path(os.getenv("DATABASE_PATH", str(BASE_DIR.parent / "data" / "enzysoil.db"))).resolve()

# Cloud-First Execution & Local-Compute Disablement Policy
ENZYSOIL_EXECUTION_MODE = os.getenv("ENZYSOIL_EXECUTION_MODE", "cloud_only").strip().lower()
ENZYSOIL_RUNTIME_ROLE = os.getenv("ENZYSOIL_RUNTIME_ROLE", "thin_client").strip().lower()
LOCAL_COMPUTE_DISABLED = True

# Remote Worker & Cloud Compute Endpoints
ENZYSOIL_REMOTE_WORKER_URL = os.getenv("ENZYSOIL_REMOTE_WORKER_URL", "").strip()
ENZYSOIL_REMOTE_GPU_WORKER_URL = os.getenv("ENZYSOIL_REMOTE_GPU_WORKER_URL", "").strip()
GCP_PROJECT_ID = os.getenv("GCP_PROJECT_ID", os.getenv("GOOGLE_CLOUD_PROJECT", "")).strip()
GCP_REGION = os.getenv("GCP_REGION", "us-central1").strip()
GCP_CLOUD_TASKS_QUEUE = os.getenv("GCP_CLOUD_TASKS_QUEUE", "").strip()
CLOUD_SQL_DSN = os.getenv("CLOUD_SQL_DSN", os.getenv("DATABASE_URL", "")).strip()
GCS_ARTIFACTS_BUCKET = os.getenv("GCS_ARTIFACTS_BUCKET", "").strip()

# Disabled legacy ESLM handles (kept only so legacy imports fail closed safely)
ESLM_DEFAULT_VARIANT = "disabled"
ESLM_DEVICE = "disabled"
ESLM_MODELS_DIR = Path(os.getenv("ESLM_MODELS_DIR", str(BASE_DIR.parent / "models" / "eslm"))).resolve()

# Cloud LLM Foundation Model Configuration (Zero Local / Rule-Based Fallback)
CLOUD_LLM_PROVIDER = os.getenv("CLOUD_LLM_PROVIDER", "auto").strip().lower()
VERTEX_AI_PROJECT = os.getenv("VERTEX_AI_PROJECT", GCP_PROJECT_ID).strip()
VERTEX_AI_LOCATION = os.getenv("VERTEX_AI_LOCATION", "us-central1").strip()
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "").strip()
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-2.5-flash").strip()
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "").strip()
OPENAI_MODEL = os.getenv("OPENAI_MODEL", "gpt-4.1-mini").strip()
ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY", "").strip()
ANTHROPIC_MODEL = os.getenv("ANTHROPIC_MODEL", "claude-3-5-sonnet-latest").strip()
LLM_MODEL = os.getenv(
    "ENZYSOIL_CLOUD_MODEL",
    os.getenv("LLM_MODEL", GEMINI_MODEL if (GEMINI_API_KEY or VERTEX_AI_PROJECT) else OPENAI_MODEL),
).strip()

REQUEST_TIMEOUT_SECONDS = max(3, min(int(os.getenv("REQUEST_TIMEOUT_SECONDS", "15")), 60))
MAX_SEARCH_RESULTS = max(1, min(int(os.getenv("MAX_SEARCH_RESULTS", "8")), 20))

# Scientific Database Credentials & Flags (Kept active for data enrichment)
CHEMSPIDER_API_KEY = os.getenv("CHEMSPIDER_API_KEY", "").strip()
BRENDA_EMAIL = os.getenv("BRENDA_EMAIL", "").strip()
BRENDA_PASSWORD = os.getenv("BRENDA_PASSWORD", "").strip()
PPDB_LICENSED_DATA = os.getenv("PPDB_LICENSED_DATA", "false").strip().lower() in ("true", "1", "yes")
PPDB_DATA_FILE = os.getenv("PPDB_DATA_FILE", "").strip()
KEGG_ENABLED = os.getenv("KEGG_ENABLED", "true").strip().lower() in ("true", "1", "yes")
PUBMED_EMAIL = os.getenv("PUBMED_EMAIL", "research@enzysoil.ai").strip()
NCBI_API_KEY = os.getenv("NCBI_API_KEY", "").strip()
