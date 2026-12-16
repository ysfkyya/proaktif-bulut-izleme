"""Aşama 4 — log anomalisi ve arıza öngörüsü (S3).

Satır = saat; karar anı t saatin SONUDUR (özellikler o anda bilinir).
Etiket_H(t) = 1: (t, t+H] içinde bir arıza/bozulma başlıyor. Herhangi bir hedef olayın
sürdüğü saatler eğitimden ve değerlendirmeden çıkarılır.
Olay düzeyi ölçütler: bkz. `event_metrics` (epizot = ardışık uyarı saatleri, en çok H saat).

Adımlar (python -m cloudmon.ariza <adim>):
  deney : eğitim içi CV ile hiperparametre, doğrulamada ölçüm. Test dönemi YÜKLENMEZ.
  sec   : kombinasyon + uyarı eşiği seçimi → secim.json (dondurulur)
  test  : eğitim + doğrulama ile yeniden eğitim, test BİR KEZ → test.json
Deneyler kaldığı yerden devam eder (results/asama4/runs/*.json).
"""
from __future__ import annotations

import argparse
import json
import logging
import time
import warnings
from functools import lru_cache

import numpy as np
import pandas as pd
from joblib import Parallel, delayed
from scipy.stats import loguniform
from sklearn.ensemble import IsolationForest
from sklearn.feature_selection import mutual_info_classif
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score
from sklearn.model_selection import ParameterSampler
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import FunctionTransformer, StandardScaler

from cloudmon import config as C
from cloudmon.secim import prefilter

HOUR = pd.Timedelta("1h")
OUT = C.STAGE4_DIR
RUNS, SEL = OUT / "runs", OUT / "secim"
TRAIN = (C.FAIL_START, "2026-01-01")          # karar anı aralıkları [baş, son)
VAL = ("2026-01-01", "2026-04-01")
TEST = ("2026-04-01", "2026-07-01")
SPACES = {
    "lojistik": {"C": loguniform(1e-5, 1e1), "class_weight": [None, "balanced"]},
    "lgbm": {"n_estimators": [100, 200, 400], "learning_rate": [0.01, 0.03, 0.1],
             "num_leaves": [4, 8, 16, 31], "min_child_samples": [20, 50, 100, 200],
             "subsample": [0.7, 1.0], "colsample_bytree": [0.3, 0.6, 1.0],
             "reg_lambda": [0.0, 1.0, 10.0, 100.0], "class_weight": [None, "balanced"]},
}


# ------------------------------------------------------------------- veri
def load_targets(until: str) -> pd.DataFrame:
    from cloudmon.audit import load_events
    e = load_events()
    e = e[e["kind"].isin(C.FAIL_KINDS) & (e["start"] < pd.Timestamp(until))]
    return e.sort_values("start").reset_index(drop=True)


@lru_cache(maxsize=2)
def data(until: str) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """(X, sözlük, hedef olaylar); `until` sonrası hiçbir satır ya da olay döndürülmez."""
    X = pd.read_parquet(C.FEATURES_HOURLY)
    X = X[(X.index >= pd.Timestamp(C.FAIL_START)) & (X.index < pd.Timestamp(until))]
    return X, pd.read_csv(C.TABLES / "ozellik_sozlugu_saatlik.csv"), load_targets(until)


def label(idx: pd.DatetimeIndex, starts, H: int) -> np.ndarray:
    t = (idx + HOUR).to_numpy()
    s = np.sort(pd.DatetimeIndex(starts).to_numpy())
    return np.searchsorted(s, t + np.timedelta64(H, "h"), "right") > np.searchsorted(s, t, "right")


def ongoing(idx: pd.DatetimeIndex, E: pd.DataFrame) -> np.ndarray:
    """Saat [idx, idx+1s) bir hedef olayın [start, end] aralığıyla kesişiyor mu?"""
    m = np.zeros(len(idx), bool)
    for s, f in zip(E["start"], E["end"]):
        m |= (idx + HOUR > s) & (idx <= f)
    return m


