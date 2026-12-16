"""Aşama 0 — Veri denetimi (yönergeler §4).

Ham veriyi (sentetik-veri/) DEĞİŞTİRMEDEN okur; tanımlayıcı tabloları
results/tables/denetim_*.csv, şekilleri results/figures/denetim_*.png,
özet sayıları results/denetim_ozet.json ve okunabilir raporu
results/denetim_raporu.md olarak yazar.

Çalıştırma:  python -m cloudmon.audit   (ya da: make audit)
"""
from __future__ import annotations

import json
import re

import numpy as np
import pandas as pd

from cloudmon import config as C
from cloudmon.sekil import duzenle  # noqa: E402

# Sütun -> (birim, açıklama). Birimler sütun adlarından ve değer aralıklarından
# çıkarılmıştır; dosyada ayrıca birim satırı yoktur.
METRIC_UNITS = {
    "vcpu_used": ("vCPU", "kullanılan (ayrılmış) sanal işlemci"),
    "vcpu_total": ("vCPU", "kurulu sanal işlemci kapasitesi"),
    "vcpu_usage_percent": ("%", "vcpu_used / vcpu_total"),
    "memory_used_gb": ("GB", "kullanılan bellek"),
    "memory_total_gb": ("GB", "kurulu bellek kapasitesi"),
    "memory_usage_percent": ("%", "memory_used_gb / memory_total_gb"),
    "disk_used_tb": ("TB", "kullanılan Ceph alanı"),
    "disk_total_tb": ("TB", "kullanılabilir Ceph kapasitesi"),
    "disk_usage_percent": ("%", "disk_used_tb / disk_total_tb"),
    "api_requests_per_hour": ("istek/saat", "API istek sayısı"),
    "api_latency_ms": ("ms", "ortalama API gecikmesi"),
    "error_rate_percent": ("%", "hatalı API yanıtı oranı"),
    "network_in_mbps": ("Mbit/s", "gelen ağ trafiği"),
    "network_out_mbps": ("Mbit/s", "giden ağ trafiği"),
    "vm_count": ("adet", "çalışan sanal makine sayısı"),
}
TR_RESOURCE = {"vcpu": "vCPU", "memory": "Bellek", "disk": "Disk"}
PERIOD_TR = {"egitim": "Eğitim", "dogrulama": "Doğrulama", "test": "Test"}


# ----------------------------------------------------------------- yardımcılar
def fmt(x, nd=1):
    """Ondalık virgüllü sayı (tez kuralı)."""
    if isinstance(x, (int, np.integer)):
        return f"{x:,}".replace(",", ".")
    return f"{x:,.{nd}f}".replace(",", "X").replace(".", ",").replace("X", ".")


def period_of(ts: pd.Series) -> pd.Series:
    out = pd.Series(pd.NA, index=ts.index, dtype="object")
    for name, (a, b) in C.PERIODS.items():
        out[(ts >= pd.Timestamp(a)) & (ts <= pd.Timestamp(b))] = name
    return out


def runs(mask: pd.Series) -> list[tuple]:
    """Ardışık True bloklarını (başlangıç, bitiş, uzunluk) olarak döndürür."""
    m = mask.astype(int).to_numpy()
    idx = mask.index
    out, start = [], None
    for i, v in enumerate(m):
        if v and start is None:
            start = i
        if (not v or i == len(m) - 1) and start is not None:
            end = i if v else i - 1
            out.append((idx[start], idx[end], end - start + 1))
            start = None
    return out


def load_metrics() -> pd.DataFrame:
    m = pd.read_csv(C.METRICS_CSV)
    m["timestamp"] = pd.to_datetime(m["timestamp"], format="%Y-%m-%d %H:%M:%S")
    return m


def load_events() -> pd.DataFrame:
    e = pd.read_csv(C.EVENTS_CSV)
    for c in ["precursor_start", "start", "end"]:
        e[c] = pd.to_datetime(e[c])
    return e


def load_logs() -> pd.DataFrame:
    lg = pd.read_csv(C.RAW_LOGS_CSV)
    lg["timestamp"] = pd.to_datetime(lg["timestamp"], format="%Y-%m-%d %H:%M:%S.%f")
    return lg


