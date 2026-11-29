"""Tez için otomatik LaTeX parçaları (yönergeler §11: tezde elle sayı yazılmaz).

Sonuç dosyalarından (results/) okur; kou-fbe-latex-tez/uretilen/ altına
- <asama>.tex     : \\newcommand makroları (metin içi sayılar)
- tablo_*.tex     : tabular gövdeleri
yazar. Tez metni bunları \\input ile kullanır.
"""
from __future__ import annotations

import json
import re

import pandas as pd

from cloudmon import config as C


def num(x, nd=0) -> str:
    """Tez biçimi: binlik ayırıcı nokta, ondalık virgül."""
    if nd == 0:
        return f"{int(round(x)):,}".replace(",", ".")
    return f"{x:,.{nd}f}".replace(",", "X").replace(".", ",").replace("X", ".")


def esc(s: str) -> str:
    s = str(s).replace("<*>", "<DEĞİŞKEN>")     # kontrol listesi: "*" kullanılmaz
    rep = {"\\": r"\textbackslash{}", "_": r"\_", "%": r"\%", "&": r"\&", "#": r"\#",
           "$": r"\$", "{": r"\{", "}": r"\}", "~": r"\textasciitilde{}", "^": r"\^{}",
           "<": r"\textless{}", ">": r"\textgreater{}"}
    return "".join(rep.get(ch, ch) for ch in s)


def macros(d: dict[str, str]) -> str:
    out = ["% OTOMATİK ÜRETİLDİ (python -m cloudmon.tex) — elle düzenlemeyin."]
    for k, v in d.items():
        if not re.fullmatch(r"[A-Za-z]+", k):
            raise ValueError(f"makro adı yalnız harf olmalı: {k}")
        out.append(f"\\newcommand{{\\{k}}}{{{v}}}")
    return "\n".join(out) + "\n"


