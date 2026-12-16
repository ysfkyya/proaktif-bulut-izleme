"""Aşama 3 (tamamlayıcı) — eşiğe kalan sürenin DOĞRUDAN modellenmesi: Cox ve RSF.

Dolaylı yöntemler kullanım yolunu tahmin edip eşikle kesiştirir; burada TTT'nin kendisi
sansürlü hedef olarak modellenir. Sonuçlar S1/S2 testlerine girmez (hipotezler Ridge için
önceden yazıldı).

Kararlar (2026-12-16, sonuç görülmeden):
  - Eğitim satırı: o < d, U(o) < L(o). Süre yalnız d gününe kadar gözlenir: ilk j ile
    U(o+j) ≥ L(o), o + j ≤ d, j ≤ 90 → olay; yoksa min(90, d − o) gününde sansürlü.
  - Girdiler: Aşama 2'deki Ridge havuzu ve seçim yöntemiyle d gününe kadarki veriden seçilen
    k özellik + yapısal girdiler (k'ya sayılmaz): eşiğe göreli pay (L − U)/L ve başlangıç
    gününün takvimi.
  - Ayar: k ∈ K_VALUES × aynı N_HPO rastgele aday; eğitim dönemiyle kurulup doğrulama
    başlangıçlarında (süreler doğrulama sonunda sansürlü) C-indeksi en yüksek olan. Test
    dönemine bakılmaz.
  - Nokta tahmini: S(h) ≤ 0,5 olan ilk gün (medyan); yoksa "90 gün içinde yok".
    Aralık: S(h) ≤ 1 − α/2 ve S(h) ≤ α/2 olan ilk günler.
  - C-indeksi iki biçimde: TTT tahminiyle (dolaylı yöntemlerle aynı tanım) ve modelin
    sürekli çıktısı olan 90 günle sınırlı beklenen süreyle.

Kullanım: python -m cloudmon.sagkalim [--isler 7]
"""
from __future__ import annotations

import argparse
import json
import logging
import warnings

import numpy as np
import pandas as pd
from joblib import Parallel, delayed
from scipy.special import logsumexp
from scipy.stats import loguniform
from sklearn.impute import SimpleImputer
from sklearn.model_selection import ParameterSampler
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from cloudmon import config as C
from cloudmon.asama2 import DAY, data, pool_size_after_prefilter, selected, takvim_yapisal
from cloudmon.asama3 import (HS, backtest_origins, best_config, chosen_pool, chunks, level,
                             select_at, setup_logging)
from cloudmon.ttt import NC, actual, c_index, coverage, jsonable, reliability_extra, ttt_metrics

OUT = C.STAGE3_DIR / "sagkalim"
SPACES = {
    "cox": {"alpha": loguniform(1e-1, 1e4)},
    "rsf": {"n_estimators": [200, 400], "min_samples_leaf": [5, 10, 20, 40],
            "max_features": ["sqrt", 0.3, 0.6], "max_depth": [None, 3, 6]},
}


# ------------------------------------------------------------------- veri
def survival_rows(r: str, start, d) -> pd.DataFrame:
    """Başlangıç → (süre, olay); d'den sonraki hiçbir ölçüm kullanılmaz."""
    d = pd.Timestamp(d)
    U = data()[2][r]
    rows = {}
    for o in U.index[(U.index >= pd.Timestamp(start)) & (U.index < d)]:
        L = level(r, o)
        if U.loc[o] >= L:
            continue
        fut = U.loc[o + DAY: min(o + C.MAX_HORIZON * DAY, d)].to_numpy()
        hit = np.nonzero(fut >= L)[0]
        rows[o] = (float(hit[0] + 1), True) if len(hit) else (float(len(fut)), False)
    return pd.DataFrame.from_dict(rows, orient="index", columns=["sure", "olay"])


def inputs(r: str, feats: list[str], idx: pd.DatetimeIndex) -> np.ndarray:
    X, _, Ud = data()
    L = np.array([level(r, o) for o in idx])
    pay = (L - Ud[r].loc[idx].to_numpy()) / L
    cal = takvim_yapisal(idx, 0)[:, :8]          # başlangıç haftanın günü + resmî tatil
    return np.column_stack([X.loc[idx, feats].to_numpy(dtype=float), pay, cal])


