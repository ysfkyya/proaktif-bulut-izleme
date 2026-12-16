"""Aşama 5 — öneri katmanının girdisi, senaryoları ve kural motoru (S4; LLM gerektirmez).

Her senaryo bir karar anıdır (saat t tamamlandıktan sonra) ve yalnız o ana kadarki bilgiyi taşır:
eşiğe kalan süre son TAMAMLANMIŞ günden hesaplanır; anomaliler son 6 saatten gelir. Ham log verilmez.
Kullanım: python -m cloudmon.oneri   → results/llm/senaryolar.json
"""
from __future__ import annotations

import json
import warnings

import numpy as np
import pandas as pd

from cloudmon import config as C
from cloudmon.ariza import (HOUR, TEST, anomaly_records, data as hourly, fit_select, label, make_model,
                            ongoing, pool_cols, rows)

TURLER = ["kapasite_genisletme", "kaynak_geri_kazanimi", "yuk_dengeleme", "izleme", "servis_inceleme",
          "sunucu_inceleme", "log_inceleme", "olay_yonetimi", "tahmin_dogrulama", "diger"]
SERVISLER = ["cinder", "keystone", "neutron", "nova_api", "nova_compute", "nova_scheduler"]
SUNUCULAR = ["api", "cmp_a", "cmp_b", "cmp_c", "ctl", "net"]
BILESENLER = ["vcpu", "memory", "disk", *SERVISLER, *[f"sunucu_{s}" for s in SUNUCULAR], "platform"]
GUNLER = ["pazartesi", "salı", "çarşamba", "perşembe", "cuma", "cumartesi", "pazar"]
BIRIM = {"vcpu": "vCPU", "memory": "GB", "disk": "TB"}


# ---------------------------------------------------------------- girdi
def capacity_block(r: str, d: pd.Timestamp) -> dict:
    """d günü sonundaki doluluk ve eşiğe kalan süre; yalnız d'ye kadar gerçekleşmiş hatalarla."""
    from cloudmon.asama2 import data
    from cloudmon.asama3 import best_config, capacity, chosen_pool, final_path, level
    from cloudmon.ileri import conformal_now
    from cloudmon.ttt import NC, actual, first_cross, load
    U, cap, L = data()[2][r], float(capacity()[r].loc[d]), float(level(r, d))
    pool = chosen_pool(r)
    path = final_path(best_config(r, pool, C.FINAL_FAMILY), r, d)[0]
    df, _ = load("model", f"{C.FINAL_FAMILY}__{pool}", r)
    ttt = float(first_cross(path[None], np.array([L]))[0])
    iv = conformal_now(df, r, d, path)["80"]
    asildi = bool(U.loc[d] >= L)
    # geçmiş başarı: aşımı d'ye kadar gerçekleşmiş başlangıçlar
    A = actual(r, df.index)
    A = A[~A["haric"] & A["ttt"].notna()]
    A = A[A.index + pd.to_timedelta(A["ttt"], "D") <= d]
    P = first_cross(df.loc[A.index].to_numpy(), A["L"].to_numpy())
    err = P - A["ttt"].to_numpy()
    doluluk = 100 * float(U.loc[d]) / cap
    gun = lambda v: None if v >= NC else int(v)
    return {"kullanim": round(float(U.loc[d]), 1), "kurulu_kapasite": round(cap, 1), "birim": BIRIM[r],
            "doluluk_yuzde": round(doluluk, 1), "esik_yuzde": C.THRESHOLDS[r],
            "esige_kalan_yuzde_puan": round(C.THRESHOLDS[r] - round(doluluk, 1), 1), "esik_asildi": asildi,
            "tahmini_esige_kalan_gun": None if asildi else gun(ttt),
            "tahmini_asim_tarihi": None if asildi or ttt >= NC else (d + pd.Timedelta(days=ttt)).strftime("%Y-%m-%d"),
            "aralik_yuzde80": None if asildi else {"en_erken_gun": gun(iv["alt"]), "en_gec_gun": gun(iv["ust"])},
            "tahmini_doluluk_yuzde": {f"{h}_gun_sonra": round(100 * float(path[h - 1]) / cap, 1) for h in (1, 7, 30)},
            "gecmis_tahmin_basarisi": {
                "asimi_gerceklesen_baslangic": int(len(A)),
                "ortalama_mutlak_hata_gun": round(float(np.abs(err).mean()), 1) if len(A) else None,
                "gec_tahmin_yuzde": round(100 * float((err > 0).mean()), 1) if len(A) else None}}


