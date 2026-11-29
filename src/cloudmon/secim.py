"""Özellik seçimi (yönergeler §6). YALNIZ verilen eğitim satırlarıyla çalışır.

1. Ön eleme: eksik oranı yüksek ve sabit özellikler; |r| > CORR_PRUNE olan
   çiftlerden hedefle ilişkisi zayıf olan (açgözlü, ilgililik sırasıyla).
2. Sıralama: pearson (|r|), mi (karşılıklı bilgi), lasso (|standart katsayı|),
   lgbm (kazanç önemi). Her yöntem H_RANK ufuklarının her birinde ayrı sıralar;
   nihai sıra, sıraların ortalamasıdır (tek bir ufka yanlılığı önler).
"""
from __future__ import annotations

import warnings

import numpy as np
import pandas as pd
from lightgbm import LGBMRegressor
from sklearn.feature_selection import mutual_info_regression
from sklearn.linear_model import LassoCV
from sklearn.model_selection import TimeSeriesSplit

from cloudmon import config as C


def _spearman_abs(X: pd.DataFrame, y: pd.Series) -> pd.Series:
    return X.rank().corrwith(y.rank()).abs().fillna(0)


def prefilter(X: pd.DataFrame, ys: dict[int, pd.Series]) -> tuple[list[str], dict]:
    """Ön eleme. ys: ufuk -> hedef (X ile aynı indeksin alt kümesi)."""
    info = {"baslangic": X.shape[1]}
    keep = X.columns[X.isna().mean() <= C.NAN_MAX_FRAC]
    info["eksik_elenen"] = X.shape[1] - len(keep)
    Xk = X[keep]
    keep = Xk.columns[Xk.nunique(dropna=True) > 1]
    info["sabit_elenen"] = Xk.shape[1] - len(keep)
    Xk = Xk[keep]
    # İlgililik: H_RANK ufuklarında |Spearman| ortalaması
    rel = pd.concat([_spearman_abs(Xk.loc[y.index], y) for y in ys.values()], axis=1).mean(axis=1)
    order = rel.sort_values(ascending=False).index
    corr = Xk[order].corr().abs().to_numpy()
    np.fill_diagonal(corr, 0)
    corr = np.nan_to_num(corr)
    kept_idx: list[int] = []
    for i in range(len(order)):
        if not kept_idx or corr[i, kept_idx].max() <= C.CORR_PRUNE:
            kept_idx.append(i)
    kept = [order[i] for i in kept_idx]
    info["korelasyon_elenen"] = len(order) - len(kept)
    info["kalan"] = len(kept)
    return kept, info


def _rank_one(method: str, X: pd.DataFrame, y: pd.Series) -> pd.Series:
    """Bir ufuk için önem skoru (büyük = önemli)."""
    Xf = X.fillna(X.median())
    if method == "pearson":
        return Xf.corrwith(y).abs().fillna(0)
    if method == "mi":
        return pd.Series(mutual_info_regression(Xf.to_numpy(), y.to_numpy(),
                                                random_state=C.SEED), index=X.columns)
    if method == "lasso":
        Z = (Xf - Xf.mean()) / Xf.std().replace(0, 1)
        yz = (y - y.mean()) / (y.std() or 1)
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            m = LassoCV(cv=TimeSeriesSplit(3), n_alphas=30, max_iter=5000,
                        random_state=C.SEED).fit(Z.to_numpy(), yz.to_numpy())
        s = pd.Series(np.abs(m.coef_), index=X.columns)
        # Sıfır katsayılı özellikler aralarında |r| ile sıralanır (bağları kırmak için)
        return s + 1e-9 * Xf.corrwith(y).abs().fillna(0)
    if method == "lgbm":
        m = LGBMRegressor(n_estimators=300, learning_rate=0.05, num_leaves=15,
                          min_child_samples=10, subsample=0.8, subsample_freq=1,
                          colsample_bytree=0.8, importance_type="gain",
                          random_state=C.SEED, n_jobs=1, verbose=-1)
        m.fit(Xf, y)
        return pd.Series(m.feature_importances_, index=X.columns)
    raise ValueError(method)


def rank_features(method: str, X: pd.DataFrame, ys: dict[int, pd.Series]) -> list[str]:
    ranks = []
    for y in ys.values():
        s = _rank_one(method, X.loc[y.index], y)
        ranks.append(s.rank(ascending=False, method="average"))
    avg = pd.concat(ranks, axis=1).mean(axis=1)
    return list(avg.sort_values(kind="mergesort").index)
