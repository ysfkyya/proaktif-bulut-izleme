"""Tez için ek (tanımlayıcı) analizler; hiçbiri S1–S4 yanıtlarını değiştirmez.

1) eşiğe kalan süre sonuçlarının dönemlere göre kırılımı (eğitim sonu, doğrulama, test),
2) öneri senaryolarının karar anlarındaki tahminler ve gerçekleşen aşım günleri (operasyonel örnek),
3) bir aşımdan 30 gün önce yapılan tahminin yolu (şekil) ve SHAP ilk özellikleri (şekil),
4) talep loglarının gelecek büyümeyle ilişkisi (yalnız eğitim dönemi),
5) arıza öngörüsünün öncül kaydına ve türe göre kırılımı, yanlış uyarıların kaynağı,
6) önceki veri kümesiyle karşılaştırma (onceki-veri/results).
Çıktı: uretilen/ek.tex, uretilen/tablo_ek_*.tex, results/ek_analiz.json, 4 şekil.
Kullanım: python -m cloudmon.rapor_ek
"""
from __future__ import annotations

import json
import shutil

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from cloudmon import config as C  # noqa: E402
from cloudmon.sekil import duzenle  # noqa: E402
from cloudmon.rapor_asama2 import FIG_THESIS, M_AD, R_AD, S_AD, T_AD  # noqa: E402
from cloudmon.rapor_asama3 import RN, f1, f2, gun, rows_multirow, yuzde  # noqa: E402
from cloudmon.tex import OLAY_TURU_ACIKLAMA, esc, macros, num  # noqa: E402

HDR = "% OTOMATİK ÜRETİLDİ (python -m cloudmon.rapor_ek) — elle düzenlemeyin.\n"
DAY = pd.Timedelta("1D")
ONCEKI = C.ROOT / "onceki-veri" / "results"
DONEM = {"2025 ikinci yarı": ("2025-07-15", "2025-12-31"), "Doğrulama": ("2026-01-01", "2026-03-31"),
         "Test": ("2026-04-01", "2026-06-30")}
DN = {"2025 ikinci yarı": "Egitim", "Doğrulama": "Dogr", "Test": "Test"}


def oku(p) -> dict:
    return json.loads(p.read_text(encoding="utf-8"))


def yaz(name: str, body: str) -> None:
    (C.THESIS_GEN / f"tablo_ek_{name}.tex").write_text(HDR + body.rstrip("\n") + "\n", encoding="utf-8")


def kaydet(fig, ad: str) -> None:
    duzenle(fig).savefig(C.FIGURES / ad, dpi=300)
    plt.close(fig)
    shutil.copy(C.FIGURES / ad, FIG_THESIS / ad)


# ------------------------------------------------------------ 1) dönem kırılımı
def donemler(S: dict, M: dict, O: dict) -> None:
    blocks = {}
    for r in C.RESOURCES:
        d = pd.read_csv(C.STAGE3_DIR / f"ttt_baslangic_{r}.csv", parse_dates=["baslangic"]).set_index("baslangic")
        sec = f"{C.FINAL_FAMILY}_{S['kaynaklar'][r]['secilen_havuz']}"
        tr = S["kaynaklar"][r]["en_iyi_trend"]
        rows = []
        for ad, (a, b) in DONEM.items():
            g = d.loc[a:b]
            g = g[~g["haric"] & ~g["sansurlu"]]
            e = {k: g[f"tahmin_{k}"] - g["ttt"] for k in (sec, tr, "ets")}
            rows.append(f"{ad} & {len(g)} & " + " & ".join(f1(e[k].abs().mean()) for k in (sec, tr, "ets")) +
                        " & " + " & ".join(yuzde((e[k] > 0).mean()) for k in (sec, tr)))
            x = {"n": len(g), "model_mae": e[sec].abs().mean(), "trend_mae": e[tr].abs().mean(), "ets_mae": e["ets"].abs().mean()}
            O.setdefault("donem", {}).setdefault(r, {})[ad] = {k: float(v) for k, v in x.items()}
            M.update({f"Donem{DN[ad]}N{RN[r]}": str(len(g)), f"Donem{DN[ad]}Model{RN[r]}": f1(x["model_mae"]),
                      f"Donem{DN[ad]}Trend{RN[r]}": f1(x["trend_mae"])})
        blocks[r] = rows
    yaz("donem", rows_multirow(blocks))


