"""Aşama 1b — Aday özellik havuzlarının üretimi.

İki matris üretilir:
- GÜNLÜK (Bileşen 1: kapasite / eşiğe kalan gün): satır = gün d; bilgi d gününün
  sonunda (23:59) mevcuttur.
- SAATLİK (Bileşen 2: arıza öngörüsü): satır = saat t (t:00–t:59); bilgi saatin
  sonunda mevcuttur.

İLERİYE BAKAN ÖZELLİK YOKTUR: her dönüşüm yalnız o satırın ve öncesinin verisini
kullanır (gecikme, geriye dönük kayan pencere, geçmiş pencereye göre z-skor).
`tests/test_features.py` bunu, veriyi kesip yeniden hesaplayarak sınar.

Özellik adları: <grup>_<temel seri>__<dönüşüm>
  grup: m = metrik, c = kapasite, t = takvim, l = log
Her özelliğin Türkçe açıklaması results/tables/ozellik_sozlugu_{gunluk,saatlik}.csv
dosyasındadır (tezde özelliklerin anlatımı bu sözlükten yapılır).
"""
from __future__ import annotations

import json
import math

import holidays
import numpy as np
import pandas as pd

from cloudmon import config as C

BASE_METRICS = [
    "vcpu_used", "memory_used_gb", "disk_used_tb",
    "vcpu_usage_percent", "memory_usage_percent", "disk_usage_percent",
    "api_requests_per_hour", "api_latency_ms", "error_rate_percent",
    "network_in_mbps", "network_out_mbps", "vm_count",
]
TR_TRANSFORM = {
    "deger": "o anki değer", "fark1": "bir önceki adıma göre değişim",
    "oran": "toplam log satırı içindeki payı",
}


# ----------------------------------------------------------- dönüşümler
def _minp(w: int) -> int:
    return max(2, math.ceil(w * C.ROLL_MIN_FRAC))


def rolling_slope(x: pd.Series, w: int) -> pd.Series:
    """Geriye dönük w adımlık pencerede en küçük kareler eğimi (birim/adım)."""
    t = pd.Series(np.arange(len(x), dtype=float), index=x.index)
    t = t.where(x.notna())
    r = dict(window=w, min_periods=_minp(w))
    mt, mx = t.rolling(**r).mean(), x.rolling(**r).mean()
    mtx, mtt = (t * x).rolling(**r).mean(), (t * t).rolling(**r).mean()
    var = mtt - mt * mt
    return ((mtx - mt * mx) / var).where(var > 0)


def robust_z(x: pd.Series, w: int, count: bool) -> pd.Series:
    """x'in, BUGÜNÜ/BU SAATİ İÇERMEYEN son w adımın medyanına göre robust z-skoru.
    Ölçek = IQR/1,349 (normal dağılımda std'ye eşit). Sayım serilerinde ölçeğe +1
    eklenir (sıfır yoğun serilerde patlamayı önler); metriklerde ölçek en az
    |medyan|'ın %1'idir."""
    prev = x.shift(1)
    r = dict(window=w, min_periods=_minp(w))
    med = prev.rolling(**r).median()
    iqr = prev.rolling(**r).quantile(.75) - prev.rolling(**r).quantile(.25)
    scale = iqr / 1.349
    scale = scale + 1.0 if count else np.maximum(scale, 0.01 * med.abs()).replace(0, 1e-9)
    return (x - med) / scale


def transforms(x: pd.Series, spec: list[tuple]) -> dict[str, pd.Series]:
    out = {}
    for kind, w in spec:
        if kind == "deger":
            out["deger"] = x
        elif kind == "gecikme":
            out[f"gecikme{w}"] = x.shift(w)
        elif kind == "ort":
            out[f"ort{w}"] = x.rolling(w, min_periods=_minp(w)).mean()
        elif kind == "std":
            out[f"std{w}"] = x.rolling(w, min_periods=_minp(w)).std()
        elif kind == "egim":
            out[f"egim{w}"] = rolling_slope(x, w)
        elif kind == "fark1":
            out["fark1"] = x.diff()
        elif kind == "rz":
            out[f"rz{w}"] = robust_z(x, w, count=True)
        elif kind == "rzm":
            out[f"rz{w}"] = robust_z(x, w, count=False)
        else:
            raise ValueError(kind)
    return out


def describe(transform: str, step: str) -> str:
    if transform in TR_TRANSFORM:
        return TR_TRANSFORM[transform]
    for pre, txt in [("gecikme", "{} {} önceki değer"), ("ort", "son {} {} ortalaması"),
                     ("std", "son {} {} standart sapması"), ("egim", "son {} {} doğrusal eğimi"),
                     ("rz", "önceki {} {} medyanına göre robust z-skoru")]:
        if transform.startswith(pre) and transform[len(pre):].isdigit():
            return txt.format(transform[len(pre):], step)
    raise ValueError(transform)


