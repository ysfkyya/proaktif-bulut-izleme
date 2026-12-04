"""Aşama 3 — eşiğe kalan süre (TTT) değerlendirmesi ve S1/S2 hipotez testleri.

Girdi: `asama3 tahmin` çıktıları (başlangıç × ufuk 1–90 için Û miktar).

Tanımlar (DURUM.md karar günlüğü, 2026-12-03):
  - Eşik düzeyi L(d) = kurulu kapasite(d) × eşik. Başlangıçta U(d) ≥ L(d) ise başlangıç
    TTT değerlendirmesinden çıkarılır (zaten aşılmış; "kalan süre" tanımsız).
  - Gerçek TTT: U(d+j) ≥ L(d) olan ilk j ∈ 1..90. Yoksa sansürlü (gözlenen gün sayısı
    = min(90, veri sonuna kalan gün)).
  - Tahmini TTT: Û(d+h) ≥ L(d) olan ilk h; yoksa TTT_NO_CROSS (= 91, "90 gün içinde yok").
  - Konformal aralık: d'de bilinen geçmiş başlangıç hataları e_h(o) = U(o+h) − Û_o(o+h)
    (o + h ≤ d). Ufuk başına işaretli hata yüzdelikleri → alt/üst kullanım yolları →
    TTT aralığı [üst yolun ilk kesişimi, alt yolun ilk kesişimi]. Her ufukta en az
    CONF_MIN_CAL hata yoksa aralık üretilmez.
  - Trend taban çizgisi için ayrıca blok bootstrap TTT yüzdelikleri (tahmin adımında).
Testler (hipotezler deneylerden önce yazıldı, DURUM.md):
  - S1: |hata| farkı (model − en iyi trend), sansürsüz başlangıçlarda; hareketli blok
    bootstrap (blok 30 gün, 2000 yineleme, seed 42), tek yönlü; Holm (3 kaynak).
  - S2: kullanım tahmininde DM (HLN), h ∈ {1, 7, 30}, tek yönlü; TTT için blok bootstrap.

Kullanım: python -m cloudmon.ttt
"""
from __future__ import annotations

import glob
import json

import numpy as np
import pandas as pd
from scipy import stats

from cloudmon import config as C
from cloudmon.asama2 import DAY, data, mase_scale
from cloudmon.asama3 import OUT, HS, best_config, chosen_pool, level

NC = C.TTT_NO_CROSS
H_USAGE = [1, 7, 30, 90]          # kullanım doğruluğu raporu (yönergeler §8)
H_DM_S2 = [1, 7, 30]              # S2 hipotezinde önceden belirlenen ufuklar
BOOT_REPS, BOOT_BLOCK_DAYS, ALPHA = 2000, 30, 0.05
OUTDIR = C.STAGE3_DIR


# ------------------------------------------------------------------ yükleme
def load(kind: str, name: str, r: str) -> tuple[pd.DataFrame, dict]:
    files = sorted(glob.glob(str(OUT / f"{kind}__{name}__{r}__*.parquet")))
    if not files:
        raise FileNotFoundError(f"{kind}__{name}__{r}")
    df = pd.concat([pd.read_parquet(f) for f in files]).sort_index()
    meta: dict = {}
    for f in files:
        m = json.loads(open(f.replace(".parquet", ".json"), encoding="utf-8").read())
        for key in ("baslangiclar", "bootstrap_ttt"):
            if key in m:
                meta.setdefault(key, {}).update(m[key])
        meta.update({k: v for k, v in m.items() if k not in ("baslangiclar", "bootstrap_ttt")})
    return df, meta


def methods(r: str) -> dict[str, tuple[str, str]]:
    """Değerlendirilen yöntemler: görünen ad → (tür, dosya adı)."""
    out = {f"{C.FINAL_FAMILY}_{p}": ("model", f"{C.FINAL_FAMILY}__{p}") for p in C.POOLS}
    out.update({m: ("taban", m) for m in C.BASELINES_S3})
    # Ek tablo: diğer aileler (seçilen havuzla); tahmin dosyaları tamsa eklenir, hipotez testine girmez
    from cloudmon.asama3 import chunks
    pool = chosen_pool(r)
    for fam in C.EXTRA_FAMILIES:
        if len(glob.glob(str(OUT / f"model__{fam}__{pool}__{r}__*.parquet"))) == len(chunks()):
            out[f"{fam}_{pool}"] = ("model", f"{fam}__{pool}")
    return out