def shap_block() -> dict:
    S = json.loads((C.STAGE3_DIR / "shap.json").read_text(encoding="utf-8"))
    out = {}
    for r in C.RESOURCES:
        u = S[r][S[r]["secilen_havuz"]]["ufuklar"]["30"]
        out[r] = {"ilk_ozellikler": [o["ozellik"] for o in u["ilk10"] if o["grup"] not in ("takvim_yapisal", "ufuk")][:3],
                  "grup_payi_yuzde": {g: round(100 * v, 1) for g, v in u["grup_payi"].items()}}
    return out


def seri_adi(s: str) -> tuple[str, str]:
    """Özellik havuzundaki seri adı → (tür, bileşen)."""
    if s.startswith("servis_"):
        return "servis", s[7:]
    if s.startswith("host_"):
        return "sunucu_grubu", f"sunucu_{s[5:]}"
    return "toplu", {"toplam": "tum_loglar", "sablon_nadir": "nadir_sablonlar", "sablon_yeni": "yeni_sablonlar",
                     "seviye_error": "error_duzeyi", "seviye_warning": "warning_duzeyi",
                     "seviye_critical": "critical_duzeyi"}[s]


def anomaly_block(X: pd.DataFrame, t: pd.Timestamp, th: float) -> list[dict]:
    best: dict[str, dict] = {}
    for k in range(C.S4_ANOMALY_HOURS):
        for a in anomaly_records(X, t - k * HOUR, th):
            if a["seri"] not in best or a["z"] > best[a["seri"]]["z"]:
                best[a["seri"]] = {**a, "saat": t - k * HOUR}
    out = []
    for s, a in sorted(best.items(), key=lambda x: -x[1]["z"]):
        tur, ad = seri_adi(s)
        out.append({"tur": tur, "bilesen": ad, "saat": a["saat"].strftime("%Y-%m-%d %H:00"), "yon": a["yon"],
                    "saatlik_log_sayisi": int(a["deger"]), "onceki_hafta_medyani": round(a["onceki_medyan"], 1),
                    "oran": None if a["oran"] is None else round(a["oran"], 1), "robust_z": round(a["z"], 1)})
    return out


class Ariza:
    """Aşama 4'te dondurulan 24 saatlik ana model; testteki eğitimin aynısı."""

    def __init__(self) -> None:
        self.X, _, self.E = hourly(TEST[1])
        D = json.loads((C.STAGE4_DIR / "secim.json").read_text(encoding="utf-8"))["24"]["yontemler"]["model_log"]
        self.T = json.loads((C.STAGE4_DIR / "test.json").read_text(encoding="utf-8"))["ufuklar"]["24"]
        b, self.esik = D["yapilandirma"], D["esik"]
        Y = label(self.X.index, self.E["start"], 24)
        tr = rows(self.X.index, self.E, (C.FAIL_START, TEST[0]), 24)
        s = fit_select(self.X.loc[tr, pool_cols("log")], Y[tr], 24)["siralar"][b["yontem"]]
        self.f = s if b["k"] == "tumu" else s[:b["k"]]
        self.m = make_model(b["model"], b["parametre"]).fit(self.X.loc[tr, self.f], Y[tr])
        self.z_th = self.T["tespit"]["robust_z"]["esik"]

    def blok(self, t: pd.Timestamp) -> dict:
        p = float(self.m.predict_proba(self.X.loc[[t], self.f])[0, 1])
        m = self.T["yontemler"]["model_log"]
        return {"ufuk_saat": 24, "olasilik_yuzde": round(100 * p, 1), "uyari_esigi_yuzde": round(100 * self.esik, 1),
                "uyari": bool(p >= self.esik),
                "guvenilirlik": {"testte_yakalanan_olay": m["test"]["yakalanan"], "testteki_olay": m["test"]["n_olay"],
                                 "rastgele_uyaridan_iyi": bool(m["kaydirma"]["p"] < 0.05)}}


