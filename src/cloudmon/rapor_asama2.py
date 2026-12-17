"""Aşama 2 sonuçlarının toplanması: tablolar, şekiller, rapor ve tez makroları.

Girdi : results/asama2/runs/*.json (model × k deneyleri), results/asama2/taban/*.json,
        results/asama2/secim/*_tam.json (ön eleme bilgisi)
Çıktı : results/tables/asama2_*.csv, results/figures/asama2_*.png,
        results/asama2_ozet.json, results/asama2_raporu.md,
        kou-fbe-latex-tez/uretilen/asama2.tex + tablo_asama2_*.tex
Kullanım: python -m cloudmon.rapor_asama2   (make asama2-rapor)
Test dönemine bakılmaz; tüm sayılar doğrulama dönemindendir.
"""
from __future__ import annotations

import json
import shutil

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402

from cloudmon import config as C  # noqa: E402
from cloudmon.sekil import duzenle  # noqa: E402
from cloudmon.tex import macros, num  # noqa: E402

RUNS = C.STAGE2_DIR / "runs"
RUNS_V1 = C.STAGE2_DIR / "runs_v1"  # hedef günün takvimi OLMADAN ilk koşu (karşılaştırma için saklanır)
TABAN = C.STAGE2_DIR / "taban"
SEL = C.STAGE2_DIR / "secim"
FIG_THESIS = C.ROOT / "kou-fbe-latex-tez" / "resimler"

R_AD = {"vcpu": "vCPU", "memory": "Bellek", "disk": "Disk"}
M_AD = {"ridge": "Ridge", "lasso": "Lasso", "lgbm": "LightGBM", "xgb": "XGBoost", "catboost": "CatBoost"}
S_AD = {"pearson": "Pearson", "mi": "Karşılıklı bilgi", "lasso": "Lasso katsayısı", "lgbm": "Ağaç önemi"}
H_AD = {"metrik": "Yalnız metrik", "metrik_log": "Metrik + log"}
T_AD = {"naif": "Naif", "mevsimsel_naif": "Mevsimsel naif", "dogrusal_trend": "Doğrusal trend",
        "theil_sen": "Theil–Sen", "ets": "ETS", "sarima": "SARIMA"}
K_ORDER = ["25", "50", "100", "tumu"]
K_AD = {"25": "25", "50": "50", "100": "100", "tumu": "Tümü"}


# ---------------------------------------------------------------- yükleme
def load_runs(dizin=RUNS) -> pd.DataFrame:
    rows = []
    for f in sorted(dizin.glob("*.json")):
        j = json.loads(f.read_text(encoding="utf-8"))
        row = {k: j.get(k) for k in ["kimlik", "kaynak", "havuz", "model", "yontem", "durum",
                                     "havuz_on_eleme_sonrasi", "k_gercek", "cv_skor", "dogrulama_skor",
                                     "egitim_sn", "tahmin_sn", "toplam_sn", "log_payi",
                                     "katman_kararliligi_jaccard"]}
        row["k"] = str(j["k"])
        for h, v in (j.get("dogrulama_mase") or {}).items():
            row[f"mase_h{h}"] = v
        row["en_iyi_parametre"] = json.dumps(j.get("en_iyi_parametre"), ensure_ascii=False)
        rows.append(row)
    d = pd.DataFrame(rows)
    if (d["durum"] != "tamam").any():
        raise RuntimeError("tamamlanmamış ya da yinelenen deney var; rapor bunları ayrıca ele almalı")
    return d


def load_taban() -> pd.DataFrame:
    rows = []
    for f in sorted(TABAN.glob("*.json")):
        j = json.loads(f.read_text(encoding="utf-8"))
        row = {"kaynak": j["kaynak"], "yontem": j["yontem"], "pencere": j.get("pencere"),
               "dogrulama_skor": j["dogrulama_skor"], "basarisiz_kestirim": j.get("basarisiz_kestirim", 0)}
        for h, v in j["dogrulama_mase"].items():
            row[f"mase_h{h}"] = v
        rows.append(row)
    return pd.DataFrame(rows)


def load_prefilter() -> pd.DataFrame:
    rows = []
    for r in C.RESOURCES:
        for p in C.POOLS:
            b = json.loads((SEL / f"{r}_{p}_tam.json").read_text(encoding="utf-8"))["bilgi"]
            rows.append({"kaynak": r, "havuz": p, **{k: b[k] for k in
                         ["baslangic", "eksik_elenen", "sabit_elenen", "korelasyon_elenen", "kalan", "satir"]}})
    return pd.DataFrame(rows)