def best_trend(r: str) -> str:
    """Aşama 2 doğrulamasında daha iyi olan trend (önceden belirlenen kural)."""
    sk = {}
    for m in ("dogrusal_trend", "theil_sen"):
        sk[m] = json.loads((C.STAGE2_DIR / "taban" / f"{m}__{r}.json").read_text(encoding="utf-8"))["dogrulama_skor"]
    return min(sk, key=sk.get)


# ------------------------------------------------------------- gerçek TTT
def actual(r: str, orig: pd.DatetimeIndex) -> pd.DataFrame:
    U = data()[2][r]
    end = U.index.max()
    rows = []
    for d in orig:
        L = level(r, d)
        fut = U.loc[d + DAY: min(d + C.MAX_HORIZON * DAY, end)].to_numpy()
        hit = np.nonzero(fut >= L)[0]
        rows.append({"baslangic": d, "L": L, "U0": float(U.loc[d]), "haric": bool(U.loc[d] >= L),
                     "ttt": float(hit[0] + 1) if len(hit) else np.nan,
                     "sansurlu": not len(hit), "gozlenen": len(fut)})
    return pd.DataFrame(rows).set_index("baslangic")


def first_cross(paths: np.ndarray, L: np.ndarray) -> np.ndarray:
    """paths: n × 90, L: n → ilk kesişim günü (yoksa NC)."""
    hit = paths >= L[:, None]
    return np.where(hit.any(axis=1), hit.argmax(axis=1) + 1, NC).astype(float)


# ------------------------------------------------------- konformal aralık
def errors(df: pd.DataFrame, r: str) -> np.ndarray:
    """E[i, h−1] = U(o_i + h) − Û_{o_i}(h); hedef veri dışındaysa NaN."""
    U = data()[2][r]
    E = np.full(df.shape, np.nan)
    for j, h in enumerate(HS):
        t = df.index + h * DAY
        ok = t <= U.index.max()
        E[ok, j] = U.reindex(t[ok]).to_numpy() - df.iloc[:, j].to_numpy()[ok]
    return E


def conformal_paths(df: pd.DataFrame, r: str, lv: float) -> tuple[np.ndarray, np.ndarray]:
    """Her başlangıç için alt/üst kullanım yolu (yalnız o güne kadar bilinen hatalarla)."""
    E = errors(df, r)
    a = 1 - lv
    lo = np.full(df.shape, np.nan)
    hi = np.full(df.shape, np.nan)
    o = df.index
    P = df.to_numpy()
    for i, d in enumerate(o):
        for j, h in enumerate(HS):
            cal = E[o + h * DAY <= d, j]
            cal = cal[np.isfinite(cal)]
            n = len(cal)
            if n < C.CONF_MIN_CAL:
                continue
            # Sonlu örnek düzeltmeli bölünmüş konformal yüzdelikler
            p_hi = min(1.0, np.ceil((n + 1) * (1 - a / 2)) / n)
            p_lo = max(0.0, np.floor((n + 1) * (a / 2)) / n)
            hi[i, j] = P[i, j] + np.quantile(cal, p_hi, method="higher")
            lo[i, j] = P[i, j] + np.quantile(cal, p_lo, method="lower")
    return lo, hi


def ttt_interval_conformal(df: pd.DataFrame, r: str, A: pd.DataFrame) -> dict[float, pd.DataFrame]:
    out = {}
    L = A["L"].to_numpy()
    for lv in C.CONF_LEVELS:
        lo, hi = conformal_paths(df, r, lv)
        ok = np.isfinite(lo).all(axis=1)
        alt = np.where(ok, first_cross(np.nan_to_num(hi, nan=-np.inf), L), np.nan)  # üst yol → erken sınır
        ust = np.where(ok, first_cross(np.nan_to_num(lo, nan=-np.inf), L), np.nan)
        out[lv] = pd.DataFrame({"alt": alt, "ust": ust}, index=df.index)
    return out