def asama1() -> None:
    P = json.loads((C.RESULTS / "log_ayristirma_ozet.json").read_text(encoding="utf-8"))
    F = json.loads((C.RESULTS / "ozellik_ozet.json").read_text(encoding="utf-8"))
    Dg = pd.read_csv(C.TABLES / "ozellik_sozlugu_gunluk.csv")
    Ds = pd.read_csv(C.TABLES / "ozellik_sozlugu_saatlik.csv")
    T = pd.read_csv(C.TABLES / "log_sablonlar.csv")
    Xg = pd.read_parquet(C.FEATURES_DAILY)
    Xs = pd.read_parquet(C.FEATURES_HOURLY)
    warm_d = int((Xg.index < Xg.dropna().index[0]).sum())
    warm_h = int((Xs.index < Xs.dropna().index[0]).sum())
    log_series_d = Dg.loc[Dg.grup == "log", "temel_seri"].nunique()
    mem_example = Dg[Dg.temel_seri.str.startswith("memory_used_gb")]
    m = {
        "HamMetrikSutun": "15",
        "BagimsizMetrik": "12",
        "LogSatir": num(P["satir"]),
        "DrainBenzerlik": num(C.DRAIN_SIM_TH, 1),
        "DrainDerinlik": str(C.DRAIN_DEPTH),
        "SablonSayisi": str(P["sablon_sayisi"]),
        "NadirSablon": str(P["nadir_sablon"]),
        "NadirMinGun": str(C.LOG_TEMPLATE_MIN_DAYS),
        "EslesmeyenDogrulama": num(100 * P["eslesmeyen_oran"]["dogrulama"], 2),
        "EslesmeyenTest": num(100 * P["eslesmeyen_oran"]["test"], 2),
        "EslesmeyenDogrulamaSatir": num(P["eslesmeyen_satir"]["dogrulama"]),
        "EslesmeyenTestSatir": num(P["eslesmeyen_satir"]["test"]),
        "KategoriSafligi": num(100 * P["agirlikli_kategori_safligi_egitim"], 2),
        "MetrikTemelSeriGunluk": str(Dg.loc[Dg.grup == "metrik", "temel_seri"].nunique()),
        "LogTemelSeri": str(log_series_d),
        "OzellikGunluk": str(F["gunluk"]["ozellik"]),
        "OzellikSaatlik": str(F["saatlik"]["ozellik"]),
        "MetrikOzellikGunluk": str(F["gunluk"]["grup"]["metrik"]),
        "LogOzellikGunluk": str(F["gunluk"]["grup"]["log"]),
        "KapasiteOzellikGunluk": str(F["gunluk"]["grup"]["kapasite"]),
        "TakvimOzellikGunluk": str(F["gunluk"]["grup"]["takvim"]),
        "MetrikOzellikSaatlik": str(F["saatlik"]["grup"]["metrik"]),
        "LogOzellikSaatlik": str(F["saatlik"]["grup"]["log"]),
        "KapasiteOzellikSaatlik": str(F["saatlik"]["grup"]["kapasite"]),
        "TakvimOzellikSaatlik": str(F["saatlik"]["grup"]["takvim"]),
        "SatirGunluk": num(F["gunluk"]["satir"]),
        "SatirSaatlik": num(F["saatlik"]["satir"]),
        "IsinmaGun": str(warm_d),
        "IsinmaSaat": str(warm_h),
        "SabitOzellikGunluk": str(F["gunluk"]["egitimde_sabit_ozellik"]),
        "SabitOzellikSaatlik": str(F["saatlik"]["egitimde_sabit_ozellik"]),
        "BellekOrnekOzellik": str(len(mem_example)),
        "PencereDolulukYuzde": num(100 * C.ROLL_MIN_FRAC),
    }
    out = C.THESIS_GEN
    out.mkdir(parents=True, exist_ok=True)
    (out / "asama1.tex").write_text(macros(m), encoding="utf-8")

    # Tablo: özellik grupları (günlük ve saatlik yan yana)
    def grp(level):
        g = pd.read_csv(C.TABLES / f"ozellik_gruplari_{level}.csv")
        return g.set_index(["grup", "alt_grup"])
    gd, gs = grp("gunluk"), grp("saatlik")
    names = {("metrik", "metrik serisi"): "Metrik", ("kapasite", "kapasite"): "Kapasite",
             ("takvim", "takvim"): "Takvim", ("log", "sablon"): "Log: Drain şablonu",
             ("log", "sablon (nadir/yeni)"): "Log: nadir ve yeni şablon",
             ("log", "servis"): "Log: servis grubu", ("log", "seviye"): "Log: önem seviyesi",
             ("log", "host"): "Log: sunucu grubu", ("log", "toplam"): "Log: toplam"}
    rows = []
    for key, label in names.items():
        a, b = gd.loc[key], gs.loc[key]
        rows.append(f"{label} & {a.temel_seri} & {a.ozellik} & {b.temel_seri} & {b.ozellik} \\\\")
    rows.append("\\hline")
    rows.append(f"Toplam & {int(gd.temel_seri.sum())} & {int(gd.ozellik.sum())} & "
                f"{int(gs.temel_seri.sum())} & {int(gs.ozellik.sum())} \\\\")
    (out / "tablo_ozellik_gruplari.tex").write_text(
        "% OTOMATİK ÜRETİLDİ — elle düzenlemeyin.\n" + "\n".join(rows) + "\n", encoding="utf-8")

    # Tablo: en sık 10 şablon
    rows = []
    for _, r in T[T.template_id >= 0].head(10).iterrows():
        rows.append(f"{r.template_id} & {esc(r.baskin_servis)} & {esc(r.baskin_seviye)} & "
                    f"{num(r.n_egitim)} & \\texttt{{{esc(str(r.sablon)[:70])}}} \\\\")
    (out / "tablo_sik_sablonlar.tex").write_text(
        "% OTOMATİK ÜRETİLDİ — elle düzenlemeyin.\n" + "\n".join(rows) + "\n", encoding="utf-8")

    # Tablo: bellek örneği (memory_used_gb'den türeyen özellikler)
    rows = []
    for _, r in mem_example.iterrows():
        rows.append(f"\\texttt{{{esc(r.ozellik)}}} & {esc(r.aciklama.split(': ', 1)[-1])} \\\\")
    (out / "tablo_bellek_ornegi.tex").write_text(
        "% OTOMATİK ÜRETİLDİ — elle düzenlemeyin.\n" + "\n".join(rows) + "\n", encoding="utf-8")
    print(f"tamam: {out}/asama1.tex + 3 tablo")


