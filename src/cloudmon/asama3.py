"""Aşama 3 — Bileşen 1: eşiğe kalan süre (TTT) için kayan başlangıçlı geriye dönük test.

Bu modül TAHMİN adımıdır: her başlangıç günü d (BACKTEST_START … veri sonu − 1) için,
yalnız d gününe kadar bilinen veriyle, 1–MAX_HORIZON gün ufuklarında günlük en yüksek
kullanılan miktar tahmini Û(d+h) üretir. TTT, aralıklar ve ölçütler `ttt` adımındadır.

Model tarafı (Aşama 2 ayarları SABİT, yalnız veri ilerler):
  - Aile, havuz, seçim yöntemi, k ve hiperparametreler Aşama 2 doğrulamasından okunur.
  - Doğrusal aileler (Ridge, Lasso): her başlangıçta özellik seçimi (ön eleme + sıralama)
    ve ufuk başına ayrı model yeniden kurulur. Eğitim satırları: o + h ≤ d (hedefi d'de
    bilinen başlangıçlar).
  - Ağaç aileleri (ek tablo): TREE_REFIT_DAYS günde bir yeniden seçim + eğitim; arada
    son model kullanılır (yine yalnız geçmiş veri).
Taban çizgileri: naif, doğrusal trend, Theil–Sen (pencere Aşama 2'de seçildi), ETS.
Trendler için ayrıca hareketli blok bootstrap ile TTT dağılımı (yüzdelikler) saklanır.

Kullanım:
  python -m cloudmon.asama3 tahmin [--ek] [--deneme] [--isler 8]
Kaldığı yerden devam eder: biten iş logs/asama3/<kimlik>.done bırakır.
"""
from __future__ import annotations

import argparse
import glob
import json
import logging
import time
import warnings
from functools import lru_cache

import numpy as np
import pandas as pd
from joblib import Parallel, delayed
from scipy.stats import theilslopes

from cloudmon import config as C
from cloudmon.asama2 import (DAY, LINEAR, data, make_model, origins, pool_cols, rate,
                             tree_rows, with_cal)
from cloudmon.secim import prefilter, rank_features
from cloudmon.taban import forecast as taban_forecast

DONE = C.ROOT / "logs" / "asama3"
OUT = C.STAGE3_DIR / "tahmin"
HS = list(range(1, C.MAX_HORIZON + 1))
CHUNK = 28                      # bir işteki başlangıç sayısı (7'nin katı: ağaç yeniden eğitimi hizalı)


def setup_logging() -> None:
    (C.ROOT / "logs").mkdir(exist_ok=True)
    logging.basicConfig(filename=C.ROOT / "logs" / "asama3.log", level=logging.INFO,
                        format="%(asctime)s %(processName)s %(message)s")


# ------------------------------------------------------------------ yardımcılar
@lru_cache(maxsize=1)
def capacity() -> dict[str, pd.Series]:
    """Günlük kurulu kapasite (gün sonundaki değer)."""
    from cloudmon.audit import load_metrics
    mi = load_metrics().set_index("timestamp")
    return {r: mi[c].resample("D").last() for r, (_, c, _) in C.RESOURCES.items()}


def level(r: str, d: pd.Timestamp) -> float:
    """Eşik düzeyi (miktar): başlangıçtaki kurulu kapasite × eşik."""
    return float(capacity()[r].loc[d]) * C.THRESHOLDS[r] / 100.0


def backtest_origins() -> pd.DatetimeIndex:
    idx = data()[0].index
    return idx[(idx >= pd.Timestamp(C.BACKTEST_START)) & (idx < idx.max())]


def chunks() -> list[pd.DatetimeIndex]:
    o = backtest_origins()
    return [o[i:i + CHUNK] for i in range(0, len(o), CHUNK)]


def best_config(r: str, pool: str, family: str) -> dict:
    """Aşama 2 doğrulamasında bu kaynak × havuz × aile için en iyi deney."""
    best = None
    for f in glob.glob(str(C.STAGE2_DIR / "runs" / f"{r}__{pool}__{family}__*.json")):
        d = json.loads(open(f, encoding="utf-8").read())
        if d.get("durum") == "tamam" and (best is None or d["dogrulama_skor"] < best["dogrulama_skor"]):
            best = d
    return {"kimlik": best["kimlik"], "aile": family, "havuz": pool, "yontem": best["yontem"],
            "k": best["k"], "parametre": best["en_iyi_parametre"],
            "asama2_dogrulama_skor": best["dogrulama_skor"]}


