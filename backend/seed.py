"""Rebuild the UnderCover database from the business data."""

from backend import db


def main() -> None:
    """Delete the database and seed it again."""
    db.db_path().unlink(missing_ok=True)
    conn = db.connect()
    try:
        claims = conn.execute("SELECT count(*) FROM claims").fetchone()[0]
    finally:
        conn.close()
    print(f"Seeded {claims} claims.")


if __name__ == "__main__":
    main()