def rows(idx: pd.DatetimeIndex, E: pd.DataFrame, span, H: int) -> np.ndarray:
    """Dönemdeki değerlendirilebilir satırlar: olay sürmüyor, etiket penceresi dönem içinde bitiyor."""
    t = idx + HOUR
    return ((idx >= pd.Timestamp(span[0])) & (t + H * HOUR <= pd.Timestamp(span[1])) & ~ongoing(idx, E))


def pool_cols(pool: str) -> list[str]:
    D = pd.read_csv(C.TABLES / "ozellik_sozlugu_saatlik.csv")
    return list(D.loc[D["grup"].isin(C.FAIL_POOLS[pool]), "ozellik"])


# ------------------------------------------------------------ özellik seçimi
def slog(X):
    return np.sign(X) * np.log1p(np.abs(X))


def make_model(name: str, p: dict):
    if name == "lojistik":
        # Sayım ve z-skorları çok çarpık → işaretli logaritma, sonra standartlaştırma
        return make_pipeline(SimpleImputer(strategy="median", keep_empty_features=True),
                             FunctionTransformer(slog), StandardScaler(),
                             LogisticRegression(max_iter=1000, **p))
    from lightgbm import LGBMClassifier
    return LGBMClassifier(subsample_freq=1, random_state=C.SEED, n_jobs=1, verbose=-1, **p)


def rank(method: str, X: pd.DataFrame, y: np.ndarray) -> list[str]:
    Z = pd.DataFrame(slog(X.fillna(X.median()).to_numpy(dtype=float)), index=X.index, columns=X.columns)
    r = Z.corrwith(pd.Series(y.astype(float), index=X.index)).abs().fillna(0)
    if method == "pearson":
        s = r
    elif method == "mi":
        s = pd.Series(mutual_info_classif(Z.to_numpy(), y, random_state=C.SEED), index=X.columns)
    elif method == "lasso":
        m = LogisticRegression(penalty="l1", solver="liblinear", C=0.05, max_iter=500,
                               random_state=C.SEED).fit(StandardScaler().fit_transform(Z), y)
        s = pd.Series(np.abs(m.coef_[0]), index=X.columns) + 1e-9 * r
    else:
        m = make_model("lgbm", dict(n_estimators=300, learning_rate=0.05, num_leaves=15, subsample=0.8,
                                    colsample_bytree=0.8, importance_type="gain")).fit(X, y)
        s = pd.Series(m.feature_importances_, index=X.columns) + 1e-9 * r
    return list(s.sort_values(ascending=False, kind="mergesort").index)


def fit_select(X: pd.DataFrame, y: np.ndarray, H: int) -> dict:
    kept, info = prefilter(X, {H: pd.Series(y.astype(float), index=X.index)})
    return {"kalan": kept, "bilgi": info, "siralar": {m: rank(m, X[kept], y) for m in C.SELECTION_METHODS}}


def splits(H: int, X: pd.DataFrame, E: pd.DataFrame) -> dict[str, tuple[np.ndarray, np.ndarray]]:
    """ad → (eğitim, değerlendirme) maskeleri; eğitim satırının etiket penceresi blok başından önce biter."""
    out = {}
    for i, (a, b) in enumerate(C.FAIL_FOLDS, 1):
        son = pd.Timestamp(b) + pd.Timedelta("1D")
        out[f"k{i}"] = (rows(X.index, E, (C.FAIL_START, a), H), rows(X.index, E, (a, son), H))
    out["tam"] = (rows(X.index, E, TRAIN, H), rows(X.index, E, VAL, H))
    return out


def select_task(H: int, pool: str, fold: str) -> None:
    p = SEL / f"h{H}_{pool}_{fold}.json"
    if p.exists():
        return
    warnings.filterwarnings("ignore")
    X, _, E = data(VAL[1])
    tr = splits(H, X, E)[fold][0]
    s = fit_select(X.loc[tr, pool_cols(pool)], label(X.index, E["start"], H)[tr], H)
    p.write_text(json.dumps(s, ensure_ascii=False), encoding="utf-8")


def feats(H: int, pool: str, fold: str, method: str, k) -> list[str]:
    o = json.loads((SEL / f"h{H}_{pool}_{fold}.json").read_text(encoding="utf-8"))["siralar"][method]
    return o if k == "tumu" else o[:k]


