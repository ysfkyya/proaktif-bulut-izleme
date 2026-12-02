"""Aşama 2 — Bileşen 1 için özellik seçimi + model × k karşılaştırması (yönergeler §6–7).

Test dönemine HİÇ bakılmaz: kullanılan en geç hedef günü doğrulama sonudur.

Hedef: oran_h(d) = (U[d+h] − U[d]) / h; U = günlük en yüksek kullanılan miktar.
Birincil metrik: doğrulama başlangıçlarında h ∈ H_SELECT için MASE ortalaması;
MASE_h = MAE_h / (eğitimde aynı ufukta "değişmez" naif tahminin MAE'si).

Akış (her kaynak × havuz × model × seçim yöntemi × k):
  1) Eğitim içi 3 katmanlı zaman serisi CV (arındırılmış). Her katmanda özellik
     ön elemesi + sıralaması yalnız o katmanın eğitim kısmında yapılır (önbellek).
  2) Aynı N_HPO rastgele hiperparametre adayı → CV ortalama MASE en iyi aday.
  3) En iyi aday tüm eğitimle (özellikler de tüm eğitimde yeniden seçilerek)
     eğitilir ve doğrulama döneminde bir kez ölçülür.

Kullanım:
  python -m cloudmon.asama2 secim          # seçim önbelleği
  python -m cloudmon.asama2 deney [--deneme]
  python -m cloudmon.asama2 taban          # özelliksiz taban çizgileri
  python -m cloudmon.asama2 hepsi
Kaldığı yerden devam eder: biten iş logs/asama2/<kimlik>.done bırakır.
"""
from __future__ import annotations

import argparse
import itertools
import json
import logging
import time
import warnings
from functools import lru_cache

import numpy as np
import pandas as pd
from joblib import Parallel, delayed
from sklearn.impute import SimpleImputer
from sklearn.linear_model import Lasso, Ridge
from sklearn.model_selection import ParameterSampler
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from scipy.stats import loguniform

from cloudmon import config as C
from cloudmon.secim import prefilter, rank_features

DONE = C.ROOT / "logs" / "asama2"
RUNS = C.STAGE2_DIR / "runs"
SEL = C.STAGE2_DIR / "secim"
DAY = pd.Timedelta("1D")

SPACES = {
    "ridge": {"alpha": loguniform(1e-3, 1e3)},
    "lasso": {"alpha": loguniform(1e-4, 1e0)},
    "lgbm": {"n_estimators": [200, 400, 800], "learning_rate": [0.01, 0.03, 0.1],
             "num_leaves": [7, 15, 31], "min_child_samples": [10, 20, 40],
             "subsample": [0.7, 1.0], "colsample_bytree": [0.5, 0.8, 1.0],
             "reg_lambda": [0.0, 1.0, 10.0]},
    "xgb": {"n_estimators": [200, 400, 800], "learning_rate": [0.01, 0.03, 0.1],
            "max_depth": [2, 3, 4, 6], "min_child_weight": [1, 5, 10],
            "subsample": [0.7, 1.0], "colsample_bytree": [0.5, 0.8, 1.0],
            "reg_lambda": [0.0, 1.0, 10.0]},
    "catboost": {"iterations": [300, 600], "learning_rate": [0.03, 0.1],
                 "depth": [3, 4, 6], "l2_leaf_reg": [1.0, 3.0, 10.0]},
}
LINEAR = {"ridge", "lasso"}


def setup_logging() -> None:
    (C.ROOT / "logs").mkdir(exist_ok=True)
    logging.basicConfig(filename=C.ROOT / "logs" / "asama2.log", level=logging.INFO,
                        format="%(asctime)s %(processName)s %(message)s")


# ------------------------------------------------------------------ veri
@lru_cache(maxsize=1)
def data():
    from cloudmon.audit import load_metrics
    X = pd.read_parquet(C.FEATURES_DAILY)
    D = pd.read_csv(C.TABLES / "ozellik_sozlugu_gunluk.csv")
    mi = load_metrics().set_index("timestamp")
    U = {r: mi[u].resample("D").max() for r, (u, _, _) in C.RESOURCES.items()}
    return X, D, U