# ------------------------------------------------------- 2) operasyonel örnekler
def ornekler(M: dict, O: dict) -> None:
    from cloudmon.ttt import actual
    SC = [s for s in oku(C.LLM_DIR / "senaryolar.json")["senaryolar"] if s["tur"] != "son_saat"]
    gunler = sorted({s["girdi"]["kapasite_verisi_gunu"] for s in SC})
    G = {s["girdi"]["kapasite_verisi_gunu"]: s["girdi"]["kapasite"] for s in SC}
    A = {r: actual(r, pd.DatetimeIndex(gunler)) for r in C.RESOURCES}
    blocks, icinde, toplam, hata = {}, 0, 0, []
    for r in C.RESOURCES:
        rows = []
        for g in gunler:
            k, a = G[g][r], A[r].loc[g]
            t = f"{g[8:10]}.{g[5:7]}.{g[:4]}"
            if k["esik_asildi"]:
                continue
            iv = k["aralik_yuzde80"]
            lo, hi = iv["en_erken_gun"], iv["en_gec_gun"]
            ger = None if a["sansurlu"] else float(a["ttt"])
            son = "--"
            if ger is not None:
                ok = (lo or 91) <= ger <= (hi or 91)
                icinde, toplam, son = icinde + ok, toplam + 1, "Evet" if ok else "Hayır"
                hata.append((k["tahmini_esige_kalan_gun"] or C.TTT_NO_CROSS) - ger)
            rows.append(f"{t} & \\%{num(k['doluluk_yuzde'], 1)} & {gun(k['tahmini_esige_kalan_gun'])} & "
                        f"[{gun(lo)}; {gun(hi)}] & {gun(ger) if ger is not None else 'sansürlü'} & {son}")
        blocks[r] = rows
    yaz("ornek", rows_multirow(blocks))
    h = np.array(hata)
    M.update({"OrnekKapsanan": str(icinde), "OrnekToplam": str(toplam), "OrnekMae": f1(np.abs(h).mean()),
              "OrnekGec": str(int((h > 0).sum()))})
    O["ornek"] = {"kapsanan": icinde, "toplam": toplam, "mae": float(np.abs(h).mean())}


# ------------------------------------------------------------- 3) yol ve SHAP
def yol_sekli(S: dict) -> None:
    """Test dönemindeki ilk aşım epizodundan 30 gün önceki başlangıç: kullanım yolu ve %80 aralık."""
    from cloudmon.asama2 import data
    from cloudmon.ttt import conformal_paths, load
    fig, axs = plt.subplots(3, 1, figsize=(9, 9.5))
    for ax, r in zip(axs, C.RESOURCES):
        K = S["kaynaklar"][r]
        ep = next(e["epizot"] for e in K["olaylar"] if e["epizot"] >= "2026-05-01")
        d = pd.Timestamp(ep) - 30 * DAY
        U = data()[2][r]
        dm, _ = load("model", f"{C.FINAL_FAMILY}__{K['secilen_havuz']}", r)
        dt, _ = load("taban", K["en_iyi_trend"], r)
        i = dm.index.get_loc(d)
        a, u = conformal_paths(dm, r, 0.80)
        t = pd.date_range(d + DAY, periods=60)
        L = pd.read_csv(C.STAGE3_DIR / f"ttt_baslangic_{r}.csv", parse_dates=["baslangic"]).set_index("baslangic").loc[d, "L"]
        ax.plot(U.loc[d - 45 * DAY:d + 60 * DAY], color="black", lw=1.4, label="Gerçekleşen günlük en yüksek kullanım")
        ax.plot(t, dm.iloc[i, :60], color="#1f77b4", lw=1.4, label="Seçilen model")
        ax.fill_between(t, np.asarray(a)[i][:60], np.asarray(u)[i][:60], color="#1f77b4", alpha=0.18, label="Yüzde 80 aralık")
        ax.plot(t, dt.iloc[dt.index.get_loc(d), :60], color="gray", ls="--", lw=1.2, label="Doğrusal trend")
        ax.axhline(L, color="#b22222", lw=1, label="Eşik düzeyi")
        ax.axvline(d, color="gray", ls=":", lw=1)
        ax.set_title(f"{R_AD[r]} (başlangıç {d:%d.%m.%Y}, aşım {pd.Timestamp(ep):%d.%m.%Y})")
        ax.set_ylabel({"vcpu": "vCPU", "memory": "GB", "disk": "TB"}[r])
        ax.grid(alpha=0.3)
    axs[0].legend(loc="lower center", bbox_to_anchor=(0.5, 1.12), ncol=3, frameon=False)
    fig.tight_layout()
    kaydet(fig, "ek_tahmin_yolu.png")


def aciklama_sozluk() -> dict[str, str]:
    D = pd.read_csv(C.TABLES / "ozellik_sozlugu_gunluk.csv").set_index("ozellik")["aciklama"].to_dict()
    return D