# ------------------------------------------------------------ olay düzeyi ölçüt
def windows(idx: pd.DatetimeIndex, starts, H: int) -> np.ndarray:
    """Olay başına, `idx` (değerlendirilebilir saatler) içinde karar anı [s − H, s) olan konum aralığı."""
    t = (idx + HOUR).to_numpy()
    s = pd.DatetimeIndex(starts).to_numpy()
    return np.column_stack([np.searchsorted(t, s - np.timedelta64(H, "h"), "left"), np.searchsorted(t, s, "left")])


def episodes(idx: pd.DatetimeIndex, alert: np.ndarray, H: int, bol: bool = True) -> list[np.ndarray]:
    """Takvimde ardışık uyarı saatleri tek epizottur; H saatten uzunsa H saatlik parçalara bölünür."""
    pos = np.nonzero(alert)[0]
    if not len(pos):
        return []
    cut = np.nonzero(np.diff(idx[pos]) != HOUR)[0] + 1
    if not bol:                                  # ilk yazılan kural (yalnız karşılaştırma için)
        return np.split(pos, cut)
    return [g[i:i + H] for g in np.split(pos, cut) for i in range(0, len(g), H)]


def event_metrics(idx: pd.DatetimeIndex, alert: np.ndarray, starts, H: int, bol: bool = True) -> dict:
    W = windows(idx, starts, H)
    t = idx + HOUR
    hit, lead = [], []
    for (a, b), s in zip(W, pd.DatetimeIndex(starts)):
        on = np.nonzero(alert[a:b])[0]
        hit.append(bool(len(on)))
        lead.append((s - t[a + on[0]]).total_seconds() / 3600 if len(on) else np.nan)
    y = label(idx, starts, H)
    ep = episodes(idx, alert, H, bol)
    tp = sum(bool(y[g].any()) for g in ep)
    n, gun = len(W), len(idx) / 24
    rec = float(np.mean(hit)) if n else np.nan
    pre = tp / len(ep) if ep else np.nan
    f1 = 2 * pre * rec / (pre + rec) if ep and pre + rec > 0 else 0.0
    return {"n_olay": n, "yakalanan": int(sum(hit)), "duyarlilik": rec, "epizot": len(ep),
            "dogru_epizot": tp, "kesinlik": pre, "f1": f1, "yanlis_alarm_gun": (len(ep) - tp) / gun,
            "uyari_sure_orani": float(alert.mean()), "gun": gun,
            "degerlendirilemeyen_olay": int((W[:, 1] == W[:, 0]).sum()) if n else 0,
            "oncul_sure_medyan_saat": float(np.nanmedian(lead)) if any(hit) else np.nan,
            "yakalandi": hit, "oncul_sure": lead}


def thresholds(score: np.ndarray, n: int = 300) -> np.ndarray:
    return np.unique(np.quantile(score, np.linspace(0, 1, n)))[::-1]


def event_prauc(idx, score, starts, H: int) -> float:
    """Eşik taranarak olay duyarlılığı – epizot kesinliği eğrisinin basamaklı alanı."""
    ap = r0 = 0.0
    for th in thresholds(score):
        m = event_metrics(idx, score >= th, starts, H)
        ap += (m["duyarlilik"] - r0) * m["kesinlik"]
        r0 = m["duyarlilik"]
    return float(ap)


def choose_threshold(idx, score, starts, H: int, sans: bool = True) -> tuple[float, dict] | None:
    """Yanlış alarm ≤ FAIL_MAX_FA_DAY koşulunda olay F1'i en büyük eşik (eşitlikte yüksek eşik).
    sans=True: ayrıca dairesel kaydırma testinde rastgele uyarıdan iyi (p < 0,05) olmalı.
    sans=False ilk yazılan kuraldır; doğrulamada neredeyse sürekli alarm veren eşikleri seçti."""
    M = [(float(th), event_metrics(idx, score >= th, starts, H)) for th in thresholds(score)]
    M = [m for m in M if m[1]["yanlis_alarm_gun"] <= C.FAIL_MAX_FA_DAY and m[1]["yakalanan"]]
    for th, m in sorted(M, key=lambda m: (-m[1]["f1"], -m[0])):
        if not sans or shift_test(idx, score >= th, starts, H)["p"] < 0.05:
            return th, m
    return None