# ---------------------------------------------------------------- analiz
def analyse(d: pd.DataFrame, t: pd.DataFrame) -> dict:
    hcols = [f"mase_h{h}" for h in C.H_SELECT]
    best_r = d.loc[d.groupby("kaynak")["dogrulama_skor"].idxmin()].set_index("kaynak")
    best_rm = d.loc[d.groupby(["kaynak", "model"])["dogrulama_skor"].idxmin()]
    fam = best_rm.groupby("model")["dogrulama_skor"].mean().sort_values()
    family = fam.index[0]
    best_t = t.loc[t.groupby("kaynak")["dogrulama_skor"].idxmin()].set_index("kaynak")
    trend = t[t.yontem.isin(["dogrusal_trend", "theil_sen"])]
    best_trend = trend.loc[trend.groupby("kaynak")["dogrulama_skor"].idxmin()].set_index("kaynak")
    # model × k: her (kaynak, model, k) için yöntem ve havuz üzerinden en iyi
    mk = d.groupby(["kaynak", "model", "k"])["dogrulama_skor"].min().unstack("k")[K_ORDER]
    # nihai aile × k × havuz
    fk = (d[d.model == family].groupby(["kaynak", "havuz", "k"])["dogrulama_skor"].min()
          .unstack("k")[K_ORDER].reindex(list(C.RESOURCES), level=0))
    pool = d.groupby(["kaynak", "havuz"])["dogrulama_skor"].min().unstack()
    pool_med = d.groupby(["kaynak", "havuz"])["dogrulama_skor"].median().unstack()
    meth = d.groupby(["kaynak", "yontem"])["dogrulama_skor"].median().unstack()
    kmed = d.groupby(["kaynak", "k"])["dogrulama_skor"].median().unstack()[K_ORDER]
    k_best_count = (d.loc[d.groupby(["kaynak", "havuz", "model", "yontem"])["dogrulama_skor"].idxmin(), "k"]
                    .value_counts().reindex(K_ORDER, fill_value=0))
    stab = d.groupby(["kaynak", "k"])["katman_kararliligi_jaccard"].mean().unstack()[K_ORDER]
    logshare = d[d.havuz == "metrik_log"].groupby(["kaynak", "k"])["log_payi"].mean().unstack()[K_ORDER]
    cvcorr = {r: float(g["cv_skor"].corr(g["dogrulama_skor"], method="spearman"))
              for r, g in d.groupby("kaynak")}
    lin = d[d.model.isin(["ridge", "lasso"])].groupby("kaynak")["dogrulama_skor"].min()
    tree = d[~d.model.isin(["ridge", "lasso"])].groupby("kaynak")["dogrulama_skor"].min()
    return dict(hcols=hcols, best_r=best_r, best_rm=best_rm, fam=fam, family=family, best_t=best_t,
                best_trend=best_trend, mk=mk, fk=fk, pool=pool, pool_med=pool_med, meth=meth, kmed=kmed,
                k_best_count=k_best_count, stab=stab, logshare=logshare, cvcorr=cvcorr, lin=lin, tree=tree)


def haftalik_dongu() -> dict:
    """Eğitim döneminde günlük maks. kullanımın hafta sonu sapması (%): 7 günlük merkezli
    ortalamaya göre cumartesi+pazar ortalaması. Takvim girdilerinin hangi kaynakta işe
    yarayacağını açıklamak için (yalnız eğitim verisi)."""
    from cloudmon.audit import load_metrics
    mi = load_metrics().set_index("timestamp")
    a, b = C.PERIODS["egitim"]
    out = {}
    for r, (u, _, _) in C.RESOURCES.items():
        s = mi[u].resample("D").max().loc[a:b]
        dev = (s / s.rolling(7, center=True).mean() - 1) * 100
        out[r] = float(dev[dev.index.dayofweek >= 5].mean())
    return out


