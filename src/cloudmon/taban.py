"""Aşama 2 — Özellik kullanmayan taban çizgilerinin doğrulama dönemi ölçümü.

Taban çizgileri yalnız hedef serinin (günlük en yüksek kullanılan miktar U)
kendi geçmişini kullanır; özellik seçimi uygulanamaz (k = uygulanamaz).
- naif           : Û(d+h) = U(d)
- mevsimsel naif : Û(d+h) = U(d+h − 7·⌈h/7⌉)  (aynı haftanın günündeki son gözlem)
- dogrusal_trend : son W günde en küçük kareler doğrusu, d+h'ye uzatılır
- theil_sen      : son W günde Theil–Sen doğrusu (aykırılara dayanıklı)
- ets            : toplamsal sönümlü trend + 7 günlük toplamsal mevsimsellik
- sarima         : SARIMA(1,1,1)(1,0,1)7, sürüklenme terimli
W ∈ TREND_WINDOWS eğitim içi katmanlarda seçilir (Aşama 2 protokolüyle aynı).
ETS ve SARIMA biçimleri önceden sabittir (ayar yapılmaz); her başlangıçta yalnız
o güne kadarki veriyle yeniden kestirilir.
"""
from __future__ import annotations

import json
import math
import warnings

import numpy as np
import pandas as pd
from joblib import Parallel, delayed
from scipy.stats import theilslopes

from cloudmon import config as C
from cloudmon.asama2 import DAY, data, folds, mase_scale, origins

TREND_WINDOWS = [30, 60, 90]
# Geçerli tahmin aralığı: 0 ≤ Û ≤ PLAUSIBLE_MAX × (o güne kadarki en yüksek U); dışı başarısız kestirim
PLAUSIBLE_MAX = 2.0
METHODS = ["naif", "mevsimsel_naif", "dogrusal_trend", "theil_sen", "ets", "sarima"]


def forecast(method: str, U: pd.Series, d: pd.Timestamp, hs: list[int], W: int | None = None) -> dict:
    """d gününe kadarki U ile hs ufuklarında Û(d+h)."""
    hist = U.loc[:d]
    if method == "naif":
        return {h: float(hist.iloc[-1]) for h in hs}
    if method == "mevsimsel_naif":
        return {h: float(U.loc[d + (h - 7 * math.ceil(h / 7)) * DAY]) for h in hs}
    if method in ("dogrusal_trend", "theil_sen"):
        y = hist.iloc[-W:].to_numpy()
        x = np.arange(len(y), dtype=float)
        if method == "dogrusal_trend":
            b, a = np.polyfit(x, y, 1)
        else:
            b, a, _, _ = theilslopes(y, x)
        return {h: float(a + b * (len(y) - 1 + h)) for h in hs}
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        y = hist.to_numpy(dtype=float)
        if method == "ets":
            from statsmodels.tsa.holtwinters import ExponentialSmoothing
            fc = ExponentialSmoothing(y, trend="add", damped_trend=True, seasonal="add",
                                      seasonal_periods=7).fit().forecast(max(hs))
        elif method == "sarima":
            from statsmodels.tsa.statespace.sarimax import SARIMAX
            fc = SARIMAX(y, order=(1, 1, 1), seasonal_order=(1, 0, 1, 7), trend="t").fit(
                disp=False).forecast(max(hs))
        else:
            raise ValueError(method)
    return {h: float(fc[h - 1]) for h in hs}


def evaluate(method: str, r: str, fold: dict, W: int | None = None) -> dict:
    U = data()[2][r]
    preds: dict[int, dict] = {h: {} for h in C.H_SELECT}
    starts = origins(fold["deg_bas"], fold["deg_son_hedef"], min(C.H_SELECT))
    starts = starts[starts <= fold["deg_son"]]
    failed = 0
    for d in starts:
        hs = [h for h in C.H_SELECT if d + h * DAY <= fold["deg_son_hedef"]]
        try:
            fc = forecast(method, U, d, hs, W)
            # fiziksel olarak olanaksız tahmin = ıraksamış kestirim (ör. SARIMA −1e17)
            ust = PLAUSIBLE_MAX * float(U.loc[:d].max())
            if not all(np.isfinite(v) and 0 <= v <= ust for v in fc.values()):
                raise ValueError("sonlu olmayan ya da olanaksız tahmin")
        except Exception:  # kestirim başarısızsa o başlangıçta naif tahmine düşülür
            failed += 1
            fc = forecast("naif", U, d, hs)
        for h, v in fc.items():
            preds[h][d] = v
    mase = {}
    for h in C.H_SELECT:
        p = pd.Series(preds[h])
        err = (p - U.loc[p.index + h * DAY].to_numpy()).abs()
        mase[h] = float(err.mean() / mase_scale(r, h))
    return {"mase": mase, "skor": float(np.mean(list(mase.values()))), "basarisiz_kestirim": failed,
            "tahminler": {h: {k.strftime("%Y-%m-%d"): round(v, 4) for k, v in preds[h].items()}
                          for h in C.H_SELECT}}


def task(method: str, r: str) -> dict:
    F = folds()
    res = {"kaynak": r, "yontem": method, "k": "uygulanamaz"}
    W = None
    if method in ("dogrusal_trend", "theil_sen"):
        cv = {w: float(np.mean([evaluate(method, r, f, w)["skor"] for f in F[:-1]]))
              for w in TREND_WINDOWS}
        W = min(cv, key=cv.get)
        res["pencere_cv"] = cv
    res["pencere"] = W
    v = evaluate(method, r, F[-1], W)
    res.update({"dogrulama_mase": v["mase"], "dogrulama_skor": v["skor"],
                "basarisiz_kestirim": v["basarisiz_kestirim"],
                "dogrulama_tahminleri": v["tahminler"]})
    return res


PARTS = C.STAGE2_DIR / "taban"


def task_cached(method: str, r: str) -> dict:
    """Her iş ayrı dosyaya yazılır; koşu kesilirse bitenler yeniden hesaplanmaz."""
    f = PARTS / f"{method}__{r}.json"
    if f.exists():
        return json.loads(f.read_text(encoding="utf-8"))
    res = task(method, r)
    f.write_text(json.dumps(res, ensure_ascii=False), encoding="utf-8")
    return res


def main(n_jobs: int = 2) -> None:
    PARTS.mkdir(parents=True, exist_ok=True)
    out = Parallel(n_jobs=n_jobs)(delayed(task_cached)(m, r) for m in METHODS for r in C.RESOURCES)
    (C.STAGE2_DIR / "taban.json").write_text(json.dumps(out, ensure_ascii=False), encoding="utf-8")
    for o in out:
        print(f"{o['kaynak']:7s} {o['yontem']:15s} skor={o['dogrulama_skor']:.3f} W={o['pencere']} "
              f"başarısız={o['basarisiz_kestirim']}")


if __name__ == "__main__":
    main()
