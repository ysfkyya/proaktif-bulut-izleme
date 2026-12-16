"""Aşama 4: etiket, olay düzeyi ölçüt ve sızıntı testleri."""
import numpy as np
import pandas as pd

from cloudmon import config as C
from cloudmon import ariza as A

IDX = pd.date_range("2025-03-01", periods=240, freq="h")


def test_etiket_penceresi_sinirlari():
    s = [pd.Timestamp("2025-03-02 10:30")]
    y = A.label(IDX, s, 6)
    # karar anı (saat sonu) 05:00…10:00 → pozitif; 11:00 değil
    poz = IDX[y] + A.HOUR
    assert poz.min() == pd.Timestamp("2025-03-02 05:00") and poz.max() == pd.Timestamp("2025-03-02 10:00")
    a, b = A.windows(IDX, s, 6)[0]
    assert np.array_equal(np.nonzero(y)[0], np.arange(a, b))


def test_olay_olcutleri():
    s = [pd.Timestamp("2025-03-02 10:30"), pd.Timestamp("2025-03-05 12:00")]
    al = np.zeros(len(IDX), bool)
    al[IDX.get_loc("2025-03-02 07:00")] = True          # karar anı 08:00 → 2,5 saat önce
    al[[100, 101, 102]] = True                          # 05.03 04:00 → 24 s içinde: doğru
    al[200] = True                                      # yanlış alarm
    m = A.event_metrics(IDX, al, s, 24)
    assert m["duyarlilik"] == 1 and m["epizot"] == 3 and m["dogru_epizot"] == 2
    assert m["oncul_sure"][0] == 2.5 and np.isclose(m["yanlis_alarm_gun"], 1 / 10)


def test_surekli_alarm_basarili_gorunmez():
    """Sürekli alarm H saatlik parçalara bölünür ve şansa karşı testte anlamsızdır."""
    s = [pd.Timestamp("2025-03-05 12:00")]
    al = np.ones(len(IDX), bool)
    m = A.event_metrics(IDX, al, s, 24)
    assert m["epizot"] == 10 and m["kesinlik"] < 0.5
    assert A.shift_test(IDX, al, s, 24, 200)["p"] == 1.0


def test_deney_verisi_testi_icermez_ve_arindirilmis():
    X, _, E = A.data(A.VAL[1])
    assert X.index.max() < pd.Timestamp(C.TEST_START) and E["start"].max() < pd.Timestamp(C.TEST_START)
    for H in C.FAIL_HORIZONS:
        for tr, te in A.splits(H, X, E).values():
            assert X.index[tr].max() + A.HOUR * (H + 1) <= X.index[te].min()
            assert not A.ongoing(X.index[tr | te], E).any()


def test_prauc_bootstrap_nokta_farki_dogrudan_hesapla_ayni():
    rng = np.random.default_rng(1)
    s = pd.DatetimeIndex(["2025-03-03 10:30", "2025-03-06 12:00", "2025-03-08 05:10"])
    a, b = rng.random(len(IDX)), rng.random(len(IDX))
    a[A.label(IDX, s, 6)] += 1
    r = A.prauc_bootstrap(IDX, a, b, s, 6, 50)
    assert np.isclose(r["fark"], A.event_prauc(IDX, a, s, 6) - A.event_prauc(IDX, b, s, 6))
    assert r["fark"] > 0.5


def test_anomali_metni_tutarli():
    """"artış" denen her anomalide oran > 1 ve değişim > 0 (yönergeler §9)."""
    X = A.data(A.VAL[1])[0]
    n = 0
    for w in X.index[500:3500:25]:
        for r in A.anomaly_records(X, w, 3.0):
            n += 1
            assert r["yon"] == "artış" and r["degisim"] > 0 and (r["oran"] is None or r["oran"] > 1)
    assert n > 0
