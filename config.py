# ================================================================
# MedCore Analytics | St. Aurelius General Hospital
# The Darko Method 2026
#
# Reads settings from .env — never stores credentials directly.
# ================================================================
 
import os, pathlib, logging
from dotenv import load_dotenv
 
load_dotenv()
 
# ── Schema / identity ──────────────────────────────────────────
SCHEMA         = os.getenv("SCHEMA",         "healthcare")
LEARNER_SCHEMA = os.getenv("LEARNER_SCHEMA", "learner_41")
 
# ── Paths ──────────────────────────────────────────────────────
PROJECT_ROOT = pathlib.Path(__file__).resolve().parent
DATA_DIR     = PROJECT_ROOT / "data"
SQL_DIR      = PROJECT_ROOT / "sql"
DATA_DIR.mkdir(exist_ok=True)
 
RAW_DATA_PATH = DATA_DIR / "raw-data.csv"
 
# ── Database connection ────────────────────────────────────────
# DB_URL is set in .env as:
#   DB_URL=postgresql+psycopg2://user:password@host:5432/dbname
DB_URL = os.getenv("DB_URL", "")
 
try:
    from sqlalchemy import create_engine, text
    if not DB_URL:
        raise ValueError("DB_URL not set. Check your .env file.")
    engine = create_engine(
        DB_URL,
        pool_pre_ping=True,
        connect_args={"connect_timeout": 10},
    )
    with engine.connect() as c:
        c.execute(text("SELECT 1"))
    DB_AVAILABLE = True
except Exception:
    engine       = None
    DB_AVAILABLE = False
 
 
# ── Logger ─────────────────────────────────────────────────────
def _setup_logger() -> logging.Logger:
    lgr = logging.getLogger("p01_healthcare")
    lgr.setLevel(logging.INFO)
    if not lgr.handlers:
        h = logging.StreamHandler()
        h.setFormatter(logging.Formatter(
            "%(asctime)s [%(levelname)s] %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S",
        ))
        lgr.addHandler(h)
    return lgr
 
logger = _setup_logger()
 
if not DB_AVAILABLE:
    logger.warning(
        "Database not connected. "
        "Check your .env file — DB_URL must be set to your Supabase connection string.")