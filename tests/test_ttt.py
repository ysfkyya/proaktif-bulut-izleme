"""TTT değerlendirme yardımcılarının birim testleri."""
import numpy as np
import pandas as pd

from cloudmon import config as C
from cloudmon.ttt import c_index, dm_hln, first_cross, holm


def test_first_cross_ilk_kesisim_ve_yok():
    paths = np.array([[1, 2, 5, 6], [1, 1, 1, 1]], dtype=float)
    assert first_cross(paths, np.array([5.0, 5.0])).tolist() == [3.0, C.TTT_NO_CROSS]


def test_c_index_mukemmel_ve_ters():
    T = np.array([1.0, 2.0, 3.0]); E = np.array([1, 1, 1])
    assert c_index(T, E, np.array([1.0, 2.0, 3.0])) == 1.0
    assert c_index(T, E, np.array([3.0, 2.0, 1.0])) == 0.0


def test_c_index_sansurlu_cift_karsilastirilmaz():
    # i sansürlü ise (E=0) i'den başlayan çift sayılmaz
    T = np.array([1.0, 2.0]); E = np.array([0, 1])
    assert np.isnan(c_index(T, E, np.array([2.0, 1.0])))


def test_dm_birinci_daha_iyi_ise_p_kucuk():
    rng = np.random.default_rng(0)
    idx = pd.date_range("2025-01-01", periods=200)
    e2 = pd.Series(np.abs(rng.normal(0, 1, 200)) + 1.0, index=idx)
    e1 = e2 - 0.5
    assert dm_hln(e1, e2, 1)["p_tek_yonlu"] < 0.01
    assert dm_hln(e2, e2, 1)["atlandi"]


def test_holm():
    adj = holm({"a": 0.01, "b": 0.04, "c": 0.03})
    assert np.isclose(adj["a"], 0.03) and np.isclose(adj["c"], 0.06) and np.isclose(adj["b"], 0.06)


def test_ek_guvenilirlik_uyari_isabet_yakalama():
    from cloudmon.ttt import reliability_extra
    idx = pd.date_range("2025-01-01", periods=4)
    A = pd.DataFrame({"haric": [False] * 4, "sansurlu": [False, False, True, False],
                      "ttt": [5.0, 40.0, np.nan, 10.0], "gozlenen": [90] * 4}, index=idx)
    pred = pd.Series([6.0, 8.0, 91.0, 91.0], index=idx)
    u = reliability_extra(pred, A)["uyari"]["30"]
    # gerçek ≤30: gün 1 ve 4; uyarı ≤30: gün 1 ve 2 → isabet 1/2, yakalama 1/2
    assert u["isabet"] == 0.5 and u["yakalama"] == 0.5
    d = reliability_extra(pred, A)["ttt_dilimleri"]["1-7"]
    assert d["n"] == 1 and d["mae_gun"] == 1.0