# ------------------------------------------------------------------ modeller
class Surv:
    """Ortak arayüz: fit → S(h | x), h = 1…90."""

    def __init__(self, kind: str, params: dict):
        self.kind, self.params, self.m, self.base = kind, params, None, None

    def fit(self, X: np.ndarray, T: pd.DataFrame) -> "Surv":
        if int(T["olay"].sum()) < C.SURV_MIN_EVENTS:
            return self                          # model kurulamaz → S = 1 ("yok")
        from sksurv.util import Surv as Y
        y = Y.from_arrays(T["olay"].to_numpy(dtype=bool), T["sure"].to_numpy(dtype=float))
        if self.kind == "cox":
            from sksurv.linear_model import CoxPHSurvivalAnalysis
            est = CoxPHSurvivalAnalysis(ties="efron", n_iter=200, **self.params)
        else:
            from sksurv.ensemble import RandomSurvivalForest
            est = RandomSurvivalForest(random_state=C.SEED, n_jobs=1, **self.params)
        self.m = make_pipeline(SimpleImputer(strategy="median", keep_empty_features=True),
                               StandardScaler(), est).fit(X, y)
        if self.kind == "cox":
            self.base = log_baseline_hazard(self.m.predict(X), T["olay"].to_numpy(dtype=bool),
                                            T["sure"].to_numpy(dtype=float))
        return self

    def surv(self, X: np.ndarray) -> np.ndarray:
        if self.m is None:
            return np.ones((len(X), len(HS)))
        if self.kind == "cox":
            S = cox_survival(self.base, self.m.predict(X))
        else:
            S = np.vstack([step_eval(f.x, f.y, HS) for f in self.m.predict_survival_function(X)])
        if not (np.isfinite(S).all() and S.min() >= -1e-9 and S.max() <= 1 + 1e-9):
            raise ArithmeticError(f"{self.kind}: sağkalım olasılığı [0, 1] dışında")
        return S


def log_baseline_hazard(lp: np.ndarray, olay: np.ndarray, sure: np.ndarray) -> np.ndarray:
    """Breslow temel birikimli tehlikesinin logaritması, h = 1…90 (olay yoksa −inf).
    scikit-survival paydayı toplamdan ardışık çıkararak bulur; risk skorları çok farklı
    büyüklükteyken bu, yuvarlama nedeniyle negatif tehlike (S > 1) üretir. Burada payda
    risk kümesi üzerinden log ölçeğinde toplanır: log H0(h) = log Σ_{t ≤ h} d_t / Σ_{T_j ≥ t} e^{lp_j}."""
    out, cur = np.full(len(HS), -np.inf), -np.inf
    for i, h in enumerate(HS):
        n = int((olay & (sure == h)).sum())
        if n:
            cur = np.logaddexp(cur, np.log(n) - logsumexp(lp[sure >= h]))
        out[i] = cur
    return out


def cox_survival(log_h0: np.ndarray, lp: np.ndarray) -> np.ndarray:
    """S(h | x) = exp(−H0(h)·e^{lp}); üs 700'de kesilir (S zaten 0)."""
    return np.exp(-np.exp(np.minimum(log_h0[None, :] + np.asarray(lp)[:, None], 700.0)))


def step_eval(x: np.ndarray, y: np.ndarray, h) -> np.ndarray:
    """Sağdan sürekli basamak işlevi; ilk olaydan önce 1, son süreden sonra son değer."""
    i = np.searchsorted(x, np.asarray(h, dtype=float), side="right") - 1
    return np.where(i < 0, 1.0, np.asarray(y)[np.maximum(i, 0)])


def first_below(S: np.ndarray, q: float) -> np.ndarray:
    hit = S <= q
    return np.where(hit.any(axis=1), hit.argmax(axis=1) + 1, NC).astype(float)