def build(t: pd.Timestamp, A: Ariza, shap: dict) -> dict:
    son = t + HOUR                                   # karar anı: saat t'nin bitişi
    d = son.normalize() - pd.Timedelta(days=1)       # son tamamlanmış gün
    return {"karar_ani": son.strftime("%Y-%m-%d %H:00"), "karar_ani_gun_adi": GUNLER[son.weekday()],
            "kapasite_verisi_gunu": d.strftime("%Y-%m-%d"), "kapasite_verisi_gun_adi": GUNLER[d.weekday()],
            "tahmin_ufku_gun": C.MAX_HORIZON,
            "kapasite": {r: capacity_block(r, d) for r in C.RESOURCES},
            "tahmini_etkileyen_ozellikler": shap,
            "log_anomalileri": {"pencere_saat": C.S4_ANOMALY_HOURS, "robust_z_esigi": round(A.z_th, 1),
                                "kayitlar": anomaly_block(A.X, t, A.z_th)},
            "ariza_olasiligi": A.blok(t)}


# ---------------------------------------------------------- senaryo seçimi
def pick(A: Ariza, span: tuple[str, str], adet: dict, rng: np.random.Generator) -> list[dict]:
    """Önceden yazılan kurallarla (DURUM.md) karar anlarını seçer."""
    from cloudmon.asama2 import data
    from cloudmon.asama3 import capacity, chosen_pool, level
    from cloudmon.audit import load_events
    from cloudmon.ttt import first_cross, load
    X, E, ev = A.X, A.E, load_events()
    idx = X.index[(X.index >= pd.Timestamp(span[0]) + 3 * pd.Timedelta("1D")) &
                  (X.index < pd.Timestamp(span[1]) - 3 * pd.Timedelta("1D"))]
    dolu, yakin = pd.DataFrame(index=idx), pd.DataFrame(index=idx)
    gun = (idx + HOUR).normalize() - pd.Timedelta(days=1)
    for r in C.RESOURCES:
        df, _ = load("model", f"{C.FINAL_FAMILY}__{chosen_pool(r)}", r)
        D = pd.DatetimeIndex(sorted(set(gun)))
        ttt = pd.Series(first_cross(df.loc[D].to_numpy(), np.array([level(r, x) for x in D])), D)
        oc = 100 * data()[2][r].loc[D] / capacity()[r].loc[D]
        yakin[r] = ((ttt <= C.S4_TTT_NEAR) | (oc >= C.THRESHOLDS[r] - C.AUDIT_APPROACH_PP)).reindex(gun).to_numpy()
    cev = np.zeros(len(idx), bool)                   # herhangi bir olay/bakım/değişikliğe ±S4_QUIET_HOURS
    for s, f in zip(ev["start"], ev["end"]):
        cev |= (idx + (C.S4_QUIET_HOURS + 1) * HOUR > s) & (idx - C.S4_QUIET_HOURS * HOUR <= f)
    rz = [c for c in X.columns if c.endswith(f"__rz{C.HOURLY_ROBUST_WIN}") and
          c.startswith(("l_toplam", "l_sablon_", "l_servis_", "l_seviye_", "l_host_"))]
    anom = (X[rz].max(axis=1) >= A.z_th).rolling(C.S4_ANOMALY_HOURS, min_periods=1).max().loc[idx].to_numpy() > 0
    yk = yakin.any(axis=1).to_numpy()
    sakin = ~cev & ~anom
    per = E[(E["start"] >= idx[0]) & (E["start"] < pd.Timestamp(span[1]))]
    once = [s.floor("h") - HOUR for s in per["start"]]
    surer = ongoing(X.index, E)
    once = [(t, e) for t, e in zip(once, per["event_id"]) if not surer[X.index.get_loc(t)]]
    ani = [(s.floor("h") + HOUR, e) for s, e in zip(per["start"], per["event_id"])]
    havuz = {"normal": [(t, None) for t in idx[sakin & ~yk]], "esige_yakin": [(t, None) for t in idx[sakin & yk]],
             "ariza_oncesi": once, "ariza_ani": ani, "son_saat": [(X.index[-1], None)]}
    out = []
    for tur, n in adet.items():
        h = havuz[tur]
        print(f"  {tur}: {len(h)} aday, {n} seçim")
        # normal/eşiğe yakın: farklı günlerden; arıza öncesi ve anı: farklı olaylardan
        sec, gorulen = [], {o["olay"] for o in out if o["olay"]}
        for i in rng.permutation(len(h)):
            t, e = h[i]
            anahtar = e or str(t.date())
            if anahtar in gorulen:
                continue
            gorulen.add(anahtar)
            sec.append({"tur": tur, "saat": t, "olay": e})
            if len(sec) == n:
                break
        out += sorted(sec, key=lambda o: o["saat"])
    return out