def chosen_pool(r: str) -> str:
    """Nihai ailenin Aşama 2'de bu kaynak için seçilen havuzu (S1 ana sonucu bu havuzla)."""
    return min(C.POOLS, key=lambda p: best_config(r, p, C.FINAL_FAMILY)["asama2_dogrulama_skor"])


@lru_cache(maxsize=1)
def trend_windows() -> dict:
    out = {}
    for f in glob.glob(str(C.STAGE2_DIR / "taban" / "*.json")):
        d = json.loads(open(f, encoding="utf-8").read())
        if d["pencere"]:
            out[(d["yontem"], d["kaynak"])] = d["pencere"]
    return out


def select_at(r: str, pool: str, method: str, k, d: pd.Timestamp) -> list[str]:
    """d gününe kadarki veriyle Aşama 2'deki seçim prosedürü (ön eleme + sıralama)."""
    X = data()[0][pool_cols(pool)]
    rows = X.index[(X.index >= pd.Timestamp(C.WARMUP_END)) & (X.index <= d)]
    ys = {h: rate(r, h).loc[origins(C.WARMUP_END, d, h)] for h in C.H_RANK}
    ys = {h: y for h, y in ys.items() if len(y) >= 30}
    kept, _ = prefilter(X.loc[rows], ys)
    order = rank_features(method, X.loc[rows, kept], ys)
    return order if k == "tumu" else order[:k]


# ------------------------------------------------------------- model tahmini
def linear_forecast(cfg: dict, r: str, d: pd.Timestamp) -> tuple[np.ndarray, list[str], dict]:
    X, _, Ud = data()
    U = Ud[r]
    feats = select_at(r, cfg["havuz"], cfg["yontem"], cfg["k"], d)
    xd = X.loc[[d], feats]
    out = np.empty(len(HS))
    coefs = {}
    for i, h in enumerate(HS):
        o = origins(C.WARMUP_END, d, h)
        y = rate(r, h).loc[o]
        mu, sd = y.mean(), y.std() or 1.0
        m = make_model(cfg["aile"], cfg["parametre"]).fit(with_cal(X.loc[o, feats], h), (y - mu) / sd)
        xh = with_cal(xd, h)
        out[i] = U.loc[d] + (m.predict(xh)[0] * sd + mu) * h
        if h in C.COEF_HORIZONS:
            # Doğrusal SHAP için: standartlaştırılmış girdi × katsayı (oran birimi, /gün)
            z = m[:-1].transform(xh)[0]
            coefs[h] = {"ozellik": list(xh.columns), "katsayi": (m[-1].coef_ * sd).round(8).tolist(),
                        "z": np.round(z, 6).tolist()}
    return out, feats, coefs


def tree_fit(cfg: dict, r: str, d: pd.Timestamp):
    feats = select_at(r, cfg["havuz"], cfg["yontem"], cfg["k"], d)
    Xs, ys = tree_rows(feats, d, r)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        m = make_model(cfg["aile"], cfg["parametre"]).fit(Xs, ys)
    return m, feats


def tree_inputs(feats: list[str], d: pd.Timestamp) -> pd.DataFrame:
    X = data()[0]
    Xv = pd.DataFrame(np.repeat(X.loc[[d], feats].to_numpy(), len(HS), axis=0), columns=feats,
                      index=pd.DatetimeIndex([d] * len(HS)))
    Xv["ufuk"] = np.asarray(HS, dtype=float)
    from cloudmon.asama2 import CAL_COLS, takvim_yapisal
    cal = takvim_yapisal(Xv.index, np.asarray(HS))
    for j, c in enumerate(CAL_COLS):
        Xv[c] = cal[:, j]
    return Xv


def tree_forecast(m, feats: list[str], r: str, d: pd.Timestamp) -> np.ndarray:
    return data()[2][r].loc[d] + m.predict(tree_inputs(feats, d)) * np.asarray(HS)