def restricted_mean(S: np.ndarray) -> np.ndarray:
    """90 günle sınırlı beklenen süre: S(0) + … + S(89)."""
    return 1.0 + S[:, :-1].sum(axis=1)


# --------------------------------------------------------------- ayar (doğrulama)
def tune_one(kind: str, r: str, k, n_cand: int) -> list[dict]:
    warnings.filterwarnings("ignore")
    cfg = best_config(r, chosen_pool(r), C.FINAL_FAMILY)
    feats = selected(r, cfg["havuz"], "tam", cfg["yontem"], k)
    tr = survival_rows(r, C.WARMUP_END, pd.Timestamp(C.TRAIN_END).normalize())
    va = survival_rows(r, C.VAL_START, pd.Timestamp(C.VAL_END).normalize())
    Xt, Xv = inputs(r, feats, tr.index), inputs(r, feats, va.index)
    out = []
    for p in ParameterSampler(SPACES[kind], n_cand, random_state=C.SEED):
        p = {a: (v.item() if hasattr(v, "item") else v) for a, v in p.items()}
        try:
            P = restricted_mean(Surv(kind, p).fit(Xt, tr).surv(Xv))
            c, hata = c_index(va["sure"].to_numpy(), va["olay"].to_numpy(), P), None
        except (ValueError, ArithmeticError, np.linalg.LinAlgError) as e:
            c, hata = None, str(e)[:120]
        out.append({"model": kind, "kaynak": r, "k": k, "gercek_k": len(feats), "parametre": p,
                    "c_dogrulama": c, "hata": hata, "n_egitim": len(tr), "olay_egitim": int(tr["olay"].sum()),
                    "n_dogrulama": len(va), "olay_dogrulama": int(va["olay"].sum())})
    return out


# --------------------------------------------------------------- kayan test
def predict_at(kind: str, r: str, cfg: dict, origs: pd.DatetimeIndex) -> dict:
    """Bir işteki başlangıçlar için S(h); model SURV_REFIT_DAYS günde bir yeniden kurulur."""
    setup_logging()
    warnings.filterwarnings("ignore")
    rows, bos, hata = {}, 0, 0
    m = feats = None
    for j, d in enumerate(origs):
        if j % C.SURV_REFIT_DAYS[kind] == 0:
            feats = select_at(r, cfg["havuz"], cfg["yontem"], cfg["k"], d)
            T = survival_rows(r, C.WARMUP_END, d)
            try:
                m = Surv(kind, cfg["parametre"]).fit(inputs(r, feats, T.index), T)
            except (ValueError, ArithmeticError, np.linalg.LinAlgError):
                logging.exception("sagkalim kestirim %s %s %s", kind, r, d.date())
                m, hata = Surv(kind, cfg["parametre"]), hata + 1
        bos += m.m is None
        rows[d] = m.surv(inputs(r, feats, pd.DatetimeIndex([d])))[0]
    return {"S": rows, "modelsiz": bos, "hata": hata}


