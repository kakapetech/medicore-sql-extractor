# ================================================================
# src/data_extractor.py
# ================================================================
# MedCore Analytics | St. Aurelius General Hospital
# The Darko Method 2026
#
# CONTEXT:
#   SQLQueryRunner can run any query.
#   DataExtractor runs ONE specific query: the production extraction
#   query in sql/05_extract_raw_data.sql.
#
#   DataExtractor is the DELIVERY of this project.
#   Its output — raw-data.csv — is the INPUT to Module 05 ETL.
#
# THE PIPELINE CONNECTION:
#   DataExtractor --> data/raw-data.csv --> Module 05 ETLPipeline
# ================================================================

import sys, pathlib, datetime

_root = pathlib.Path(__file__).resolve().parent
while not (_root / "config.py").exists() and _root != _root.parent:
    _root = _root.parent
if str(_root) not in sys.path:
    sys.path.insert(0, str(_root))

import pandas as pd
from config import SCHEMA, RAW_DATA_PATH, DB_AVAILABLE, logger
from src.query_runner import SQLQueryRunner


class DataExtractor:
    """
    Runs the production extraction query and saves data/raw-data.csv.

    Responsibilities
    ----------------
    - SQLQueryRunner  handles the database connection and query execution.
    - DataExtractor   handles which query to run and what to do with the result.

    If the database is unavailable the extractor generates synthetic
    healthcare data so the project can still be demonstrated offline.

    Usage
    -----
        extractor = DataExtractor()
        extractor.extract().save().report()
    """

    # ── Extraction SQL (Section 5 of the SQL file) ──────────────────────
    _EXTRACT_SQL = """
    SELECT
        p.patient_id,
        p.first_name                  AS patient_first_name,
        p.last_name                   AS patient_last_name,
        p.date_of_birth,
        p.gender,
        p.blood_type,
        p.city,
        p.insurance_type,
        p.email                       AS patient_email,
        p.phone                       AS patient_phone,
        a.appointment_id,
        a.appointment_date,
        a.appointment_time,
        a.status                      AS appointment_status,
        a.visit_type,
        a.duration_mins,
        a.fee                         AS appointment_fee,
        a.notes,
        d.doctor_id,
        d.first_name                  AS doctor_first_name,
        d.last_name                   AS doctor_last_name,
        d.specialization,
        d.years_exp                   AS doctor_years_exp,
        b.bill_id,
        b.amount_charged,
        b.insurance_paid,
        b.patient_paid,
        b.payment_status,
        b.payment_method,
        b.bill_date
    FROM {schema}.patients p
    JOIN {schema}.appointments a  ON p.patient_id     = a.patient_id
    JOIN {schema}.doctors d       ON a.doctor_id      = d.doctor_id
    JOIN {schema}.billing b       ON a.appointment_id = b.appointment_id
    ORDER BY a.appointment_date DESC
    """

    def __init__(self):
        self.schema  = SCHEMA
        self.runner  = SQLQueryRunner()
        self.raw_df  = None      # populated by extract()
        self._status = "ready"

    def extract(self) -> "DataExtractor":
        """
        Run the extraction query and load results into self.raw_df.

        Falls back to synthetic data if the database is unavailable,
        so downstream steps (save, report) can always be demonstrated.
        """
        logger.info(f"[EXTRACT] Starting extraction — schema: {self.schema}")

        if DB_AVAILABLE:
            # Try running from the .sql file first (preferred)
            self.raw_df = self.runner.run_file("05_extract_raw_data.sql")
            # If the file doesn't exist yet, run the inline SQL
            if self.raw_df is None or self.raw_df.empty:
                logger.info("[EXTRACT] .sql file not found — running inline extraction query")
                sql = self._EXTRACT_SQL.replace("{schema}", self.schema)
                self.raw_df = self.runner.run(sql)
        else:
            logger.warning("[EXTRACT] DB unavailable — generating synthetic healthcare data")
            self.raw_df = self._synthetic_raw_data()

        if self.raw_df is None or self.raw_df.empty:
            logger.warning("[EXTRACT] Query returned 0 rows — using synthetic data")
            self.raw_df = self._synthetic_raw_data()

        self._status = "extracted"
        logger.info(
            f"[EXTRACT] {len(self.raw_df):,} rows x {self.raw_df.shape[1]} columns extracted"
        )
        return self

    def save(self) -> "DataExtractor":
        """
        Save self.raw_df to data/raw-data.csv.
        This file is the input to Module 05 ETL.
        """
        if self.raw_df is None or self.raw_df.empty:
            logger.error("[EXTRACT] No data to save. Run extract() first.")
            return self

        self.raw_df.to_csv(RAW_DATA_PATH, index=False, encoding="utf-8")
        file_size_kb = RAW_DATA_PATH.stat().st_size / 1024
        logger.info(
            f"[EXTRACT] Saved {len(self.raw_df):,} rows to "
            f"{RAW_DATA_PATH.name} ({file_size_kb:.1f} KB)"
        )
        self._status = "saved"
        return self

    def report(self) -> None:
        """Print a summary of the extraction to the terminal."""
        if self.raw_df is None:
            print("No data extracted. Run extract() first.")
            return

        print()
        print("=" * 60)
        print(f"  P01 HEALTHCARE — EXTRACTION COMPLETE")
        print(f"  Schema: {self.schema.upper()}")
        print("=" * 60)
        print(f"  Rows extracted  : {len(self.raw_df):,}")
        print(f"  Columns         : {self.raw_df.shape[1]}")
        print(f"  Output file     : {RAW_DATA_PATH.name}")
        if RAW_DATA_PATH.exists():
            print(f"  File size       : {RAW_DATA_PATH.stat().st_size / 1024:.1f} KB")
        print()

        # Data quality preview — NULLs
        nulls = self.raw_df.isna().sum()
        null_cols = nulls[nulls > 0]
        if not null_cols.empty:
            print("  NULL COLUMNS (raw data — Module 05 will clean these):")
            for col in null_cols.index:
                pct = round(null_cols[col] / len(self.raw_df) * 100, 1)
                print(f"    {col}: {null_cols[col]:,} nulls ({pct}%)")
        else:
            print("  No NULL values detected in raw data.")

        print()
        print("  NEXT STEP:")
        print("    Copy data/raw-data.csv to Module 05 and run:")
        print("    python module-05-data-engineering-and-etl/run.py")
        print("=" * 60)

    # ── Synthetic data fallback ─────────────────────────────────────────

    @staticmethod
    def _synthetic_raw_data(n: int = 300) -> pd.DataFrame:
        """
        Generate synthetic healthcare data matching the extraction query output.
        Used when the database is unavailable (e.g. offline demo).
        """
        import random
        random.seed(42)

        specializations = ["Cardiology", "Neurology", "Orthopedics", "Pediatrics", "General Practice"]
        visit_types     = ["Consultation", "Follow-up", "Emergency", "Routine Checkup"]
        statuses        = ["Completed", "Scheduled", "Cancelled", "No-show"]
        pay_statuses    = ["Paid", "Unpaid", "Partial"]
        pay_methods     = ["Insurance", "Cash", "Card", None]
        insurance_types = ["Private", "NHS", "HMO", "PPO", None]
        cities          = ["London", "Manchester", "Birmingham", "Leeds", "Glasgow", None]
        blood_types     = ["A+", "A-", "B+", "B-", "O+", "O-", "AB+", "AB-"]
        genders         = ["Male", "Female"]
        doctor_names    = [
            ("James", "Osei"), ("Amara", "Mensah"), ("Clara", "Boateng"),
            ("David", "Asante"), ("Esi", "Adjei"),
        ]

        rows = []
        for i in range(1, n + 1):
            doc  = random.choice(doctor_names)
            appt_fee   = round(random.uniform(50, 500), 2)
            charged    = round(appt_fee * random.uniform(1.0, 1.3), 2)
            ins_paid   = round(charged * random.uniform(0.0, 0.8), 2) if random.random() > 0.2 else 0.0
            pat_paid   = round(charged - ins_paid, 2) if random.random() > 0.3 else 0.0
            year       = random.randint(2022, 2024)
            month      = random.randint(1, 12)
            day        = random.randint(1, 28)
            rows.append({
                "patient_id":           i,
                "patient_first_name":   random.choice(["Ama","Kofi","Akua","Kwame","Abena","Yaw"]),
                "patient_last_name":    random.choice(["Asante","Mensah","Boateng","Darko","Osei"]),
                "date_of_birth":        f"{random.randint(1950,2005)}-{month:02d}-{day:02d}",
                "gender":               random.choice(genders),
                "blood_type":           random.choice(blood_types),
                "city":                 random.choice(cities),
                "insurance_type":       random.choice(insurance_types),
                "patient_email":        f"patient{i}@medcore.demo",
                "patient_phone":        f"+233 20 {random.randint(1000000,9999999)}",
                "appointment_id":       1000 + i,
                "appointment_date":     f"{year}-{month:02d}-{day:02d}",
                "appointment_time":     f"{random.randint(8,17):02d}:{random.choice(['00','15','30','45'])}",
                "appointment_status":   random.choice(statuses),
                "visit_type":           random.choice(visit_types),
                "duration_mins":        random.choice([15, 20, 30, 45, 60]),
                "appointment_fee":      appt_fee,
                "notes":                random.choice(["Routine visit", "Follow-up required", None, None]),
                "doctor_id":            doctor_names.index(doc) + 1,
                "doctor_first_name":    doc[0],
                "doctor_last_name":     doc[1],
                "specialization":       random.choice(specializations),
                "doctor_years_exp":     random.randint(2, 25),
                "bill_id":              2000 + i,
                "amount_charged":       charged,
                "insurance_paid":       ins_paid,
                "patient_paid":         pat_paid,
                "payment_status":       random.choice(pay_statuses),
                "payment_method":       random.choice(pay_methods),
                "bill_date":            f"{year}-{month:02d}-{day:02d}",
            })
        return pd.DataFrame(rows)

    def __str__(self) -> str:
        return f"DataExtractor(schema={self.schema!r}, status={self._status!r})"

    def __repr__(self) -> str:
        return f"DataExtractor(schema={self.schema!r})"