def ttt_interval_bootstrap(meta: dict, idx: pd.DatetimeIndex) -> dict[float, pd.DataFrame]:
    b = meta.get("bootstrap_ttt", {})
    out = {}
    for lv in C.CONF_LEVELS:
        ql, qh = f"q{(1 - lv) / 2:.3f}", f"q{1 - (1 - lv) / 2:.3f}"
        out[lv] = pd.DataFrame({"alt": [b.get(d.strftime("%Y-%m-%d"), {}).get(ql, np.nan) for d in idx],
                                "ust": [b.get(d.strftime("%Y-%m-%d"), {}).get(qh, np.nan) for d in idx]},
                               index=idx)
    return out


def coverage(iv: pd.DataFrame, A: pd.DataFrame) -> dict:
    """Kapsama: sansürsüzde alt ≤ ttt ≤ üst; 90 gün boyunca aşılmayanda üst = NC (aralık 'yok'u içerir).
    Kısmen gözlenen sansürlü başlangıçlar (veri sonu) kapsama hesabına girmez."""
    m = ~A["haric"] & iv["alt"].notna()
    unc = m & ~A["sansurlu"]
    full = m & A["sansurlu"] & (A["gozlenen"] == C.MAX_HORIZON)
    cov_u = (iv.loc[unc, "alt"] <= A.loc[unc, "ttt"]) & (A.loc[unc, "ttt"] <= iv.loc[unc, "ust"])
    cov_c = iv.loc[full, "ust"] >= NC
    n = int(unc.sum() + full.sum())
    return {"n": n, "n_sansursuz": int(unc.sum()),
            "kapsama": float((cov_u.sum() + cov_c.sum()) / n) if n else np.nan,
            "kapsama_sansursuz": float(cov_u.mean()) if unc.any() else np.nan,
            "medyan_genislik_sansursuz": float((iv.loc[unc, "ust"] - iv.loc[unc, "alt"]).median())
            if unc.any() else np.nan}


# ------------------------------------------------------------------ ölçütler
def c_index(T: np.ndarray, E: np.ndarray, P: np.ndarray) -> float:
    """Harrell C: T_i < T_j ve i olay ise karşılaştırılabilir; P_i < P_j uyumlu, eşitlik 0,5."""
    num = den = 0.0
    for i in np.nonzero(E)[0]:
        j = T > T[i]
        den += j.sum()
        num += (P[i] < P[j]).sum() + 0.5 * (P[i] == P[j]).sum()
    return float(num / den) if den else np.nan


def ttt_metrics(pred: pd.Series, A: pd.DataFrame) -> dict:
    inc = ~A["haric"]
    unc = inc & ~A["sansurlu"]
    full = inc & A["sansurlu"] & (A["gozlenen"] == C.MAX_HORIZON)
    e = pred[unc] - A.loc[unc, "ttt"]
    T = np.where(A.loc[inc, "sansurlu"], A.loc[inc, "gozlenen"], A.loc[inc, "ttt"]).astype(float)
    return {
        "n_baslangic": int(len(A)), "n_haric": int(A["haric"].sum()),
        "n_sansursuz": int(unc.sum()), "n_sansurlu_90": int(full.sum()),
        "n_sansurlu_kismi": int((inc & A["sansurlu"]).sum() - full.sum()),
        "mae_gun": float(e.abs().mean()) if unc.any() else np.nan,
        "medyan_mutlak_hata_gun": float(e.abs().median()) if unc.any() else np.nan,
        "medyan_hata_gun": float(e.median()) if unc.any() else np.nan,
        "gec_orani": float((e > 0).mean()) if unc.any() else np.nan,
        "erken_orani": float((e < 0).mean()) if unc.any() else np.nan,
        "kacirma_orani": float((pred[unc] >= NC).mean()) if unc.any() else np.nan,
        "yanlis_alarm_orani": float((pred[full] < NC).mean()) if full.any() else np.nan,
        "c_index": c_index(T, (~A.loc[inc, "sansurlu"]).to_numpy(), pred[inc].to_numpy()),
    }