def ozellik_ad(o: str, D: dict, sab: dict) -> str:
    """Şekilde kullanılan kısa Türkçe ad."""
    seri = {"vcpu_used": "vCPU", "memory_used_gb": "Bellek", "disk_used_tb": "Disk", "vm_count": "Makine sayısı",
            "vcpu_usage_percent": "vCPU yüzdesi", "memory_usage_percent": "Bellek yüzdesi",
            "disk_usage_percent": "Disk yüzdesi", "api_requests_per_hour": "API isteği", "api_latency_ms": "API gecikmesi",
            "error_rate_percent": "Hata oranı", "network_in_mbps": "Gelen trafik", "network_out_mbps": "Giden trafik"}
    don = {"deger": "bugünkü değer", "fark": "fark", "oran": "pay"}
    if o == "ufuk":
        return "Tahmin ufku"
    if o.startswith(("hdf_", "bas_")):
        return D.get(o) or {"hdf_tatil": "Hedef gün: tatil", "bas_tatil": "Başlangıç günü: tatil"}.get(
            o, ("Hedef gün: " if o.startswith("hdf") else "Başlangıç günü: ") +
            ["pazartesi", "salı", "çarşamba", "perşembe", "cuma", "cumartesi", "pazar"][int(o[-1])])
    if o.startswith("c_"):
        r, t = o[2:].split("__")
        return f"{R_AD[r]}: " + {"kapasite": "kurulu kapasite", "esige_pay": "eşiğe kalan pay"}[t]
    if o.startswith("t_"):
        return {"t_haftanin_gunu": "Haftanın günü", "t_hafta_sonu": "Hafta sonu", "t_resmi_tatil": "Resmî tatil", "t_ay": "Ay", "t_ayin_gunu": "Ayın günü"}[o]
    if "__" not in o:
        return D.get(o, o)
    s, t = o.split("__", 1)
    import re
    tt = don.get(t) or re.sub(r"^gecikme(\d+)$", r"\1 gün önce", t)
    tt = re.sub(r"^ort(\d+)$", r"\1 günlük ortalama", tt)
    tt = re.sub(r"^std(\d+)$", r"\1 günlük sapma", tt)
    tt = re.sub(r"^egim(\d+)$", r"\1 günlük eğim", tt)
    tt = re.sub(r"^rz(\d+)$", r"robust z", tt)
    if s.startswith("m_"):
        b = s[2:]
        k = "en yüksek" if b.endswith("_max") else "ortalama"
        return f"{seri[b.rsplit('_', 1)[0]]} ({k}), {tt}"
    if s.startswith("l_sablon") and s[8:].isdigit():
        return f"Log: {sab[int(s[8:])]} (şablon {s[8:]}), {tt}"
    ad = {"l_toplam": "toplam", "l_sablon_yeni": "yeni şablon", "l_sablon_nadir": "nadir şablon"}.get(s)
    if ad is None:
        tur, x = s[2:].split("_", 1)
        ad = f"{ {'servis': 'servis', 'seviye': 'düzey', 'host': 'sunucu grubu'}[tur] } {x}".strip()
    return f"Log: {ad}, {tt}"


KAT_AD = {"slow_response": "yavaş yanıt", "connection_pool_warn": "bağlantı havuzu", "memory_pressure": "bellek baskısı",
          "scheduler_degradation": "zamanlayıcı", "quota_pressure": "kota", "disk_io_degradation": "disk G/Ç",
          "cascade_indicator": "zincirleme belirti", "timeout": "zaman aşımı", "db_connection": "veri tabanı bağlantısı",
          "auth_failure": "kimlik doğrulama", "network_error": "ağ hatası", "scheduler_error": "zamanlayıcı hatası",
          "io_error": "G/Ç hatası"}


def shap_sekli(M: dict, O: dict) -> None:
    SH, D = oku(C.STAGE3_DIR / "shap.json"), aciklama_sozluk()
    T = pd.read_csv(C.TABLES / "log_sablonlar.csv").set_index("template_id")
    sab = {int(i): KAT_AD[k] for i, k in T["baskin_kategori"].dropna().items()}
    fig, axs = plt.subplots(3, 1, figsize=(8.5, 10.5))
    renk = {"metrik": "#1f77b4", "log": "#d62728", "kapasite": "#2ca02c", "takvim": "#9467bd", "takvim_yapisal": "#9467bd", "ufuk": "gray"}
    for ax, r in zip(axs, C.RESOURCES):
        L = SH[r]["metrik_log"]["ufuklar"]["30"]["ilk10"][::-1]
        ax.barh([ozellik_ad(o["ozellik"], D, sab) for o in L], [o["ort_mutlak_shap"] for o in L], color=[renk[o["grup"]] for o in L])
        ax.set_title(R_AD[r])
        ax.grid(alpha=0.3, axis="x")
        ilk = [o for o in L[::-1] if o["grup"] == "log"]
        O.setdefault("shap_ilk_log", {})[r] = [ozellik_ad(o["ozellik"], D, sab) for o in ilk]
        O.setdefault("shap_ilk10", {})[r] = [ozellik_ad(o["ozellik"], D, sab) for o in L[::-1]]
    axs[-1].set_xlabel("Ortalama mutlak SHAP değeri (günlük değişim hızı; vCPU, GB, TB)")
    from matplotlib.patches import Patch
    axs[0].legend(handles=[Patch(color=renk[k], label=a) for k, a in (("metrik", "Metrik"), ("log", "Log"), ("kapasite", "Kapasite"),
                  ("takvim", "Takvim"), ("ufuk", "Ufuk"))], loc="lower center", bbox_to_anchor=(0.1, 1.12), ncol=5, frameon=False)
    fig.tight_layout()
    kaydet(fig, "ek_shap.png")


