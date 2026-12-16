"""Aşama 4 sonuçlarının toplanması: tez tabloları, makroları ve şekilleri.

Girdi : results/asama4/{runs/*.json, secim.json, test.json, tani.json, test_skorlar.parquet}
Çıktı : uretilen/asama4.tex, uretilen/tablo_asama4_*.tex, 2 şekil, results/tables/asama4_*.csv
Kullanım: python -m cloudmon.rapor_asama4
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
from cloudmon.rapor_asama2 import FIG_THESIS  # noqa: E402
from cloudmon.rapor_asama3 import f1, f2, pval, yuzde  # noqa: E402
from cloudmon.tex import esc, macros, num  # noqa: E402

S4 = C.STAGE4_DIR
HDR = "% OTOMATİK ÜRETİLDİ (python -m cloudmon.rapor_asama4) — elle düzenlemeyin.\n"
AD = {"model_log": "Model (log)", "model_metrik_log": "Model (metrik + log)", "taban_robust_z": "Robust z-skor",
      "taban_isolation_forest": "Isolation Forest", "taban_zincirleme": "Zincirleme"}
MOD = {"lojistik": "Lojistik regresyon", "lgbm": "LightGBM"}
HV = {"log": "Log", "metrik_log": "Metrik + log"}
YON = {"pearson": "Pearson", "mi": "karşılıklı bilgi", "lasso": "Lasso", "lgbm": "LightGBM önemi"}


def write(name: str, rows: list[str]) -> None:
    (C.THESIS_GEN / f"tablo_asama4_{name}.tex").write_text(HDR + "\n".join(rows) + "\n", encoding="utf-8")


def grup(baslik: str, rows: list[str], son: bool) -> list[str]:
    out = [f"{baslik if i == 0 else ''} & {r} \\\\" for i, r in enumerate(rows)]
    return out if son else out + ["\\hline"]


def olay_satir(e: dict, key: str) -> str:
    m = e.get(key)
    if not m:
        return "-- & -- & -- & -- & -- & --"
    return (f"{m['yakalanan']}/{m['n_olay']} & {f2(m['kesinlik'])} & {f2(m['yanlis_alarm_gun'])} & "
            f"{f1(m['oncul_sure_medyan_saat'])} & {yuzde(m['uyari_sure_orani'])} & {pval(e['kaydirma']['p'])}")


def main() -> None:
    R = pd.DataFrame([json.loads(f.read_text(encoding="utf-8")) for f in sorted((S4 / "runs").glob("*.json"))])
    D = json.loads((S4 / "secim.json").read_text(encoding="utf-8"))
    T = json.loads((S4 / "test.json").read_text(encoding="utf-8"))
    N = json.loads((S4 / "tani.json").read_text(encoding="utf-8"))
    R.assign(parametre=R["parametre"].map(str)).to_csv(C.TABLES / "asama4_deneyler.csv", index=False)
    H0 = C.FAIL_HORIZONS[0]
    # 1) model × k (ana ufuk): her hücre dört seçim yönteminin en iyisi
    r0, out = R[R["H"] == H0], []
    for i, p in enumerate(C.FAIL_POOLS):
        q = r0[r0["havuz"] == p].groupby(["model", "k"])["dogrulama_prauc"].max()
        out += grup(HV[p], [f"{MOD[m]} & " + " & ".join(f2(q.get((m, k))) for k in C.K_VALUES)
                            for m in C.FAIL_MODELS], i == len(C.FAIL_POOLS) - 1)
    write("modelk", out)
    # 2) ana ufuk: doğrulama ve test
    d, t = D[str(H0)]["yontemler"], T["ufuklar"][str(H0)]["yontemler"]
    out = []
    for i, (ad, S, key) in enumerate((("Doğrulama", d, "dogrulama"), ("Test", t, "test"))):
        out += grup(ad, [f"{AD[n]} & {f2(S[n]['saatlik_prauc'])} & {f2(S[n]['olay_prauc'])} & "
                         f"{olay_satir(S[n], key)}" for n in AD], i == 1)
    write("sonuc", out)
    # 3) ikincil ufuklar (test)
    out = []
    for i, H in enumerate(C.FAIL_HORIZONS[1:]):
        S = T["ufuklar"][str(H)]["yontemler"]
        out += grup(f"{H} saat", [f"{AD[n]} & {f2(S[n]['saatlik_prauc'])} & {f2(S[n]['olay_prauc'])} & "
                                  f"{olay_satir(S[n], 'test')}" for n in AD], i == len(C.FAIL_HORIZONS) - 2)
    write("ikincil", out)
    # 4) test olayları tek tek
    u, tes = T["ufuklar"][str(H0)], T["ufuklar"][str(H0)]["tespit"]
    ana = t["model_log"]["test"]
    out = []
    for j, o in enumerate(u["olaylar"]):
        b = pd.Timestamp(o["baslangic"])
        out.append(f"{b:%d.%m.%Y %H.%M} & \\texttt{{{esc(o['tur'])}}} & {'Var' if o['oncul_kayitli'] else '--'} & "
                   f"{f1(ana['oncul_sure'][j])} & {f1(tes['robust_z']['gecikme'][j])} & "
                   f"{f1(tes['zincirleme']['gecikme'][j])} \\\\")
    write("olaylar", out)
    # 5) olay sırasında tespit
    write("tespit", [f"{AD['taban_' + n]} & {v['tespit']}/{v['n_olay']} & {f1(v['medyan_gecikme_saat'])} & "
                     f"{f2(v['olay_disi_uyari_gun'])} \\\\" for n, v in tes.items()])
    # --- makrolar
    b, bv, m = d["model_log"]["yapilandirma"], d["model_log"], t["model_log"]
    z = tes["robust_z"]
    M = {"UcYanit": T["S3"]["yanit"], "ArizaDeney": str(len(R)),
         "ArizaModelAd": MOD[b["model"]].lower() if b["model"] == "lojistik" else MOD[b["model"]],
         "ArizaK": str(b["gercek_k"]), "ArizaYontem": YON[b["yontem"]], "ArizaCv": f2(b["cv_prauc"]),
         "ArizaDogrPr": f2(bv["saatlik_prauc"]), "ArizaDogrOran": f2(D[str(H0)]["taban_oran"]),
         "ArizaDogrYakalanan": str(bv["dogrulama"]["yakalanan"]), "ArizaDogrOlay": str(bv["dogrulama"]["n_olay"]),
         "ArizaDogrP": pval(bv["kaydirma"]["p"]), "ArizaDogrSure": yuzde(bv["dogrulama"]["uyari_sure_orani"]),
         "ArizaTestPr": f2(m["saatlik_prauc"]), "ArizaTestOran": f2(u["taban_oran"]),
         "ArizaTestYakalanan": str(m["test"]["yakalanan"]), "ArizaTestOlay": str(m["test"]["n_olay"]),
         "ArizaTestKesinlik": f2(m["test"]["kesinlik"]), "ArizaTestYanlis": f2(m["test"]["yanlis_alarm_gun"]),
         "ArizaTestRast": f2(m["kaydirma"]["rastgele_ortalama"]), "ArizaTestP": pval(m["kaydirma"]["p"]),
         "ArizaTestDuy": f2(m["test"]["duyarlilik"]),
         "ArizaPrFark": num(m["prauc_fark"]["fark"], 3), "ArizaPrFarkAlt": f2(m["prauc_fark"]["alt_sinir_95"]),
         "ArizaIlkDogrSure": yuzde(bv["ilk_esik"]["dogrulama"]["uyari_sure_orani"]),
         "ArizaIlkDogrYak": str(bv["ilk_esik"]["dogrulama"]["yakalanan"]),
         "ArizaIlkTestSure": yuzde(m["ilk_esik"]["test"]["uyari_sure_orani"]),
         "ArizaIlkTestDuy": f2(m["ilk_esik"]["test"]["duyarlilik"]),
         "ArizaIlkTestYanlis": f2(m["ilk_esik"]["test"]["yanlis_alarm_gun"]),
         "ArizaIlkTestP": f2(m["ilk_esik"]["kaydirma"]["p"]),
         "TaniOlay": str(N["n_olay"]), "TaniOncul": str(N["oncul_kayitli"]),
         "TaniGorulebilir": str(N["saat_sonunda_gorulebilir"]), "TaniTavan": yuzde(N["tavan_oran"]),
         "TaniOnculDk": num(N["oncul_medyan_dk"], 0),
         "TespitZ": f"{z['tespit']}/{z['n_olay']}", "TespitZGecikme": f1(z["medyan_gecikme_saat"]),
         "TespitZYanlis": f2(z["olay_disi_uyari_gun"]),
         "TespitZincir": f"{tes['zincirleme']['tespit']}/{z['n_olay']}",
         "TespitZincirGecikme": f1(tes["zincirleme"]["medyan_gecikme_saat"]),
         "TespitForest": f"{tes['isolation_forest']['tespit']}/{z['n_olay']}"}
    (C.THESIS_GEN / "asama4.tex").write_text(macros(M), encoding="utf-8")
    figures(N, T, H0)
    print("tamam: uretilen/asama4.tex, 5 tablo, 2 şekil; S3 =", T["S3"]["yanit"])


def kaydet(fig, ad: str) -> None:
    duzenle(fig).savefig(C.FIGURES / ad, dpi=200, bbox_inches="tight")
    plt.close(fig)
    shutil.copy(C.FIGURES / ad, FIG_THESIS / ad)


def figures(N: dict, T: dict, H0: int) -> None:
    fig, ax = plt.subplots(figsize=(7.5, 3.6))
    for k, ad, st in (("oncullu", "Öncül kaydı olan", "-o"), ("oncul_yok", "Öncül kaydı olmayan", "--s")):
        ax.plot(N["saatler"], N[k]["medyan_z"], st, label=f"{ad} olaylar (n = {N[k]['n']})")
    ax.axvline(-0.5, color="gray", lw=1, ls=":")
    ax.axhline(N["esik"], color="#b22222", lw=1, label="Anomali eşiği")
    ax.set_xlabel("Olayın başladığı saate göre saat")
    ax.set_ylabel("Medyan robust z-skoru")
    ax.set_xticks(N["saatler"])
    ax.grid(alpha=0.3)
    ax.legend(frameon=False)
    kaydet(fig, "asama4_olay_cevresi.png")
    S = pd.read_parquet(S4 / "test_skorlar.parquet")[f"h{H0}_model_log"].dropna()
    fig, ax = plt.subplots(figsize=(10, 3.4))
    ax.plot(S.index, S.where(S.index.to_series().diff() <= pd.Timedelta("1h")), lw=0.8, label="Arıza olasılığı")
    e = T["ufuklar"][str(H0)]
    ax.axhline(e["yontemler"]["model_log"]["esik"], color="#b22222", lw=1, label="Uyarı eşiği")
    for i, o in enumerate(e["olaylar"]):
        y = e["yontemler"]["model_log"]["test"]["yakalandi"][i]
        ax.axvline(pd.Timestamp(o["baslangic"]), color="#2e8b57" if y else "black", ls="-" if y else ":", lw=1.2)
    ax.plot([], [], color="#2e8b57", label="Önceden yakalanan olay")
    ax.plot([], [], color="black", ls=":", label="Kaçırılan olay")
    ax.set_ylabel("Olasılık")
    ax.legend(loc="lower center", bbox_to_anchor=(0.5, 1.0), ncol=4, frameon=False)
    ax.grid(alpha=0.3)
    kaydet(fig, "asama4_test_zaman.png")


if __name__ == "__main__":
    main()
