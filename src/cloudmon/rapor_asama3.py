"""Aşama 3 sonuçlarının toplanması: tez tabloları, makroları ve şekli.

Girdi : results/asama3/ttt_sonuclar.json, ttt_baslangic_<kaynak>.csv, ileri_tahmin.json, shap.json,
        sagkalim.json (python -m cloudmon.sagkalim)
Çıktı : kou-fbe-latex-tez/uretilen/asama3.tex (makrolar) + tablo_asama3_*.tex,
        results/figures/asama3_ttt_zaman.png (tez resimler/ klasörüne de kopyalanır)
Biçim (KOÜ TYK): tablolarda kalın/italik yok, ondalık virgül, açıklamalar tez metninde.
Kullanım: python -m cloudmon.rapor_asama3
"""
from __future__ import annotations

import json
import re
import shutil

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from cloudmon import config as C  # noqa: E402
from cloudmon.sekil import duzenle  # noqa: E402
from cloudmon.rapor_asama2 import FIG_THESIS, H_AD, M_AD, R_AD, T_AD  # noqa: E402
from cloudmon.tex import macros, num  # noqa: E402

S3 = C.STAGE3_DIR
RN = {"vcpu": "Vcpu", "memory": "Bellek", "disk": "Disk"}
HDR = "% OTOMATİK ÜRETİLDİ (python -m cloudmon.rapor_asama3) — elle düzenlemeyin.\n"
NC = C.TTT_NO_CROSS
SURV_AD = {"cox": "Cox", "rsf": "RSF"}


def yontem_ad(k: str) -> str:
    if k in T_AD:
        return T_AD[k]
    fam, pool = k.split("_", 1)
    return f"{M_AD[fam]} ({H_AD[pool].lower()})"


def f1(x) -> str:
    return "--" if x is None or (isinstance(x, float) and not np.isfinite(x)) else num(x, 1)


def f2(x) -> str:
    return "--" if x is None or (isinstance(x, float) and not np.isfinite(x)) else num(x, 2)


def yuzde(x) -> str:
    return "--" if x is None or (isinstance(x, float) and not np.isfinite(x)) else f"\\%{num(100 * x, 0)}"


def gun(x) -> str:
    return "$>$90" if x is None or x >= NC else num(x, 0)


def pval(p) -> str:
    if p is None:
        return "--"
    return "$<$0,001" if p < 0.001 else num(p, 3)


def order(res: dict) -> list[str]:
    sec = f"{C.FINAL_FAMILY}_{res['secilen_havuz']}"
    diger = [f"{C.FINAL_FAMILY}_{p}" for p in C.POOLS if p != res["secilen_havuz"]]
    return [sec] + diger + list(C.BASELINES_S3)


def rows_multirow(blocks: dict[str, list[str]]) -> str:
    out = []
    for r, rows in blocks.items():
        for i, row in enumerate(rows):
            lead = f"\\multirow{{{len(rows)}}}{{*}}{{{R_AD[r]}}}" if i == 0 else ""
            out.append(f"{lead} & {row} \\\\")
        out.append("\\hline")
    return "\n".join(out[:-1]) + "\n"


def write(name: str, body: str) -> None:
    body = re.sub(r"& -(?=\d)", "& $-$", body)  # eksi işareti kısa çizgi değil
    (C.THESIS_GEN / f"tablo_asama3_{name}.tex").write_text(HDR + body, encoding="utf-8")