def usage_mase(df: pd.DataFrame, r: str) -> dict:
    U = data()[2][r]
    out = {}
    for h in H_USAGE:
        t = df.index + h * DAY
        ok = t <= U.index.max()
        err = np.abs(df[f"h{h}"].to_numpy()[ok] - U.reindex(t[ok]).to_numpy())
        out[h] = float(err.mean() / mase_scale(r, h))
    return out


def abs_err(df: pd.DataFrame, r: str, h: int) -> pd.Series:
    U = data()[2][r]
    t = df.index + h * DAY
    ok = t <= U.index.max()
    return pd.Series(np.abs(df[f"h{h}"].to_numpy()[ok] - U.reindex(t[ok]).to_numpy()), index=df.index[ok])


# ------------------------------------------------- ek güvenilirlik analizi (sonradan)
# Hipotezlerde önceden tanımlanmamıştır; tezde "ek analiz" olarak etiketlenir ve S1/S2
# yanıtlarını değiştirmez. Amaç operatör gözüyle güvenilirliği göstermektir.
TTT_DILIMLERI = [(1, 7), (8, 30), (31, 60), (61, 90)]
UYARI_PENCERELERI = [7, 14, 30]


def reliability_extra(pred: pd.Series, A: pd.DataFrame) -> dict:
    inc = ~A["haric"]
    unc = inc & ~A["sansurlu"]
    dil = {}
    for a, b in TTT_DILIMLERI:
        m = unc & A["ttt"].between(a, b)
        e = pred[m] - A.loc[m, "ttt"]
        dil[f"{a}-{b}"] = {"n": int(m.sum()), "mae_gun": float(e.abs().mean()) if m.any() else None,
                           "gec_orani": float((e > 0).mean()) if m.any() else None,
                           "kacirma_orani": float((pred[m] >= NC).mean()) if m.any() else None}
    uy = {}
    for w in UYARI_PENCERELERI:
        # Gerçek durum yalnız w gün boyunca gözlenebilen başlangıçlarda bilinir
        known = inc & (~A["sansurlu"] | (A["gozlenen"] >= w))
        gercek = (A["ttt"] <= w) & known
        uyari = (pred <= w) & known
        tp = int((gercek & uyari).sum())
        uy[str(w)] = {"n": int(known.sum()), "gercek_pozitif": int(gercek.sum()), "uyari": int(uyari.sum()),
                      "isabet": tp / int(uyari.sum()) if uyari.any() else None,
                      "yakalama": tp / int(gercek.sum()) if gercek.any() else None}
    return {"ttt_dilimleri": dil, "uyari": uy}


# ------------------------------------------------------------------- testler
def block_bootstrap_mean(x: pd.Series, reps: int = BOOT_REPS, block: int = BOOT_BLOCK_DAYS) -> np.ndarray:
    """Takvim ızgarasında hareketli blok bootstrap; NaN günler (değerlendirmeye girmeyen) blokta kalır."""
    grid = x.reindex(pd.date_range(x.index.min(), x.index.max(), freq="D")).to_numpy()
    n = len(grid)
    rng = np.random.default_rng(C.SEED)
    nb = int(np.ceil(n / block))
    out = np.empty(reps)
    for b in range(reps):
        st = rng.integers(0, max(n - block + 1, 1), nb)
        s = np.concatenate([grid[i:i + block] for i in st])[:n]
        out[b] = np.nanmean(s) if np.isfinite(s).any() else np.nan
    return out


def boot_test(diff: pd.Series) -> dict:
    """H1: ortalama fark < 0 (birinci yöntem daha iyi). Tek yönlü; %95 üst sınır < 0 ise kabul."""
    if diff.empty:
        return {"n": 0}
    bs = block_bootstrap_mean(diff)
    bs = bs[np.isfinite(bs)]
    return {"n": int(len(diff)), "ort_fark": float(diff.mean()),
            "ust_sinir_95": float(np.quantile(bs, 0.95)), "alt_sinir_95": float(np.quantile(bs, 0.05)),
            "p_tek_yonlu": float((np.sum(bs >= 0) + 1) / (len(bs) + 1))}


