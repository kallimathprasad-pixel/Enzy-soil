from pathlib import Path
import os
from dotenv import load_dotenv

load_dotenv()

BASE_DIR = Path(__file__).resolve().parent

APP_NAME = os.getenv("APP_NAME", "EnzySoil AI")
DATABASE_PATH = Path(os.getenv("DATABASE_PATH", str(BASE_DIR.parent / "data" / "enzysoil.db"))).resolve()

# EnzySoil Language Model (ESLM) Configuration
ESLM_DEFAULT_VARIANT = os.getenv("ESLM_DEFAULT_VARIANT", "eslm-1.5b")
ESLM_DEVICE = os.getenv("ESLM_DEVICE", "metal")
ESLM_MODELS_DIR = Path(os.getenv("ESLM_MODELS_DIR", str(BASE_DIR.parent / "models" / "eslm"))).resolve()
LLM_MODEL = ESLM_DEFAULT_VARIANT

# Backwards compatibility handles for legacy imports
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "").strip()
OPENAI_MODEL = os.getenv("OPENAI_MODEL", "eslm-1.5b")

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