def tables(S: dict, I: dict, SH: dict) -> None:
    K, T = S["kaynaklar"], S["testler"]
    # 1) başlangıç sayıları
    body = []
    for r in C.RESOURCES:
        t = K[r]["yontemler"][order(K[r])[0]]["ttt"]
        body.append(f"{R_AD[r]} & {t['n_baslangic']} & {t['n_haric']} & {t['n_sansursuz']} & "
                    f"{t['n_sansurlu_90']} & {t['n_sansurlu_kismi']} \\\\")
    write("sayilar", "\n".join(body) + "\n")
    # 2) TTT ölçütleri
    blocks = {}
    for r in C.RESOURCES:
        rows = []
        for k in order(K[r]):
            t = K[r]["yontemler"][k]["ttt"]
            rows.append(f"{yontem_ad(k)} & {f1(t['mae_gun'])} & {num(t['medyan_hata_gun'], 0)} & "
                        f"{yuzde(t['gec_orani'])} & {yuzde(t['kacirma_orani'])} & "
                        f"{yuzde(t['yanlis_alarm_orani'])} & {f2(t['c_index'])}")
        blocks[r] = rows
    write("ttt", rows_multirow(blocks))
    # 3) kullanım MASE
    blocks = {}
    for r in C.RESOURCES:
        blocks[r] = [f"{yontem_ad(k)} & " + " & ".join(f2(v) for v in K[r]["yontemler"][k]["kullanim_mase"].values())
                     for k in order(K[r])]
    write("mase", rows_multirow(blocks))
    # 4) aralık kapsaması
    blocks = {}
    for r in C.RESOURCES:
        sec, tr = order(K[r])[0], K[r]["en_iyi_trend"]
        rows = []
        for k, tur in [(sec, "konformal"), (tr, "konformal"), (tr, "bootstrap"), ("ets", "konformal")]:
            a = K[r]["yontemler"][k]["aralik"]
            a80, a95 = a.get(f"{tur}_80", {}), a.get(f"{tur}_95", {})
            rows.append(f"{yontem_ad(k)} & {'Konformal' if tur == 'konformal' else 'Blok bootstrap'} & "
                        f"{a80.get('n', '--')} & {f2(a80.get('kapsama'))} & {f2(a95.get('kapsama'))} & "
                        f"{f1(a80.get('medyan_genislik_sansursuz'))}")
        blocks[r] = rows
    write("kapsama", rows_multirow(blocks))
    # 5) S1
    body = []
    for r in C.RESOURCES:
        t = T["S1"][r]
        body.append(f"{R_AD[r]} & {T_AD[t['taban']]} & {t['n']} & {num(t['ort_fark'], 1)} & "
                    f"{num(t['ust_sinir_95'], 1)} & {pval(t['p_holm'])} & "
                    f"{'Evet' if t['dogruluk_H1'] else 'Hayır'} & "
                    f"{'Evet' if t['guvenilirlik_saglandi'] else 'Hayır'} \\\\")
    write("s1", "\n".join(body) + "\n")
    # 6) S2
    body = []
    for r in C.RESOURCES:
        dm = [T["S2"][f"dm_h{h}"][r] for h in (1, 7, 30)]
        tt = T["S2"]["ttt"][r]
        body.append(f"{R_AD[r]} & " + " & ".join("--" if d.get("atlandi") else pval(d.get("p_holm")) for d in dm)
                    + f" & {num(tt['ort_fark'], 1)} & {pval(tt.get('p_holm'))} \\\\")
    write("s2", "\n".join(body) + "\n")
    # 7) olay tablosu (epizottan 30, 7 ve 1 gün önce)
    blocks = {}
    for r in C.RESOURCES:
        sec, tr = order(K[r])[0], K[r]["en_iyi_trend"]
        rows = [f"{e['epizot'][8:10]}.{e['epizot'][5:7]}.{e['epizot'][:4]} & {e['once_gun']} & {gun(e['gercek'])} & "
                f"{gun(e[sec])} & {gun(e[tr])} & {gun(e['ets'])}"
                for e in K[r]["olaylar"] if e["once_gun"] in (30, 7, 1)]
        if rows:
            blocks[r] = rows
    write("olay", rows_multirow(blocks))
    # 8) operasyonel ileri tahmin
    body = []
    for r in C.RESOURCES:
        o = I[r]
        a = o["aralik"]["80"]
        tu = o["trend_uzatmasi"]
        body.append(f"{R_AD[r]} & \\%{num(o['doluluk_yuzde'], 1)} & \\%{num(o['esik_yuzde'], 0)} & "
                    f"{gun(o['tahmini_ttt_gun'])} & [{gun(a['alt'])}; {gun(a['ust'])}] & "
                    f"{num(o['gecmis_basari']['mae_gun'], 0)} & {num(tu['gun'], 0)} \\\\")
    write("ileri", "\n".join(body) + "\n")
    # 8b) bütün yöntemlerin son gün tahmini (karşılaştırma; ana sonuç Ridge)
    blocks, csv = {}, []
    for r in C.RESOURCES:
        TY = I[r]["tum_yontemler"]
        sec = f"{C.FINAL_FAMILY}_{K[r]['secilen_havuz']}"
        adlar = [sec] + [k for k in TY if k.startswith(C.FINAL_FAMILY) and k != sec] + \
                [k for k in TY if not k.startswith(C.FINAL_FAMILY) and k not in C.BASELINES_S3] + \
                [k for k in C.BASELINES_S3 if k in TY]
        rows = []
        for k in adlar:
            t = TY[k]
            a = (t["aralik"] or {}).get("80")
            tarih = t["tahmini_tarih"]
            g = t["gecmis_basari"]
            rows.append(f"{yontem_ad(k)} & {gun(t['tahmini_ttt_gun'])} & "
                        f"{tarih[8:10] + '.' + tarih[5:7] + '.' + tarih[:4] if tarih else '--'} & "
                        f"{'[' + gun(a['alt']) + '; ' + gun(a['ust']) + ']' if a else '--'} & "
                        f"{f1(g['mae_gun'])} & {yuzde(g['yanlis_alarm_orani'])}")
            csv.append({"kaynak": r, "yontem": k, "ttt_gun": t["tahmini_ttt_gun"], "tarih": tarih,
                        "alt80": a["alt"] if a else None, "ust80": a["ust"] if a else None,
                        "gecmis_mae_gun": g["mae_gun"], "gecmis_yanlis_alarm": g["yanlis_alarm_orani"]})
        blocks[r] = rows
    write("ileri_tum", rows_multirow(blocks))
    pd.DataFrame(csv).to_csv(C.TABLES / "asama3_ileri_tum.csv", index=False)
    # 9) SHAP grup payları (h = 30)
    G = ["metrik", "log", "kapasite", "takvim", "takvim_yapisal"]
    body = []
    for r in C.RESOURCES:
        for p in C.POOLS:
            g = SH[r][p]["ufuklar"]["30"]["grup_payi"]
            body.append(f"{R_AD[r]} & {H_AD[p]} & " + " & ".join(yuzde(g.get(x, 0.0)) if x in g or x != "log"
                                                                   else "--" for x in G) + " \\\\")
    write("shap", "\n".join(body) + "\n")
    # 10) ek aileler (varsa)
    blocks = {}
    for r in C.RESOURCES:
        ex = [k for k in K[r]["yontemler"] if k.split("_")[0] in C.EXTRA_FAMILIES]
        if ex:
            rows = []
            for k in [order(K[r])[0]] + ex:
                e = K[r]["yontemler"][k]
                rows.append(f"{yontem_ad(k)} & {f1(e['ttt']['mae_gun'])} & {yuzde(e['ttt']['gec_orani'])} & "
                            f"{yuzde(e['ttt']['yanlis_alarm_orani'])} & "
                            f"{yuzde(e['ek_analiz']['uyari']['30']['isabet'])} & "
                            f"{f2(e['kullanim_mase']['30'])} & {f2(e['kullanim_mase']['90'])}")
            blocks[r] = rows
    write("ek", rows_multirow(blocks) if blocks else "\\multicolumn{8}{c}{Henüz hesaplanmadı} \\\\\n")


