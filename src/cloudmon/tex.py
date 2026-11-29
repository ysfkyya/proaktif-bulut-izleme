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


if __name__ == "__main__":
    asama1()
