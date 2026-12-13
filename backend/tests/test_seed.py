from backend import db, seed


def test_rebuilds_the_database(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("UNDERCOVER_DB", str(tmp_path / "seed.db"))
    conn = db.connect()
    conn.execute("UPDATE claims SET status = 'decided'")
    conn.commit()
    conn.close()

    seed.main()

    assert capsys.readouterr().out == "Seeded 25 claims.\n"
    conn = db.connect()
    assert conn.execute("SELECT status FROM claims LIMIT 1").fetchone()[0] == "waiting"
    conn.close()
