"""Öneri katmanı: kural motoru ve olgu denetleyicisi (API kullanmaz)."""
from cloudmon.llm import Olgular, denetle, jaccard, sayi
from cloudmon.oneri import rules

G = {"karar_ani": "2026-04-17 16:00", "kapasite": {"memory": {
        "kullanim": 35123.4, "doluluk_yuzde": 72.8, "esik_yuzde": 80.0, "tahmini_asim_tarihi": "2026-06-04",
        "aralik_yuzde80": {"en_erken_gun": 1}, "tahmini_esige_kalan_gun": 49, "esik_asildi": False, "bos": None}},
     "log_anomalileri": {"kayitlar": [{"bilesen": "nova_api", "saat": "2026-04-17 14:00", "oran": 12.4}]}}


def yok(t):
    return [i["yazim"] for i in Olgular(G).metin(t) if not i["var"]]


def test_sayi_okuma():
    assert sayi("1.234,5") == (1234.5, 1) and sayi("83,9") == (83.9, 1) and sayi("83.9") == (83.9, 1)


def test_girdideki_olgular_kabul():
    assert yok("Bellek %72,8 dolu, eşik %80; 49 gün kaldı, %80 aralık.") == []
    assert yok("35.123 GB kullanılıyor; nova_api 12,4 kat arttı, 17.04.2026 saat 14:00'te, aşım 4 Haziran 2026") == []
    assert yok("yaklaşık %73") == []                      # yuvarlama serbest


def test_uydurma_yakalanir():
    assert yok("Bellek %75,3 dolu") == ["75,3"]
    assert yok("eşiğe 7,2 puan var") == ["7,2"]           # türetilmiş sayı da serbest değil
    assert yok("5 Haziran 2026'da aşılır") == ["5 Haziran 2026"]
    assert yok("saat 13:00'te") == ["13:00"]
    assert yok("Ceph kümesini denetleyin") == ["ceph"]
    assert yok("cmp-b-004 sunucusu") == ["cmp-b-004"]


def test_kanit():
    O = Olgular(G)
    assert O.kanit({"alan": "kapasite.memory.doluluk_yuzde", "deger": "72,8"})
    assert O.kanit({"alan": "log_anomalileri.kayitlar[0].bilesen", "deger": "nova_api"})
    assert O.kanit({"alan": "kapasite.memory.esik_asildi", "deger": "false"})
    assert O.kanit({"alan": "kapasite.memory.bos", "deger": "null"})
    assert not O.kanit({"alan": "kapasite.memory.doluluk_yuzde", "deger": "80"})      # yanlış alana bağlama
    assert not O.kanit({"alan": "kapasite.memory.olmayan", "deger": "72,8"})


def test_denetle_ve_jaccard():
    y = {"oneriler": [{"oncelik": 1, "tur": "izleme", "bilesen": "memory", "baslik": "Belleği izleyin",
                       "gerekce": "Doluluk %72,8.", "kanit": [], "aksiyonlar": ["99 sunucu ekleyin"]}]}
    d = denetle(y, G)[0]
    assert d["anahtar"] == "izleme/memory" and not d["tutarli"]
    assert jaccard(set(), set()) == 1 and jaccard({1, 2}, {2, 3}) == 1 / 3


def kap(**k):
    return {"tahmini_esige_kalan_gun": None, "aralik_yuzde80": None, "esik_asildi": False,
            "esige_kalan_yuzde_puan": 20.0, **k}


def test_kural_motoru():
    g = {"kapasite": {"vcpu": kap(), "memory": kap(tahmini_esige_kalan_gun=20), "disk": kap(esige_kalan_yuzde_puan=4.0)},
         "log_anomalileri": {"kayitlar": []}, "ariza_olasiligi": {"uyari": False}}
    assert [(r["tur"], r["bilesen"]) for r in rules(g)] == [("kapasite_genisletme", "memory"), ("izleme", "disk")]
    g["log_anomalileri"]["kayitlar"] = [{"tur": "servis", "bilesen": s} for s in ("nova_api", "neutron")]
    assert rules(g)[0] == {"oncelik": 1, "tur": "olay_yonetimi", "bilesen": "platform"}