# ------------------------------------------------------------ 1. metrics.csv
def audit_metrics(m: pd.DataFrame) -> tuple[dict, dict]:
    S, T = {}, {}
    ts = m["timestamp"]
    full = pd.date_range(C.DATA_START, C.DATA_END, freq="h")
    S["satir"] = len(m)
    S["beklenen_saat"] = len(full)
    S["eksik_saat"] = int(len(full.difference(ts)))
    S["tekrar_eden_zaman"] = int(ts.duplicated().sum())
    S["tamamen_tekrar_eden_satir"] = int(m.duplicated().sum())
    S["siralimi"] = bool(ts.is_monotonic_increasing)
    S["eksik_deger_toplam"] = int(m.isna().sum().sum())
    S["ilk"], S["son"] = str(ts.min()), str(ts.max())
    # Saat dilimi: dosyada ofset yok. Avrupa yaz saati geçişlerinde (son pazar
    # Mart/Ekim) tekrar ya da boşluk varsa yerel saat+DST kullanılmış demektir.
    dst_days = ["2025-03-30", "2025-10-26", "2026-03-29"]
    S["yaz_saati_izi"] = {
        d: int(((ts.dt.normalize() == d)).sum()) for d in dst_days
    }  # 24 = iz yok
    hourly_api = m.groupby(ts.dt.hour)["api_requests_per_hour"].mean()
    S["api_tepe_saat"] = int(hourly_api.idxmax())
    S["api_dip_saat"] = int(hourly_api.idxmin())

    # Tanımlayıcı istatistik (tüm dönem + dönem bazında)
    num = [c for c in m.columns if c != "timestamp"]
    rows = []
    per = period_of(ts)
    for pname in ["tum"] + list(C.PERIODS):
        d = m if pname == "tum" else m[per == pname]
        for c in num:
            x = d[c]
            rows.append({
                "donem": pname, "sutun": c, "birim": METRIC_UNITS[c][0],
                "n": len(x), "ort": x.mean(), "std": x.std(), "min": x.min(),
                "p01": x.quantile(.01), "p25": x.quantile(.25), "medyan": x.median(),
                "p75": x.quantile(.75), "p99": x.quantile(.99), "max": x.max(),
            })
    T["denetim_tanimlayici"] = pd.DataFrame(rows)

    # Sütun sözlüğü
    T["denetim_sutunlar"] = pd.DataFrame([
        {"sutun": c, "tur": str(m[c].dtype), "birim": u, "aciklama": a,
         "eksik": int(m[c].isna().sum()), "negatif": int((m[c] < 0).sum()),
         "benzersiz": int(m[c].nunique())}
        for c, (u, a) in METRIC_UNITS.items()
    ])

    # İç tutarlılık: yüzde = kullanılan / kapasite
    cons = {}
    for r, (u, t, p) in C.RESOURCES.items():
        diff = (m[u] / m[t] * 100 - m[p]).abs()
        cons[r] = {"maks_mutlak_fark_pp": float(diff.max()),
                   "yuzde_0_100_disinda": int(((m[p] < 0) | (m[p] > 100)).sum()),
                   "kullanilan_kapasiteyi_asan": int((m[u] > m[t]).sum())}
    S["yuzde_tutarliligi"] = cons

    # Ölçek: eşiklerin göreli olması gerektiğinin kanıtı
    sc = {}
    for c in ["api_requests_per_hour", "api_latency_ms", "error_rate_percent",
              "network_in_mbps", "network_out_mbps", "vm_count"]:
        x = m[c]
        sc[c] = {"min": float(x.min()), "medyan": float(x.median()), "max": float(x.max()),
                 "max_min_orani": float(x.max() / x.min()),
                 "max_medyan_orani": float(x.max() / x.median()),
                 "donem_medyanlari": {p: float(m.loc[per == p, c].median()) for p in C.PERIODS}}
    S["olcek"] = sc

    # Aykırı değerler (betimsel)
    out_rows = []
    for c in num:
        if c.endswith("_total"):
            continue
        x = m[c]
        med = x.median()
        mad = (x - med).abs().median() * 1.4826
        rz = ((x - med).abs() / mad) if mad > 0 else pd.Series(0, index=x.index)
        q1, q3 = x.quantile(.25), x.quantile(.75)
        iqr = q3 - q1
        iq = (x < q1 - C.AUDIT_IQR_K * iqr) | (x > q3 + C.AUDIT_IQR_K * iqr)
        out_rows.append({"sutun": c, "robust_z_asan": int((rz > C.AUDIT_ROBUST_Z).sum()),
                         "iqr_disi": int(iq.sum()),
                         "robust_z_asan_oran": float((rz > C.AUDIT_ROBUST_Z).mean())})
    T["denetim_aykiri"] = pd.DataFrame(out_rows)

    # Kapasite değişiklikleri (metriklerden)
    cap_rows = []
    for r, (u, t, p) in C.RESOURCES.items():
        ch = m[m[t].diff().fillna(0) != 0]
        for _, row in ch.iterrows():
            prev = m.loc[row.name - 1, t]
            cap_rows.append({"kaynak": r, "zaman": row["timestamp"], "onceki": prev,
                             "yeni": row[t], "degisim": row[t] - prev,
                             "donem": period_of(pd.Series([row["timestamp"]])).iloc[0]})
    T["denetim_kapasite_degisimleri"] = pd.DataFrame(cap_rows)
    return S, T


def capacity_steps(m: pd.DataFrame, e: pd.DataFrame) -> pd.DataFrame:
    """Saatlik kapasite değişimlerini basamaklara (aralarında ≤24 saat olan
    değişimler) birleştirir ve olay kayıtlarıyla eşleştirir. Kapasite 14 gün
    içinde önceki düzeyine dönüyorsa basamak 'geçici' sayılır (host arızası)."""
    rows = []
    cand = e[(e["kind"] == "change") | (e["event_type"] == "compute_host_failure")]
    mi = m.set_index("timestamp")
    for r, (u, t, p) in C.RESOURCES.items():
        ch = mi[t].diff().fillna(0)
        times = ch[ch != 0].index
        groups, cur = [], []
        for ts in times:
            if cur and ts - cur[-1] > pd.Timedelta("24h"):
                groups.append(cur); cur = []
            cur.append(ts)
        if cur:
            groups.append(cur)
        for g in groups:
            a, b = g[0], g[-1]
            before = mi[t].shift(1).loc[a]
            after = mi.loc[b, t]
            nxt = mi.loc[b + pd.Timedelta("1h"): b + pd.Timedelta("14D"), t]
            back = bool((nxt == before).any()) if after < before else False
            ev = cand[(cand["start"] <= b + pd.Timedelta("1D")) & (cand["end"] >= a - pd.Timedelta("1D"))]
            rows.append({"kaynak": r, "baslangic": a, "bitis": b, "onceki": before, "sonraki": after,
                         "net": after - before, "donem": period_of(pd.Series([a])).iloc[0],
                         "tur": ("geçici düşüş" if back else ("artış" if after > before else "kalıcı düşüş")),
                         "eslesen_olay": ", ".join(f"{i} ({k})" for i, k in zip(ev["event_id"], ev["event_type"]))})
    df = pd.DataFrame(rows)
    # Geçici düşüşten sonra gelen geri dönüş artışlarını işaretle
    for r in C.RESOURCES:
        sub = df[df.kaynak == r]
        for i in sub.index:
            if df.loc[i, "tur"] == "artış":
                prev = sub[sub.index < i]
                if len(prev) and prev.iloc[-1]["tur"] == "geçici düşüş" and \
                        df.loc[i, "sonraki"] == prev.iloc[-1]["onceki"]:
                    df.loc[i, "tur"] = "geri dönüş"
    return df