# ------------------------------------------------------ 4) log öncülü: talep → kullanım
def log_oncul(M: dict, O: dict) -> None:
    """Bugünkü 7 günlük uyarı ortalaması ve 14 günlük geçmiş büyüme, SONRAKİ 14 günlük büyümeyle ne kadar ilişkili? (eğitim)"""
    from cloudmon.asama2 import data
    P = pd.read_parquet(C.LOGS_PARSED)
    z = next(c for c in P.columns if "time" in c or "zaman" in c)
    kat = {"vcpu": "scheduler_degradation", "memory": "memory_pressure", "disk": "disk_io_degradation"}
    a, b = pd.Timestamp(C.TRAIN_START), pd.Timestamp(C.TRAIN_END).normalize()
    fig, axs = plt.subplots(3, 1, figsize=(9, 8), sharex=True)
    for ax, r in zip(axs, C.RESOURCES):
        U, cap = data()[2][r], None
        g = P[P["category"] == kat[r]].groupby(pd.to_datetime(P[z]).dt.normalize()).size()
        g = g.reindex(U.index, fill_value=0).rolling(7).mean()
        B = U.rolling(7).mean()
        gel, gec = (B.shift(-14) - B) / B * 100, (B - B.shift(14)) / B * 100
        X = pd.DataFrame({"log": g, "gel": gel, "gec": gec}).loc[a:b - 14 * DAY].dropna()
        c1, c2 = X["log"].corr(X["gel"], method="spearman"), X["gec"].corr(X["gel"], method="spearman")
        O.setdefault("log_oncul", {})[r] = {"log_gelecek": float(c1), "gecmis_gelecek": float(c2), "n": len(X)}
        M.update({f"OnculLog{RN[r]}": f2(c1), f"OnculGecmis{RN[r]}": f2(c2)})
        ax.plot(X.index, X["gel"], color="black", label="Sonraki 14 günün büyümesi (%)")
        ax.set_ylabel("Büyüme (%)")
        ax2 = ax.twinx()
        ax2.plot(X.index, X["log"], color="#d62728", lw=1, label="İlgili uyarıların 7 günlük ortalaması")
        ax2.set_ylabel("Uyarı / gün")
        ax.set_title(f"{R_AD[r]} ({KAT_AD[kat[r]]} uyarıları)")
        ax.grid(alpha=0.3)
        if r == "vcpu":
            h1, l1 = ax.get_legend_handles_labels()
            h2, l2 = ax2.get_legend_handles_labels()
            ax.legend(h1 + h2, l1 + l2, loc="lower center", bbox_to_anchor=(0.5, 1.14), ncol=2, frameon=False)
    fig.tight_layout()
    kaydet(fig, "ek_log_oncul.png")