def shift_test(idx, alert: np.ndarray, starts, H: int, reps: int = 2000) -> dict:
    """Aynı uyarı düzeni zamanda rastgele kaydırılsaydı duyarlılık ne olurdu? (tek yönlü p)"""
    W, n = windows(idx, starts, H), len(alert)
    rng = np.random.default_rng(C.SEED)
    rec = np.empty(reps)
    for i, k in enumerate(rng.integers(1, n, reps)):
        c = np.concatenate([[0], np.cumsum(np.roll(alert, k))])
        rec[i] = (c[W[:, 1]] > c[W[:, 0]]).mean()
    obs = float(np.mean([alert[a:b].any() for a, b in W]))
    return {"duyarlilik": obs, "rastgele_ortalama": float(rec.mean()),
            "p": float((np.sum(rec >= obs - 1e-12) + 1) / (reps + 1))}


# ---------------------------------------------------------------- deneyler
def run_task(H: int, pool: str, model: str, method: str, k) -> None:
    p = RUNS / f"h{H}__{pool}__{model}__{method}__k{k}.json"
    if p.exists():
        return
    logging.basicConfig(filename=C.ROOT / "logs" / "asama4.log", level=logging.INFO,
                        format="%(asctime)s %(processName)s %(message)s")
    warnings.filterwarnings("ignore")
    t0 = time.time()
    try:
        X, _, E = data(VAL[1])
        Y, S = label(X.index, E["start"], H), splits(H, X, E)
        cand = list(ParameterSampler(SPACES[model], C.N_HPO, random_state=C.SEED))
        sk = np.zeros((len(cand), len(C.FAIL_FOLDS)))
        for j in range(len(C.FAIL_FOLDS)):
            f = feats(H, pool, f"k{j + 1}", method, k)
            tr, te = S[f"k{j + 1}"]
            for i, c in enumerate(cand):
                m = make_model(model, c).fit(X.loc[tr, f], Y[tr])
                sk[i, j] = average_precision_score(Y[te], m.predict_proba(X.loc[te, f])[:, 1])
        b = cand[int(sk.mean(axis=1).argmax())]
        f = feats(H, pool, "tam", method, k)
        tr, te = S["tam"]
        m = make_model(model, b).fit(X.loc[tr, f], Y[tr])
        sc = m.predict_proba(X.loc[te, f])[:, 1]
        b = {a: (v.item() if hasattr(v, "item") else v) for a, v in b.items()}
        p.write_text(json.dumps({
            "H": H, "havuz": pool, "model": model, "yontem": method, "k": k, "gercek_k": len(f),
            "parametre": b, "cv_prauc": float(sk.mean(axis=1).max()),
            "dogrulama_prauc": float(average_precision_score(Y[te], sc)), "taban_oran": float(Y[te].mean()),
            "sure_sn": round(time.time() - t0, 1)}, ensure_ascii=False), encoding="utf-8")
    except Exception:
        logging.exception("HATA %s", p.stem)
        raise


def deney(n_jobs: int) -> None:
    from cloudmon import ariza as M
    RUNS.mkdir(parents=True, exist_ok=True)
    SEL.mkdir(parents=True, exist_ok=True)
    folds = [f"k{i + 1}" for i in range(len(C.FAIL_FOLDS))] + ["tam"]
    Parallel(n_jobs=n_jobs)(delayed(M.select_task)(H, p, f) for H in C.FAIL_HORIZONS for p in C.FAIL_POOLS
                            for f in folds)
    print("özellik seçimi tamam", flush=True)
    T = [(H, p, m, s, k) for H in C.FAIL_HORIZONS for p in C.FAIL_POOLS for m in C.FAIL_MODELS
         for s in C.SELECTION_METHODS for k in C.K_VALUES]
    # Havuz k'dan küçükse aynı küme "tumu" ile bir kez çalışır
    T = [t for t in T if t[4] == "tumu" or t[4] < len(feats(t[0], t[1], "tam", t[3], "tumu"))]
    Parallel(n_jobs=n_jobs, verbose=1)(delayed(M.run_task)(*t) for t in T)
    print(f"deneyler tamam: {len(list(RUNS.glob('*.json')))}/{len(T)}")


