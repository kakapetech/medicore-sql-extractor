# ================================================================
# src/query_runner.py
# ================================================================
# MedCore Analytics | St. Aurelius General Hospital
# The Darko Method 2026
#
# CONTEXT:
#   We wrote SQL queries against the healthcare schema.
#   SQLQueryRunner executes those queries from Python and returns
#   the results as pandas DataFrames.
#
# THE ANALOGY:
#   Think of SQLQueryRunner as a translator.
#   You hand it a SQL query (a string or a .sql file).
#   It sends that query to PostgreSQL via Supabase.
#   PostgreSQL sends back rows of data.
#   SQLQueryRunner packages those rows as a DataFrame.
#
# KEY pandas FUNCTION: pd.read_sql()
#   pd.read_sql(sql_string, engine) executes SQL and returns a DataFrame.
#   This is what powers every Python + database workflow.
#
# WHY A CLASS AND NOT JUST pd.read_sql() DIRECTLY?
#   The class adds:
#     - Error handling  (what if the query fails?)
#     - Logging         (track what ran and when)
#     - Timing          (how long did each query take?)
#     - File loading    (run SQL straight from .sql files)
#   These extras make it production-grade rather than just a script.
# ================================================================

import sys, pathlib, time

# ── make sure project root is on sys.path so config.py is importable ──
_root = pathlib.Path(__file__).resolve().parent
while not (_root / "config.py").exists() and _root != _root.parent:
    _root = _root.parent
if str(_root) not in sys.path:
    sys.path.insert(0, str(_root))

import pandas as pd
from config import engine, DB_AVAILABLE, SQL_DIR, SCHEMA, logger