# ---------------------------------------------------------- 2. eşik analizi
def audit_thresholds(m: pd.DataFrame) -> tuple[dict, dict]:
    rows, ep_rows = [], []
    ts = m["timestamp"]
    per_h = period_of(ts)
    daily = m.set_index("timestamp").resample("D")
    for r, (u, t, p) in C.RESOURCES.items():
        thr = C.THRESHOLDS[r]
        dmean, dmax = daily[p].mean(), daily[p].max()
        per_d = period_of(pd.Series(dmean.index, index=dmean.index))
        for pname in ["tum"] + list(C.PERIODS):
            hm = slice(None) if pname == "tum" else (per_h == pname)
            dm = slice(None) if pname == "tum" else (per_d == pname)
            x = m.loc[hm, p]
            imax = x.idxmax()
            rows.append({
                "kaynak": r, "esik": thr, "donem": pname, "saat": len(x),
                "saat_asim": int((x >= thr).sum()),
                "saat_yaklasma": int(((x >= thr - C.AUDIT_APPROACH_PP) & (x < thr)).sum()),
                "gun": int(dmean[dm].size),
                "gun_ort_asim": int((dmean[dm] >= thr).sum()),
                "gun_maks_asim": int((dmax[dm] >= thr).sum()),
                "maks_yuzde": float(x.max()), "maks_zaman": m.loc[imax, "timestamp"],
                "gunluk_ort_maks": float(dmean[dm].max()),
            })
        for kind, ser in [("gunluk_maks", dmax), ("gunluk_ort", dmean)]:
            for a, b, n in runs(ser >= thr):
                ep_rows.append({"kaynak": r, "olcut": kind, "baslangic": a.date(),
                                "bitis": b.date(), "gun": n,
                                "donem": period_of(pd.Series([a])).iloc[0],
                                "tepe_yuzde": float(ser[a:b].max())})
    T = {"denetim_esik_asimlari": pd.DataFrame(rows),
         "denetim_esik_epizotlari": pd.DataFrame(ep_rows)}
    eps = T["denetim_esik_epizotlari"]
    S = {"epizot_sayisi": {
        f"{r}_{k}": int(((eps.kaynak == r) & (eps.olcut == k)).sum())
        for r in C.RESOURCES for k in ["gunluk_maks", "gunluk_ort"]}}
    return S, T


# ------------------------------------------------------------ 3. events.csv
def audit_events(e: pd.DataFrame, m: pd.DataFrame) -> tuple[dict, dict]:
    S, T = {}, {}
    e = e.copy()
    e["donem"] = period_of(e["start"])
    S["olay_sayisi"] = len(e)
    S["tur_sayisi"] = e["kind"].value_counts().to_dict()
    S["siddet"] = e["severity"].value_counts().to_dict()
    S["tekrar_eden_id"] = int(e["event_id"].duplicated().sum())
    S["bitis_baslangictan_once"] = int((e["end"] < e["start"]).sum())
    dur = (e["end"] - e["start"]).dt.total_seconds() / 60
    S["sure_tutarsiz"] = int(((dur - e["duration_min"]).abs() > 1).sum())
    S["veri_araligi_disinda"] = int(((e["start"] < pd.Timestamp(C.DATA_START)) |
                                     (e["start"] > pd.Timestamp(C.DATA_END))).sum())

    fail = e[e["kind"].isin(["incident", "degradation"])].copy()
    S["ariza_bozulma"] = len(fail)
    S["ariza_bozulma_donem"] = fail["donem"].value_counts().reindex(list(C.PERIODS), fill_value=0).to_dict()
    has_pre = fail["precursor_start"].notna()
    lead = (fail["start"] - fail["precursor_start"]).dt.total_seconds() / 60
    S["oncul_var"] = int(has_pre.sum())
    S["oncul_once_degil"] = int((lead[has_pre] <= 0).sum())
    S["oncul_sure_dk"] = {"min": float(lead.min()), "medyan": float(lead.median()),
                          "max": float(lead.max())}

    T["denetim_olay_turleri"] = (e.groupby(["kind", "event_type"])
                                 .agg(sayi=("event_id", "size"),
                                      oncul_var=("precursor_start", lambda s: int(s.notna().sum())),
                                      medyan_sure_dk=("duration_min", "median"))
                                 .reset_index())
    T["denetim_olay_donem"] = (e.pivot_table(index="kind", columns="donem", values="event_id",
                                             aggfunc="size", fill_value=0)
                               .reindex(columns=list(C.PERIODS), fill_value=0).reset_index())

    # Kapasite ile ilgili değişiklikler ve olaylarda yazan yüzdelerin metrikle kıyası
    roll7 = m.set_index("timestamp")[["memory_usage_percent", "vcpu_usage_percent",
                                      "disk_usage_percent"]].rolling("7D").max()
    cap_rows = []
    chg = e[e["kind"] == "change"]
    for _, r in chg.iterrows():
        row = {"event_id": r["event_id"], "event_type": r["event_type"],
               "baslangic": r["start"], "donem": r["donem"], "aciklama": r["description"]}
        mm = re.search(r"peak RAM allocation ([\d.]+)%", r["description"])
        md = re.search(r"cluster at ([\d.]+)%", r["description"])
        at = roll7.index.asof(r["start"])
        if mm:
            row["olaydaki_yuzde"] = float(mm.group(1))
            row["metrik_7g_maks_bellek"] = float(roll7.loc[at, "memory_usage_percent"])
            row["metrik_7g_maks_vcpu"] = float(roll7.loc[at, "vcpu_usage_percent"])
        if md:
            row["olaydaki_yuzde"] = float(md.group(1))
            row["metrik_anlik_disk"] = float(m.set_index("timestamp").loc[at, "disk_usage_percent"])
        cap_rows.append(row)
    T["denetim_degisiklikler"] = pd.DataFrame(cap_rows)

    cap = e[e["event_type"] == "capacity_exhaustion"].copy()
    mi = m.set_index("timestamp")
    for c, col in [("bellek", "memory_usage_percent"), ("vcpu", "vcpu_usage_percent")]:
        cap[f"{c}_maks"] = [float(mi.loc[a:b, col].max()) for a, b in zip(cap["start"], cap["end"])]
    T["denetim_kapasite_olaylari"] = cap[["event_id", "start", "end", "donem", "severity",
                                          "bellek_maks", "vcpu_maks"]]

    # incidents.csv çapraz kontrol
    inc = pd.read_csv(C.CHECK_INCIDENTS_CSV)
    S["incidents_csv"] = {
        "satir": len(inc),
        "events_ile_ayni_id_kumesi": set(inc["event_id"]) == set(fail["event_id"]),
    }
    # Olay çakışmaları (arıza/bozulma ile bakım aynı anda)
    maint = e[e["kind"] == "maintenance"]
    ov = 0
    for _, f in fail.iterrows():
        ov += int(((maint["start"] < f["end"]) & (maint["end"] > f["start"])).any())
    S["bakimla_cakisan_ariza"] = ov
    return S, T