# --------------------------------------------------------- anomali skorları
AGG = ["toplam", "sablon_nadir", "sablon_yeni", "servis_", "seviye_", "host_"]


def anomaly_scores(X: pd.DataFrame, fit: np.ndarray) -> pd.DataFrame:
    """`fit`: yalnız öğrenmede kullanılan (olaysız, geçmiş) satırlar."""
    rz = [c for c in X.columns if c.startswith("l_") and c.endswith(f"__rz{C.HOURLY_ROBUST_WIN}")]
    agg = [c for c in rz if c[2:].startswith(tuple(AGG))]
    srv = [c for c in rz if c.startswith("l_servis_")]
    Z = X[rz].fillna(0.0)
    q = Z.loc[fit, srv].quantile(C.CASCADE_Q)
    iso = IsolationForest(n_estimators=300, random_state=C.SEED, n_jobs=1).fit(slog(Z.loc[fit].to_numpy()))
    return pd.DataFrame({"robust_z": Z[agg].max(axis=1),
                         "isolation_forest": -iso.score_samples(slog(Z.to_numpy())),
                         "zincirleme": (Z[srv] > q).sum(axis=1).astype(float)}, index=X.index)


# ------------------------------------------------------- seçim (dondurma) ve test
BASE = ["robust_z", "isolation_forest", "zincirleme"]


def best_run(H: int, pool: str) -> dict:
    R = [json.loads(f.read_text(encoding="utf-8")) for f in sorted(RUNS.glob(f"h{H}__{pool}__*.json"))]
    return max(R, key=lambda r: r["dogrulama_prauc"])


def clean(m: dict) -> dict:
    """JSON için: sonlu olmayan sayılar None, numpy türleri yerleşik türlere."""
    from cloudmon.ttt import jsonable
    return jsonable(m)


def sec() -> None:
    """Kombinasyonu ve uyarı eşiklerini yalnız doğrulamayla seçer ve dondurur."""
    if (OUT / "test.json").exists():
        raise SystemExit("test.json var: test görüldükten sonra seçim değiştirilemez")
    warnings.filterwarnings("ignore")
    X, _, E = data(VAL[1])
    out = {}
    for H in C.FAIL_HORIZONS:
        Y = label(X.index, E["start"], H)
        tr, te = splits(H, X, E)["tam"]
        st = E.loc[E["start"] >= pd.Timestamp(VAL[0]), "start"]
        idx = X.index[te]
        scores = {f"taban_{b}": v for b, v in anomaly_scores(X, tr).loc[te].items()}
        cfg = {}
        for pool in C.FAIL_POOLS:
            b = best_run(H, pool)
            f = feats(H, pool, "tam", b["yontem"], b["k"])
            m = make_model(b["model"], b["parametre"]).fit(X.loc[tr, f], Y[tr])
            scores[f"model_{pool}"] = pd.Series(m.predict_proba(X.loc[te, f])[:, 1], index=idx)
            cfg[f"model_{pool}"] = b
        o = {}
        for name, sc in scores.items():
            sc = sc.to_numpy()
            c, c0 = choose_threshold(idx, sc, st, H), choose_threshold(idx, sc, st, H, sans=False)
            o[name] = {"yapilandirma": cfg.get(name), "esik": None if c is None else c[0],
                       "saatlik_prauc": float(average_precision_score(Y[te], sc)),
                       "olay_prauc": event_prauc(idx, sc, st, H)}
            if c0:
                o[name]["ilk_esik"] = {"esik": c0[0], "dogrulama": c0[1],
                                       "kaydirma": shift_test(idx, sc >= c0[0], st, H)}
            if c:
                al = sc >= c[0]
                o[name].update({"dogrulama": c[1], "kaydirma": shift_test(idx, al, st, H)})
        out[str(H)] = {"taban_oran": float(Y[te].mean()), "n_saat": int(te.sum()), "yontemler": o}
    (OUT / "secim.json").write_text(json.dumps(clean(out), ensure_ascii=False, indent=1), encoding="utf-8")
    show(out, "dogrulama")