CAL_COLS = ([f"bas_hg_{i}" for i in range(7)] + ["bas_tatil"]
            + [f"hdf_hg_{i}" for i in range(7)] + ["hdf_tatil"]) if C.HEDEF_TAKVIM else []


@lru_cache(maxsize=1)
def _tatiller() -> frozenset:
    import holidays
    idx = data()[0].index
    return frozenset(holidays.Turkey(years=range(idx.year.min(), idx.year.max() + 2)))


def takvim_yapisal(d: pd.DatetimeIndex, h) -> np.ndarray:
    """Yapısal takvim girdileri (CAL_COLS sırasıyla): başlangıç günü d ve hedef günü d + h.
    Takvim önceden bilinir; geleceğe ait ölçüm içermez (sızıntı yok)."""
    if not CAL_COLS:
        return np.empty((len(d), 0))
    d = pd.DatetimeIndex(d)
    t = d + pd.to_timedelta(np.broadcast_to(np.asarray(h), (len(d),)), unit="D")
    tat = _tatiller()
    def blok(x):
        oh = np.eye(7)[x.dayofweek]
        return np.column_stack([oh, [float(z.date() in tat) for z in x]])
    return np.hstack([blok(d), blok(t)])


def with_cal(Xf: pd.DataFrame, h) -> pd.DataFrame:
    if not CAL_COLS:
        return Xf
    cal = pd.DataFrame(takvim_yapisal(Xf.index, h), index=Xf.index, columns=CAL_COLS)
    return pd.concat([Xf, cal], axis=1)


def pool_cols(pool: str) -> list[str]:
    X, D, _ = data()
    return list(D.loc[D["grup"].isin(C.POOLS[pool]), "ozellik"])


def rate(r: str, h: int) -> pd.Series:
    U = data()[2][r]
    return (U.shift(-h) - U) / h


def origins(start, last_target, h: int) -> pd.DatetimeIndex:
    """Başlangıç günleri: start ≤ d ve d + h ≤ last_target."""
    idx = data()[0].index
    return idx[(idx >= pd.Timestamp(start)) & (idx + h * DAY <= pd.Timestamp(last_target))]


def folds() -> list[dict]:
    """Eğitim içi katmanlar + 'tam' (eğitim → doğrulama)."""
    tr_end = pd.Timestamp(C.TRAIN_END).normalize()
    out = []
    for i, (a, b) in enumerate(C.INNER_FOLDS, 1):
        out.append({"ad": f"k{i}", "egitim_son_hedef": pd.Timestamp(a) - DAY,
                    "deg_bas": pd.Timestamp(a), "deg_son": pd.Timestamp(b), "deg_son_hedef": tr_end})
    out.append({"ad": "tam", "egitim_son_hedef": tr_end,
                "deg_bas": pd.Timestamp(C.VAL_START), "deg_son": pd.Timestamp(C.VAL_END).normalize(),
                "deg_son_hedef": pd.Timestamp(C.VAL_END).normalize()})
    return out


@lru_cache(maxsize=None)
def mase_scale(r: str, h: int) -> float:
    """Eğitimde h ufkunda 'değişmez' naif tahminin MAE'si (birim: miktar)."""
    U = data()[2][r]
    o = origins(C.WARMUP_END, pd.Timestamp(C.TRAIN_END).normalize(), h)
    return float((U.shift(-h) - U).loc[o].abs().mean())