# ----------------------------------------------------------- log sayımları
def log_counts(logs: pd.DataFrame, freq: str, index: pd.DatetimeIndex,
               rare_ids: set[int]) -> dict[str, pd.Series]:
    """Zaman adımı başına log sayım serileri (şablon, nadir, servis, seviye, host grubu, toplam)."""
    t = logs["timestamp"].dt.floor(freq)

    def cnt(by: pd.Series | None = None) -> pd.DataFrame:
        if by is None:
            return t.value_counts().reindex(index, fill_value=0).astype(float).to_frame("toplam")
        return (pd.crosstab(t, by).reindex(index, fill_value=0).astype(float))

    series: dict[str, pd.Series] = {}
    tpl = cnt(logs["template_id"])
    for tid, s in tpl.items():
        series[f"sablon{'_yeni' if tid == -1 else int(tid)}"] = s
    series["sablon_nadir"] = tpl[[c for c in tpl.columns if c in rare_ids]].sum(axis=1)
    for name, col in [("servis", "service_group"), ("seviye", "level"), ("host", "host_group")]:
        for k, s in cnt(logs[col]).items():
            series[f"{name}_{str(k).lower().replace('-', '_')}"] = s
    series["toplam"] = cnt()["toplam"]
    return series


# ----------------------------------------------------------- matrisler
def build(metrics: pd.DataFrame, logs: pd.DataFrame, templates: pd.DataFrame,
          level: str) -> tuple[pd.DataFrame, pd.DataFrame]:
    """level = 'gunluk' ya da 'saatlik'. (özellik matrisi, özellik sözlüğü) döndürür."""
    daily = level == "gunluk"
    step = "gün" if daily else "saat"
    mi = metrics.set_index("timestamp").sort_index()
    rare_ids = set(templates.loc[templates["nadir"], "template_id"].astype(int))
    all_ids = set(templates["template_id"].astype(int))
    logs = logs.copy()
    # Şablon tablosunda olmayan kimlik olamaz; tutarlılık denetimi
    if not set(logs["template_id"].unique()) <= all_ids:
        raise ValueError("log_sablonlar.csv ile logs_parsed uyumsuz")

    cols: dict[str, pd.Series] = {}
    rows: list[dict] = []

    def add(group: str, base: str, tr: str, s: pd.Series, desc_base: str):
        name = f"{group}_{base}__{tr}"
        cols[name] = s
        rows.append({"ozellik": name, "grup": {"m": "metrik", "c": "kapasite", "t": "takvim",
                                                "l": "log"}[group],
                     "temel_seri": base, "donusum": tr,
                     "aciklama": f"{desc_base}: {describe(tr, step)}" if tr else desc_base})

    # --- metrik
    if daily:
        idx = mi.resample("D").size().index
        spec = ([("deger", 0)] + [("gecikme", w) for w in C.DAILY_LAGS]
                + [("ort", w) for w in C.DAILY_ROLL] + [("std", w) for w in C.DAILY_ROLL]
                + [("egim", w) for w in C.DAILY_SLOPE])
        for col in BASE_METRICS:
            for agg, aggtr in [("max", "günlük en yüksek"), ("mean", "günlük ortalama")]:
                base = mi[col].resample("D").agg(agg)
                for tr, s in transforms(base, spec).items():
                    add("m", f"{col}_{agg}", tr, s, f"{col} ({aggtr})")
    else:
        idx = mi.index
        spec = ([("deger", 0)] + [("gecikme", w) for w in C.HOURLY_LAGS]
                + [("ort", w) for w in C.HOURLY_ROLL] + [("std", w) for w in C.HOURLY_ROLL]
                + [("egim", w) for w in C.HOURLY_SLOPE] + [("fark1", 0)]
                + [("rzm", C.HOURLY_ROBUST_WIN)])
        for col in BASE_METRICS:
            for tr, s in transforms(mi[col], spec).items():
                add("m", col, tr, s, col)

    # --- kapasite (kurulu kapasite dışsal ve bilinen bilgidir)
    for r, (u, t, p) in C.RESOURCES.items():
        if daily:
            cap = mi[t].resample("D").last()
            used = mi[u].resample("D").max()
        else:
            cap, used = mi[t], mi[u]
        cols[f"c_{r}__kapasite"] = cap
        rows.append({"ozellik": f"c_{r}__kapasite", "grup": "kapasite", "temel_seri": r,
                     "donusum": "kapasite", "aciklama": f"{r} kurulu kapasitesi ({step} sonu)"})
        pay = cap * C.THRESHOLDS[r] / 100 - used
        cols[f"c_{r}__esige_pay"] = pay
        rows.append({"ozellik": f"c_{r}__esige_pay", "grup": "kapasite", "temel_seri": r,
                     "donusum": "esige_pay",
                     "aciklama": f"kapasite × eşik (%{C.THRESHOLDS[r]:g}) − kullanılan "
                                 f"({'günlük en yüksek' if daily else 'saatlik'}); eşiğe kalan mutlak pay"})

    # --- takvim
    tr_h = holidays.Turkey(years=sorted(set(idx.year)))
    cal = {
        "haftanin_gunu": (pd.Series(idx.dayofweek, index=idx).astype(float), "haftanın günü (0 = pazartesi)"),
        "hafta_sonu": (pd.Series((idx.dayofweek >= 5).astype(float), index=idx), "hafta sonu mu (1/0)"),
        "resmi_tatil": (pd.Series([float(d in tr_h) for d in idx.date], index=idx), "Türkiye resmî tatili mi (1/0)"),
    }
    if daily:
        cal["ay"] = (pd.Series(idx.month, index=idx).astype(float), "ay (1–12)")
        cal["ayin_gunu"] = (pd.Series(idx.day, index=idx).astype(float), "ayın günü")
    else:
        cal["saat"] = (pd.Series(idx.hour, index=idx).astype(float), "günün saati (0–23)")
    for k, (s, d) in cal.items():
        cols[f"t_{k}"] = s
        rows.append({"ozellik": f"t_{k}", "grup": "takvim", "temel_seri": k, "donusum": "",
                     "aciklama": d})

    # --- log
    freq = "D" if daily else "h"
    series = log_counts(logs, freq, idx, rare_ids)
    total = series["toplam"]
    if daily:
        tpl_spec = [("deger", 0), ("ort", C.DAILY_LOG_ROLL), ("rz", C.DAILY_ROBUST_WIN)]
        agg_spec = [("deger", 0), ("fark1", 0), ("ort", C.DAILY_LOG_ROLL),
                    ("std", C.DAILY_LOG_ROLL), ("rz", C.DAILY_ROBUST_WIN)]
    else:
        w1, w2 = C.HOURLY_ROLL
        tpl_spec = [("deger", 0), ("ort", w2), ("rz", C.HOURLY_ROBUST_WIN)]
        agg_spec = [("deger", 0), ("fark1", 0), ("ort", w1), ("ort", w2), ("std", w2),
                    ("rz", C.HOURLY_ROBUST_WIN)]
    tpl_text = templates.set_index("template_id")["sablon"].to_dict()
    for name, s in series.items():
        is_tpl = name.startswith("sablon") and name != "sablon_nadir"
        if is_tpl:
            tid = -1 if name == "sablon_yeni" else int(name[len("sablon"):])
            desc = f"şablon {tid} sayısı «{str(tpl_text.get(tid, ''))[:80]}»"
        elif name == "sablon_nadir":
            desc = f"nadir şablonların (eğitimde < {C.LOG_TEMPLATE_MIN_DAYS} gün görülen) toplam sayısı"
        elif name == "toplam":
            desc = "toplam WARNING/ERROR/CRITICAL log satırı"
        else:
            desc = f"{name.replace('_', ' ')} log satırı sayısı"
        for tr, v in transforms(s, tpl_spec if is_tpl else agg_spec).items():
            add("l", name, tr, v, desc)
        if not is_tpl and name != "toplam":
            add("l", name, "oran", s / total.replace(0, np.nan), desc)

    X = pd.DataFrame(cols, index=idx).astype("float32")
    X.index.name = "zaman"
    return X, pd.DataFrame(rows)