class SQLQueryRunner:
    """
    Executes SQL queries against the Supabase / PostgreSQL database. With error handling capabilities.
    Returns results as pandas DataFrames.

    Attributes
    ----------
    schema   str           the configured schema (healthcare)
    history  list[dict]    audit log of every query run
    """

    def __init__(self):
        self.schema  = SCHEMA
        self.history = []
        logger.info(f"SQLQueryRunner ready — schema: {self.schema} | db_available: {DB_AVAILABLE}")

    # ── Core execution ──────────────────────────────────────────────────

    def run(self, sql: str, params: dict = None) -> pd.DataFrame:
        """
        Execute a raw SQL string and return results as a DataFrame.

        Args:
            sql     SQL query to execute. Use {schema} as a placeholder
                    for the schema name — it is substituted automatically.
            params  optional dict for parameterised queries
                    e.g. params={"status": "Paid"}
                    used as WHERE payment_status = :status in the SQL

        Returns:
            pd.DataFrame with query results, or an empty DataFrame on failure.
        """
        if not DB_AVAILABLE or engine is None:
            logger.warning("[SQL] Database not available — returning empty DataFrame.")
            return pd.DataFrame()

        # substitute {schema} placeholder so SQL files stay portable
        sql = sql.replace("{schema}", self.schema)

        start = time.time()
        try:
            df = pd.read_sql(sql, engine, params=params)
            elapsed = round((time.time() - start) * 1000, 1)

            self.history.append({
                "sql_preview": sql[:80].strip(),
                "rows":        len(df),
                "cols":        len(df.columns),
                "duration_ms": elapsed,
                "status":      "success",
            })
            logger.info(
                f"[SQL] Query complete — "
                f"{len(df):,} rows x {len(df.columns)} cols | {elapsed} ms"
            )
            return df

        except Exception as e:
            self.history.append({
                "sql_preview": sql[:80].strip(),
                "rows":        0,
                "cols":        0,
                "duration_ms": round((time.time() - start) * 1000, 1),
                "status":      f"error: {str(e)[:100]}",
            })
            logger.error(f"[SQL] Query failed: {e}")
            return pd.DataFrame()

    def run_file(self, filename: str) -> pd.DataFrame:
        """
        Load a .sql file from the sql/ directory and execute it.

        Args:
            filename   e.g. "05_extract_raw_data.sql"

        Returns:
            pd.DataFrame with query results.
        """
        sql_path = SQL_DIR / filename
        if not sql_path.exists():
            logger.error(f"[SQL] File not found: {sql_path}")
            return pd.DataFrame()

        logger.info(f"[SQL] Loading file: {filename}")
        sql_text = sql_path.read_text(encoding="utf-8")
        return self.run(sql_text)

    # ── Demo methods (used during teaching sessions) ────────────────────

    def demo_basics(self) -> None:
        """Run exploration queries — mirrors Section 1 of the SQL file."""
        demos = [
            (
                "Row counts per table",
                f"""
                SELECT 'patients'     AS table_name, COUNT(*) AS row_count FROM {self.schema}.patients
                UNION ALL
                SELECT 'doctors',                    COUNT(*)               FROM {self.schema}.doctors
                UNION ALL
                SELECT 'appointments',               COUNT(*)               FROM {self.schema}.appointments
                UNION ALL
                SELECT 'billing',                    COUNT(*)               FROM {self.schema}.billing
                """,
            ),
            (
                "Distinct appointment statuses",
                f"SELECT DISTINCT status FROM {self.schema}.appointments ORDER BY status",
            ),
            (
                "Distinct payment statuses",
                f"SELECT DISTINCT payment_status FROM {self.schema}.billing ORDER BY payment_status",
            ),
            (
                "Distinct visit types",
                f"SELECT DISTINCT visit_type FROM {self.schema}.appointments ORDER BY visit_type",
            ),
        ]
        for title, sql in demos:
            print(f"\n-- {title}:")
            df = self.run(sql)
            if not df.empty:
                print(df.to_string(index=False))

    def demo_aggregation(self) -> None:
        """Revenue and appointment summaries — mirrors Section 2."""
        queries = [
            (
                "Total revenue summary",
                f"""
                SELECT
                    SUM(amount_charged)  AS total_charged,
                    SUM(insurance_paid)  AS total_insurance_paid,
                    SUM(patient_paid)    AS total_patient_paid,
                    COUNT(*)             AS total_bills
                FROM {self.schema}.billing
                """,
            ),
            (
                "Revenue by payment status",
                f"""
                SELECT
                    payment_status,
                    COUNT(*)             AS num_bills,
                    SUM(amount_charged)  AS total_charged,
                    SUM(patient_paid)    AS total_collected
                FROM {self.schema}.billing
                GROUP BY payment_status
                ORDER BY total_charged DESC
                """,
            ),
            (
                "Appointments by visit type",
                f"""
                SELECT
                    visit_type,
                    COUNT(*)           AS total_visits,
                    AVG(duration_mins) AS avg_duration_mins,
                    AVG(fee)           AS avg_fee
                FROM {self.schema}.appointments
                GROUP BY visit_type
                ORDER BY total_visits DESC
                """,
            ),
        ]
        for title, sql in queries:
            print(f"\n-- {title}:")
            df = self.run(sql)
            if not df.empty:
                print(df.to_string(index=False))

    def demo_joins(self) -> None:
        """Four-table join — mirrors Section 3."""
        sql = f"""
            SELECT
                p.patient_id,
                p.first_name           AS patient_first_name,
                p.last_name            AS patient_last_name,
                p.city,
                p.insurance_type,
                a.appointment_date,
                a.status               AS appointment_status,
                a.visit_type,
                d.first_name           AS doctor_first_name,
                d.specialization,
                b.amount_charged,
                b.payment_status
            FROM {self.schema}.patients p
            JOIN {self.schema}.appointments a  ON p.patient_id     = a.patient_id
            JOIN {self.schema}.doctors d       ON a.doctor_id      = d.doctor_id
            JOIN {self.schema}.billing b       ON a.appointment_id = b.appointment_id
            ORDER BY a.appointment_date DESC
            LIMIT 10
        """
        print("\n-- Full join preview (top 10 rows):")
        df = self.run(sql)
        if not df.empty:
            print(df.to_string(index=False))

    def demo_cte_window(self) -> None:
        """CTE and window function demos — mirrors Section 4."""
        queries = [
            (
                "Patient billing summary (CTE)",
                f"""
                WITH patient_billing AS (
                    SELECT
                        p.patient_id,
                        p.first_name || ' ' || p.last_name  AS patient_name,
                        p.insurance_type,
                        COUNT(b.bill_id)                     AS total_bills,
                        SUM(b.amount_charged)                AS total_charged,
                        SUM(b.insurance_paid)                AS total_insurance_paid,
                        SUM(b.patient_paid)                  AS total_patient_paid,
                        SUM(b.amount_charged - b.insurance_paid - b.patient_paid) AS outstanding_balance
                    FROM {self.schema}.patients p
                    JOIN {self.schema}.billing b ON p.patient_id = b.patient_id
                    GROUP BY p.patient_id, p.first_name, p.last_name, p.insurance_type
                )
                SELECT * FROM patient_billing ORDER BY total_charged DESC LIMIT 10
                """,
            ),
            (
                "Rank patients by total spend (window function)",
                f"""
                SELECT
                    p.patient_id,
                    p.first_name || ' ' || p.last_name       AS patient_name,
                    p.city,
                    SUM(b.amount_charged)                     AS total_charged,
                    RANK() OVER (ORDER BY SUM(b.amount_charged) DESC) AS spend_rank
                FROM {self.schema}.patients p
                JOIN {self.schema}.billing b ON p.patient_id = b.patient_id
                GROUP BY p.patient_id, p.first_name, p.last_name, p.city
                ORDER BY spend_rank
                LIMIT 10
                """,
            ),
            (
                "Month-over-month revenue growth (CTE + window)",
                f"""
                WITH monthly_revenue AS (
                    SELECT
                        DATE_TRUNC('month', bill_date) AS month,
                        SUM(amount_charged)             AS revenue
                    FROM {self.schema}.billing
                    GROUP BY month
                )
                SELECT
                    month,
                    revenue,
                    LAG(revenue) OVER (ORDER BY month) AS prev_month_revenue,
                    ROUND(
                        (revenue - LAG(revenue) OVER (ORDER BY month))
                        / NULLIF(LAG(revenue) OVER (ORDER BY month), 0) * 100, 2
                    ) AS pct_growth
                FROM monthly_revenue
                ORDER BY month
                """,
            ),
        ]
        for title, sql in queries:
            print(f"\n-- {title}:")
            df = self.run(sql)
            if not df.empty:
                print(df.to_string(index=False))

    def __str__(self) -> str:
        return f"SQLQueryRunner(schema={self.schema!r}, queries_run={len(self.history)})"

    def __repr__(self) -> str:
        return f"SQLQueryRunner(schema={self.schema!r})"