def dm_hln(e1: pd.Series, e2: pd.Series, h: int) -> dict:
    """Diebold–Mariano (Harvey–Leybourne–Newbold düzeltmeli), kayıp = mutlak hata.
    d = e1 − e2; H1: E[d] < 0 (birinci daha iyi), tek yönlü. Özdeş tahminlerde test atlanır."""
    d = (e1 - e2).dropna()
    n = len(d)
    if n < 10 or np.allclose(d, 0):
        return {"n": n, "atlandi": True}
    dc = d - d.mean()
    gam = [float(np.dot(dc[k:], dc[:n - k]) / n) for k in range(h)]
    var = (gam[0] + 2 * sum(gam[1:])) / n
    if var <= 0:
        var = gam[0] / n
    dm = d.mean() / np.sqrt(var)
    k = np.sqrt((n + 1 - 2 * h + h * (h - 1) / n) / n)
    stat = dm * k
    return {"n": n, "ort_fark": float(d.mean()), "istatistik": float(stat),
            "p_tek_yonlu": float(stats.t.cdf(stat, df=n - 1)), "atlandi": False}


def holm(ps: dict) -> dict:
    """Holm–Bonferroni: düzeltilmiş p değerleri."""
    items = sorted((p, k) for k, p in ps.items() if p is not None and np.isfinite(p))
    m, run, out = len(items), 0.0, {}
    for i, (p, k) in enumerate(items):
        run = max(run, min(1.0, (m - i) * p))
        out[k] = run
    return out


# --------------------------------------------------------------- olay tablosu
def episodes(r: str, A: pd.DataFrame) -> list[pd.Timestamp]:
    """Aşım epizodu başlangıçları: U(e) ≥ θ·C(e) ve önceki gün değil (backtest aralığında)."""
    from cloudmon.asama3 import capacity
    U = data()[2][r]
    above = U >= capacity()[r].reindex(U.index) * C.THRESHOLDS[r] / 100
    st = above & ~above.shift(1, fill_value=False)
    return [e for e in U.index[st] if A.index.min() < e <= A.index.max() + DAY]


# ---------------------------------------------------------------------- ana
def evaluate_resource(r: str) -> dict:
    meth = methods(r)
    F = {k: load(*v, r) for k, v in meth.items()}
    idx = F[f"{C.FINAL_FAMILY}_{chosen_pool(r)}"][0].index
    A = actual(r, idx)
    L = A["L"].to_numpy()
    res = {"kaynak": r, "secilen_havuz": chosen_pool(r), "en_iyi_trend": best_trend(r),
           "yapilandirmalar": {p: best_config(r, p, C.FINAL_FAMILY) for p in C.POOLS},
           "yontemler": {}}
    preds = {}
    for k, (df, meta) in F.items():
        df = df.reindex(idx)
        p = pd.Series(first_cross(df.to_numpy(), L), index=idx)
        preds[k] = p
        ent = {"ttt": ttt_metrics(p, A), "kullanim_mase": usage_mase(df, r), "aralik": {},
               "ek_analiz": reliability_extra(p, A)}
        ivs = {}
        if k != "naif":
            for lv, iv in ttt_interval_conformal(df, r, A).items():
                ivs[f"konformal_{int(lv * 100)}"] = iv
            if meta.get("bootstrap_ttt"):
                for lv, iv in ttt_interval_bootstrap(meta, idx).items():
                    ivs[f"bootstrap_{int(lv * 100)}"] = iv
        ent["aralik"] = {a: coverage(iv, A) for a, iv in ivs.items()}
        res.setdefault("_iv", {})[k] = ivs
        res["yontemler"][k] = ent
    # Başlangıç düzeyi tablo (tez ekleri ve olay tablosu için)
    tab = A.copy()
    for k, p in preds.items():
        tab[f"tahmin_{k}"] = p
    tab.to_csv(OUTDIR / f"ttt_baslangic_{r}.csv")
    # Olay olay tablo: her epizottan 1/7/14/30 gün önceki başlangıçlar
    ev = []
    for e in episodes(r, A):
        for k in (30, 14, 7, 1):
            d = e - k * DAY
            if d in A.index and not A.loc[d, "haric"]:
                ev.append({"epizot": e.strftime("%Y-%m-%d"), "once_gun": k, "gercek": A.loc[d, "ttt"],
                           **{m: preds[m].loc[d] for m in preds}})
    res["olaylar"] = ev
    # Kullanım hataları (testler için)
    res["_abs"] = {k: {h: abs_err(F[k][0].reindex(idx), r, h) for h in set(H_USAGE) | set(H_DM_S2)}
                   for k in F}
    res["_pred"], res["_A"] = preds, A
    return res


