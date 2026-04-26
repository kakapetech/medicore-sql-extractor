# ================================================================
# run.py — P01 Healthcare SQL | Entry Point
# ================================================================
# MedCore Analytics | St. Aurelius General Hospital
# The Darko Method 2026
#
# USAGE (PowerShell):
#   python run.py
#
# WHAT HAPPENS:
#   1. Demo SQL concepts live in the terminal
#      (basics, aggregation, joins, CTEs & window functions)
#   2. Run the full extraction query against the healthcare schema
#   3. Save raw-data.csv to data/
# ================================================================
 
import sys, pathlib
 
_root = pathlib.Path(__file__).resolve().parent
if str(_root) not in sys.path:
    sys.path.insert(0, str(_root))
 
from config import SCHEMA, DB_AVAILABLE, logger
from src.query_runner   import SQLQueryRunner
from src.data_extractor import DataExtractor
 
 
def main() -> None:
    logger.info("=" * 60)
    logger.info("  P01 HEALTHCARE SQL — THE DARKO METHOD 2026")
    logger.info(f"  Schema     : {SCHEMA}")
    logger.info(f"  DB Online  : {DB_AVAILABLE}")
    logger.info("=" * 60)
 
    runner = SQLQueryRunner()
 
    # ── DEMO 1: Basics — explore each table ─────────────────────────────
    print("\n" + "=" * 60)
    print("  DEMO 1 — BASICS: Row counts and distinct values")
    print("=" * 60)
    runner.demo_basics()
 
    # ── DEMO 2: Aggregations — summary statistics ────────────────────────
    print("\n" + "=" * 60)
    print("  DEMO 2 — AGGREGATIONS: Revenue and appointment summaries")
    print("=" * 60)
    runner.demo_aggregation()
 
    # ── DEMO 3: Joins — combined views ───────────────────────────────────
    print("\n" + "=" * 60)
    print("  DEMO 3 — JOINS: Patients + Appointments + Doctors + Billing")
    print("=" * 60)
    runner.demo_joins()
 
    # ── DEMO 4: CTEs and window functions ────────────────────────────────
    print("\n" + "=" * 60)
    print("  DEMO 4 — CTEs & WINDOW FUNCTIONS: Rankings and trends")
    print("=" * 60)
    runner.demo_cte_window()
 
    # ── PRODUCTION EXTRACTION ────────────────────────────────────────────
    # This is the real deliverable — produces raw-data.csv for Module 05.
    print("\n" + "=" * 60)
    print("  EXTRACTION: Running full raw data extract...")
    print("=" * 60)
    logger.info("[EXTRACT] Starting production extraction...")
 
    extractor = DataExtractor()
    extractor.extract().save().report()
 
 
if __name__ == "__main__":
    main()
 