# ------------------------------------------------------------------ 5) arıza
def ariza(M: dict, O: dict) -> None:
    from cloudmon.ariza import HOUR, TEST, VAL, episodes, label
    T = oku(C.STAGE4_DIR / "test.json")["ufuklar"]["24"]
    D = oku(C.STAGE4_DIR / "secim.json")["24"]["yontemler"]
    ev = pd.read_csv(C.EVENTS_CSV, parse_dates=["start", "precursor_start", "end"])
    ev = ev[ev.kind.isin(C.FAIL_KINDS)].sort_values("start")
    rows, say = [], {}
    for ad, span, yon in (("Doğrulama", VAL, {k: D[k]["dogrulama"]["yakalandi"] if D[k].get("dogrulama") else None for k in D}),
                          ("Test", TEST, {k: T["yontemler"][k]["test"]["yakalandi"] if T["yontemler"][k].get("test") else None
                                          for k in T["yontemler"]})):
        e = ev[(ev.start >= span[0]) & (ev.start < span[1])].reset_index(drop=True)
        for i, (on, m) in enumerate((("Var", e.precursor_start.notna()), ("Yok", e.precursor_start.isna()))):
            c = {}
            for k in ("model_log", "model_metrik_log", "taban_robust_z"):
                y = yon[k]
                assert len(y) == len(e), "olay listesi değerlendirmeyle aynı değil"
                c[k] = f"{int(np.sum(np.array(y)[m]))}/{int(m.sum())}"
                say[f"{ad}_{on}_{k}"] = c[k]
            rows.append(f"{ad if i == 0 else ''} & {on} & " + " & ".join(c.values()) + " \\\\")
        if ad == "Doğrulama":
            rows.append("\\hline")
    yaz("ariza_oncul", "\n".join(rows))
    O["ariza_oncul"] = say
    for a_, A_ in (("Doğrulama", "Dogr"), ("Test", "Test")):
        for o_ in ("Var", "Yok"):
            M[f"Yakala{A_}Oncul{o_}"] = say[f"{a_}_{o_}_model_log"]
    # tür kırılımı (test)
    y = np.array(T["yontemler"]["model_log"]["test"]["yakalandi"])
    lead = np.array([np.nan if v is None else v for v in T["yontemler"]["model_log"]["test"]["oncul_sure"]], float)
    tur = pd.DataFrame({"tur": [o["tur"] for o in T["olaylar"]], "oncul": [o["oncul_kayitli"] for o in T["olaylar"]], "y": y, "l": lead})
    rows = []
    for t, g in sorted(tur.groupby("tur"), key=lambda x: OLAY_TURU_ACIKLAMA[x[0]][0]):
        rows.append(f"{OLAY_TURU_ACIKLAMA[t][0]} & {len(g)} & {int(g.oncul.sum())} & {int(g.y.sum())} & "
                    f"{f1(g.l.median()) if g.y.any() else '--'} \\\\")
    yaz("ariza_tur", "\n".join(rows))
    # yanlış uyarı epizotları: kaçı veriye bilerek konan "kendiliğinden düzelen belirti" ile ilişkili?
    s = pd.read_parquet(C.STAGE4_DIR / "test_skorlar.parquet")["h24_model_log"].dropna()
    al = (s >= T["yontemler"]["model_log"]["esik"]).to_numpy()
    e = ev[(ev.start >= TEST[0]) & (ev.start < TEST[1])]
    lab = label(s.index, e.start, 24)
    yan = [g for g in episodes(s.index, al, 24) if not lab[g].any()]
    assert len(yan) == T["yontemler"]["model_log"]["test"]["epizot"] - T["yontemler"]["model_log"]["test"]["dogru_epizot"]
    Y = pd.DataFrame(oku(C.DATA_RAW / "tasarim_gercegi.json")["yanlis_alarmlar"])
    Y[["baslangic", "bitis"]] = Y[["baslangic", "bitis"]].apply(pd.to_datetime)
    Y = Y[(Y.bitis >= TEST[0]) & (Y.baslangic < TEST[1])]
    bag = olay = 0
    for g in yan:
        a, b = s.index[g[0]], s.index[g[-1]] + HOUR
        if ((Y.baslangic < b) & (Y.bitis + pd.Timedelta("24h") > a)).any():
            bag += 1
        elif ((ev.start < a) & (ev.end + pd.Timedelta("24h") > a)).any():
            olay += 1
    tet = sum(bool(al[(s.index + HOUR > r_.baslangic) & (s.index < r_.bitis)].any()) for r_ in Y.itertuples())
    O["yanlis_uyari"] = {"epizot": len(yan), "belirti_kaynakli": bag, "onceki_ariza_sonrasi": olay, "belirti_sayisi": len(Y), "uyari_verilen_belirti": tet}
    M.update({"YanlisEpizot": str(len(yan)), "YanlisBelirti": str(bag), "YanlisArizaSonrasi": str(olay),
              "YanlisDiger": str(len(yan) - bag - olay), "BelirtiSayisi": str(len(Y)), "BelirtiUyari": str(tet)})
    for k, A_ in (("model_log", "ModelLog"), ("model_metrik_log", "ModelMetrik"), ("taban_robust_z", "Robust"), ("taban_isolation_forest", "Forest")):
        q, t_ = T["yontemler"][k], T["yontemler"][k]["test"]
        M.update({f"S{'uc'}{A_}Yak": f"{t_['yakalanan']}/{t_['n_olay']}", f"Suc{A_}Kes": f2(t_["kesinlik"]), f"Suc{A_}Fa": f2(t_["yanlis_alarm_gun"]),
                  f"Suc{A_}P": num(q["kaydirma"]["p"], 3), f"Suc{A_}Olay": f2(q["olay_prauc"]), f"Suc{A_}Fbir": f2(t_["f1"]),
                  f"Suc{A_}Rast": f2(q["kaydirma"]["rastgele_ortalama"])})


# ------------------------------------------------------------ 6) önceki veri
def onceki(S: dict, M: dict, O: dict) -> None:
    if not ONCEKI.exists():
        raise FileNotFoundError("onceki-veri/results yok; karşılaştırma tablosu üretilemez")
    def topla(kok, s3):
        a, t = oku(kok / "denetim_ozet.json"), oku(kok / "asama4" / "test.json")
        e = pd.read_csv(kok / "tables" / "denetim_esik_asimlari.csv")
        e = e[e.donem == "test"].set_index("kaynak").gun_maks_asim
        z, ll = oku(kok / "asama2_ozet.json"), oku(kok / "llm" / "degerlendirme.json")
        m = t["ufuklar"]["24"]["yontemler"]["model_log"]
        out = {"Log satırı": num(a["loglar"]["satir"]) if "satir" in a["loglar"] else num(sum(a["loglar"]["seviye"].values())),
               "Arıza ve bozulma (toplam / test)": f"{a['olaylar']['ariza_bozulma']} / {a['olaylar']['ariza_bozulma_donem']['test']}",
               "Öncül belirti kaydı olan olay": yuzde(a["olaylar"]["oncul_var"] / a["olaylar"]["ariza_bozulma"]),
               "Testte eşik üstü gün (vCPU / bellek / disk)": " / ".join(str(int(e[r])) for r in C.RESOURCES),
               "Seçilen model ailesi": M_AD[z["nihai_aile_onerisi"]]}
        for r in C.RESOURCES:
            q = s3["testler"]["S1"][r]
            K = s3["kaynaklar"][r]["yontemler"]
            out[f"{R_AD[r]}: model / trend hatası (gün)"] = f"{f1(K[q['model']]['ttt']['mae_gun'])} / {f1(K[q['taban']]['ttt']['mae_gun'])}"
        out["Testte önceden yakalanan arıza (24 saat)"] = f"{m['test']['yakalanan']}/{m['test']['n_olay']}"
        out["Testte günlük yanlış uyarı"] = f2(m["test"]["yanlis_alarm_gun"])
        for q in ("S1", "S2"):
            out[f"{q} yanıtı"] = s3["yanitlar"][q]["yanit"]
        out["S3 yanıtı"], out["S4 yanıtı"] = t["S3"]["yanit"], ll["S4"]
        return out
    A, B = topla(ONCEKI, oku(ONCEKI / "asama3" / "ttt_sonuclar.json")), topla(C.RESULTS, S)
    yaz("onceki", "\n".join(f"{k} & {A[k]} & {B[k]} \\\\" for k in A))
    O["onceki"] = {"onceki": A, "bu_calisma": B}
    M.update({f"OncekiS{n}": A[f"S{i} yanıtı"] for i, n in ((1, "bir"), (2, "iki"), (3, "uc"), (4, "dort"))})