def show(out: dict, key: str) -> None:
    for H, o in out.items():
        print(f"\n== H={H} taban oran {o['taban_oran']:.3f}")
        for n, e in o["yontemler"].items():
            m = e.get(key)
            if not m:
                print(f"  {n:24s} uygun eşik yok")
                continue
            lead = m["oncul_sure_medyan_saat"]
            print(f"  {n:24s} PR saat/olay={e['saatlik_prauc']:.3f}/{e['olay_prauc']:.3f} "
                  f"duy={m['yakalanan']}/{m['n_olay']} kes={m['kesinlik'] or 0:.2f} F1={m['f1']:.2f} "
                  f"YA/gün={m['yanlis_alarm_gun']:.2f} öncül={lead if lead is None else round(lead, 1)}s "
                  f"uyarıda={m['uyari_sure_orani']:.2f} rast={e['kaydirma']['rastgele_ortalama']:.2f} "
                  f"p={e['kaydirma']['p']:.3f}")


def prauc_bootstrap(idx, s1, s2, starts, H: int, reps: int = 2000) -> dict:
    """Olaylar üzerinde eşleştirilmiş bootstrap: olay PR-AUC farkı (s1 − s2).
    Her eşikte doğru epizot, öngördüğü ilk olayın ağırlığıyla sayılır; yanlışlar sabittir."""
    W, n = windows(idx, starts, H), len(starts)
    w = np.random.default_rng(C.SEED).multinomial(n, np.full(n, 1 / n), reps).astype(float)
    w = np.vstack([np.ones(n), w])
    first = np.full(len(idx), -1)
    for j in range(n - 1, -1, -1):
        first[W[j, 0]:W[j, 1]] = j

    def curve(sc):
        ap = r0 = np.zeros(len(w))
        for th in thresholds(sc):
            al = sc >= th
            hit = np.array([al[a:b].any() for a, b in W], float)
            tp, fp = np.zeros(n), 0
            for g in episodes(idx, al, H):
                f = first[g][first[g] >= 0]
                if len(f):
                    tp[f[0]] += 1
                else:
                    fp += 1
            t = w @ tp
            r = w @ hit / n
            ap = ap + (r - r0) * np.divide(t, t + fp, out=np.zeros_like(t), where=t + fp > 0)
            r0 = r
        return ap
    d = curve(s1) - curve(s2)
    return {"fark": float(d[0]), "alt_sinir_95": float(np.quantile(d[1:], 0.05)),
            "p": float((np.sum(d[1:] <= 0) + 1) / (reps + 1))}


def detection(X, E, sc: pd.DataFrame, fit: np.ndarray, span) -> dict:
    """Olay SIRASINDA tespit: eşik, öğrenme satırlarının yüzdeliği (zincirlemede ≥ 2 servis)."""
    per = (X.index >= pd.Timestamp(span[0])) & (X.index < pd.Timestamp(span[1]))
    ev = E[(E["start"] >= pd.Timestamp(span[0])) & (E["start"] < pd.Timestamp(span[1]))]
    t, act, out = X.index + HOUR, ongoing(X.index, E), {}
    for n in sc.columns:
        th = 2.0 if n == "zincirleme" else float(sc.loc[fit, n].quantile(C.ANOMALY_Q))
        al = (sc[n] >= th).to_numpy()
        gec = []
        for s, f in zip(ev["start"], ev["end"]):
            h = np.nonzero(al & (t > s) & (X.index <= f))[0]
            gec.append((t[h[0]] - s).total_seconds() / 3600 if len(h) else np.nan)
        dis = per & ~act
        yanlis = len(episodes(X.index[dis], al[dis], 24))
        ok = np.isfinite(gec)
        out[n] = {"esik": th, "n_olay": len(ev), "tespit": int(ok.sum()), "tespit_orani": float(ok.mean()),
                  "medyan_gecikme_saat": float(np.nanmedian(gec)) if ok.any() else np.nan,
                  "olay_disi_uyari_gun": yanlis / (dis.sum() / 24),
                  "tur": ev["event_type"].tolist(), "gecikme": gec}
    return out