def tree_shap(m, feats: list[str], d: pd.Timestamp) -> dict:
    """CatBoost TreeSHAP (birim: günlük değişim hızı); linear_forecast ile aynı biçimde saklanır (φ = katsayı·z, katsayı = 1)."""
    from catboost import Pool
    Xv = tree_inputs(feats, d).iloc[[h - 1 for h in C.COEF_HORIZONS]]
    phi = m.get_feature_importance(Pool(Xv), type="ShapValues")[:, :-1]
    return {h: {"ozellik": list(Xv.columns), "katsayi": [1.0] * Xv.shape[1], "z": phi[i].round(8).tolist()}
            for i, h in enumerate(C.COEF_HORIZONS)}


def final_path(cfg: dict, r: str, d: pd.Timestamp) -> tuple[np.ndarray, list[str]]:
    """d gününde yeniden eğitilen nihai modelin 1–90 günlük yolu (doğrusal ya da ağaç aile)."""
    if cfg["aile"] in LINEAR:
        return linear_forecast(cfg, r, d)[:2]
    m, feats = tree_fit(cfg, r, d)
    return tree_forecast(m, feats, r, d), feats


# ------------------------------------------------------- taban çizgisi tahmini
def trend_bootstrap(method: str, U: pd.Series, d: pd.Timestamp, W: int, L: float) -> dict:
    """Hareketli blok bootstrap: penceredeki artıklar bloklar hâlinde yeniden örneklenir,
    trend yeniden kestirilir ve geleceğe yine blok artıklar eklenir → yol başına TTT.
    Döndürür: TTT yüzdelikleri; 90 gün içinde kesişim yoksa TTT_NO_CROSS (= ufuk dışı)."""
    y = U.loc[:d].iloc[-W:].to_numpy(dtype=float)
    x = np.arange(W, dtype=float)
    fit = (np.polyfit(x, y, 1) if method == "dogrusal_trend" else theilslopes(y, x)[:2])
    b, a = fit[0], fit[1]
    res = y - (a + b * x)
    rng = np.random.default_rng(C.SEED + d.toordinal())
    nb_in = int(np.ceil(W / C.BOOT_BLOCK))
    nb_out = int(np.ceil(C.MAX_HORIZON / C.BOOT_BLOCK))
    starts_max = W - C.BOOT_BLOCK + 1
    hs = np.asarray(HS, dtype=float)
    ttt = np.empty(C.BOOT_B)
    for i in range(C.BOOT_B):
        st = rng.integers(0, starts_max, nb_in)
        r_in = np.concatenate([res[s:s + C.BOOT_BLOCK] for s in st])[:W]
        ys = a + b * x + r_in
        bb, aa = (np.polyfit(x, ys, 1) if method == "dogrusal_trend" else theilslopes(ys, x)[:2])
        st = rng.integers(0, starts_max, nb_out)
        r_out = np.concatenate([res[s:s + C.BOOT_BLOCK] for s in st])[:C.MAX_HORIZON]
        path = aa + bb * (W - 1 + hs) + r_out
        hit = np.nonzero(path >= L)[0]
        ttt[i] = hs[hit[0]] if len(hit) else C.TTT_NO_CROSS
    qs = sorted({q for lv in C.CONF_LEVELS for q in ((1 - lv) / 2, 1 - (1 - lv) / 2)} | {0.5})
    return {f"q{q:.3f}": float(np.quantile(ttt, q)) for q in qs}


# ------------------------------------------------------------------------ işler
def task_id(kind: str, name: str, r: str, start: pd.Timestamp) -> str:
    return f"{kind}__{name}__{r}__{start:%Y%m%d}"


def model_task(cfg: dict, r: str, orig: pd.DatetimeIndex) -> None:
    name = f"{cfg['aile']}__{cfg['havuz']}"
    tid = task_id("model", name, r, orig[0])
    if (DONE / f"{tid}.done").exists():
        return
    t0 = time.time()
    rows, extra = {}, {}
    m = feats = None
    for j, d in enumerate(orig):
        if cfg["aile"] in LINEAR:
            rows[d], f, coefs = linear_forecast(cfg, r, d)
            extra[d.strftime("%Y-%m-%d")] = {"ozellikler": f, "katsayilar": coefs}
        else:
            if j % C.TREE_REFIT_DAYS == 0:
                m, feats = tree_fit(cfg, r, d)
                extra[d.strftime("%Y-%m-%d")] = {"ozellikler": feats}
            rows[d] = tree_forecast(m, feats, r, d)
            if cfg["aile"] == C.FINAL_FAMILY == "catboost":
                extra[d.strftime("%Y-%m-%d")] = {"ozellikler": feats, "katsayilar": tree_shap(m, feats, d)}
    save(tid, rows, {"yapilandirma": cfg, "baslangiclar": extra})
    logging.info("%s %d başlangıç %.0fs", tid, len(orig), time.time() - t0)