def hypothesis_tests(R: dict) -> dict:
    out = {"S1": {}, "S2": {}, "naife_karsi_dm": {}}
    # --- S1: model (seçilen havuz) vs en iyi trend, TTT |hata| farkı
    p1 = {}
    for r, res in R.items():
        A, P = res["_A"], res["_pred"]
        m, b = f"{C.FINAL_FAMILY}_{res['secilen_havuz']}", res["en_iyi_trend"]
        unc = ~A["haric"] & ~A["sansurlu"]
        diff = (P[m][unc] - A.loc[unc, "ttt"]).abs() - (P[b][unc] - A.loc[unc, "ttt"]).abs()
        t = boot_test(diff)
        # Güvenilirlik: %80 kapsama sapması (İKİ aralığın da bulunduğu ORTAK başlangıçlarda)
        # ve geç tahmin oranı (aynı sansürsüz başlangıçlarda)
        ivm, ivb = res["_iv"][m]["konformal_80"], res["_iv"][b]["bootstrap_80"]
        ort = ivm.index[ivm["alt"].notna() & ivb["alt"].notna()]
        km, kb = coverage(ivm.loc[ort], A.loc[ort]), coverage(ivb.loc[ort], A.loc[ort])
        cm, cb = km["kapsama"], kb["kapsama"]
        gm, gb = res["yontemler"][m]["ttt"]["gec_orani"], res["yontemler"][b]["ttt"]["gec_orani"]
        t.update({"model": m, "taban": b, "kapsama80_model": cm, "kapsama80_taban": cb,
                  "kapsama_ortak_n": km["n"], "kapsama_ortak_n_sansursuz": km["n_sansursuz"],
                  "gec_model": gm, "gec_taban": gb,
                  "guvenilirlik_saglandi": bool(abs(cm - 0.8) < abs(cb - 0.8) and gm <= gb)
                  if np.isfinite(cm) and np.isfinite(cb) else None})
        out["S1"][r] = t
        p1[r] = t.get("p_tek_yonlu")
    for r, ph in holm(p1).items():
        out["S1"][r]["p_holm"] = ph
        out["S1"][r]["dogruluk_H1"] = bool(ph < ALPHA and out["S1"][r]["ust_sinir_95"] < 0)
    # --- S2: metrik+log vs yalnız metrik (aynı aile, aynı protokol)
    for h in H_DM_S2:
        ph = {}
        for r, res in R.items():
            e = res["_abs"]
            t = dm_hln(e[f"{C.FINAL_FAMILY}_metrik_log"][h], e[f"{C.FINAL_FAMILY}_metrik"][h], h)
            out["S2"].setdefault(f"dm_h{h}", {})[r] = t
            ph[r] = None if t.get("atlandi") else t["p_tek_yonlu"]
        for r, p in holm(ph).items():
            out["S2"][f"dm_h{h}"][r]["p_holm"] = p
    ph = {}
    for r, res in R.items():
        A, P = res["_A"], res["_pred"]
        unc = ~A["haric"] & ~A["sansurlu"]
        diff = ((P[f"{C.FINAL_FAMILY}_metrik_log"][unc] - A.loc[unc, "ttt"]).abs()
                - (P[f"{C.FINAL_FAMILY}_metrik"][unc] - A.loc[unc, "ttt"]).abs())
        out["S2"].setdefault("ttt", {})[r] = boot_test(diff)
        ph[r] = out["S2"]["ttt"][r].get("p_tek_yonlu")
    for r, p in holm(ph).items():
        out["S2"]["ttt"][r]["p_holm"] = p
    # --- Ek: model vs naif, kullanım DM (yönergeler §8), iki yönlü bilgi için tek yönlü p
    for r, res in R.items():
        m = f"{C.FINAL_FAMILY}_{res['secilen_havuz']}"
        out["naife_karsi_dm"][r] = {h: dm_hln(res["_abs"][m][h], res["_abs"]["naif"][h], h) for h in H_USAGE}
    return out