def summarize(X: pd.DataFrame, D: pd.DataFrame) -> dict:
    train = X.loc[C.TRAIN_START:C.TRAIN_END]
    nan_rows = X.isna().any(axis=1)
    const_train = train.nunique(dropna=True) <= 1
    return {
        "satir": len(X), "ozellik": X.shape[1],
        "grup": D["grup"].value_counts().to_dict(),
        "log_alt_grup": D[D.grup == "log"]["temel_seri"].str.extract(r"^(sablon|servis|seviye|host|toplam)")[0]
                         .value_counts().to_dict(),
        "eksik_iceren_ilk_satir_sayisi": int(nan_rows.cummin().sum()) if nan_rows.iloc[0] else 0,
        "tamamen_dolu_ilk_zaman": str(X.index[~nan_rows][0]) if (~nan_rows).any() else None,
        "egitimde_sabit_ozellik": int(const_train.sum()),
        "egitimde_sabit_gruplar": D.set_index("ozellik").loc[const_train[const_train].index, "grup"]
                                   .value_counts().to_dict(),
        "sonsuz_deger": int(np.isinf(X.to_numpy()).sum()),
    }


def main() -> None:
    from cloudmon.audit import load_metrics
    metrics = load_metrics()
    logs = pd.read_parquet(C.LOGS_PARSED)
    templates = pd.read_csv(C.TABLES / "log_sablonlar.csv")
    C.DATA_PROCESSED.mkdir(parents=True, exist_ok=True)
    out = {}
    for level, path in [("gunluk", C.FEATURES_DAILY), ("saatlik", C.FEATURES_HOURLY)]:
        X, D = build(metrics, logs, templates, level)
        X.to_parquet(path)
        D.to_csv(C.TABLES / f"ozellik_sozlugu_{level}.csv", index=False)
        out[level] = summarize(X, D)
        print(f"{level}: {X.shape[0]} satır × {X.shape[1]} özellik {out[level]['grup']}")
    (C.RESULTS / "ozellik_ozet.json").write_text(json.dumps(out, ensure_ascii=False, indent=2),
                                                 encoding="utf-8")


if __name__ == "__main__":
    main()