# ------------------------------------------------------------- 4. ham loglar
def audit_logs(lg: pd.DataFrame, e: pd.DataFrame) -> tuple[dict, dict]:
    S, T = {}, {}
    S["satir"] = len(lg)
    S["ilk"], S["son"] = str(lg["timestamp"].min()), str(lg["timestamp"].max())
    S["eksik_deger"] = {c: int(v) for c, v in lg.isna().sum().items() if v}
    S["tekrar_eden_satir"] = int(lg.duplicated(subset=["timestamp", "host", "raw_line"]).sum())
    S["siralimi"] = bool(lg["timestamp"].is_monotonic_increasing)
    S["seviye"] = lg["level"].value_counts().to_dict()
    # raw_line içindeki zaman damgası ve seviye, sütunlarla tutarlı mı?
    head_ts = pd.to_datetime(lg["raw_line"].str.slice(0, 23), format="%Y-%m-%d %H:%M:%S.%f",
                             errors="coerce")
    S["raw_line_zaman_tutarsiz"] = int((head_ts != lg["timestamp"]).sum())
    lvl = lg["raw_line"].str.extract(r"^\S+ \S+ \d+ (\w+) ")[0]
    S["raw_line_seviye_tutarsiz"] = int((lvl != lg["level"]).sum())
    hours = lg["timestamp"].dt.floor("h")
    full = pd.date_range(C.DATA_START, C.DATA_END, freq="h")
    S["logsuz_saat"] = int(len(full.difference(hours.unique())))
    hc = hours.value_counts()
    S["saatlik_satir"] = {"min": int(hc.min()), "medyan": float(hc.median()), "max": int(hc.max())}

    host_grp = lg["host"].str.extract(r"^([a-z]+(?:-[a-z])?)-")[0]
    S["host_sayisi"] = lg.groupby(host_grp)["host"].nunique().to_dict()
    T["denetim_log_dagilim"] = pd.concat([
        lg.groupby(["service_group", "program", "level"]).size().rename("satir").reset_index()
        .assign(boyut="servis_program_seviye"),
    ])
    T["denetim_log_kategori"] = (lg.groupby(["category", "level"]).size().unstack(fill_value=0)
                                 .assign(toplam=lambda d: d.sum(axis=1))
                                 .sort_values("toplam", ascending=False).reset_index())

    # event_id sütunu: olay etiketiyle doğrudan bağ -> özellik olarak KULLANILAMAZ
    tagged = lg["event_id"].notna()
    S["event_id_dolu_satir"] = int(tagged.sum())
    S["event_id_dolu_oran"] = float(tagged.mean())
    ids = set(lg.loc[tagged, "event_id"].unique())
    S["event_id_benzersiz"] = len(ids)
    S["event_id_events_icinde"] = int(len(ids & set(e["event_id"])))
    S["event_id_tur"] = e[e["event_id"].isin(ids)]["kind"].value_counts().to_dict()

    # log_features.csv çapraz kontrolü (yalnız doğrulama; model girdisi değil)
    lf = pd.read_csv(C.CHECK_LOG_FEATURES_CSV, parse_dates=["timestamp"]).set_index("timestamp")
    def hourly(mask=None, by=None):
        d = lg if mask is None else lg[mask]
        h = d["timestamp"].dt.floor("h")
        g = d.groupby([h, d[by]]).size().unstack(fill_value=0) if by else d.groupby(h).size()
        return g.reindex(full, fill_value=0)
    cmp_rows = []
    cat = hourly(by="category")
    for c in cat.columns:
        col = f"{c}_count"
        if col in lf:
            cmp_rows.append((col, cat[c], lf[col]))
    err = lg["level"].isin(["ERROR", "CRITICAL"])
    cmp_rows.append(("total_errors", hourly(err), lf["total_errors"]))
    cmp_rows.append(("total_warning_count", hourly(lg["level"] == "WARNING"), lf["total_warning_count"]))
    cmp_rows.append(("critical_count", hourly(lg["level"] == "CRITICAL"), lf["critical_count"]))
    sg = hourly(err, by="service_group")
    for c in sg.columns:
        if f"{c}_errors" in lf:
            cmp_rows.append((f"{c}_errors", sg[c], lf[f"{c}_errors"]))
    T["denetim_log_capraz_kontrol"] = pd.DataFrame([
        {"log_features_sutunu": n, "ham_toplam": int(a.sum()), "lf_toplam": int(b.sum()),
         "esit_saat_orani": float((a.values == b.values).mean()),
         "maks_mutlak_fark": int(np.abs(a.values - b.values).max())}
        for n, a, b in cmp_rows])
    S["log_features_ham_disi_sutunlar"] = [c for c in lf.columns if c not in
                                           set(T["denetim_log_capraz_kontrol"]["log_features_sutunu"])]
    S["total_log_count_medyan"] = float(lf["total_log_count"].median())
    return S, T


