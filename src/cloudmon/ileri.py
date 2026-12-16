"""Aşama 3 — operasyonel ileri tahmin: verinin son gününden eşiğe kalan süre.

Bileşen 1'in operatöre (ve Aşama 5'teki öneri katmanına) giden çıktısıdır. Geriye dönük
testteki tahminle AYNI yöntemi kullanır; yalnız başlangıç günü verinin son günüdür:
  - Nihai model (Ridge, seçilen havuz) ile 1–90 gün kullanım yolu → tahmini TTT.
  - Konformal aralık: geriye dönük testin, son güne kadar hedefi gerçekleşmiş hataları.
  - Güvenilirlik: aynı yöntemin geriye dönük testteki MAE, geç tahmin oranı ve %80 kapsaması.
  - 90 gün ötesi: yalnız en iyi trendin (Aşama 2'de seçilen pencere) doğrusal uzatması;
    model doğrulanmış ufkun dışında olduğu için "doğrulanmamış uzatma" olarak etiketlenir
    ve kurulu kapasitenin artırılmayacağını varsayar.
  - Ek (2026-12-04, kullanıcı isteği): geriye dönük testteki BÜTÜN yöntemlerin son gün
    tahmini ("tum_yontemler"): Ridge iki havuz, ek aileler (seçilen havuz; ağaçlar son günde
    yeniden eğitilir), naif, doğrusal trend, Theil–Sen, ETS. Aralık her yöntem için kendi
    geriye dönük hatalarıyla aynı konformal kural; trendlerde ayrıca blok bootstrap.
    Ana sonuç yine Ridge'dir; diğerleri karşılaştırma içindir.
Kullanım: python -m cloudmon.ileri   (önce: asama3 tahmin, ttt)
"""
from __future__ import annotations

import json

import numpy as np
import pandas as pd
from scipy.stats import theilslopes

from cloudmon import config as C
from cloudmon.asama2 import DAY, data
from cloudmon.asama2 import LINEAR
from cloudmon.asama3 import (HS, best_config, chosen_pool, final_path, level, linear_forecast, trend_bootstrap,
                             trend_windows, tree_fit, tree_forecast)
from cloudmon.taban import forecast as taban_forecast
from cloudmon.ttt import NC, best_trend, errors, first_cross, load


def conformal_now(df: pd.DataFrame, r: str, d: pd.Timestamp, path: np.ndarray) -> dict:
    E = errors(df, r)
    out = {}
    for lv in C.CONF_LEVELS:
        a = 1 - lv
        lo, hi = np.full(len(HS), np.nan), np.full(len(HS), np.nan)
        for j, h in enumerate(HS):
            cal = E[df.index + h * DAY <= d, j]
            cal = cal[np.isfinite(cal)]
            n = len(cal)
            if n < C.CONF_MIN_CAL:
                continue
            hi[j] = path[j] + np.quantile(cal, min(1.0, np.ceil((n + 1) * (1 - a / 2)) / n), method="higher")
            lo[j] = path[j] + np.quantile(cal, max(0.0, np.floor((n + 1) * (a / 2)) / n), method="lower")
        L = np.array([level(r, d)])
        out[f"{int(lv * 100)}"] = {"alt": float(first_cross(hi[None], L)[0]),
                                   "ust": float(first_cross(lo[None], L)[0])}
    return out


def trend_extrapolation(r: str, d: pd.Timestamp) -> dict:
    m = best_trend(r)
    W = trend_windows()[(m, r)]
    y = data()[2][r].loc[:d].iloc[-W:].to_numpy(dtype=float)
    x = np.arange(W, dtype=float)
    b, a = (np.polyfit(x, y, 1) if m == "dogrusal_trend" else theilslopes(y, x)[:2])
    now = a + b * (W - 1)
    L = level(r, d)
    gun = float(np.ceil((L - now) / b)) if b > 0 and L > now else (0.0 if L <= now else np.inf)
    return {"yontem": m, "pencere": W, "egim_gunluk": float(b), "trend_bugun": float(now),
            "gun": gun, "tarih": (d + gun * DAY).strftime("%Y-%m-%d") if np.isfinite(gun) else None,
            "not": "doğrulanmamış uzatma; kurulu kapasite artırılmazsa"}


