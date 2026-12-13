"""The UnderCover database: SQLite, seeded from the business data in data/."""

import json
import os
import sqlite3
from pathlib import Path

DATA = Path(__file__).resolve().parent.parent / "data"
DEFAULT_DB = Path(__file__).resolve().parent / "undercover.db"

SCHEMA = """
CREATE TABLE IF NOT EXISTS claims (
    claim_id TEXT PRIMARY KEY,
    policy_id TEXT NOT NULL,
    customer_id TEXT NOT NULL,
    claim_type TEXT NOT NULL,
    submitted_on TEXT NOT NULL,
    incident_date TEXT NOT NULL,
    incident_location TEXT NOT NULL,
    summary TEXT NOT NULL,
    story TEXT NOT NULL,
    items TEXT NOT NULL,
    amount_claimed REAL NOT NULL,
    status TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS documents (
    id INTEGER PRIMARY KEY,
    claim_id TEXT NOT NULL REFERENCES claims (claim_id),
    name TEXT NOT NULL,
    type TEXT NOT NULL,
    content TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS policies (
    policy_id TEXT PRIMARY KEY,
    customer_id TEXT NOT NULL,
    plan TEXT NOT NULL,
    add_ons TEXT NOT NULL,
    purchased_on TEXT NOT NULL,
    sold_through TEXT NOT NULL,
    trip TEXT NOT NULL,
    travelers TEXT NOT NULL,
    status TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS customers (
    customer_id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    email TEXT NOT NULL,
    phone TEXT NOT NULL,
    date_of_birth TEXT NOT NULL,
    address TEXT NOT NULL,
    customer_since TEXT NOT NULL,
    previous_claims TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS handlers (
    handler_id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    role TEXT NOT NULL,
    email TEXT NOT NULL,
    can_approve_over_limit INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS decisions (
    claim_id TEXT PRIMARY KEY,
    decision TEXT NOT NULL,
    payout REAL NOT NULL,
    calculation TEXT NOT NULL,
    reason TEXT NOT NULL,
    policy_section TEXT NOT NULL,
    decided_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS payments (
    claim_id TEXT PRIMARY KEY,
    amount REAL NOT NULL,
    paid_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS sign_offs (
    claim_id TEXT PRIMARY KEY,
    handler_id TEXT NOT NULL,
    signed_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS steps (
    id INTEGER PRIMARY KEY,
    claim_id TEXT NOT NULL REFERENCES claims (claim_id),
    message TEXT NOT NULL,
    at TEXT NOT NULL
);
"""

TABLES = (
    "steps",
    "sign_offs",
    "payments",
    "decisions",
    "handlers",
    "customers",
    "policies",
    "documents",
    "claims",
)


def db_path() -> Path:
    """Return the database file, from UNDERCOVER_DB or the default."""
    return Path(os.environ.get("UNDERCOVER_DB", DEFAULT_DB))


def connect() -> sqlite3.Connection:
    """Open the database, seeding it on first use."""
    path = db_path()
    new = not path.exists()
    conn = sqlite3.connect(path, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA busy_timeout = 5000")
    if new:
        seed(conn)
    return conn


def read_data(name: str) -> list[dict]:
    """Read one JSON file from the business data."""
    return json.loads((DATA / name).read_text(encoding="utf-8"))


def policy_wording() -> str:
    """Return the policy wording text."""
    return (DATA / "policy_wording.md").read_text(encoding="utf-8")


def company() -> dict:
    """Return the company settings."""
    return json.loads((DATA / "company.json").read_text(encoding="utf-8"))


def seed(conn: sqlite3.Connection) -> None:
    """Create the tables and load the business data."""
    conn.executescript(SCHEMA)
    load(conn)
    conn.commit()


def load(conn: sqlite3.Connection) -> None:
    """Write the business data into the tables."""
    seed_claims(conn)
    seed_policies(conn)
    seed_customers(conn)
    seed_handlers(conn)


def seed_claims(conn: sqlite3.Connection) -> None:
    """Load the claims queue and its documents."""
    for claim in read_data("claims.json"):
        conn.execute(
            "INSERT INTO claims (claim_id, policy_id, customer_id, claim_type,"
            " submitted_on, incident_date, incident_location, summary, story, items,"
            " amount_claimed, status) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                claim["claim_id"],
                claim["policy_id"],
                claim["customer_id"],
                claim["claim_type"],
                claim["submitted_on"],
                claim["incident_date"],
                claim["incident_location"],
                claim["summary"],
                claim["story"],
                json.dumps(claim["items"]),
                claim["amount_claimed"],
                "waiting",
            ),
        )
        for document in claim["documents"]:
            conn.execute(
                "INSERT INTO documents (claim_id, name, type, content)"
                " VALUES (?, ?, ?, ?)",
                (
                    claim["claim_id"],
                    document["name"],
                    document["type"],
                    document["content"],
                ),
            )


def seed_policies(conn: sqlite3.Connection) -> None:
    """Load the policies."""
    for policy in read_data("policies.json"):
        conn.execute(
            "INSERT INTO policies VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                policy["policy_id"],
                policy["customer_id"],
                policy["plan"],
                json.dumps(policy["add_ons"]),
                policy["purchased_on"],
                policy["sold_through"],
                json.dumps(policy["trip"]),
                json.dumps(policy["travelers"]),
                policy["status"],
            ),
        )


def seed_customers(conn: sqlite3.Connection) -> None:
    """Load the customers."""
    for customer in read_data("customers.json"):
        conn.execute(
            "INSERT INTO customers VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (
                customer["customer_id"],
                customer["name"],
                customer["email"],
                customer["phone"],
                customer["date_of_birth"],
                json.dumps(customer["address"]),
                customer["customer_since"],
                json.dumps(customer["previous_claims"]),
            ),
        )


def seed_handlers(conn: sqlite3.Connection) -> None:
    """Load the handlers."""
    for handler in read_data("handlers.json"):
        conn.execute(
            "INSERT INTO handlers VALUES (?, ?, ?, ?, ?)",
            (
                handler["handler_id"],
                handler["name"],
                handler["role"],
                handler["email"],
                int(handler["can_approve_over_limit"]),
            ),
        )


def reset(conn: sqlite3.Connection) -> None:
    """Empty every table and load the business data again, in one transaction."""
    for table in TABLES:
        conn.execute(f"DELETE FROM {table}")  # noqa: S608 - names are fixed
    load(conn)
    conn.commit()