def answer(o: dict) -> dict:
    """Önceden yazılan yanıt kuralı (DURUM.md; 2026-12-16 sıkılaştırmasıyla)."""
    m = o["test"]
    k = {"duyarlilik": m["duyarlilik"] >= C.FAIL_MIN_RECALL,
         "yanlis_alarm": m["yanlis_alarm_gun"] <= C.FAIL_MAX_FA_DAY,
         "oncul_sure": bool(np.nan_to_num(m["oncul_sure_medyan_saat"]) >= C.FAIL_MIN_LEAD_H),
         "prauc_tabandan_yuksek": o["prauc_fark"]["alt_sinir_95"] > 0,
         "sanstan_iyi": o["kaydirma"]["p"] < 0.05}
    y = "evet" if all(k.values()) else "kısmen" if k["duyarlilik"] and k["sanstan_iyi"] else "hayır"
    return {"kosullar": k, "yanit": y}


def test() -> None:
    """Dondurulan seçimle eğitim + doğrulamada yeniden eğitim ve TEK test ölçümü."""
    if (OUT / "test.json").exists():
        raise SystemExit("test.json var: test bir kez raporlanır")
    warnings.filterwarnings("ignore")
    D = json.loads((OUT / "secim.json").read_text(encoding="utf-8"))
    X, _, E = data(TEST[1])
    out, saatlik = {}, {}
    for H in C.FAIL_HORIZONS:
        Y = label(X.index, E["start"], H)
        tr, te = rows(X.index, E, (C.FAIL_START, TEST[0]), H), rows(X.index, E, TEST, H)
        ev = E[E["start"] >= pd.Timestamp(TEST[0])]
        st, idx = ev["start"], X.index[te]
        A = anomaly_scores(X, tr)
        scores = {f"taban_{b}": A.loc[te, b].to_numpy() for b in BASE}
        onem = {}
        for pool in C.FAIL_POOLS:
            b = D[str(H)]["yontemler"][f"model_{pool}"]["yapilandirma"]
            s = fit_select(X.loc[tr, pool_cols(pool)], Y[tr], H)["siralar"][b["yontem"]]
            f = s if b["k"] == "tumu" else s[:b["k"]]
            m = make_model(b["model"], b["parametre"]).fit(X.loc[tr, f], Y[tr])
            scores[f"model_{pool}"] = m.predict_proba(X.loc[te, f])[:, 1]
            g = (np.abs(m[-1].coef_[0]) if b["model"] == "lojistik"
                 else m.booster_.feature_importance("gain"))
            onem[f"model_{pool}"] = pd.Series(g / max(g.sum(), 1e-12), index=f).nlargest(15).to_dict()
        o = {}
        for n, sc in scores.items():
            e = D[str(H)]["yontemler"][n]
            r = {"saatlik_prauc": float(average_precision_score(Y[te], sc)) if Y[te].any() else np.nan,
                 "olay_prauc": event_prauc(idx, sc, st, H), "esik": e["esik"], "onem": onem.get(n)}
            if e["esik"] is not None:
                al = sc >= e["esik"]
                r.update({"test": event_metrics(idx, al, st, H), "kaydirma": shift_test(idx, al, st, H),
                          "ilk_kural": {a: v for a, v in event_metrics(idx, al, st, H, bol=False).items()
                                        if a in ("epizot", "yanlis_alarm_gun", "kesinlik", "f1")},
                          "prauc_fark": prauc_bootstrap(idx, sc, scores["taban_robust_z"], st, H)})
            if e.get("ilk_esik"):
                a0 = sc >= e["ilk_esik"]["esik"]
                r["ilk_esik"] = {"test": event_metrics(idx, a0, st, H), "kaydirma": shift_test(idx, a0, st, H)}
            o[n] = r
            saatlik[f"h{H}_{n}"] = pd.Series(sc, index=idx)
        out[str(H)] = {"taban_oran": float(Y[te].mean()), "n_saat": int(te.sum()), "yontemler": o,
                       "olaylar": [{"baslangic": str(a), "tur": b, "oncul_kayitli": bool(pd.notna(c))}
                                   for a, b, c in zip(st, ev["event_type"], ev["precursor_start"])]}
        if H == C.FAIL_HORIZONS[0]:
            out[str(H)]["tespit"] = detection(X, E, A, tr, TEST)
    ana = out[str(C.FAIL_HORIZONS[0])]["yontemler"]["model_log"]
    res = {"ufuklar": out, "S3": answer(ana) if "test" in ana else {"yanit": "hayır", "kosullar": {}}}
    (OUT / "test.json").write_text(json.dumps(clean(res), ensure_ascii=False, indent=1), encoding="utf-8")
    pd.DataFrame(saatlik).to_parquet(OUT / "test_skorlar.parquet")
    show(out, "test")
    print(json.dumps(clean(res["S3"]), ensure_ascii=False))