# ------------------------------------------------------------ seçim önbelleği
def selection_task(r: str, pool: str, fold: dict) -> None:
    path = SEL / f"{r}_{pool}_{fold['ad']}.json"
    if path.exists():
        return
    X = data()[0][pool_cols(pool)]
    last = fold["egitim_son_hedef"]
    rows = X.index[(X.index >= pd.Timestamp(C.WARMUP_END)) & (X.index < last)]
    ys = {h: rate(r, h).loc[origins(C.WARMUP_END, last, h)] for h in C.H_RANK}
    ys = {h: y for h, y in ys.items() if len(y) >= 30}
    t0 = time.time()
    kept, info = prefilter(X.loc[rows], ys)
    orders = {m: rank_features(m, X.loc[rows, kept], ys) for m in C.SELECTION_METHODS}
    info.update({"satir": len(rows), "ufuklar": list(ys), "sure_sn": round(time.time() - t0, 1)})
    SEL.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"kalan": kept, "bilgi": info, "siralar": orders},
                               ensure_ascii=False), encoding="utf-8")
    logging.info("secim %s %s %s: %s", r, pool, fold["ad"], info)


def selected(r: str, pool: str, fold: str, method: str, k) -> list[str]:
    s = json.loads((SEL / f"{r}_{pool}_{fold}.json").read_text(encoding="utf-8"))
    order = s["siralar"][method]
    return order if k == "tumu" else order[:k]


def pool_size_after_prefilter(r: str, pool: str) -> int:
    s = json.loads((SEL / f"{r}_{pool}_tam.json").read_text(encoding="utf-8"))
    return len(s["kalan"])


# ------------------------------------------------------------------ modeller
def make_model(name: str, params: dict):
    if name == "ridge":
        return make_pipeline(SimpleImputer(strategy="median"), StandardScaler(), Ridge(**params))
    if name == "lasso":
        return make_pipeline(SimpleImputer(strategy="median"), StandardScaler(),
                             Lasso(max_iter=20000, **params))
    if name == "lgbm":
        from lightgbm import LGBMRegressor
        return LGBMRegressor(subsample_freq=1, random_state=C.SEED, n_jobs=1, verbose=-1, **params)
    if name == "xgb":
        from xgboost import XGBRegressor
        return XGBRegressor(tree_method="hist", random_state=C.SEED, n_jobs=1, **params)
    if name == "catboost":
        from catboost import CatBoostRegressor
        return CatBoostRegressor(random_seed=C.SEED, thread_count=1, verbose=0,
                                 allow_writing_files=False, **params)
    raise ValueError(name)


def tree_rows(feats: list[str], last_target, r: str) -> tuple[pd.DataFrame, pd.Series]:
    return _tree_rows(tuple(feats), pd.Timestamp(last_target), r)


@lru_cache(maxsize=16)
def _tree_rows(feats: tuple, last_target: pd.Timestamp, r: str) -> tuple[pd.DataFrame, pd.Series]:
    """Ağaç modelleri için yığılmış eğitim satırları: (başlangıç, ufuk) çiftleri.
    Her başlangıç için TREE_H_PER_ORIGIN ufuk, başlangıç gününe bağlı sabit tohumla örneklenir."""
    feats = list(feats)
    X, _, U = data()
    last = last_target
    parts, ys = [], []
    for d in X.index[(X.index >= pd.Timestamp(C.WARMUP_END)) & (X.index < last)]:
        hmax = min(C.MAX_HORIZON, (last - d).days)
        rng = np.random.default_rng(C.SEED + d.toordinal())
        hs = np.sort(rng.choice(np.arange(1, hmax + 1), size=min(C.TREE_H_PER_ORIGIN, hmax),
                                replace=False))
        parts.append(np.column_stack([np.repeat(X.loc[[d], feats].to_numpy(), len(hs), axis=0), hs,
                                      takvim_yapisal(pd.DatetimeIndex([d] * len(hs)), hs)]))
        Ur = U[r]
        ys.append((Ur.loc[d + pd.to_timedelta(hs, unit="D")].to_numpy() - Ur.loc[d]) / hs)
    return (pd.DataFrame(np.vstack(parts), columns=feats + ["ufuk"] + CAL_COLS), pd.Series(np.concatenate(ys)))