def v1_karsilastir(d: pd.DataFrame, t: pd.DataFrame) -> pd.DataFrame | None:
    """v1 (hedef gün takvimi yok) ile v2 (takvim yapısal girdi) koşularının kaynak başına özeti."""
    if not RUNS_V1.exists():
        return None
    v1 = load_runs(RUNS_V1)
    key = ["kaynak", "havuz", "model", "yontem", "k"]
    m = v1.merge(d, on=key, suffixes=("_v1", "_v2"))
    if len(m) != len(d):
        raise RuntimeError("v1 ve v2 deney kümeleri eşleşmiyor")
    rows = []
    for r in C.RESOURCES:
        g, a, b = m[m.kaynak == r], v1[v1.kaynak == r], d[d.kaynak == r]
        ba, bb = a.loc[a.dogrulama_skor.idxmin()], b.loc[b.dogrulama_skor.idxmin()]
        ets = t[(t.kaynak == r) & (t.yontem == "ets")].iloc[0]
        rows.append({"kaynak": r, "v1_en_iyi": ba.dogrulama_skor, "v1_en_iyi_model": ba.model,
                     "v2_en_iyi": bb.dogrulama_skor, "v2_en_iyi_model": bb.model,
                     "v1_medyan": a.dogrulama_skor.median(), "v2_medyan": b.dogrulama_skor.median(),
                     "v2_daha_iyi_oran": float((g.dogrulama_skor_v2 < g.dogrulama_skor_v1).mean()),
                     "ets": ets.dogrulama_skor,
                     **{f"v1_h{h}": ba[f"mase_h{h}"] for h in C.H_SELECT},
                     **{f"v2_h{h}": bb[f"mase_h{h}"] for h in C.H_SELECT},
                     **{f"ets_h{h}": ets[f"mase_h{h}"] for h in C.H_SELECT}})
    out = pd.DataFrame(rows).set_index("kaynak")
    out.attrs["v2_daha_iyi_genel"] = float((m.dogrulama_skor_v2 < m.dogrulama_skor_v1).mean())
    return out


# ---------------------------------------------------------------- şekiller
def figures(d: pd.DataFrame, t: pd.DataFrame, A: dict) -> list[str]:
    C.FIGURES.mkdir(parents=True, exist_ok=True)
    out = []
    colors = {"ridge": "#1f77b4", "lasso": "#ff7f0e", "lgbm": "#2ca02c", "xgb": "#d62728", "catboost": "#9467bd"}
    # 1) model × k (her kaynak bir panel); taban çizgileri yatay çizgi
    fig, axs = plt.subplots(2, 2, figsize=(10, 7.5))
    axes = axs.ravel()
    x = range(len(K_ORDER))
    for ax, r in zip(axes[:3], C.RESOURCES):
        for m in C.MODELS:
            ax.plot(x, A["mk"].loc[(r, m)].to_numpy(), marker="o", label=M_AD[m], color=colors[m])
        tb = t[t.kaynak == r].set_index("yontem")["dogrulama_skor"]
        ax.axhline(tb["naif"], ls=":", color="gray", label="Naif")
        ax.axhline(tb["ets"], ls="--", color="black", label="ETS")
        ax.axhline(1.0, lw=0.6, color="lightgray")
        ax.set_xticks(list(x), [K_AD[k] for k in K_ORDER])
        ax.set_title(R_AD[r])
        ax.set_xlabel("Özellik sayısı (k)")
        ax.grid(alpha=0.3)
    for ax in (axes[0], axes[2]):
        ax.set_ylabel("Doğrulama MASE")
    h_, l_ = axes[0].get_legend_handles_labels()
    axes[3].axis("off")
    axes[3].legend(h_, l_, loc="center", fontsize=11, frameon=False)
    fig.tight_layout()
    p = C.FIGURES / "asama2_model_k.png"
    duzenle(fig).savefig(p, dpi=300)
    plt.close(fig)
    out.append(p.name)
    # 2) ufuk bazında: her kaynağın en iyi modeli vs taban çizgileri
    fig, axs = plt.subplots(2, 2, figsize=(10, 7.5))
    axes = axs.ravel()
    hs = [str(h) for h in C.H_SELECT]
    for ax, r in zip(axes[:3], C.RESOURCES):
        b = A["best_r"].loc[r]
        ax.plot(hs, [b[f"mase_h{h}"] for h in C.H_SELECT], marker="o", color="#ff7f0e",
                label="En iyi model")
        tb = t[t.kaynak == r].set_index("yontem")
        for m, st in [("naif", ":"), ("mevsimsel_naif", "-."), ("theil_sen", "--"), ("ets", "-")]:
            ax.plot(hs, [tb.loc[m, f"mase_h{h}"] for h in C.H_SELECT], ls=st, color="gray" if m != "ets" else "black",
                    marker=".", label=T_AD[m])
        ax.set_title(f"{R_AD[r]} (en iyi: {M_AD[b.model]})")
        ax.set_xlabel("Ufuk h (gün)")
        ax.grid(alpha=0.3)
    for ax in (axes[0], axes[2]):
        ax.set_ylabel("Doğrulama MASE")
    h_, l_ = axes[0].get_legend_handles_labels()
    axes[3].axis("off")
    axes[3].legend(h_, l_, loc="center", fontsize=11, frameon=False)
    fig.tight_layout()
    p = C.FIGURES / "asama2_ufuk.png"
    duzenle(fig).savefig(p, dpi=300)
    plt.close(fig)
    out.append(p.name)
    FIG_THESIS.mkdir(parents=True, exist_ok=True)
    for n in out:
        shutil.copy(C.FIGURES / n, FIG_THESIS / n)
    return out