def sagkalim_tablo(S: dict, G: dict) -> None:
    """Doğrudan TTT modelleri (Cox, RSF) ile dolaylı ana modelin aynı başlangıçlardaki ölçütleri."""
    blocks = {}
    for r in C.RESOURCES:
        e = S["kaynaklar"][r]["yontemler"][order(S["kaynaklar"][r])[0]]
        rows = [(yontem_ad(order(S["kaynaklar"][r])[0]), "--", e, e["aralik"]["konformal_80"])]
        for kind in C.SURV_MODELS:
            g = G[r][kind]
            rows.append((SURV_AD[kind], f2(g["yapilandirma"]["c_dogrulama"]), g, g["aralik"]["sagkalim_80"]))
        blocks[r] = [f"{ad} & {cd} & {f1(x['ttt']['mae_gun'])} & {yuzde(x['ttt']['gec_orani'])} & "
                     f"{yuzde(x['ttt']['kacirma_orani'])} & {yuzde(x['ttt']['yanlis_alarm_orani'])} & "
                     f"{f2(x['ttt']['c_index'])} & {f2(a['kapsama'])}" for ad, cd, x, a in rows]
    write("sagkalim", rows_multirow(blocks))


def sagkalim_makro(G: dict) -> dict:
    m = {"SagkalimMinOlay": str(C.SURV_MIN_EVENTS), "SagkalimAday": str(C.N_HPO)}
    for r in C.RESOURCES:
        for kind, K in (("cox", "Cox"), ("rsf", "Rsf")):
            g, R = G[r][kind], RN[r]
            t, u = g["ttt"], g["ek_analiz"]["uyari"]["30"]
            m.update({f"{K}Mae{R}": f1(t["mae_gun"]), f"{K}Yanlis{R}": yuzde(t["yanlis_alarm_orani"]),
                      f"{K}C{R}": f2(t["c_index"]), f"{K}CDogr{R}": f2(g["yapilandirma"]["c_dogrulama"]),
                      f"{K}K{R}": str(g["yapilandirma"]["gercek_k"]), f"{K}Isabet{R}": yuzde(u["isabet"]),
                      f"{K}Yakalama{R}": yuzde(u["yakalama"]), f"{K}Modelsiz{R}": str(g["modelsiz_baslangic"]),
                      f"{K}Kapsama{R}": f2(g["aralik"]["sagkalim_80"]["kapsama"]),
                      f"{K}Genislik{R}": num(g["aralik"]["sagkalim_80"]["medyan_genislik_sansursuz"], 0),
                      f"{K}Ileri{R}": gun(g["ileri"]["medyan"])})
        m[f"SagkalimOlayDogr{RN[r]}"] = str(G[r]["cox"]["yapilandirma"]["olay_dogrulama"])
        m[f"SagkalimNDogr{RN[r]}"] = str(G[r]["cox"]["yapilandirma"]["n_dogrulama"])
    return m