def tasarim(M: dict) -> None:
    """Sentetik veri üretecinin tasarım parametreleri (metinde kullanılır)."""
    import re
    t = (C.DATA_RAW / "uretec" / "uret.py").read_text(encoding="utf-8")
    ikili = lambda ad: re.search(ad + r"\s*= \(([\d.]+), ([\d.]+)\)", t).groups()  # noqa: E731
    for ad, k in (("Rejim", "REJIM_GUN"), ("Tedarik", "TEDARIK_GUN"), ("OnculTasarim", "ONCUL_SAAT")):
        a, b = ikili(k)
        M[f"{ad}Min"], M[f"{ad}Maks"] = a, b
    M["TalepGecikme"] = re.search(r"GECIKME_GUN = (\d+)", t).group(1)
    M["UretecTohum"] = re.search(r"TOHUM = (\d+)", t).group(1)
    ev = pd.read_csv(C.EVENTS_CSV)
    M["OnculYok"] = str(int((ev.kind.isin(C.FAIL_KINDS) & ev.precursor_start.isna()).sum()))
    M["ArizaTurSayisi"] = str(ev[ev.kind.isin(C.FAIL_KINDS)]["event_type"].nunique())
    Y = pd.to_datetime(pd.DataFrame(oku(C.DATA_RAW / "tasarim_gercegi.json")["yanlis_alarmlar"]).baslangic)
    M["BelirtiToplam"] = str(len(Y))
    M["BelirtiEgitim"] = str(int((Y < C.VAL_START).sum()))
    M["BelirtiDogr"] = str(int(((Y >= C.VAL_START) & (Y < C.TEST_START)).sum()))


def ariza_araligi(M: dict) -> None:
    """Üretecin arızalar arasına koyduğu en kısa aralığın sonuca etkisi (sonuçlar görüldükten sonra yapılan analiz)."""
    import re
    from sklearn.metrics import average_precision_score
    from cloudmon.ariza import label
    t = (C.DATA_RAW / "uretec" / "uret.py").read_text(encoding="utf-8")
    ara = int(re.search(r"yerlestir\(N_ARIZA, dolu, (\d+)\)", t).group(1))
    T = pd.read_parquet(C.STAGE4_DIR / "test_skorlar.parquet")
    E = pd.read_csv(C.EVENTS_CSV, parse_dates=["start", "end"])
    E = E[E.kind.isin(C.FAIL_KINDS)]
    y = label(T.index, E.start, 24)
    an, son = (T.index + pd.Timedelta("1h")).to_numpy(), np.sort(E.end.to_numpy())
    gecen = (an - son[np.searchsorted(son, an, "right") - 1]) / np.timedelta64(1, "h")
    q = T["h24_model_log"].notna().to_numpy() & (gecen >= ara)
    M["ArizaAralik"], M["UzakSaat"] = str(ara), num(int(q.sum()))
    m = oku(C.STAGE4_DIR / "test.json")["ufuklar"]["24"]["yontemler"]["model_log"]["test"]
    M["OnculMedyan"] = num(m["oncul_sure_medyan_saat"], 1)
    M["ArizaTestSure"] = "\\%" + num(100 * m["uyari_sure_orani"], 0)
    M["UzakOran"] = num(float(y[q].mean()), 2)
    for ad, c in (("Model", "h24_model_log"), ("Robust", "h24_taban_robust_z")):
        M[f"Uzak{ad}"] = num(float(average_precision_score(y[q], T[c].to_numpy()[q])), 2)