def tani() -> None:
    """Ek analiz (test sonucu görüldükten SONRA): öncül iz gerçekten var mı? → tani.json"""
    X, _, E = data(TEST[1])
    E = E[E["start"] >= pd.Timestamp(C.FAIL_START)].reset_index(drop=True)
    t = X.index + HOUR
    var = E["precursor_start"].notna().to_numpy()
    gor = np.array([bool(v and ((t > a) & (t <= b)).any())
                    for v, a, b in zip(var, E["precursor_start"], E["start"])])
    tr = rows(X.index, E, TRAIN, 24)
    z = anomaly_scores(X, tr)["robust_z"]
    th = float(z[tr].quantile(C.ANOMALY_Q))
    K = list(range(-6, 4))
    M = np.array([[z.get(s.floor("h") + k * HOUR, np.nan) for k in K] for s in E["start"]])
    sure = (E["start"] - E["precursor_start"]).dt.total_seconds() / 60
    out = {"n_olay": len(E), "oncul_kayitli": int(var.sum()), "saat_sonunda_gorulebilir": int(gor.sum()),
           "tavan_oran": float(gor.mean()), "oncul_medyan_dk": float(sure.median()), "saatler": K, "esik": th,
           **{ad: {"n": int(m.sum()), "medyan_z": np.nanmedian(M[m], axis=0).tolist(),
                   "esik_ustu_oran": np.nanmean(M[m] >= th, axis=0).tolist()}
              for ad, m in (("oncullu", var), ("oncul_yok", ~var))}}
    (OUT / "tani.json").write_text(json.dumps(clean(out), ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(clean(out), ensure_ascii=False))


def anomaly_records(X: pd.DataFrame, when: pd.Timestamp, th: float) -> list[dict]:
    """`when` saatindeki toplu log anomalileri (Aşama 5 girdisi). "artış" yalnız değer önceki
    168 saatin medyanını aşıyorsa yazılır; oran > 1 ve değişim > 0 birlikte sağlanır."""
    W, out = C.HOURLY_ROBUST_WIN, []
    for c in X.columns:
        if not (c.startswith("l_") and c.endswith(f"__rz{W}") and c[2:].startswith(tuple(AGG))):
            continue
        z, seri = float(X.at[when, c]), c[2:].split("__")[0]
        if not z >= th:
            continue
        s = X[f"l_{seri}__deger"]
        med = float(s.loc[when - W * HOUR: when - HOUR].median())
        v = float(s.at[when])
        if v <= med:
            raise ValueError(f"tutarsız anomali: {seri} z={z:.1f} ama değer {v} ≤ medyan {med}")
        out.append({"seri": seri, "deger": v, "onceki_medyan": med, "degisim": v - med,
                    "oran": v / med if med > 0 else None, "z": z, "yon": "artış"})
    return sorted(out, key=lambda r: -r["z"])


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("adim", choices=["deney", "sec", "test", "tani"])
    ap.add_argument("--isler", type=int, default=7)
    a = ap.parse_args()
    {"deney": lambda: deney(a.isler), "sec": sec, "test": test, "tani": tani}[a.adim]()


if __name__ == "__main__":
    main()