def evaluate(S: pd.DataFrame, A: pd.DataFrame) -> tuple[dict, pd.Series]:
    s = S.to_numpy()
    pred = pd.Series(first_below(s, 0.5), index=S.index)
    inc = ~A["haric"]
    T = np.where(A["sansurlu"], A["gozlenen"], A["ttt"]).astype(float)[inc.to_numpy()]
    ar = {}
    for lv in C.CONF_LEVELS:
        a = 1 - lv
        iv = pd.DataFrame({"alt": first_below(s, 1 - a / 2), "ust": first_below(s, a / 2)}, index=S.index)
        ar[f"sagkalim_{int(lv * 100)}"] = coverage(iv, A)
    return {"ttt": ttt_metrics(pred, A),
            "c_surekli": c_index(T, (~A.loc[inc, "sansurlu"]).to_numpy(),
                                 restricted_mean(s)[inc.to_numpy()]),
            "aralik": ar, "ek_analiz": reliability_extra(pred, A)}, pred


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--isler", type=int, default=7)
    n_jobs = ap.parse_args().isler
    setup_logging()
    from cloudmon import sagkalim as M           # işçilerde çözülebilsin (__main__ değil)
    OUT.mkdir(parents=True, exist_ok=True)
    grid = []
    for r in C.RESOURCES:
        cfg = best_config(r, chosen_pool(r), C.FINAL_FAMILY)
        n = pool_size_after_prefilter(r, cfg["havuz"])
        ks = [k for k in C.K_VALUES if k == "tumu" or k < n]
        grid += [(kind, r, k, C.N_HPO) for kind in C.SURV_MODELS for k in ks]
    tun = [x for part in Parallel(n_jobs=n_jobs)(delayed(M.tune_one)(*g) for g in grid) for x in part]
    pd.DataFrame(tun).to_csv(C.TABLES / "asama3_sagkalim_ayar.csv", index=False)
    print(f"ayar tamam: {len(tun)} deney, {sum(t['hata'] is not None for t in tun)} hata", flush=True)

    out, idx = {}, backtest_origins()
    for r in C.RESOURCES:
        base = best_config(r, chosen_pool(r), C.FINAL_FAMILY)
        A = actual(r, idx)
        son = data()[2][r].index.max()
        tab = A.copy()
        out[r] = {}
        for kind in C.SURV_MODELS:
            ok = [t for t in tun if t["model"] == kind and t["kaynak"] == r and t["c_dogrulama"] is not None]
            b = max(ok, key=lambda t: t["c_dogrulama"])   # eşitlikte ilk (küçük k) kalır
            cfg = {"havuz": base["havuz"], "yontem": base["yontem"], "k": b["k"], "parametre": b["parametre"]}
            parts = Parallel(n_jobs=n_jobs)(delayed(M.predict_at)(kind, r, cfg, o)
                                            for o in chunks() + [pd.DatetimeIndex([son])])
            S = pd.DataFrame.from_dict({d: s for p in parts[:-1] for d, s in p["S"].items()},
                                       orient="index", columns=[f"h{h}" for h in HS]).sort_index()
            S.to_parquet(OUT / f"{kind}__{r}.parquet")
            ev, pred = evaluate(S, A)
            s = parts[-1]["S"][son][None]
            g = {a: float(first_below(s, q)[0]) for a, q in (("medyan", .5), ("alt80", .9), ("ust80", .1))}
            out[r][kind] = {"yapilandirma": {**cfg, "c_dogrulama": b["c_dogrulama"], "gercek_k": b["gercek_k"],
                                              "n_dogrulama": b["n_dogrulama"],
                                              "olay_dogrulama": b["olay_dogrulama"]},
                            "modelsiz_baslangic": sum(p["modelsiz"] for p in parts[:-1]),
                            "kestirim_hatasi": sum(p["hata"] for p in parts[:-1]), **ev,
                            "ileri": {**g, "p_asim_30": float(1 - s[0, 29]), "p_asim_90": float(1 - s[0, 89])}}
            tab[f"tahmin_{kind}"] = pred
            t = ev["ttt"]
            print(f"{r:7s} {kind} k={b['k']} Cdog={b['c_dogrulama']:.3f} MAE={t['mae_gun']:.1f} "
                  f"medH={t['medyan_hata_gun']:+.0f} geç={t['gec_orani']:.2f} kaçır={t['kacirma_orani']:.2f} "
                  f"YA={t['yanlis_alarm_orani']:.2f} C={t['c_index']:.3f}/{ev['c_surekli']:.3f} "
                  f"kaps80={ev['aralik']['sagkalim_80']['kapsama']:.2f} modelsiz={out[r][kind]['modelsiz_baslangic']} "
                  f"hata={out[r][kind]['kestirim_hatasi']} ileri={g}", flush=True)
        tab.to_csv(C.STAGE3_DIR / f"sagkalim_baslangic_{r}.csv")
    (C.STAGE3_DIR / "sagkalim.json").write_text(json.dumps(jsonable(out), ensure_ascii=False, indent=1),
                                                encoding="utf-8")


if __name__ == "__main__":
    main()