# ---------------------------------------------------------------- rapor (md)
def f3(x) -> str:
    return num(x, 3)


def md_report(d, t, P, A, figs) -> str:
    L = ["# Aşama 2 — Özellik Seçimi ve Model × k Karşılaştırması (Doğrulama)", "",
         "> `python -m cloudmon.rapor_asama2` ile otomatik üretilir; elle düzenlemeyin.",
         "> Tüm sayılar DOĞRULAMA dönemindendir (2026-01–03); test dönemine bakılmamıştır.",
         "> Veri SENTETİKTİR. Doğrulama döneminde vCPU (08.01.2026) ve bellek (09.01.2026) kapasitesi genişletilmiştir.",
         "", f"- Deney sayısı: {len(d)} (3 kaynak × 2 havuz × 5 model × 4 seçim yöntemi × 4 k); hepsi tamam, "
         "yinelenen (k ≥ havuz) deney yok.",
         "- Birincil metrik: h ∈ {1, 7, 14, 30} gün ufuklarında MASE ortalaması (< 1: eğitimdeki naif hatadan iyi).", "",
         "## 1. Ön eleme (tüm eğitim verisinde, nihai seçim için)", "",
         "| Kaynak | Havuz | Başlangıç | Sabit | Korelasyon (|r|>0,95) | Kalan |", "|---|---|---|---|---|---|"]
    for _, r in P.iterrows():
        L.append(f"| {R_AD[r.kaynak]} | {H_AD[r.havuz]} | {r.baslangic} | {r.sabit_elenen} | "
                 f"{r.korelasyon_elenen} | {r.kalan} |")
    L += ["", "## 2. Kaynak başına en iyi kombinasyon", "",
          "| Kaynak | Model | Havuz | Seçim | k | CV MASE | Doğrulama MASE | h1 | h7 | h14 | h30 |",
          "|---|---|---|---|---|---|---|---|---|---|---|"]
    for r in C.RESOURCES:
        b = A["best_r"].loc[r]
        L.append(f"| {R_AD[r]} | {M_AD[b.model]} | {H_AD[b.havuz]} | {S_AD[b.yontem]} | {K_AD[b.k]} | "
                 f"{f3(b.cv_skor)} | **{f3(b.dogrulama_skor)}** | " + " | ".join(f3(b[c]) for c in A["hcols"]) + " |")
    L += ["", "## 3. Taban çizgileri (özelliksiz)", "",
          "| Kaynak | Yöntem | W | Doğrulama MASE | h1 | h7 | h14 | h30 | Başarısız kestirim |",
          "|---|---|---|---|---|---|---|---|---|"]
    for _, r in t.sort_values(["kaynak", "dogrulama_skor"]).iterrows():
        w = "—" if pd.isna(r.pencere) else str(int(r.pencere))
        L.append(f"| {R_AD[r.kaynak]} | {T_AD[r.yontem]} | {w} | {f3(r.dogrulama_skor)} | "
                 + " | ".join(f3(r[c]) for c in A["hcols"]) + f" | {int(r.basarisiz_kestirim)} |")
    L += ["", "## 4. Model × k (yöntem ve havuz üzerinden en iyi doğrulama MASE)", ""]
    for r in C.RESOURCES:
        L += [f"**{R_AD[r]}**", "", "| Model | " + " | ".join(K_AD[k] for k in K_ORDER) + " |",
              "|---|" + "---|" * len(K_ORDER)]
        for m in C.MODELS:
            L.append(f"| {M_AD[m]} | " + " | ".join(f3(v) for v in A["mk"].loc[(r, m)]) + " |")
        L.append("")
    L += [f"## 5. Model ailesi (kaynak başına en iyi MASE'lerin ortalaması)", "",
          "| Model | Ortalama |", "|---|---|"]
    for m, v in A["fam"].items():
        L.append(f"| {M_AD[m]} | {f3(v)} |")
    L += ["", f"Tek aile seçilirse: **{M_AD[A['family']]}**.", "",
          f"## 6. Nihai aile ({M_AD[A['family']]}) × k × havuz", "",
          "| Kaynak | Havuz | " + " | ".join(K_AD[k] for k in K_ORDER) + " |", "|---|---|" + "---|" * len(K_ORDER)]
    for (r, p), row in A["fk"].iterrows():
        L.append(f"| {R_AD[r]} | {H_AD[p]} | " + " | ".join(f3(v) for v in row) + " |")
    L += ["", "## 7. Genel eğilimler (medyan doğrulama MASE)", "",
          "| Kaynak | " + " | ".join(f"k={K_AD[k]}" for k in K_ORDER) + " | " +
          " | ".join(S_AD[s] for s in C.SELECTION_METHODS) + " | Yalnız metrik | Metrik + log |",
          "|---|" + "---|" * (len(K_ORDER) + len(C.SELECTION_METHODS) + 2)]
    for r in C.RESOURCES:
        L.append(f"| {R_AD[r]} | " + " | ".join(f3(v) for v in A["kmed"].loc[r]) + " | " +
                 " | ".join(f3(A["meth"].loc[r, s]) for s in C.SELECTION_METHODS) + " | " +
                 f"{f3(A['pool_med'].loc[r, 'metrik'])} | {f3(A['pool_med'].loc[r, 'metrik_log'])} |")
    L += ["", f"- En iyi k sayımı (120 kaynak×havuz×model×yöntem grubunda en iyi k; eşitlikte ilk sıradaki): " +
          ", ".join(f"{K_AD[k]}: {v}" for k, v in A["k_best_count"].items()),
          "- Seçim kararlılığı (katmanlar arası ort. Jaccard): " +
          "; ".join(f"{R_AD[r]} " + ", ".join(f"k={K_AD[k]} {num(A['stab'].loc[r, k], 2)}" for k in K_ORDER)
                    for r in C.RESOURCES),
          "- Seçilen özellikler içindeki log payı (metrik + log havuzu, ort.): " +
          "; ".join(f"{R_AD[r]} " + ", ".join(f"k={K_AD[k]} %{num(100 * A['logshare'].loc[r, k], 0)}" for k in K_ORDER)
                    for r in C.RESOURCES),
          "- İç CV ile doğrulama MASE arasındaki Spearman sıra korelasyonu: " +
          ", ".join(f"{R_AD[r]} {num(v, 2)}" for r, v in A["cvcorr"].items()),
          ""]
    V = A.get("v1")
    if V is not None:
        L += ["## 8. v1 (hedef gün takvimi yok) → v2 (takvim yapısal girdi) karşılaştırması", "",
              "| Kaynak | v1 en iyi | v2 en iyi | v1 medyan | v2 medyan | v2 daha iyi (eşleşen deney) | ETS |",
              "|---|---|---|---|---|---|---|"]
        for r, x in V.iterrows():
            L.append(f"| {R_AD[r]} | {f3(x.v1_en_iyi)} ({M_AD[x.v1_en_iyi_model]}) | "
                     f"{f3(x.v2_en_iyi)} ({M_AD[x.v2_en_iyi_model]}) | {f3(x.v1_medyan)} | {f3(x.v2_medyan)} | "
                     f"%{num(100 * x.v2_daha_iyi_oran, 0)} | {f3(x.ets)} |")
        L += ["", f"- Tüm eşleşen deneylerde v2'nin daha iyi olduğu oran: %{num(100 * V.attrs['v2_daha_iyi_genel'], 0)}",
              "- En iyi kombinasyonun ufuk bazında MASE değeri (v1 / v2 / ETS):", ""]
        for r, x in V.iterrows():
            L.append(f"  - {R_AD[r]}: " + "; ".join(
                f"h{h} {f3(x[f'v1_h{h}'])} / {f3(x[f'v2_h{h}'])} / {f3(x[f'ets_h{h}'])}" for h in C.H_SELECT))
        L.append("")
    L += ["## 9. Şekiller", ""] + [f"- `results/figures/{f}`" for f in figs]
    return "\n".join(L) + "\n"