def answers(T: dict) -> dict:
    """Önceden belirlenen yanıt kuralları (DURUM.md, Hipotezler)."""
    s1 = T["S1"]
    both = [r for r, t in s1.items() if t.get("dogruluk_H1") and t.get("guvenilirlik_saglandi")]
    any_ = [r for r, t in s1.items() if t.get("dogruluk_H1") or t.get("guvenilirlik_saglandi")]
    worse = [r for r, t in s1.items() if t.get("ort_fark", 0) > 0 and t.get("alt_sinir_95", -1) > 0]
    a1 = "evet" if len(both) >= 2 and not [w for w in worse if w not in both] else ("kısmen" if any_ else "hayır")
    s2 = T["S2"]
    ttt_sig = [r for r, t in s2["ttt"].items() if t.get("p_holm", 1) < ALPHA and t.get("ust_sinir_95", 1) < 0]
    dm_sig = sorted({h for h in H_DM_S2 for r, t in s2[f"dm_h{h}"].items()
                     if not t.get("atlandi") and t.get("p_holm", 1) < ALPHA})
    a2 = "evet" if len(ttt_sig) >= 2 or len(dm_sig) >= 2 else ("kısmen" if ttt_sig or dm_sig else "hayır")
    return {"S1": {"yanit": a1, "iki_olcut_saglanan_kaynaklar": both, "en_az_biri": any_, "kotulesme": worse},
            "S2": {"yanit": a2, "ttt_anlamli_kaynaklar": ttt_sig, "dm_anlamli_ufuklar": dm_sig}}


def jsonable(o):
    if isinstance(o, dict):
        return {str(k): jsonable(v) for k, v in o.items() if not str(k).startswith("_")}
    if isinstance(o, list):
        return [jsonable(v) for v in o]
    if isinstance(o, (np.floating, float)):
        return None if not np.isfinite(o) else float(o)
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, np.bool_):
        return bool(o)
    return o


def main() -> None:
    OUTDIR.mkdir(parents=True, exist_ok=True)
    R = {r: evaluate_resource(r) for r in C.RESOURCES}
    T = hypothesis_tests(R)
    out = {"kaynaklar": R, "testler": T, "yanitlar": answers(T)}
    (OUTDIR / "ttt_sonuclar.json").write_text(json.dumps(jsonable(out), ensure_ascii=False, indent=1),
                                               encoding="utf-8")
    for r, res in R.items():
        print(f"\n== {r} (havuz {res['secilen_havuz']}, en iyi trend {res['en_iyi_trend']})")
        for k, e in res["yontemler"].items():
            t = e["ttt"]
            cv = {a: round(v["kapsama"], 2) if v.get("kapsama") is not None and np.isfinite(v["kapsama"]) else None
                  for a, v in e["aralik"].items()}
            print(f"  {k:18s} MAE={t['mae_gun']:.1f} medH={t['medyan_hata_gun']:+.0f} geç={t['gec_orani']:.2f} "
                  f"kaçır={t['kacirma_orani']:.2f} YA={t['yanlis_alarm_orani']:.2f} C={t['c_index']:.3f} "
                  f"MASE={[round(v, 2) for v in e['kullanim_mase'].values()]} {cv}")
        ana = res["yontemler"][C.FINAL_FAMILY + "_" + res["secilen_havuz"]]["ttt"]
        print("  sayılar:", {k: v for k, v in ana.items() if k.startswith("n_")})
    print(json.dumps(jsonable({"S1": T["S1"], "yanitlar": answers(T)}), ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