# ----------------------------------------------------------------- şekiller
def make_figures(m: pd.DataFrame, e: pd.DataFrame, lg: pd.DataFrame) -> list[str]:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.dates as mdates
    import matplotlib.pyplot as plt
    from matplotlib.ticker import FuncFormatter

    plt.rcParams.update({"font.size": 9, "axes.spines.top": False, "axes.spines.right": False,
                         "axes.grid": True, "grid.color": "#e6e6e6", "grid.linewidth": .6,
                         "axes.edgecolor": "#999999", "figure.dpi": 150})
    comma = FuncFormatter(lambda v, _: f"{v:g}".replace(".", ","))
    COL = {"vcpu": "#257de0", "memory": "#f47230", "disk": "#00b894"}
    INK2 = "#666666"
    shade = {"egitim": None, "dogrulama": "#f2f2f2", "test": "#e3e3e3"}
    C.FIGURES.mkdir(parents=True, exist_ok=True)
    out = []

    def periods(ax, label=False):
        for p, (a, b) in C.PERIODS.items():
            if shade[p]:
                ax.axvspan(pd.Timestamp(a), pd.Timestamp(b), color=shade[p], zorder=0, lw=0)
            if label:
                ax.text(pd.Timestamp(a) + (pd.Timestamp(b) - pd.Timestamp(a)) / 2, 1.02,
                        PERIOD_TR[p], transform=ax.get_xaxis_transform(), ha="center",
                        va="bottom", color=INK2, fontsize=8)
        ax.xaxis.set_major_formatter(mdates.DateFormatter("%m.%Y"))

    steps = capacity_steps(m, e)
    caps = steps[steps["tur"].isin(["artış", "kalıcı düşüş"])].drop_duplicates("baslangic")
    caps = caps.rename(columns={"baslangic": "timestamp"})
    mi = m.set_index("timestamp")

    # 1) Kullanım yüzdeleri ve eşikler
    fig, axs = plt.subplots(3, 1, figsize=(7.5, 7), sharex=True)
    for i, (ax, (r, (u, t, p))) in enumerate(zip(axs, C.RESOURCES.items())):
        periods(ax, label=(i == 0))
        ax.plot(mi.index, mi[p], color=COL[r], lw=.4, alpha=.35, label="saatlik")
        ax.plot(mi[p].resample("D").mean(), color=COL[r], lw=1.5, label="günlük ortalama")
        ax.axhline(C.THRESHOLDS[r], color="#191919", ls="--", lw=1)
        ax.text(1.0, C.THRESHOLDS[r], f" eşik\n %{C.THRESHOLDS[r]:g}", fontsize=8,
                transform=ax.get_yaxis_transform(), va="center", ha="left")
        for ts in caps["timestamp"]:
            ax.axvline(ts, color=INK2, lw=.8, ls=":")
        ax.set_ylabel(f"{TR_RESOURCE[r]} kullanımı (%)")
        ax.yaxis.set_major_formatter(comma)
    axs[0].legend(loc="lower left", frameon=False, ncol=2)
    axs[2].text(0, -.22, "Noktalı dikey çizgiler: kalıcı kapasite değişiklikleri.", transform=axs[2].transAxes,
                fontsize=8, color=INK2)
    fig.tight_layout()
    f = C.FIGURES / "denetim_kullanim_yuzde.png"; duzenle(fig).savefig(f); plt.close(fig); out.append(f.name)

    # 2) Mutlak kullanım ve kurulu kapasite
    fig, axs = plt.subplots(3, 1, figsize=(7.5, 7), sharex=True)
    unit = {"vcpu": "vCPU", "memory": "GB", "disk": "TB"}
    for i, (ax, (r, (u, t, p))) in enumerate(zip(axs, C.RESOURCES.items())):
        periods(ax, label=(i == 0))
        ax.plot(mi[u].resample("D").mean(), color=COL[r], lw=1.5, label="kullanılan (günlük ort.)")
        ax.step(mi.index, mi[t], where="post", color="#191919", lw=1.2, label="kurulu kapasite")
        ax.step(mi.index, mi[t] * C.THRESHOLDS[r] / 100, where="post", color="#191919", lw=.8,
                ls="--", label="kapasite × eşik")
        ax.set_ylabel(f"{TR_RESOURCE[r]} ({unit[r]})")
        ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:,.0f}".replace(",", ".")))
    axs[0].legend(loc="upper left", frameon=False, fontsize=8)
    fig.tight_layout()
    f = C.FIGURES / "denetim_mutlak_kapasite.png"; duzenle(fig).savefig(f); plt.close(fig); out.append(f.name)

    # 3) API yükü, gecikme, hata oranı (ölçek farkı)
    fig, axs = plt.subplots(3, 1, figsize=(7.5, 7), sharex=True)
    spec = [("api_requests_per_hour", "API isteği (istek/saat)", False),
            ("api_latency_ms", "API gecikmesi (ms, log)", True),
            ("error_rate_percent", "Hata oranı (%, log)", True)]
    fails = e[e["kind"].isin(["incident", "degradation"])]
    for i, (ax, (c, lab, lo)) in enumerate(zip(axs, spec)):
        periods(ax, label=(i == 0))
        ax.plot(mi.index, mi[c], color="#257de0", lw=.4)
        for a, b in zip(fails["start"], fails["end"]):
            ax.axvspan(a, b, color="#ec4647", alpha=.25, lw=0, zorder=1)
        if lo:
            ax.set_yscale("log")
        ax.set_ylabel(lab)
        ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:,.6g}".replace(",", "X").replace(".", ",").replace("X", ".")))
    axs[2].text(1, -.2, "Kırmızı bantlar: arıza/bozulma olayları (events.csv)", transform=axs[2].transAxes,
                ha="right", fontsize=8, color=INK2)
    fig.tight_layout()
    f = C.FIGURES / "denetim_api_hata.png"; duzenle(fig).savefig(f); plt.close(fig); out.append(f.name)

    # 4) Günlük log hacmi, servis grubu bazında (küçük çoklu)
    d = lg.groupby([lg["timestamp"].dt.floor("D"), "service_group"]).size().unstack(fill_value=0)
    fig, axs = plt.subplots(3, 2, figsize=(7.5, 6.5), sharex=True)
    for ax, sgp in zip(axs.flat, d.sum().sort_values(ascending=False).index):
        periods(ax)
        ax.plot(d.index, d[sgp], color="#257de0", lw=.8)
        ax.set_title(sgp, fontsize=9, loc="left")
        ax.tick_params(axis="x", labelrotation=30, labelsize=7)
    fig.supylabel("WARNING/ERROR/CRITICAL satırı (gün)")
    fig.tight_layout()
    f = C.FIGURES / "denetim_log_hacmi.png"; duzenle(fig).savefig(f); plt.close(fig); out.append(f.name)

    # 5) Olay zaman çizelgesi
    kinds = ["incident", "degradation", "maintenance", "change"]
    ktr = {"incident": "Arıza", "degradation": "Bozulma", "maintenance": "Bakım", "change": "Değişiklik"}
    kcol = {"incident": "#257de0", "degradation": "#f47230", "maintenance": "#00b894", "change": "#6a4ce2"}
    fig, ax = plt.subplots(figsize=(7.5, 2.8))
    periods(ax, label=True)
    for j, k in enumerate(kinds):
        ek = e[e["kind"] == k]
        ax.scatter(ek["start"], np.full(len(ek), j), s=12 + np.sqrt(ek["duration_min"]) * 1.5,
                   color=kcol[k], edgecolor="white", lw=.8, zorder=3)
    ax.set_yticks(range(len(kinds)), [ktr[k] for k in kinds])
    ax.set_ylim(-.6, len(kinds) - .4)
    ax.grid(axis="y", visible=False)
    ax.text(1, -.25, "İşaret boyutu olay süresiyle orantılıdır.", transform=ax.transAxes,
            ha="right", fontsize=8, color=INK2)
    fig.tight_layout()
    f = C.FIGURES / "denetim_olay_zaman_cizelgesi.png"; duzenle(fig).savefig(f); plt.close(fig); out.append(f.name)

    # 6) Dönem bazında saatlik kullanım dağılımı ve eşik
    per = period_of(m["timestamp"])
    fig, axs = plt.subplots(1, 3, figsize=(7.5, 3))
    for ax, (r, (u, t, p)) in zip(axs, C.RESOURCES.items()):
        data = [m.loc[per == q, p] for q in C.PERIODS]
        bp = ax.boxplot(data, widths=.5, patch_artist=True, showfliers=False, whis=(0, 100),
                        medianprops={"color": "#191919"})
        for b in bp["boxes"]:
            b.set(facecolor=COL[r], alpha=.6, edgecolor="#191919", lw=.6)
        ax.axhline(C.THRESHOLDS[r], color="#191919", ls="--", lw=1)
        ax.set_xticks([1, 2, 3], [PERIOD_TR[q] for q in C.PERIODS], fontsize=8)
        ax.set_title(f"{TR_RESOURCE[r]} (eşik %{C.THRESHOLDS[r]:g})", fontsize=9)
        ax.yaxis.set_major_formatter(comma)
    axs[0].set_ylabel("Saatlik kullanım (%)")
    fig.text(.99, .01, "Kutu: çeyrekler arası; bıyıklar: en küçük ve en büyük değer.", ha="right",
             fontsize=8, color=INK2)
    fig.tight_layout(rect=(0, .04, 1, 1))
    f = C.FIGURES / "denetim_donem_dagilim.png"; duzenle(fig).savefig(f); plt.close(fig); out.append(f.name)
    return out