# ---------------------------------------------------------------- tez parçaları
def tex_parts(d, t, P, A) -> None:
    out = C.THESIS_GEN
    out.mkdir(parents=True, exist_ok=True)
    fam = A["family"]
    m = {"DeneySayisi": str(len(d)), "NHPO": str(C.N_HPO), "KorelasyonEsik": num(C.CORR_PRUNE, 2),
         "NihaiAile": M_AD[fam], "EksikMaksYuzde": num(100 * C.NAN_MAX_FRAC)}
    rn = {"vcpu": "Vcpu", "memory": "Bellek", "disk": "Disk"}
    for r in C.RESOURCES:
        b, tb, tr = A["best_r"].loc[r], A["best_t"].loc[r], A["best_trend"].loc[r]
        R = rn[r]
        m.update({
            f"EnIyiModel{R}": M_AD[b.model], f"EnIyiHavuz{R}": H_AD[b.havuz].lower(),
            f"EnIyiSecim{R}": S_AD[b.yontem] if b.yontem == "pearson" else S_AD[b.yontem].lower(), f"EnIyiK{R}": K_AD[b.k].lower(),
            f"EnIyiMase{R}": f3(b.dogrulama_skor),
            f"EnIyiTaban{R}": T_AD[tb.yontem], f"EnIyiTabanMase{R}": f3(tb.dogrulama_skor),
            f"EnIyiTrend{R}": T_AD[tr.yontem], f"EnIyiTrendMase{R}": f3(tr.dogrulama_skor),
            f"NaifMase{R}": f3(t[(t.kaynak == r) & (t.yontem == "naif")].dogrulama_skor.iloc[0]),
            f"EtsMase{R}": f3(t[(t.kaynak == r) & (t.yontem == "ets")].dogrulama_skor.iloc[0]),
            f"MevsimselMase{R}": f3(t[(t.kaynak == r) & (t.yontem == "mevsimsel_naif")].dogrulama_skor.iloc[0]),
            f"MetrikHavuzEnIyi{R}": f3(A["pool"].loc[r, "metrik"]),
            f"LogHavuzEnIyi{R}": f3(A["pool"].loc[r, "metrik_log"]),
            f"DogrusalEnIyi{R}": f3(A["lin"].loc[r]), f"AgacEnIyi{R}": f3(A["tree"].loc[r]),
            f"CvKorelasyon{R}": num(A["cvcorr"][r], 2),
            f"EnIyiHbir{R}": f3(b["mase_h1"]),
            f"MevsimselHbir{R}": f3(t[(t.kaynak == r) & (t.yontem == "mevsimsel_naif")].mase_h1.iloc[0]),
            f"EtsHbir{R}": f3(t[(t.kaynak == r) & (t.yontem == "ets")].mase_h1.iloc[0]),
            f"SarimaBasarisiz{R}": str(int(t[(t.kaynak == r) & (t.yontem == "sarima")].basarisiz_kestirim.iloc[0])),
        })
    for p, P_ in [("metrik", "Metrik"), ("metrik_log", "MetrikLog")]:
        row = P[(P.kaynak == "memory") & (P.havuz == p)].iloc[0]
        m[f"OnElemeBaslangic{P_}"] = str(row.baslangic)
        m[f"OnElemeKalanMin{P_}"] = str(P[P.havuz == p].kalan.min())
        m[f"OnElemeKalanMaks{P_}"] = str(P[P.havuz == p].kalan.max())
    m["EnIyiKSayi"] = ", ".join(f"{K_AD[k]}: {v}" for k, v in A["k_best_count"].items())
    for k, nm in [("25", "Yirmibes"), ("50", "Elli"), ("100", "Yuz"), ("tumu", "Tumu")]:
        m[f"EnIyiKAdet{nm}"] = str(int(A["k_best_count"][k]))
    for k, nm in [("25", "Yirmibes"), ("tumu", "Tumu")]:
        m[f"Kararlilik{nm}"] = num(A["stab"][k].mean(), 2)
        m[f"LogPayi{nm}"] = num(100 * A["logshare"][k].mean(), 0)
    # seçim yöntemi medyanlarında kaynak başına en iyi yöntem; en iyi kombinasyonlardaki farklı yöntem sayısı
    for r in C.RESOURCES:
        y = A["meth"].loc[r].idxmin()
        m[f"MedyanEnIyiSecim{rn[r]}"] = S_AD[y] if y == "pearson" else S_AD[y].lower()
    m["EnIyiFarkliSecimSayisi"] = str(A["best_r"]["yontem"].nunique())
    # MASE paydası: eğitim döneminde aynı ufuktaki naif tahminin MAE'si (kaynağın kendi biriminde)
    from cloudmon.asama2 import mase_scale
    for r in C.RESOURCES:
        for h in C.H_SELECT:
            ad = {1: "Hbir", 7: "Hyedi", 14: "Hondort", 30: "Hotuz"}[h]
            m[f"Olcek{ad}{rn[r]}"] = num(mase_scale(r, h), 2 if r == "disk" else 0)
    for r in C.RESOURCES:  # ufuk başına en iyi model ve ETS (LaTeX makro adında rakam olamaz)
        ets = t[(t.kaynak == r) & (t.yontem == "ets")].iloc[0]
        for h in C.H_SELECT:
            ad = {1: "Hbir", 7: "Hyedi", 14: "Hondort", 30: "Hotuz"}[h]
            m[f"Ets{ad}{rn[r]}"] = f3(ets[f"mase_h{h}"])
            m[f"EnIyi{ad}{rn[r]}"] = f3(A["best_r"].loc[r][f"mase_h{h}"])
        m[f"SarimaMase{rn[r]}"] = f3(t[(t.kaynak == r) & (t.yontem == "sarima")].dogrulama_skor.iloc[0])
    for mo, v in A["fam"].items():
        m[f"AileOrt{ {'ridge': 'Ridge', 'lasso': 'Lasso', 'lgbm': 'Lgbm', 'xgb': 'Xgb', 'catboost': 'Catboost'}[mo] }".replace(" ", "")] = f3(v)
    for mo in C.MODELS:  # modele göre en iyi k dağılımı (24 grup: 3 kaynak × 2 havuz × 4 yöntem)
        q = d[d.model == mo]
        kk = q.loc[q.groupby(["kaynak", "havuz", "yontem"])["dogrulama_skor"].idxmin(), "k"].value_counts()
        for k, nm in [("25", "Yirmibes"), ("50", "Elli"), ("100", "Yuz"), ("tumu", "Tumu")]:
            m[f"KAdet{ {'ridge': 'Ridge', 'lasso': 'Lasso', 'lgbm': 'Lgbm', 'xgb': 'Xgb', 'catboost': 'Catboost'}[mo] }{nm}".replace(" ", "")] = str(int(kk.get(k, 0)))
    for r, v in A["haftalik"].items():
        m[f"HaftasonuSapma{rn[r]}"] = num(abs(v), 1)
    V = A.get("v1")
    if V is not None:
        m["VbirDahaIyiOranGenel"] = num(100 * V.attrs["v2_daha_iyi_genel"], 0)
        for r, x in V.iterrows():
            R = rn[r]
            m.update({f"VbirEnIyi{R}": f3(x.v1_en_iyi), f"VbirEnIyiModel{R}": M_AD[x.v1_en_iyi_model],
                      f"VbirMedyan{R}": f3(x.v1_medyan), f"VikiMedyan{R}": f3(x.v2_medyan),
                      f"VbirHbir{R}": f3(x.v1_h1)})
    (out / "asama2.tex").write_text(macros(m), encoding="utf-8")

    hdr = "% OTOMATİK ÜRETİLDİ (python -m cloudmon.rapor_asama2) — elle düzenlemeyin.\n"
    # ön eleme tablosu
    rows = [f"{R_AD[r.kaynak]} & {H_AD[r.havuz]} & {r.baslangic} & {r.sabit_elenen} & "
            f"{r.korelasyon_elenen} & {r.kalan} \\\\" for _, r in P.iterrows()]
    (out / "tablo_asama2_on_eleme.tex").write_text(hdr + "\n".join(rows) + "\n", encoding="utf-8")
    # model × k: her kaynak için satır grubu; satır içinde en iyi değer kalın
    rows = []
    for r in C.RESOURCES:
        best = A["mk"].loc[r].min().min()
        for i, mo in enumerate(C.MODELS):
            vals = A["mk"].loc[(r, mo)]
            cells = [f3(v) for v in vals]
            lead = f"\\multirow{{5}}{{*}}{{{R_AD[r]}}}" if i == 0 else ""
            rows.append(f"{lead} & {M_AD[mo]} & " + " & ".join(cells) + " \\\\")
        rows.append("\\hline")
    (out / "tablo_asama2_model_k.tex").write_text(hdr + "\n".join(rows[:-1]) + "\n", encoding="utf-8")
    # en iyi kombinasyon + taban
    rows = []
    for r in C.RESOURCES:
        b = A["best_r"].loc[r]
        rows.append(f"{R_AD[r]} & {M_AD[b.model]} & {H_AD[b.havuz]} & {S_AD[b.yontem]} & {K_AD[b.k]} & "
                    f"{f3(b.dogrulama_skor)} & " + " & ".join(f3(b[c]) for c in A["hcols"]) + " \\\\")
    (out / "tablo_asama2_en_iyi.tex").write_text(hdr + "\n".join(rows) + "\n", encoding="utf-8")
    rows = []
    for r in C.RESOURCES:
        tr = t[t.kaynak == r].set_index("yontem")
        for i, y in enumerate(T_AD):
            row = tr.loc[y]
            lead = f"\\multirow{{6}}{{*}}{{{R_AD[r]}}}" if i == 0 else ""
            w = "--" if pd.isna(row.pencere) else str(int(row.pencere))
            rows.append(f"{lead} & {T_AD[y]} & {w} & {f3(row.dogrulama_skor)} & "
                        + " & ".join(f3(row[c]) for c in A["hcols"]) + " \\\\")
        rows.append("\\hline")
    (out / "tablo_asama2_taban.tex").write_text(hdr + "\n".join(rows[:-1]) + "\n", encoding="utf-8")
    # nihai aile × k × havuz
    rows = []
    for (r, p), row in A["fk"].iterrows():
        best = row.min()
        cells = [f3(v) for v in row]
        rows.append(f"{R_AD[r]} & {H_AD[p]} & " + " & ".join(cells) + " \\\\")
    (out / "tablo_asama2_aile_k.tex").write_text(hdr + "\n".join(rows) + "\n", encoding="utf-8")
    # genel eğilimler
    rows = []
    for r in C.RESOURCES:
        rows.append(f"{R_AD[r]} & " + " & ".join(f3(v) for v in A["kmed"].loc[r]) + " & " +
                    " & ".join(f3(A["meth"].loc[r, s]) for s in C.SELECTION_METHODS) + " \\\\")
    (out / "tablo_asama2_egilim.tex").write_text(hdr + "\n".join(rows) + "\n", encoding="utf-8")
    # v1 → v2 karşılaştırması
    if V is not None:
        rows = [f"{R_AD[r]} & {f3(x.v1_en_iyi)} & {f3(x.v2_en_iyi)} & {f3(x.v1_medyan)} & {f3(x.v2_medyan)} & "
                f"\\%{num(100 * x.v2_daha_iyi_oran, 0)} & {f3(x.ets)} \\\\" for r, x in V.iterrows()]
        (out / "tablo_asama2_v1_v2.tex").write_text(hdr + "\n".join(rows) + "\n", encoding="utf-8")