# ------------------------------------------------------------- kural motoru
def rules(g: dict) -> list[dict]:
    """Taban çizgisi: aynı girdiden kural tabanlı öneriler, öncelik sırasıyla (1 = en acil)."""
    R = []
    for r, k in g["kapasite"].items():
        t = k["tahmini_esige_kalan_gun"]
        alt = (k["aralik_yuzde80"] or {}).get("en_erken_gun")
        if k["esik_asildi"] or (t is not None and t <= C.S4_TTT_NEAR):
            R.append((1 if k["esik_asildi"] else 2, "kapasite_genisletme", r))
        elif t is not None or (alt is not None and alt <= C.S4_TTT_NEAR) or \
                k["esige_kalan_yuzde_puan"] <= C.AUDIT_APPROACH_PP:
            R.append((4, "izleme", r))
    an = g["log_anomalileri"]["kayitlar"]
    srv = [a["bilesen"] for a in an if a["tur"] == "servis"]
    hst = [a["bilesen"] for a in an if a["tur"] == "sunucu_grubu"]
    if len(srv) >= 2:
        R.append((1, "olay_yonetimi", "platform"))
    R += [(2, "servis_inceleme", s) for s in srv] + [(3, "sunucu_inceleme", s) for s in hst]
    if an and not srv and not hst:
        R.append((3, "log_inceleme", "platform"))
    if g["ariza_olasiligi"]["uyari"]:
        R.append((4, "izleme", "platform"))
    return [{"oncelik": o, "tur": t, "bilesen": b} for o, t, b in sorted(R, key=lambda x: x[0])]


def main() -> None:
    warnings.filterwarnings("ignore")
    A, shap = Ariza(), shap_block()
    eski = pd.read_parquet(C.STAGE4_DIR / "test_skorlar.parquet")["h24_model_log"].dropna()
    yeni = A.m.predict_proba(A.X.loc[eski.index, A.f])[:, 1]
    assert np.allclose(eski, yeni, atol=1e-6), "arıza modeli Aşama 4 testindekiyle aynı değil"
    rng = np.random.default_rng(C.SEED)
    print("Test dönemi:")
    S = pick(A, TEST, C.S4_SCENARIOS, rng)
    print("Deneme (doğrulama dönemi):")
    P = pick(A, ("2026-01-01", "2026-04-01"), {"ariza_ani": 1}, rng)
    out = {}
    for ad, L in (("senaryolar", S), ("deneme", P)):
        out[ad] = []
        for i, s in enumerate(L, 1):
            g = build(s["saat"], A, shap)
            out[ad].append({"kimlik": f"{'S' if ad == 'senaryolar' else 'D'}{i:02d}", "tur": s["tur"], "olay": s["olay"],
                            "saat": str(s["saat"]), "girdi": g, "kural_motoru": rules(g)})
    C.LLM_DIR.mkdir(parents=True, exist_ok=True)
    (C.LLM_DIR / "senaryolar.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    for s in out["senaryolar"] + out["deneme"]:
        k = s["girdi"]["kapasite"]
        print(s["kimlik"], s["tur"], s["saat"], s["olay"], {r: (v["doluluk_yuzde"], v["tahmini_esige_kalan_gun"]) for r, v in k.items()},
              "anomali", len(s["girdi"]["log_anomalileri"]["kayitlar"]), "p", s["girdi"]["ariza_olasiligi"]["olasilik_yuzde"],
              "\n     kural:", [f"{x['tur']}/{x['bilesen']}" for x in s["kural_motoru"]])


if __name__ == "__main__":
    main()
