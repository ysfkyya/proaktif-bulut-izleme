"""Aşama 5 sonuçlarının toplanması: tez tabloları, makrolar ve kör değerlendirme formu.

Girdi : results/llm/{senaryolar.json, degerlendirme.json, yanitlar/}
Çıktı : uretilen/asama5.tex, uretilen/tablo_asama5_*.tex, results/tables/asama5_senaryolar.csv,
        results/llm/kor_degerlendirme.md (+ _anahtar.json)
Kullanım: python -m cloudmon.rapor_asama5
"""
from __future__ import annotations

import json

import numpy as np
import pandas as pd

from cloudmon import config as C
from cloudmon.rapor_asama3 import f1, f2, yuzde
from cloudmon.tex import esc, macros, num

HDR = "% OTOMATİK ÜRETİLDİ (python -m cloudmon.rapor_asama5) — elle düzenlemeyin.\n"
TUR = {"normal": "Sakin", "esige_yakin": "Eşiğe yakın", "ariza_oncesi": "Arıza öncesi", "ariza_ani": "Arıza sırası",
       "son_saat": "Son saat"}
ONERI = {"kapasite_genisletme": "kapasite genişletme", "kaynak_geri_kazanimi": "kaynak geri kazanımı",
         "yuk_dengeleme": "yük dengeleme", "izleme": "izleme", "servis_inceleme": "servis inceleme",
         "sunucu_inceleme": "sunucu inceleme", "log_inceleme": "log inceleme", "olay_yonetimi": "olay yönetimi",
         "tahmin_dogrulama": "tahmin doğrulama", "diger": "diğer"}
BIL = {"vcpu": "vCPU", "memory": "bellek", "disk": "disk"}


def ad(tur: str, b: str) -> str:
    return f"{ONERI[tur][0].upper().replace('I', 'İ') if ONERI[tur][0] == 'i' else ONERI[tur][0].upper()}{ONERI[tur][1:]}: {BIL.get(b, b)}"


def write(name: str, rows: list[str]) -> None:
    (C.THESIS_GEN / f"tablo_asama5_{name}.tex").write_text(HDR + "\n".join(rows) + "\n", encoding="utf-8")


def yanit(k: str, t: int) -> list[dict]:
    y = json.loads((C.LLM_DIR / "yanitlar" / f"{k}__t{t}.json").read_text(encoding="utf-8"))
    return sorted(json.loads(y["metin"])["oneriler"], key=lambda o: o["oncelik"])


def kor_form(S: list[dict]) -> None:
    """Kimin ürettiği gizli A/B listeleri: iki yöntem de yalnız tür ve bileşenle, aynı biçimde yazılır."""
    rng, key = np.random.default_rng(C.SEED), {}
    out = ["# Kör karşılaştırma formu", "",
           "Her durumda iki öneri listesi vardır; hangisinin hangi yönteme ait olduğu gizlidir.",
           "Her listeye 1 (çok kötü) – 5 (çok iyi) puan verin: doğruluk, öncelik sırası, uygulanabilirlik.",
           "Anahtar dosyasına (kor_degerlendirme_anahtar.json) form bitmeden bakmayın.", ""]
    for s in S:
        llm = [ad(o["tur"], o["bilesen"]) for o in yanit(s["kimlik"], 1)]
        kural = [ad(o["tur"], o["bilesen"]) for o in s["kural_motoru"]]
        a, b = (("llm", llm), ("kural", kural))[:: 1 if rng.random() < 0.5 else -1]
        key[s["kimlik"]] = {"A": a[0], "B": b[0]}
        g = s["girdi"]
        out += [f"## {s['kimlik']} — {g['karar_ani']} ({g['karar_ani_gun_adi']})", ""]
        for r, k in g["kapasite"].items():
            t = k["tahmini_esige_kalan_gun"]
            out.append(f"- {BIL[r]}: doluluk %{num(k['doluluk_yuzde'], 1)}, eşik %{num(k['esik_yuzde'], 0)}, eşiğe kalan "
                       + ("eşik aşıldı" if k["esik_asildi"] else f"{t} gün" if t else "90 günden fazla"))
        an = [f"{x['bilesen']} (z {num(x['robust_z'], 1)})" for x in g["log_anomalileri"]["kayitlar"]]
        p = g["ariza_olasiligi"]
        out += [f"- Log anomalileri: {', '.join(an) or 'yok'}",
                f"- Arıza olasılığı: %{num(p['olasilik_yuzde'], 1)} ({'uyarı var' if p['uyari'] else 'uyarı yok'}; model güvenilir değil)", ""]
        for h, (_, L) in zip("AB", (a, b)):
            out += [f"Liste {h}:", ""] + [f"{i}. {x}" for i, x in enumerate(L, 1)] + [""]
        out += ["| Liste | Doğruluk | Öncelik | Uygulanabilirlik |", "|---|---|---|---|", "| A | | | |", "| B | | | |", ""]
    f = C.LLM_DIR / "kor_degerlendirme.md"
    if not f.exists():                                # doldurulmuş form üzerine yazılmaz
        f.write_text("\n".join(out), encoding="utf-8")
        (C.LLM_DIR / "kor_degerlendirme_anahtar.json").write_text(json.dumps(key, indent=1), encoding="utf-8")