def zayifliklar(M: dict, O: dict) -> None:
    """Sentetik verinin gerçek platformlardan ayrıldığı noktalar (Sınırlılıklar'da kullanılır)."""
    m = pd.read_csv(C.METRICS_CSV, parse_dates=["timestamp"]).set_index("timestamp")
    e = pd.read_csv(C.EVENTS_CSV, parse_dates=["start", "end"])
    a = e[e.kind.isin(C.FAIL_KINDS)].sort_values("start")
    g = pd.read_csv(C.RAW_LOGS_CSV, parse_dates=["timestamp"])
    ay = g.groupby(g.timestamp.dt.to_period("M")).size()
    vm = m.vm_count.resample("MS").mean()
    ara = (a.start - a.end.shift()).dt.total_seconds() / 3600
    icinde = np.zeros(len(m), bool)
    for b, s in zip(a.start, a.end):
        icinde |= (m.index >= b.floor("h")) & (m.index <= s)
    ilk = g.groupby("host").timestamp.min()
    assert (ilk < m.index[0] + 31 * DAY).all(), "sunucuların hepsi ilk ayda görülmüyor; metni güncelleyin"
    assert ara.min() > 0, "üst üste binen arıza var; metni güncelleyin"
    x = {"log_ay_min": int(ay.min()), "log_ay_maks": int(ay.max()), "vm_kat": float(vm.iloc[-1] / vm.iloc[0]),
         "ariza_gun": len(m) / 24 / len(a), "ariza_bosluk_min_saat": float(ara.min()), "sunucu": len(ilk)}
    for r, (_, _, p) in C.RESOURCES.items():
        x[f"doluluk_ariza_{r}"], x[f"doluluk_normal_{r}"] = float(m[p][icinde].mean()), float(m[p][~icinde].mean())
        x[f"esik_ustu_gun_{r}"] = float((m[p].resample("D").max() >= C.THRESHOLDS[r]).mean())
        M[f"EsikGunPayi{RN[r]}"] = "\\%" + num(100 * x[f"esik_ustu_gun_{r}"], 0)
    O["veri_zayifliklari"] = x
    M.update({"LogAyMin": num(x["log_ay_min"]), "LogAyMaks": num(x["log_ay_maks"]), "VmKat": num(x["vm_kat"], 1),
              "ArizaGun": num(x["ariza_gun"], 0), "ArizaBosluk": num(np.floor(x["ariza_bosluk_min_saat"]), 0), "SunucuSayisi": str(len(ilk)),
              "DolulukArizaVcpu": "\\%" + num(x["doluluk_ariza_vcpu"], 0), "DolulukNormalVcpu": "\\%" + num(x["doluluk_normal_vcpu"], 0)})


def kullanim_hatasi(S: dict, M: dict, O: dict) -> None:
    """Kayan başlangıçlı testte kullanım tahmininin MAE ve RMSE değerleri (kaynağın biriminde) ve naife karşı DM testleri."""
    from cloudmon.ttt import H_USAGE, abs_err, load
    blocks = {}
    for r in C.RESOURCES:
        K = S["kaynaklar"][r]
        idx = pd.read_csv(C.STAGE3_DIR / f"ttt_baslangic_{r}.csv", parse_dates=["baslangic"])["baslangic"]
        rows, b = [], 1 if r == "disk" else 0
        for ad, (tur, isim) in {"Seçilen model": ("model", f"{C.FINAL_FAMILY}__{K['secilen_havuz']}"),
                                T_AD[K["en_iyi_trend"]]: ("taban", K["en_iyi_trend"]), "ETS": ("taban", "ets"), "Naif": ("taban", "naif")}.items():
            e = {h: abs_err(load(tur, isim, r)[0].reindex(idx), r, h).dropna() for h in H_USAGE}
            mae, rm = [float(v.mean()) for v in e.values()], [float(np.sqrt((v ** 2).mean())) for v in e.values()]
            O.setdefault("kullanim_hatasi", {}).setdefault(r, {})[ad] = {"mae": mae, "rmse": rm, "n": [len(v) for v in e.values()]}
            rows.append(f"{ad} & " + " & ".join(num(v, b) for v in mae + rm))
        blocks[r] = rows
    yaz("kullanim_hatasi", rows_multirow(blocks))
    P = [t["p_tek_yonlu"] for r in C.RESOURCES for t in S["testler"]["naife_karsi_dm"][r].values()]
    M["NaifDmEnBuyuk"] = num(max(P), 3)


def genisletme_notu(M: dict) -> None:
    """Tabloların altına yazılan not: hangi dönemde hangi kaynağın kapasitesi genişletildi (yönerge 7)."""
    ad, d = {"vCPU": "vCPU", "Bellek": "bellek", "Disk": "disk"}, {}
    for s in (C.THESIS_GEN / "tablo_kapasite_degisimleri.tex").read_text(encoding="utf-8").splitlines():
        if not s.startswith("%") and "&" in s:
            h = [x.strip() for x in s.rstrip("\\ ").split("&")]
            d.setdefault(h[4], {}).setdefault(ad[h[0]], []).append(h[1])
    bas = pd.Timestamp(DONEM["2025 ikinci yarı"][0])
    sec = lambda p: "; ".join(f"{k} " + ", ".join(v) for k, v in p.items() if v)  # noqa: E731
    geri = {k: [t for p in d.values() for t in p.get(k, []) if pd.to_datetime(t, dayfirst=True) >= bas] for k in ad.values()}
    M["GenNotDogr"] = f"Doğrulama dönemindeki kapasite genişletmeleri: {sec(d['Doğrulama'])}"
    M["GenNotTest"] = f"Test dönemindeki kapasite genişletmeleri: {sec(d['Test'])}"
    M["GenNotGeri"] = f"Değerlendirilen aralıktaki kapasite genişletmeleri: {sec(geri)}"