def all_methods(r: str, d: pd.Timestamp, S: dict) -> dict:
    """Geriye dönük testteki her yöntemin d gününden tahmini (aynı ayar ve aynı aralık kuralı)."""
    U = data()[2][r]
    L = np.array([level(r, d)])
    pool = chosen_pool(r)
    specs = [(f"{C.FINAL_FAMILY}_{p}", "model", f"{C.FINAL_FAMILY}__{p}", best_config(r, p, C.FINAL_FAMILY))
             for p in C.POOLS]
    specs += [(f"{f}_{pool}", "model", f"{f}__{pool}", best_config(r, pool, f)) for f in C.EXTRA_FAMILIES]
    specs += [(m, "taban", m, None) for m in C.BASELINES_S3]
    out = {}
    for name, kind, fname, cfg in specs:
        if kind == "model":
            if cfg["aile"] in LINEAR:
                path = linear_forecast(cfg, r, d)[0]
            else:
                m, feats = tree_fit(cfg, r, d)
                path = tree_forecast(m, feats, r, d)
        else:
            W = trend_windows().get((fname, r))
            fc = taban_forecast(fname, U, d, HS, W)
            path = np.array([fc[h] for h in HS], dtype=float)
        ttt = float(first_cross(path[None], L)[0])
        df, _ = load(kind, fname, r)
        ev = S["kaynaklar"][r]["yontemler"].get(name, {})
        o = {"tahmini_ttt_gun": None if ttt >= NC else ttt,
             "tahmini_tarih": None if ttt >= NC else (d + ttt * DAY).strftime("%Y-%m-%d"),
             "aralik": conformal_now(df, r, d, path) if kind == "model" or fname != "naif" else None,
             "kullanim_yolu": {f"h{h}": round(float(path[h - 1]), 2) for h in (7, 30, 60, 90)},
             "gecmis_basari": {"mae_gun": ev.get("ttt", {}).get("mae_gun"),
                               "gec_orani": ev.get("ttt", {}).get("gec_orani"),
                               "yanlis_alarm_orani": ev.get("ttt", {}).get("yanlis_alarm_orani"),
                               "kapsama80": (ev.get("aralik") or {}).get("konformal_80", {}).get("kapsama")}}
        if fname in ("dogrusal_trend", "theil_sen"):
            o["bootstrap"] = trend_bootstrap(fname, U, d, trend_windows()[(fname, r)], float(L[0]))
        if cfg:
            o["yapilandirma"] = cfg["kimlik"]
        out[name] = o
    return out


def main() -> None:
    S = json.loads((C.STAGE3_DIR / "ttt_sonuclar.json").read_text(encoding="utf-8"))
    out = {}
    for r in C.RESOURCES:
        U = data()[2][r]
        d = U.index.max()
        pool = chosen_pool(r)
        cfg = best_config(r, pool, C.FINAL_FAMILY)
        path, feats = final_path(cfg, r, d)
        L = level(r, d)
        ttt = float(first_cross(path[None], np.array([L]))[0])
        name = f"{C.FINAL_FAMILY}_{pool}"
        df, _ = load("model", f"{C.FINAL_FAMILY}__{pool}", r)
        ev = S["kaynaklar"][r]["yontemler"][name]
        from cloudmon.asama3 import capacity
        out[r] = {
            "baslangic": d.strftime("%Y-%m-%d"), "kullanim": float(U.loc[d]),
            "kapasite": float(capacity()[r].loc[d]), "esik_yuzde": C.THRESHOLDS[r], "esik_duzeyi": L,
            "doluluk_yuzde": float(100 * U.loc[d] / capacity()[r].loc[d]),
            "model": name, "tahmini_ttt_gun": None if ttt >= NC else ttt,
            "tahmini_tarih": None if ttt >= NC else (d + ttt * DAY).strftime("%Y-%m-%d"),
            "aralik": conformal_now(df, r, d, path),
            "kullanim_yolu": {f"h{h}": round(float(path[h - 1]), 2) for h in (7, 30, 60, 90)},
            "gecmis_basari": {"mae_gun": ev["ttt"]["mae_gun"], "gec_orani": ev["ttt"]["gec_orani"],
                              "kapsama80": ev["aralik"].get("konformal_80", {}).get("kapsama")},
            "trend_uzatmasi": trend_extrapolation(r, d),
            "secilen_ozellik_sayisi": len(feats),
            "tum_yontemler": all_methods(r, d, S),
        }
    (C.STAGE3_DIR / "ileri_tahmin.json").write_text(json.dumps(out, ensure_ascii=False, indent=1),
                                                    encoding="utf-8")
    for r, o in out.items():
        a = o["aralik"]
        print(f"{r:7s} %{o['doluluk_yuzde']:.1f} dolu (eşik %{o['esik_yuzde']:.0f}) | {C.FINAL_FAMILY} TTT: "
              f"{o['tahmini_ttt_gun'] or '>90'} gün ({o['tahmini_tarih']}) %80 [{a['80']['alt']:.0f}, "
              f"{a['80']['ust']:.0f}] %95 [{a['95']['alt']:.0f}, {a['95']['ust']:.0f}] | geçmiş MAE "
              f"{o['gecmis_basari']['mae_gun']:.0f} gün, geç %{100 * o['gecmis_basari']['gec_orani']:.0f} | "
              f"trend ({o['trend_uzatmasi']['yontem']}, W={o['trend_uzatmasi']['pencere']}): "
              f"{o['trend_uzatmasi']['gun']:.0f} gün ({o['trend_uzatmasi']['tarih']})")
        for name, t in o["tum_yontemler"].items():
            a = t["aralik"]["80"] if t["aralik"] else None
            print(f"    {name:22s} {t['tahmini_ttt_gun'] or '>90'!s:>4} gün ({t['tahmini_tarih']})"
                  + (f" %80 [{a['alt']:.0f}, {a['ust']:.0f}]" if a else ""))


if __name__ == "__main__":
    main()