def main() -> None:
    d, t, P = load_runs(), load_taban(), load_prefilter()
    A = analyse(d, t)
    A["v1"] = v1_karsilastir(d, t)
    A["haftalik"] = haftalik_dongu()
    if A["v1"] is not None:
        A["v1"].to_csv(C.TABLES / "asama2_v1_v2.csv")
    C.TABLES.mkdir(parents=True, exist_ok=True)
    d.sort_values(["kaynak", "dogrulama_skor"]).to_csv(C.TABLES / "asama2_sonuclar.csv", index=False)
    t.to_csv(C.TABLES / "asama2_taban.csv", index=False)
    P.to_csv(C.TABLES / "asama2_on_eleme.csv", index=False)
    A["best_rm"].to_csv(C.TABLES / "asama2_model_basina_en_iyi.csv", index=False)
    figs = figures(d, t, A)
    (C.RESULTS / "asama2_raporu.md").write_text(md_report(d, t, P, A, figs), encoding="utf-8")
    ozet = {"deney": len(d), "nihai_aile_onerisi": A["family"],
            "kaynak_basina_en_iyi": {r: A["best_r"].loc[r, ["model", "havuz", "yontem", "k", "dogrulama_skor"]]
                                     .to_dict() for r in C.RESOURCES},
            "en_iyi_taban": {r: A["best_t"].loc[r, ["yontem", "dogrulama_skor"]].to_dict() for r in C.RESOURCES},
            "aile_ortalama": A["fam"].to_dict(), "cv_dogrulama_spearman": A["cvcorr"]}
    (C.RESULTS / "asama2_ozet.json").write_text(json.dumps(ozet, ensure_ascii=False, indent=1, default=str),
                                                encoding="utf-8")
    tex_parts(d, t, P, A)
    print("tamam: results/asama2_raporu.md, tablolar, şekiller, uretilen/asama2.tex")


if __name__ == "__main__":
    main()
