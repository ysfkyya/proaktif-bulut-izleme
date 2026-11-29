import pandas as pd

from cloudmon.audit import fmt, period_of, runs


def test_fmt_ondalik_virgul():
    assert fmt(1234.5, 1) == "1.234,5"
    assert fmt(12345) == "12.345"


def test_period_of_sinirlar():
    ts = pd.Series(pd.to_datetime(["2025-12-31 23:00", "2026-01-01 00:00",
                                   "2026-03-31 23:00", "2026-04-01 00:00"]))
    assert period_of(ts).tolist() == ["egitim", "dogrulama", "dogrulama", "test"]


def test_runs_ardisik_bloklar():
    idx = pd.date_range("2025-01-01", periods=7, freq="D")
    m = pd.Series([0, 1, 1, 0, 1, 0, 1], index=idx).astype(bool)
    r = runs(m)
    assert [n for _, _, n in r] == [2, 1, 1]
    assert r[0][0] == idx[1] and r[-1][1] == idx[6]
