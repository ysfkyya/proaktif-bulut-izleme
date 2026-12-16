"""Özellik üretiminin doğruluk ve sızıntı testleri.

Testler ham veriye ihtiyaç duymaz (sentetik-veri/ ham dosyaları  depoda yoktur); yalnız fonksiyonların
davranışını sınamak için rastgele küçük test tabloları kurulur.
"""
import numpy as np
import pandas as pd
import pytest

from cloudmon.features import BASE_METRICS, build, robust_z, rolling_slope
from cloudmon.logparse import extract_message


def _fixture(days=70, seed=0):
    rng = np.random.default_rng(seed)
    ts = pd.date_range("2025-01-01", periods=days * 24, freq="h")
    m = pd.DataFrame({"timestamp": ts})
    for c in BASE_METRICS:
        m[c] = rng.uniform(10, 100, len(ts)).round(2)
    m["vcpu_total"] = 3072.0
    m["memory_total_gb"] = 24576.0
    m["disk_total_tb"] = np.where(np.arange(len(ts)) > 30 * 24, 560.0, 420.0)
    n = 5000
    lg = pd.DataFrame({
        "timestamp": ts[0] + pd.to_timedelta(np.sort(rng.uniform(0, days * 86400, n)), unit="s"),
        "host_group": rng.choice(["ctl", "cmp-a"], n),
        "service_group": rng.choice(["nova_api", "keystone"], n),
        "level": rng.choice(["WARNING", "ERROR"], n),
        "template_id": rng.choice([-1, 0, 1, 2], n),
    })
    tpl = pd.DataFrame({"template_id": [-1, 0, 1, 2], "sablon": ["<yeni>", "a <*>", "b", "c"],
                        "nadir": [False, False, False, True]})
    return m, lg, tpl


@pytest.mark.parametrize("level", ["gunluk", "saatlik"])
def test_ileriye_bakan_ozellik_yok(level):
    """t anına kadarki özellikler, t'den sonraki veri silinince DEĞİŞMEMELİ."""
    m, lg, tpl = _fixture()
    cut = pd.Timestamp("2025-02-15 23:59:59")
    X_full, _ = build(m, lg, tpl, level)
    X_cut, _ = build(m[m.timestamp <= cut], lg[lg.timestamp <= cut], tpl, level)
    a = X_full.loc[:cut]
    b = X_cut.loc[:cut]
    assert a.shape == b.shape
    pd.testing.assert_frame_equal(a, b, check_exact=False, rtol=1e-5, atol=1e-5)


def test_egim_en_kucuk_kareler():
    x = pd.Series([1.0, 3, 2, 5, 4, 7, 6, 9])
    s = rolling_slope(x, 4)
    for i in range(3, len(x)):
        ref = np.polyfit(np.arange(4), x.iloc[i - 3:i + 1].to_numpy(), 1)[0]
        assert s.iloc[i] == pytest.approx(ref)


def test_robust_z_bugunu_icermez():
    x = pd.Series([1.0] * 10 + [100.0])
    z = robust_z(x, 10, count=True)
    # medyan 1, IQR 0 → ölçek 1 → z = 99
    assert z.iloc[-1] == pytest.approx(99.0)


def test_ozellik_sozlugu_tam_ve_benzersiz():
    m, lg, tpl = _fixture()
    for level in ["gunluk", "saatlik"]:
        X, D = build(m, lg, tpl, level)
        assert list(X.columns) == list(D["ozellik"])
        assert D["ozellik"].is_unique
        assert D["aciklama"].str.len().min() > 0


def test_log_basligi_ayiklanir():
    raw = pd.Series([
        "2025-01-01 00:00:14.361 5867 WARNING keystone.x [None req-1 - -] Slow request: GET took 9.5s",
        "2025-01-01 04:13:08.154 27817 ERROR nova.y [-] Failed\nGot 504: <html>\n</html>.",
    ])
    assert extract_message(raw).tolist() == ["Slow request: GET took 9.5s",
                                             "Failed Got 504: <html> </html>."]


def test_hedef_takvim_yapisal():
    """Yapısal takvim: hedef günün haftanın günü ve tatili doğru (d + h)."""
    import numpy as np
    import pandas as pd
    from cloudmon.asama2 import CAL_COLS, takvim_yapisal
    d = pd.DatetimeIndex(["2025-04-28"])           # pazartesi; 1 Mayıs 2025 perşembe, resmî tatil
    v = dict(zip(CAL_COLS, takvim_yapisal(d, 3)[0]))
    assert v["bas_hg_0"] == 1 and v["bas_tatil"] == 0
    assert v["hdf_hg_3"] == 1 and v["hdf_tatil"] == 1
    assert sum(v[f"hdf_hg_{i}"] for i in range(7)) == 1
    # dizi ufuk
    m = takvim_yapisal(pd.DatetimeIndex(["2025-04-28"] * 2), np.array([1, 5]))
    assert m[0, CAL_COLS.index("hdf_hg_1")] == 1 and m[1, CAL_COLS.index("hdf_hg_5")] == 1