# -------------------------------------------------------------------- rapor
def write_report(S: dict, T: dict, figs: list[str]) -> str:
    M, L, E, H = S["metrikler"], S["loglar"], S["olaylar"], T["denetim_esik_asimlari"]
    lines = ["# Aşama 0 — Veri Denetimi Raporu", "",
             "> Bu dosya `python -m cloudmon.audit` ile otomatik üretilir; elle düzenlemeyin.",
             "> Kaynak: SENTETİK veri (sentetik-veri/uretec/uret.py); gerçek ortamdan alınmamıştır.", ""]
    A = lines.append
    A("## 1. metrics.csv")
    A(f"- {fmt(M['satir'])} satır, beklenen {fmt(M['beklenen_saat'])} saat; eksik saat {M['eksik_saat']}, "
      f"tekrar eden zaman damgası {M['tekrar_eden_zaman']}, eksik değer {M['eksik_deger_toplam']}, sıralı: {M['siralimi']}.")
    A(f"- Dönem: {M['ilk']} → {M['son']}.")
    A(f"- Saat dilimi: dosyada ofset bilgisi yok. Avrupa yaz saati geçiş günlerindeki satır sayıları "
      f"{M['yaz_saati_izi']} (24 = tekrar/boşluk yok) → yaz saati kayması izi yok; zaman ekseni sabit ofsetli "
      f"(UTC ya da UTC+3) kabul edilir. API tepe saati {M['api_tepe_saat']}:00, dip saati {M['api_dip_saat']}:00.")
    A("- Yüzde tutarlılığı (kullanılan/kapasite×100 − yüzde, maks. mutlak fark): " + ", ".join(
        f"{TR_RESOURCE[r]} {v['maks_mutlak_fark_pp']:.4f} pp" for r, v in M["yuzde_tutarliligi"].items())
      + "; %0–100 dışı değer ve kapasiteyi aşan kullanım: " + ", ".join(
        f"{TR_RESOURCE[r]} {v['yuzde_0_100_disinda']}/{v['kullanilan_kapasiteyi_asan']}"
        for r, v in M["yuzde_tutarliligi"].items()) + ".")
    A("")
    A("### Ölçekler (eşiklerin göreli/öğrenilmiş olması gerektiğinin kanıtı)")
    A("| Sütun | min | medyan | maks | maks/min | maks/medyan | medyan (eğitim / doğrulama / test) |")
    A("|---|---|---|---|---|---|---|")
    for c, v in M["olcek"].items():
        dm = " / ".join(fmt(x, 2 if x < 10 else 0) for x in v["donem_medyanlari"].values())
        A(f"| {c} | {fmt(v['min'], 4 if v['min'] < 1 else 1)} | {fmt(v['medyan'], 4 if v['medyan'] < 1 else 1)} | "
          f"{fmt(v['max'], 1)} | {fmt(v['max_min_orani'], 1)} | {fmt(v['max_medyan_orani'], 1)} | {dm} |")
    A("")
    A("### Aykırı değerler (betimsel; robust z > "
      f"{fmt(C.AUDIT_ROBUST_Z, 0)}, IQR×{fmt(C.AUDIT_IQR_K, 0)})")
    A("| Sütun | robust z aşan | oran | IQR dışı |")
    A("|---|---|---|---|")
    for _, r in T["denetim_aykiri"].iterrows():
        A(f"| {r.sutun} | {r.robust_z_asan} | %{fmt(100 * r.robust_z_asan_oran, 2)} | {r.iqr_disi} |")
    A("")
    A("### Kapasite basamakları (metriklerden; ≤24 saat arayla gelen değişimler birleştirildi)")
    A("Saatlik ham değişimler `denetim_kapasite_degisimleri.csv` dosyasındadır.")
    A("")
    A("| Kaynak | Başlangıç | Bitiş | Önceki | Sonraki | Net | Tür | Dönem | Eşleşen olay |")
    A("|---|---|---|---|---|---|---|---|---|")
    for _, r in T["denetim_kapasite_basamaklari"].iterrows():
        A(f"| {TR_RESOURCE[r.kaynak]} | {r.baslangic:%d.%m.%Y %H:%M} | {r.bitis:%d.%m.%Y %H:%M} | "
          f"{fmt(r.onceki, 0)} | {fmt(r.sonraki, 0)} | {'+' if r.net > 0 else ''}{fmt(r.net, 0)} | {r.tur} | "
          f"{PERIOD_TR.get(r.donem, r.donem)} | {r.eslesen_olay or '—'} |")
    A("")

    A("## 2. Eşik aşımları (vCPU %{:g}, bellek %{:g}, disk %{:g})".format(*C.THRESHOLDS.values()))
    A(f"Yaklaşma bandı: eşik − {fmt(C.AUDIT_APPROACH_PP, 0)} pp ≤ değer < eşik.")
    A("")
    A("| Kaynak | Dönem | Saat ≥ eşik | Saat yaklaşma | Gün (ort. ≥ eşik) | Gün (maks. ≥ eşik) | Maks. % (zaman) |")
    A("|---|---|---|---|---|---|---|")
    for _, r in H.iterrows():
        A(f"| {TR_RESOURCE[r.kaynak]} | {PERIOD_TR.get(r.donem, 'Tümü')} | {r.saat_asim} | {r.saat_yaklasma} | "
          f"{r.gun_ort_asim} | {r.gun_maks_asim} | {fmt(r.maks_yuzde, 1)} ({r.maks_zaman:%d.%m.%Y %H:%M}) |")
    A("")
    A("### Aşım epizotları (ardışık günler, günlük maks. ≥ eşik)")
    ep = T["denetim_esik_epizotlari"]
    ep = ep[ep.olcut == "gunluk_maks"]
    A("| Kaynak | Başlangıç | Bitiş | Gün | Tepe % | Dönem |")
    A("|---|---|---|---|---|---|")
    for _, r in ep.iterrows():
        A(f"| {TR_RESOURCE[r.kaynak]} | {r.baslangic:%d.%m.%Y} | {r.bitis:%d.%m.%Y} | {r.gun} | "
          f"{fmt(r.tepe_yuzde, 1)} | {PERIOD_TR.get(r.donem, r.donem)} |")
    A("")
    A("Epizot sayıları: " + ", ".join(f"{k} = {v}" for k, v in S["esikler"]["epizot_sayisi"].items()) + ".")
    A("")

    A("## 3. events.csv")
    A(f"- {E['olay_sayisi']} olay; türler: {E['tur_sayisi']}; şiddet: {E['siddet']}.")
    A(f"- Tutarlılık: tekrar eden kimlik {E['tekrar_eden_id']}, bitiş<başlangıç {E['bitis_baslangictan_once']}, "
      f"süre alanı tutarsız {E['sure_tutarsiz']}, veri aralığı dışı {E['veri_araligi_disinda']}.")
    A(f"- Arıza+bozulma: {E['ariza_bozulma']} (dönem: {E['ariza_bozulma_donem']}); bakımla çakışan: {E['bakimla_cakisan_ariza']}.")
    A(f"- Öncül başlangıç (precursor_start) yalnız {E['oncul_var']}/{E['ariza_bozulma']} arıza/bozulmada dolu; "
      f"öncül→başlangıç süresi (dk) min {fmt(E['oncul_sure_dk']['min'], 0)}, medyan {fmt(E['oncul_sure_dk']['medyan'], 0)}, "
      f"maks {fmt(E['oncul_sure_dk']['max'], 0)}; öncülün başlangıçtan sonra olduğu kayıt: {E['oncul_once_degil']}.")
    A(f"- incidents.csv: {E['incidents_csv']['satir']} satır; events.csv arıza+bozulma kimlikleriyle aynı küme: "
      f"{E['incidents_csv']['events_ile_ayni_id_kumesi']}.")
    A("")
    A("| Tür | Olay tipi | Sayı | Öncül dolu | Medyan süre (dk) |")
    A("|---|---|---|---|---|")
    for _, r in T["denetim_olay_turleri"].iterrows():
        A(f"| {r.kind} | {r.event_type} | {r.sayi} | {r.oncul_var} | {fmt(float(r.medyan_sure_dk), 0)} |")
    A("")
    A("### Olay türü × dönem")
    od = T["denetim_olay_donem"]
    A("| Tür | Eğitim | Doğrulama | Test |")
    A("|---|---|---|---|")
    for _, r in od.iterrows():
        A(f"| {r.kind} | {r.egitim} | {r.dogrulama} | {r.test} |")
    A("")
    A("### Değişiklik kayıtları ve kayıttaki yüzdelerin metriklerle kıyası")
    A("| Kimlik | Tip | Başlangıç | Dönem | Kayıttaki % | Metrik (7 g maks. bellek / vCPU ya da anlık disk) |")
    A("|---|---|---|---|---|---|")
    for _, r in T["denetim_degisiklikler"].iterrows():
        k = r.get("olaydaki_yuzde")
        if pd.notna(r.get("metrik_7g_maks_bellek", np.nan)):
            mtr = f"{fmt(r.metrik_7g_maks_bellek, 1)} / {fmt(r.metrik_7g_maks_vcpu, 1)}"
        elif pd.notna(r.get("metrik_anlik_disk", np.nan)):
            mtr = fmt(r.metrik_anlik_disk, 1)
        else:
            mtr = "—"
        A(f"| {r.event_id} | {r.event_type} | {r.baslangic:%d.%m.%Y} | {PERIOD_TR.get(r.donem, r.donem)} | "
          f"{fmt(k, 1) if pd.notna(k) else '—'} | {mtr} |")
    A("")
    A("### Kapasite tükenmesi olayları ve olay sırasındaki maks. kullanım")
    A("| Kimlik | Başlangıç | Bitiş | Dönem | Bellek maks. % | vCPU maks. % |")
    A("|---|---|---|---|---|---|")
    for _, r in T["denetim_kapasite_olaylari"].iterrows():
        A(f"| {r.event_id} | {r.start:%d.%m.%Y %H:%M} | {r.end:%d.%m.%Y %H:%M} | {PERIOD_TR.get(r.donem, r.donem)} | "
          f"{fmt(r.bellek_maks, 1)} | {fmt(r.vcpu_maks, 1)} |")
    A("")

    A("## 4. raw_logs.csv.gz")
    A(f"- {fmt(L['satir'])} satır ({L['ilk']} → {L['son']}); seviye: {L['seviye']}; eksik değer: {L['eksik_deger']}.")
    A(f"- Tekrar eden satır (zaman+host+metin) {L['tekrar_eden_satir']}; sıralı: {L['siralimi']}; "
      f"raw_line içindeki zaman/seviye ile sütun uyuşmazlığı {L['raw_line_zaman_tutarsiz']}/{L['raw_line_seviye_tutarsiz']}.")
    A(f"- Logsuz saat {L['logsuz_saat']}; saatlik satır min {L['saatlik_satir']['min']}, medyan "
      f"{fmt(L['saatlik_satir']['medyan'], 0)}, maks {L['saatlik_satir']['max']}.")
    A(f"- Host grupları (benzersiz host): {L['host_sayisi']}.")
    A(f"- Ham loglar yalnız WARNING/ERROR/CRITICAL içerir; log_features.csv'deki total_log_count "
      f"(medyan {fmt(L['total_log_count_medyan'], 0)}/saat, INFO dahil) ham veriden yeniden üretilemez → kullanılmayacak.")
    A(f"- **Sızıntı riski:** `event_id` sütunu {fmt(L['event_id_dolu_satir'])} satırda "
      f"(%{fmt(100 * L['event_id_dolu_oran'], 1)}) dolu; {L['event_id_benzersiz']} olaya bağlı "
      f"(events.csv içinde: {L['event_id_events_icinde']}; türler {L['event_id_tur']}). Bu sütun olay etiketinin "
      f"kendisidir; özellik üretiminde KULLANILMAYACAK. Hazır `category` sütunu da Drain çıktısıyla yalnız karşılaştırma için kullanılacak.")
    A("")
    A("### log_features.csv çapraz kontrolü")
    A("| Sütun | Ham toplam | log_features toplam | Eşit saat oranı | Maks. fark |")
    A("|---|---|---|---|---|")
    for _, r in T["denetim_log_capraz_kontrol"].iterrows():
        A(f"| {r.log_features_sutunu} | {fmt(int(r.ham_toplam))} | {fmt(int(r.lf_toplam))} | "
          f"{fmt(r.esit_saat_orani, 4)} | {r.maks_mutlak_fark} |")
    A(f"Ham veriyle karşılaştırılamayan log_features sütunları: {L['log_features_ham_disi_sutunlar']}.")
    A("")
    A("## 5. Şekiller")
    for f in figs:
        A(f"- `results/figures/{f}`")
    A("")
    A("## 6. Tablolar")
    for k in T:
        A(f"- `results/tables/{k}.csv`")
    return "\n".join(lines) + "\n"