def validation_mase(kind: str, name: str, r: str) -> float:
    """Kayan testin tahminlerinin Aşama 2 doğrulama dönemindeki skoru: aynı başlangıçlar
    (hedef ≤ doğrulama sonu), aynı ufuklar (H_SELECT) ve aynı MASE ölçeği. Aşama 2'deki
    değerle farkı, 480 kombinasyon arasından doğrulamaya bakarak seçimin iyimserliğini gösterir."""
    from cloudmon.asama2 import DAY, data, mase_scale, origins
    from cloudmon.ttt import load
    df, _ = load(kind, name, r)
    U = data()[2][r]
    vs, ve = pd.Timestamp(C.VAL_START), pd.Timestamp(C.VAL_END).normalize()
    sk = []
    for h in C.H_SELECT:
        ov = origins(vs, ve, h)
        ov = ov[(ov <= ve) & ov.isin(df.index)]
        err = np.abs(U.loc[ov + h * DAY].to_numpy() - df.loc[ov, f"h{h}"].to_numpy())
        sk.append(err.mean() / mase_scale(r, h))
    return float(np.mean(sk))


def macro_dict(S: dict, I: dict, SH: dict) -> dict:
    K, T, Y = S["kaynaklar"], S["testler"], S["yanitlar"]
    m = {"BacktestBaslangic": pd.Timestamp(C.BACKTEST_START).strftime("%d.%m.%Y"),
         "BacktestSon": "29.06.2026", "UfukMaks": str(C.MAX_HORIZON), "KesisimYok": str(NC),
         "KonformalMin": str(C.CONF_MIN_CAL), "BootB": str(C.BOOT_B), "BootBlok": str(C.BOOT_BLOCK),
         "AgacYenidenGun": str(C.TREE_REFIT_DAYS),
         "SbirYanit": Y["S1"]["yanit"], "SikiYanit": Y["S2"]["yanit"]}
    for r in C.RESOURCES:
        R, sec = RN[r], order(K[r])[0]
        tr = K[r]["en_iyi_trend"]
        t, tt = K[r]["yontemler"][sec]["ttt"], K[r]["yontemler"][tr]["ttt"]
        m.update({
            f"NBaslangic{R}": str(t["n_baslangic"]), f"NSansursuz{R}": str(t["n_sansursuz"]),
            f"NHaric{R}": str(t["n_haric"]),
            f"MaeModel{R}": f1(t["mae_gun"]), f"MaeTrend{R}": f1(tt["mae_gun"]),
            f"MaeEts{R}": f1(K[r]["yontemler"]["ets"]["ttt"]["mae_gun"]),
            f"MaeNaif{R}": f1(K[r]["yontemler"]["naif"]["ttt"]["mae_gun"]),
            f"GecModel{R}": yuzde(t["gec_orani"]), f"GecTrend{R}": yuzde(tt["gec_orani"]),
            f"MedyanHataModel{R}": num(t["medyan_hata_gun"], 0),
            f"CModel{R}": f2(t["c_index"]), f"CTrend{R}": f2(tt["c_index"]),
            f"EnIyiTrendAd{R}": T_AD[tr],
            f"SecilenHavuz{R}": H_AD[K[r]["secilen_havuz"]].lower(),
            f"KapsamaModel{R}": f2(K[r]["yontemler"][sec]["aralik"].get("konformal_80", {}).get("kapsama")),
            f"KapsamaBoot{R}": f2(K[r]["yontemler"][tr]["aralik"].get("bootstrap_80", {}).get("kapsama")),
            f"SbirFark{R}": num(T["S1"][r]["ort_fark"], 1), f"SbirKazanc{R}": num(-T["S1"][r]["ort_fark"], 1),
            f"LogKazanc{R}": num(abs(T["S2"]["ttt"][r]["ort_fark"]), 1), f"LogP{R}": pval(T["S2"]["ttt"][r]["p_holm"]),
            f"DmBirP{R}": pval(T["S2"]["dm_h1"][r]["p_holm"]), f"SbirP{R}": pval(T["S1"][r]["p_holm"]),
            f"MaseOtuzModel{R}": f2(K[r]["yontemler"][sec]["kullanim_mase"]["30"]),
            f"MaseOtuzEts{R}": f2(K[r]["yontemler"]["ets"]["kullanim_mase"]["30"]),
        })
        o = I[r]
        m.update({f"IleriDoluluk{R}": num(o["doluluk_yuzde"], 1), f"IleriTtt{R}": gun(o["tahmini_ttt_gun"]),
                  f"IleriTarih{R}": "--" if not o["tahmini_tarih"] else pd.Timestamp(o["tahmini_tarih"]).strftime("%d.%m.%Y"),
                  f"IleriTrendGun{R}": num(o["trend_uzatmasi"]["gun"], 0),
                  f"IleriTrendAy{R}": num(o["trend_uzatmasi"]["gun"] / 30.44, 1),
                  f"IleriAltSeksen{R}": gun(o["aralik"]["80"]["alt"]), f"IleriUstSeksen{R}": gun(o["aralik"]["80"]["ust"])})
        # Seçim yanlılığı: Aşama 2 doğrulama skoru ile kayan testin aynı dönemdeki skoru
        pool = K[r]["secilen_havuz"]
        ets2 = json.loads((C.STAGE2_DIR / "taban" / f"ets__{r}.json").read_text(encoding="utf-8"))
        m.update({f"DogrIkiRidge{R}": f2(K[r]["yapilandirmalar"][pool]["asama2_dogrulama_skor"]),
                  f"DogrKayanRidge{R}": f2(validation_mase("model", f"{C.FINAL_FAMILY}__{pool}", r)),
                  f"DogrIkiEts{R}": f2(ets2["dogrulama_skor"]),
                  f"DogrKayanEts{R}": f2(validation_mase("taban", "ets", r))})
        # Ek analiz (sonradan): 30 gün içinde aşım uyarısı ve gerçek süre dilimleri
        for key, ad in ((sec, "Model"), (tr, "Trend"), ("ets", "Ets")):
            u = K[r]["yontemler"][key]["ek_analiz"]["uyari"]["30"]
            m[f"UyariIsabet{ad}{R}"] = yuzde(u["isabet"])
            m[f"UyariYakalama{ad}{R}"] = yuzde(u["yakalama"])
        m[f"UyariGercek{R}"] = str(K[r]["yontemler"][sec]["ek_analiz"]["uyari"]["30"]["gercek_pozitif"])
        dl = K[r]["yontemler"][sec]["ek_analiz"]["ttt_dilimleri"]
        for dk, ad in (("1-7", "Bir"), ("8-30", "Sekiz"), ("31-60", "OtuzBir"), ("61-90", "AltmisBir")):
            m[f"Dilim{ad}Mae{R}"] = f1(dl[dk]["mae_gun"]) if dl[dk]["n"] else "--"
            m[f"Dilim{ad}N{R}"] = str(dl[dk]["n"])
        # Ek aileler: en düşük TTT MAE'li aile ve yanlış alarm / h90 MASE
        ek = {f: K[r]["yontemler"][f"{f}_{pool}"] for f in C.EXTRA_FAMILIES
              if f"{f}_{pool}" in K[r]["yontemler"]}
        if ek:
            b = min(ek, key=lambda f: ek[f]["ttt"]["mae_gun"])
            m.update({f"EkEnIyiAd{R}": M_AD[b], f"EkEnIyiMae{R}": f1(ek[b]["ttt"]["mae_gun"]),
                      f"EkEnIyiGec{R}": yuzde(ek[b]["ttt"]["gec_orani"]),
                      f"EkEnIyiYanlis{R}": yuzde(ek[b]["ttt"]["yanlis_alarm_orani"]),
                      f"EkEnIyiMaseDoksan{R}": f2(ek[b]["kullanim_mase"]["90"]),
                      f"EkEnIyiIsabet{R}": yuzde(ek[b]["ek_analiz"]["uyari"]["30"]["isabet"])})
        m[f"YanlisModel{R}"] = yuzde(t["yanlis_alarm_orani"])
        m[f"MaseDoksanModel{R}"] = f2(K[r]["yontemler"][sec]["kullanim_mase"]["90"])
        m[f"KacirmaModel{R}"] = yuzde(t["kacirma_orani"])
        m[f"KapsamaOrtakModel{R}"] = f2(T["S1"][r]["kapsama80_model"])
        m[f"KapsamaOrtakTrend{R}"] = f2(T["S1"][r]["kapsama80_taban"])
        m[f"KapsamaOrtakN{R}"] = str(T["S1"][r]["kapsama_ortak_n"])
        # Son gün: bütün yöntemlerin tahmin aralığı (en kısa ve en uzun)
        TY = I[r]["tum_yontemler"]
        gl = [v["tahmini_ttt_gun"] for k, v in TY.items() if k != "naif" and v["tahmini_ttt_gun"] is not None]
        m[f"IleriTumEnKisa{R}"] = num(min(gl), 0) if gl else "--"
        m[f"IleriTumEnUzun{R}"] = num(max(gl), 0) if gl else "--"
        m[f"IleriTumKesisen{R}"] = str(len(gl))
        g = SH[r]["metrik_log"]["ufuklar"]["30"]["grup_payi"]
        m[f"ShapLogPayi{R}"] = num(100 * g.get("log", 0.0), 0)
        m[f"ShapYapisalPayi{R}"] = num(100 * SH[r][K[r]["secilen_havuz"]]["ufuklar"]["30"]["grup_payi"].get("takvim_yapisal", 0.0), 0)
        m[f"LogSecilmePayi{R}"] = num(100 * SH[r]["metrik_log"]["secilme"]["log_ozellik_secilme_payi"], 0)
    return m