def asama0() -> None:
    """Veri denetimi (Aşama 0) makroları ve tabloları."""
    A = json.loads((C.RESULTS / "denetim_ozet.json").read_text(encoding="utf-8"))
    M, O, L = A["metrikler"], A["olaylar"], A["loglar"]
    ad = {"vcpu": "vCPU", "memory": "Bellek", "disk": "Disk"}
    dn = {"egitim": "Eğitim", "dogrulama": "Doğrulama", "test": "Test"}
    m = {
        "MetrikSatir": num(M["satir"]), "EksikSaat": num(M["eksik_saat"]),
        "TekrarZaman": num(M["tekrar_eden_zaman"]), "ApiTepeSaat": str(M["api_tepe_saat"]),
        "ApiDipSaat": str(M["api_dip_saat"]),
        "OlaySayisi": str(O["olay_sayisi"]), "OlayIncident": str(O["tur_sayisi"]["incident"]),
        "OlayDegradation": str(O["tur_sayisi"]["degradation"]),
        "OlayMaintenance": str(O["tur_sayisi"]["maintenance"]), "OlayChange": str(O["tur_sayisi"]["change"]),
        "ArizaBozulma": str(O["ariza_bozulma"]),
        "ArizaEgitim": str(O["ariza_bozulma_donem"]["egitim"]),
        "ArizaDogrulama": str(O["ariza_bozulma_donem"]["dogrulama"]),
        "ArizaTest": str(O["ariza_bozulma_donem"]["test"]),
        "OnculVar": str(O["oncul_var"]), "BakimCakisan": str(O["bakimla_cakisan_ariza"]),
        "LogWarning": num(L["seviye"]["WARNING"]), "LogError": num(L["seviye"]["ERROR"]),
        "LogCritical": num(L["seviye"]["CRITICAL"]),
        "EventIdSatir": num(L["event_id_dolu_satir"]), "EventIdYuzde": num(100 * L["event_id_dolu_oran"], 1),
        "EventIdOlay": str(L["event_id_benzersiz"]),
        "HataOraniKat": num(M["olcek"]["error_rate_percent"]["max_min_orani"]),
        "GecikmeKat": num(M["olcek"]["api_latency_ms"]["max_min_orani"], 1),
        "ApiIstekKat": num(M["olcek"]["api_requests_per_hour"]["max_min_orani"], 1),
        "EsikVcpu": num(C.THRESHOLDS["vcpu"]), "EsikBellek": num(C.THRESHOLDS["memory"]),
        "EsikDisk": num(C.THRESHOLDS["disk"]),
    }
    ep = A["esikler"]["epizot_sayisi"]
    m.update({"EpizotVcpu": str(ep["vcpu_gunluk_maks"]), "EpizotBellek": str(ep["memory_gunluk_maks"]),
              "EpizotDisk": str(ep["disk_gunluk_maks"])})
    out = C.THESIS_GEN
    out.mkdir(parents=True, exist_ok=True)
    (out / "asama0.tex").write_text(macros(m), encoding="utf-8")
    hdr = "% OTOMATİK ÜRETİLDİ (python -m cloudmon.tex) — elle düzenlemeyin.\n"
    # eşik aşımları
    E = pd.read_csv(C.TABLES / "denetim_esik_asimlari.csv")
    rows = []
    for r in C.RESOURCES:
        for dname in ["egitim", "dogrulama", "test"]:
            e = E[(E.kaynak == r) & (E.donem == dname)].iloc[0]
            rows.append(f"{ad[r]} (\\%{num(e.esik)}) & {dn[dname]} & {num(e.saat_asim)} & {num(e.gun_maks_asim)} & "
                        f"{num(e.gun_ort_asim)} & {num(e.maks_yuzde, 1)} \\\\")
    (out / "tablo_esik_asimlari.tex").write_text(hdr + "\n".join(rows) + "\n", encoding="utf-8")
    # kalıcı kapasite değişiklikleri
    K = pd.read_csv(C.TABLES / "denetim_kapasite_basamaklari.csv")
    K = K[K.tur.isin(["artış", "kalıcı düşüş"])]
    rows = []
    for _, k in K.iterrows():
        olay = esc(str(k.eslesen_olay).split(" ")[0]) if isinstance(k.eslesen_olay, str) else "--"
        rows.append(f"{ad[k.kaynak]} & {pd.Timestamp(k.baslangic):%d.%m.%Y} & {num(k.onceki)} & {num(k.sonraki)} & "
                    f"{dn[k.donem]} & {olay} \\\\")
    (out / "tablo_kapasite_degisimleri.tex").write_text(hdr + "\n".join(rows) + "\n", encoding="utf-8")
    # olay türü × dönem
    T = pd.read_csv(C.TABLES / "denetim_olay_donem.csv")
    tn = {"incident": "Arıza (incident)", "degradation": "Bozulma (degradation)",
          "maintenance": "Bakım (maintenance)", "change": "Değişiklik (change)"}
    rows = [f"{tn[t.kind]} & {t.egitim} & {t.dogrulama} & {t.test} \\\\"
            for _, t in T.set_index("kind").loc[list(tn)].reset_index().iterrows()]
    (out / "tablo_olay_donem.tex").write_text(hdr + "\n".join(rows) + "\n", encoding="utf-8")
    import shutil
    for f in ["denetim_kullanim_yuzde.png", "denetim_mutlak_kapasite.png", "denetim_olay_zaman_cizelgesi.png",
              "denetim_api_hata.png", "asama1_yeni_sablon.png"]:
        shutil.copy(C.FIGURES / f, C.ROOT / "kou-fbe-latex-tez" / "resimler" / f)
    print(f"tamam: {out}/asama0.tex + 3 tablo")


if __name__ == "__main__":
    asama0()
    asama1()