# --------------------------------------------------------------------- ana
def main() -> None:
    C.TABLES.mkdir(parents=True, exist_ok=True)
    m, e = load_metrics(), load_events()
    print("metrics.csv denetleniyor…")
    sm, tm = audit_metrics(m)
    st, tt = audit_thresholds(m)
    print("events.csv denetleniyor…")
    se, te = audit_events(e, m)
    te["denetim_kapasite_basamaklari"] = capacity_steps(m, e)
    print("raw_logs.csv.gz okunuyor ve denetleniyor…")
    lg = load_logs()
    sl, tl = audit_logs(lg, e)
    S = {"metrikler": sm, "esikler": st, "olaylar": se, "loglar": sl,
         "parametreler": {"esikler": C.THRESHOLDS, "yaklasma_pp": C.AUDIT_APPROACH_PP,
                          "robust_z": C.AUDIT_ROBUST_Z, "iqr_k": C.AUDIT_IQR_K}}
    T = {**tm, **tt, **te, **tl}
    for k, df in T.items():
        df.to_csv(C.TABLES / f"{k}.csv", index=False)
    print("şekiller çiziliyor…")
    figs = make_figures(m, e, lg)
    (C.RESULTS / "denetim_ozet.json").write_text(
        json.dumps(S, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    (C.RESULTS / "denetim_raporu.md").write_text(write_report(S, T, figs), encoding="utf-8")
    print(f"tamam: {len(T)} tablo, {len(figs)} şekil, results/denetim_raporu.md")


if __name__ == "__main__":
    main()