def fit_predict(model: str, params: dict, feats: list[str], r: str, fold: dict) -> dict:
    """Bir katmanda eğitip değerlendirme başlangıçlarında H_SELECT tahmini yapar.
    Döndürür: {'mase': {h: ...}, 'skor': ort, 'egitim_sn', 'tahmin_sn', 'tahminler'}."""
    X, _, Ud = data()
    U = Ud[r]
    out = {"mase": {}, "tahminler": {}}
    t_fit = t_pred = 0.0
    if model in LINEAR:
        for h in C.H_SELECT:
            o = origins(C.WARMUP_END, fold["egitim_son_hedef"], h)
            y = rate(r, h).loc[o]
            mu, sd = y.mean(), y.std() or 1.0
            t = time.time()
            m = make_model(model, params).fit(with_cal(X.loc[o, feats], h), (y - mu) / sd)
            t_fit += time.time() - t
            ov = origins(fold["deg_bas"], fold["deg_son_hedef"], h)
            ov = ov[ov <= fold["deg_son"]]
            t = time.time()
            pr = m.predict(with_cal(X.loc[ov, feats], h)) * sd + mu
            t_pred += time.time() - t
            err = np.abs(pr * h - (U.loc[ov + h * DAY].to_numpy() - U.loc[ov].to_numpy()))
            out["mase"][h] = float(err.mean() / mase_scale(r, h))
            out["tahminler"][h] = dict(zip(ov.strftime("%Y-%m-%d"), (U.loc[ov].to_numpy() + pr * h).round(4).tolist()))
    else:
        Xs, ys = tree_rows(feats, fold["egitim_son_hedef"], r)
        t = time.time()
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            m = make_model(model, params).fit(Xs, ys)
        t_fit = time.time() - t
        for h in C.H_SELECT:
            ov = origins(fold["deg_bas"], fold["deg_son_hedef"], h)
            ov = ov[ov <= fold["deg_son"]]
            Xv = X.loc[ov, feats].copy()
            Xv["ufuk"] = float(h)
            Xv = with_cal(Xv, h)
            t = time.time()
            pr = m.predict(Xv)
            t_pred += time.time() - t
            err = np.abs(pr * h - (U.loc[ov + h * DAY].to_numpy() - U.loc[ov].to_numpy()))
            out["mase"][h] = float(err.mean() / mase_scale(r, h))
            out["tahminler"][h] = dict(zip(ov.strftime("%Y-%m-%d"), (U.loc[ov].to_numpy() + pr * h).round(4).tolist()))
    out["skor"] = float(np.mean(list(out["mase"].values())))
    out["egitim_sn"], out["tahmin_sn"] = t_fit, t_pred
    return out


def run_id(r, pool, model, method, k) -> str:
    return f"{r}__{pool}__{model}__{method}__k{k}"


def jaccard_mean(sets: list[set]) -> float:
    v = [len(a & b) / len(a | b) for a, b in itertools.combinations(sets, 2) if a | b]
    return float(np.mean(v)) if v else float("nan")