def baseline_task(method: str, r: str, orig: pd.DatetimeIndex) -> None:
    tid = task_id("taban", method, r, orig[0])
    if (DONE / f"{tid}.done").exists():
        return
    t0 = time.time()
    U = data()[2][r]
    W = trend_windows().get((method, r))
    rows, extra = {}, {}
    for d in orig:
        fc = taban_forecast(method, U, d, HS, W)
        rows[d] = np.array([fc[h] for h in HS])
        if method in ("dogrusal_trend", "theil_sen"):
            extra[d.strftime("%Y-%m-%d")] = trend_bootstrap(method, U, d, W, level(r, d))
    save(tid, rows, {"yontem": method, "pencere": W, "bootstrap_ttt": extra})
    logging.info("%s %d başlangıç %.0fs", tid, len(orig), time.time() - t0)


def save(tid: str, rows: dict, meta: dict) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    df = pd.DataFrame.from_dict(rows, orient="index", columns=[f"h{h}" for h in HS])
    df.index.name = "baslangic"
    df.to_parquet(OUT / f"{tid}.parquet")
    (OUT / f"{tid}.json").write_text(json.dumps(meta, ensure_ascii=False), encoding="utf-8")
    DONE.mkdir(parents=True, exist_ok=True)
    (DONE / f"{tid}.done").touch()


# --------------------------------------------------------------- çalıştırıcı
def _wrap(kind: str, *args):
    setup_logging()
    warnings.filterwarnings("ignore")
    try:
        (model_task if kind == "model" else baseline_task)(*args)
    except Exception:                      # hata sessizce atlanmaz
        logging.exception("HATA %s %s", kind, args[:2])
        raise


def task_list(ek: bool, deneme: bool) -> list[tuple]:
    ch = chunks()
    if deneme:
        ch = [ch[0][:3]]
    tasks = []
    for r in C.RESOURCES:
        if ek:
            pool = chosen_pool(r)
            for fam in C.EXTRA_FAMILIES:
                tasks += [("model", best_config(r, pool, fam), r, o) for o in ch]
        else:
            for pool in C.POOLS:           # S1 (seçilen havuz) + S2 ablasyonu (diğer havuz)
                tasks += [("model", best_config(r, pool, C.FINAL_FAMILY), r, o) for o in ch]
            tasks += [("taban", m, r, o) for m in C.BASELINES_S3 for o in ch]
    return tasks


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("adim", choices=["tahmin"])
    ap.add_argument("--ek", action="store_true", help="ek tablo: diğer 4 aile")
    ap.add_argument("--deneme", action="store_true", help="ilk 3 başlangıç (süre ölçümü)")
    ap.add_argument("--isler", type=int, default=8)
    a = ap.parse_args()
    setup_logging()
    tasks = task_list(a.ek, a.deneme)
    if a.deneme:
        global DONE, OUT
        DONE, OUT = DONE / "deneme", OUT / "deneme"
        for t in tasks:                    # deneme işçide değil burada, sıralı çalışır (süre)
            t0 = time.time()
            (model_task if t[0] == "model" else baseline_task)(*t[1:])
            name = t[1]["kimlik"] if t[0] == "model" else t[1]
            print(f"{t[2]:7s} {name:45s} {(time.time() - t0) / len(t[3]):6.1f} sn/başlangıç")
        return
    # Yavaş işler önce (yük dengesi): bootstrap'lı trendler ve ağaçlar
    # İşçilere modül içe aktarılarak gönderilir (__main__ işlevleri işçide çözülemez)
    from cloudmon.asama3 import _wrap as w
    Parallel(n_jobs=a.isler, backend="loky", verbose=5)(delayed(w)(*t) for t in tasks)


if __name__ == "__main__":
    main()