def figure(S: dict) -> str:
    fig, axs = plt.subplots(3, 1, figsize=(10, 10), sharex=True)
    for ax, r in zip(axs, C.RESOURCES):
        K = S["kaynaklar"][r]
        sec, tr = order(K)[0], K["en_iyi_trend"]
        d = pd.read_csv(S3 / f"ttt_baslangic_{r}.csv", parse_dates=["baslangic"]).set_index("baslangic")
        inc = ~d["haric"]
        # "90 gün içinde yok" (TTT_NO_CROSS) ayrı bir bantta, 100 düzeyinde gösterilir
        ust = lambda s: s.where(s < NC, 100.0)  # noqa: E731
        g = d["ttt"].where(inc & ~d["sansurlu"])
        ax.axhspan(95, 105, color="#f0f0f0", lw=0)
        ax.plot(d.index, g, color="black", lw=1.6, label="Gerçek")
        ax.plot(d.index, ust(d[f"tahmin_{sec}"]).where(inc), color="#1f77b4", lw=1.0, label=yontem_ad(sec))
        ax.plot(d.index, ust(d[f"tahmin_{tr}"]).where(inc), color="gray", lw=1.0, ls="--", label=T_AD[tr])
        ax.fill_between(d.index, 0, 105, where=d["haric"], color="#f2c9c9", step="mid", label="Eşik zaten aşılmış")
        ax.set_ylim(0, 105)
        ax.set_yticks([0, 30, 60, 90, 100], ["0", "30", "60", "90", "yok"])
        ax.set_ylabel("Eşiğe kalan gün")
        ax.set_title(R_AD[r])
        ax.grid(alpha=0.3)
    axs[0].legend(loc="lower center", bbox_to_anchor=(0.46, 1.12), ncol=4, frameon=False, columnspacing=1.2, handlelength=1.6)
    axs[-1].set_xlabel("Başlangıç günü")
    fig.tight_layout()
    C.FIGURES.mkdir(parents=True, exist_ok=True)
    p = C.FIGURES / "asama3_ttt_zaman.png"
    duzenle(fig).savefig(p, dpi=300)
    plt.close(fig)
    FIG_THESIS.mkdir(parents=True, exist_ok=True)
    shutil.copy(p, FIG_THESIS / p.name)
    return p.name


def main() -> None:
    S = json.loads((S3 / "ttt_sonuclar.json").read_text(encoding="utf-8"))
    I = json.loads((S3 / "ileri_tahmin.json").read_text(encoding="utf-8"))
    SH = json.loads((S3 / "shap.json").read_text(encoding="utf-8"))
    C.THESIS_GEN.mkdir(parents=True, exist_ok=True)
    tables(S, I, SH)
    G = json.loads((S3 / "sagkalim.json").read_text(encoding="utf-8"))
    sagkalim_tablo(S, G)
    (C.THESIS_GEN / "asama3.tex").write_text(macros({**macro_dict(S, I, SH), **sagkalim_makro(G)}), encoding="utf-8")
    print("şekil:", figure(S))
    print("tamam: uretilen/asama3.tex + tablo_asama3_*.tex")


if __name__ == "__main__":
    main()