def experiment_task(r: str, pool: str, model: str, method: str, k) -> None:
    rid = run_id(r, pool, model, method, k)
    done = DONE / f"{rid}.done"
    if done.exists():
        return
    t0 = time.time()
    F = folds()
    n_pool = pool_size_after_prefilter(r, pool)
    res = {"kimlik": rid, "kaynak": r, "havuz": pool, "model": model, "yontem": method, "k": k,
           "havuz_on_eleme_sonrasi": n_pool, "yapisal_girdiler": ["ufuk"] * (model not in LINEAR) + CAL_COLS}
    if k != "tumu" and k >= n_pool:
        res["durum"] = "tumu_ile_ayni"          # aynı özellik kümesi → yinelenen deney çalıştırılmaz
    else:
        cands = list(ParameterSampler(SPACES[model], n_iter=C.N_HPO, random_state=C.SEED))
        cv = []
        for p in cands:
            sc = [fit_predict(model, p, selected(r, pool, f["ad"], method, k), r, f)["skor"]
                  for f in F[:-1]]
            cv.append(float(np.mean(sc)))
        best = int(np.nanargmin(cv))
        feats = selected(r, pool, "tam", method, k)
        val = fit_predict(model, cands[best], feats, r, F[-1])
        D = data()[1].set_index("ozellik")
        sets = [set(selected(r, pool, f["ad"], method, k)) for f in F]
        res.update({
            "durum": "tamam", "k_gercek": len(feats),
            "hpo_adaylari": [{**{a: (float(b) if isinstance(b, (float, np.floating)) else b)
                                 for a, b in p.items()}, "cv_skor": s} for p, s in zip(cands, cv)],
            "en_iyi_parametre": {a: (float(b) if isinstance(b, (float, np.floating)) else b)
                                 for a, b in cands[best].items()},
            "cv_skor": cv[best], "dogrulama_mase": val["mase"], "dogrulama_skor": val["skor"],
            "egitim_sn": val["egitim_sn"], "tahmin_sn": val["tahmin_sn"],
            "ozellikler": feats, "log_payi": float((D.loc[feats, "grup"] == "log").mean()),
            "katman_kararliligi_jaccard": jaccard_mean(sets),
            "dogrulama_tahminleri": val["tahminler"], "toplam_sn": round(time.time() - t0, 1),
        })
    RUNS.mkdir(parents=True, exist_ok=True)
    (RUNS / f"{rid}.json").write_text(json.dumps(res, ensure_ascii=False), encoding="utf-8")
    done.parent.mkdir(parents=True, exist_ok=True)
    done.touch()
    logging.info("deney %s %s skor=%s %.0fs", rid, res["durum"], res.get("dogrulama_skor"),
                 time.time() - t0)


# --------------------------------------------------------------- çalıştırıcı
def run_parallel(tasks, fn, n_jobs: int) -> None:
    # İşçilere fonksiyon adı gönderilir; modül işçide içe aktarılır (__main__ sorunu olmasın)
    from cloudmon.asama2 import _wrap as w
    Parallel(n_jobs=n_jobs, backend="loky", verbose=5)(delayed(w)(fn.__name__, *t) for t in tasks)


def _wrap(fn_name, *args):
    import importlib
    fn = getattr(importlib.import_module("cloudmon.asama2"), fn_name)
    setup_logging()
    warnings.filterwarnings("ignore")
    try:
        fn(*args)
    except Exception:                      # hata SESSİZCE atlanmaz: kaydedilir ve yükseltilir
        logging.exception("HATA %s %s", fn.__name__, args)
        raise


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("adim", choices=["secim", "deney", "taban", "hepsi"])
    ap.add_argument("--deneme", action="store_true", help="küçük alt küme (süre ölçümü)")
    ap.add_argument("--isler", type=int, default=8)
    a = ap.parse_args()
    setup_logging()
    resources = list(C.RESOURCES)
    if a.adim in ("secim", "hepsi"):
        tasks = [(r, p, f) for r in resources for p in C.POOLS for f in folds()]
        run_parallel(tasks, selection_task, a.isler)
    if a.adim in ("deney", "hepsi"):
        if a.deneme:
            tasks = [("memory", "metrik_log", m, "pearson", 25) for m in C.MODELS]
        else:
            tasks = [(r, p, m, s, k) for r in resources for p in C.POOLS for m in C.MODELS
                     for s in C.SELECTION_METHODS for k in C.K_VALUES]
            # Yavaş modeller önce başlasın (yük dengesi)
            order = {"catboost": 0, "xgb": 1, "lgbm": 2, "lasso": 3, "ridge": 4}
            tasks.sort(key=lambda t: order[t[2]])
        run_parallel(tasks, experiment_task, a.isler)
    if a.adim in ("taban", "hepsi"):
        from cloudmon.taban import main as taban_main
        taban_main()


if __name__ == "__main__":
    main()