def metin_ornekleri(S: dict, M: dict) -> None:
    """Metinde tek tek anılan örnek tahminler."""
    e = max((o for o in S["kaynaklar"]["vcpu"]["olaylar"] if o["once_gun"] == 1),
            key=lambda o: o[f"{C.FINAL_FAMILY}_{S['kaynaklar']['vcpu']['secilen_havuz']}"])
    M["HataliTarih"] = f"{pd.Timestamp(e['epizot']):%d.%m.%Y}"
    M["HataliTahmin"] = num(e[f"{C.FINAL_FAMILY}_{S['kaynaklar']['vcpu']['secilen_havuz']}"], 0)
    for r, g in (("disk", "2026-06-01"), ("vcpu", "2026-05-03")):
        q = pd.read_csv(C.STAGE3_DIR / f"ttt_baslangic_{r}.csv", index_col="baslangic").loc[g]
        k = next(s["girdi"]["kapasite"][r] for s in oku(C.LLM_DIR / "senaryolar.json")["senaryolar"]
                 if s["girdi"]["kapasite_verisi_gunu"] == g)   # model karar günü yeniden eğitilmiştir (tablo_ek_ornek ile aynı)
        M[f"OrnekTahmin{RN[r]}"] = num(k["tahmini_esige_kalan_gun"], 0)
        M[f"OrnekGercek{RN[r]}"] = num(q["ttt"], 0)


def surumler(M: dict) -> None:
    import platform
    from importlib.metadata import version
    M["SurumPython"] = ".".join(platform.python_version_tuple()[:2])
    for ad, p in (("Pandas", "pandas"), ("Sklearn", "scikit-learn"), ("Lgbm", "lightgbm"), ("Xgb", "xgboost"), ("Catboost", "catboost"),
                  ("Statsmodels", "statsmodels"), ("Sksurv", "scikit-survival"), ("Drain", "drain3"), ("Shap", "shap"), ("Matplotlib", "matplotlib")):
        M[f"Surum{ad}"] = version(p)


def yapilandirma(S: dict) -> None:
    """Geriye dönük testte kullanılan nihai ayarlar."""
    ad = {"learning_rate": "öğrenme oranı", "l2_leaf_reg": "L2", "iterations": "ağaç", "depth": "derinlik"}
    rows = []
    for r in C.RESOURCES:
        K = S["kaynaklar"][r]["yapilandirmalar"][S["kaynaklar"][r]["secilen_havuz"]]
        p = ", ".join(f"{ad[k]} {num(v, 2 if k == 'learning_rate' else 0)}" for k, v in K["parametre"].items())
        rows.append(f"{R_AD[r]} & {S_AD[K['yontem']]} & {'tümü' if K['k'] == 'tumu' else K['k']} & {p} \\\\")
    yaz("yapilandirma", "\n".join(rows))


def ekler() -> None:
    """Ek tabloları: seçilen özellikler ve arama uzayları."""
    from cloudmon import asama2, ariza as AR
    from cloudmon.asama3 import best_config, chosen_pool
    D = aciklama_sozluk()
    T = pd.read_csv(C.TABLES / "log_sablonlar.csv").set_index("template_id")
    sab = {int(i): KAT_AD[k] for i, k in T["baskin_kategori"].dropna().items()}
    rows = []
    for r in C.RESOURCES:
        c = best_config(r, chosen_pool(r), C.FINAL_FAMILY)
        L = asama2.selected(r, chosen_pool(r), "tam", c["yontem"], c["k"])[:25]
        rows += [f"{R_AD[r] if i == 0 else ''} & {i + 1} & {esc(ozellik_ad(o, D, sab))} \\\\" for i, o in enumerate(L)] + ["\\hline"]
    yaz("secilen", "\n".join(rows[:-1]))


def main() -> None:
    S = oku(C.STAGE3_DIR / "ttt_sonuclar.json")
    M, O = {}, {}
    donemler(S, M, O)
    ornekler(M, O)
    yol_sekli(S)
    shap_sekli(M, O)
    log_oncul(M, O)
    ariza(M, O)
    tasarim(M)
    ariza_araligi(M)
    zayifliklar(M, O)
    genisletme_notu(M)
    metin_ornekleri(S, M)
    surumler(M)
    kullanim_hatasi(S, M, O)
    yapilandirma(S)
    ekler()
    if (C.LLM_DIR / "degerlendirme.json").exists():
        onceki(S, M, O)
    else:
        print("UYARI: LLM değerlendirmesi yok; önceki veri karşılaştırması üretilmedi")
    (C.THESIS_GEN / "ek.tex").write_text(macros(M), encoding="utf-8")
    (C.RESULTS / "ek_analiz.json").write_text(json.dumps(O, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(O, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
