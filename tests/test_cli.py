from zorecc.cli import main


def test_end_to_end(tmp_path, sample_csv, capsys):
    db = str(tmp_path / "z.db")
    assert main(["--db", db, "build", str(sample_csv)]) == 0
    assert "Saved 15 restaurants" in capsys.readouterr().out

    assert main(["--db", db, "similar", "Pasta Piazza", "-n", "2"]) == 0
    assert "Trattoria Verde" in capsys.readouterr().out

    assert main(["--db", db, "find", "--cuisine", "Biryani", "--max-cost", "900"]) == 0
    out = capsys.readouterr().out
    assert "Biryani Bazaar" in out and "Andhra Spice" in out

    assert main(["--db", db, "sql", "SELECT COUNT(*) AS n FROM restaurants"]) == 0
    assert "15" in capsys.readouterr().out

    assert main(["--db", db, "report", "--out", str(tmp_path / "r")]) == 0
    assert (tmp_path / "r" / "summary.md").exists()


def test_errors_are_reported_not_raised(tmp_path, capsys):
    assert main(["--db", str(tmp_path / "missing.db"), "similar", "x"]) == 1
    assert "zorecc build" in capsys.readouterr().err


def test_founder_commands(tmp_path, sample_csv, capsys, monkeypatch):
    from zorecc import opportunity

    # Loosen the size thresholds so the tiny sample has something to score.
    real = opportunity.opportunities
    monkeypatch.setattr(opportunity, "opportunities",
                        lambda df, **kw: real(df, min_city_count=2, min_area_count=3, min_expected=0.5))
    db = str(tmp_path / "z.db")
    main(["--db", db, "build", str(sample_csv)])
    capsys.readouterr()

    assert main(["--db", db, "gaps", "--area", "BTM", "-n", "3"]) == 0
    assert "BTM" in capsys.readouterr().out

    assert main(["--db", db, "area", "Indiranagar"]) == 0
    assert "5 restaurants" in capsys.readouterr().out

    assert main(["--db", db, "check", "--area", "Koramangala 5th Block", "--cuisine", "Tibetan", "--cost", "350"]) == 0
    out = capsys.readouterr().out
    assert "Momo Mountain" in out and "score" in out

    assert main(["--db", db, "check", "--area", "Atlantis", "--cuisine", "Italian"]) == 1