def main() -> None:
    E = json.loads((C.LLM_DIR / "degerlendirme.json").read_text(encoding="utf-8"))
    S = json.loads((C.LLM_DIR / "senaryolar.json").read_text(encoding="utf-8"))["senaryolar"]
    R = E["senaryolar"]
    pd.DataFrame(R).drop(columns=["kume_sikligi", "kural"]).to_csv(C.TABLES / "asama5_senaryolar.csv", index=False)
    rows, onceki = [], None
    for r, s in zip(R, S):
        if onceki and onceki != r["tur"]:
            rows.append("\\hline")
        rows.append(f"{TUR[r['tur']] if r['tur'] != onceki else ''} & {pd.Timestamp(s['girdi']['karar_ani']):%d.%m.%Y %H.%M} & "
                    f"{r['kural_sayisi']} & {f1(r['oneri_sayisi'])} & {f2(r['jaccard'])} & {f2(r['kapsama'])} & {f1(r['ek_oneri'])} \\\\")
        onceki = r["tur"]
    g, u, n = E["genel"], E["uydurma"], E["sonradan"]
    rows += ["\\hline", f"Ortalama & & {f1(np.mean([r['kural_sayisi'] for r in R]))} & {f1(g['oneri_sayisi']['deger'])} & "
             f"{f2(g['jaccard']['deger'])} & {f2(g['kapsama']['deger'])} & {f1(g['ek_oneri']['deger'])} \\\\"]
    write("senaryo", rows)
    adlar = {"sayi": "Sayı", "tarih": "Tarih", "saat": "Saat", "bilesen": "Bileşen adı"}
    write("uydurma", [f"{adlar[t]} & {v[1]} & {v[0]} & {yuzde1(v[0] / v[1])} \\\\" for t, v in u["tur_kirilimi"].items()]
          + ["\\hline", f"Metin toplamı & {u['metin_iddia']} & {u['metin_yok']} & {yuzde1(u['metin_oran'])} \\\\",
             f"Kanıt alanları & {u['kanit']} & {u['kanit_yanlis']} & {yuzde1(u['kanit_oran'])} \\\\"])
    # en sık öneriler: LLM (yanıt sayısı) ve kural motoru (senaryo sayısı)
    L = pd.Series([a for h in E["denetim"] for a in {d["anahtar"] for d in h["oneriler"]}]).value_counts()
    K = pd.Series([a for r in R for a in r["kural"]]).value_counts()
    write("sik", [f"{esc(ad(*a.split('/')))} & {v} & {K.get(a, 0)} \\\\" for a, v in L[L >= 5].items()])
    # örnek: arıza sırasındaki çok servisli senaryo, birinci tekrar
    o10 = next(r["senaryo"] for r in n["coklu_servis"])
    orn = yanit(o10, 1)
    write("ornek", [f"{o['oncelik']} & {esc(ad(o['tur'], o['bilesen']))} & {esc(o['baslik'])} \\\\" for o in orn])
    ci = lambda a: f"{f2(g[a]['aralik95'][0])}--{f2(g[a]['aralik95'][1])}"
    assert n["bellek_asimi_gerceklesen_senaryo"] == 0, "tez metni: hiçbir senaryoda bellek aşımı yok"
    c, d = n["coklu_servis"][0], E["denetleyici_duyarliligi"]
    M = {"OneriPencere": str(C.S4_ANOMALY_HOURS), "OneriModel": "Claude Opus 5.5", "OneriSenaryo": str(len(R)),
         "OneriTekrar": str(E["tekrar"]), "OneriYanit": str(E["yanit_sayisi"]), "OneriToplam": str(E["oneri_sayisi"]),
         "OneriOrtalama": f1(g["oneri_sayisi"]["deger"]), "DortYanit": E["S4"],
         "UydurmaIddia": str(u["metin_iddia"]), "UydurmaYok": str(u["metin_yok"]), "UydurmaMetin": yuzde1(u["metin_oran"]),
         "UydurmaKanitSayi": num(u["kanit"]), "UydurmaKanitYanlis": str(u["kanit_yanlis"]), "UydurmaKanit": yuzde1(u["kanit_oran"]),
         "UydurmaBosListe": str(n["bos_liste_kaniti"]), "UydurmaUst": yuzde1(n["uydurma_ust_sinir95"]),
         "DenetciDuyarlilik": yuzde(d["oran"]), "DenetciSayi": str(d["bozulan_sayi"]),
         "OneriJaccard": f2(g["jaccard"]["deger"]), "OneriJaccardAralik": ci("jaccard"),
         "OneriJaccardBaslik": f2(g["jaccard_baslik"]["deger"]), "OneriKapsama": f2(g["kapsama"]["deger"]),
         "OneriKapsamaAralik": ci("kapsama"), "OneriEk": f1(g["ek_oneri"]["deger"]),
         "OneriBilesenKapsama": f2(n["bilesen_kapsama"]), "OneriBilesenJaccard": f2(n["bilesen_jaccard"]),
         "OneriBellekKural": str(n["kural_bellek_izleme_senaryo"]), "OneriBellekGenis": str(n["llm_bellek_genisletme_yanit"]),
         "OneriTahminDogrulama": str(n["llm_tahmin_dogrulama_yanit"]),
         "OneriCokluKural": str(c["kural_servis"]), "OneriCokluLlm": f1(c["llm_servis"]), "OneriCokluOlay": str(c["llm_olay_yonetimi"]),
         "OneriOncesiYanit": str(n["ariza_oncesi_yanit"]), "OneriOncesiAriza": str(n["ariza_oncesi_ariza_onerisi"]),
         "OneriHarcama": num(E["harcama"]["deney_usd"], 2)}
    (C.THESIS_GEN / "asama5.tex").write_text(macros(M), encoding="utf-8")
    kor_form(S)
    print(json.dumps(M, ensure_ascii=False, indent=0))


def yuzde1(x: float) -> str:
    return f"\\%{num(100 * x, 1)}"


if __name__ == "__main__":
    main()
