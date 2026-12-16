"""Aşama 3 — açıklanabilirlik: nihai doğrusal model için SHAP değerleri.

Doğrusal bir modelde (bağımsız özellik varsayımıyla) SHAP değeri kapalı biçimdedir:
    φ_j(x) = β_j · (x_j − E[x_j]) = β_j · σ_j · z_j ,
StandardScaler sonrası Ridge'de β_j·σ_j standartlaştırılmış katsayıya, z_j standart girdiye
karşılık gelir. Tahmin adımı her başlangıç ve COEF_HORIZONS ufku için katsayıyı ve z'yi
sakladığından φ yeniden eğitim yapılmadan hesaplanır (birim: günlük değişim hızı).

Özet: başlangıçlar üzerinden ortalama |φ| (genel önem), grup payları (metrik / log /
kapasite / takvim / yapısal takvim) ve özelliklerin seçilme sıklığı.
Kullanım: python -m cloudmon.aciklama
"""
from __future__ import annotations

import glob
import json
from collections import defaultdict

import pandas as pd

from cloudmon import config as C
from cloudmon.asama2 import CAL_COLS
from cloudmon.asama3 import OUT, chosen_pool


def groups() -> dict[str, str]:
    D = pd.read_csv(C.TABLES / "ozellik_sozlugu_gunluk.csv")
    g = dict(zip(D["ozellik"], D["grup"]))
    g.update({c: "takvim_yapisal" for c in CAL_COLS})
    g["ufuk"] = "ufuk"                               # ağaç modellerinde ufuk bir girdidir
    return g


def shap_resource(r: str, pool: str) -> dict:
    G = groups()
    phi = {h: defaultdict(float) for h in C.COEF_HORIZONS}
    sel = defaultdict(int)
    n = 0
    for f in sorted(glob.glob(str(OUT / f"model__{C.FINAL_FAMILY}__{pool}__{r}__*.json"))):
        for _, b in json.loads(open(f, encoding="utf-8").read())["baslangiclar"].items():
            n += 1
            for o in b["ozellikler"]:
                sel[o] += 1
            for h, k in b["katsayilar"].items():
                for o, beta, z in zip(k["ozellik"], k["katsayi"], k["z"]):
                    phi[int(h)][o] += abs(beta * z)
    out = {"kaynak": r, "havuz": pool, "n_baslangic": n, "ufuklar": {}}
    for h in C.COEF_HORIZONS:
        s = pd.Series(phi[h]) / n
        grp = s.groupby(s.index.map(lambda o: G.get(o, "?"))).sum()
        out["ufuklar"][h] = {
            "grup_payi": (grp / grp.sum()).round(4).to_dict(),
            "ilk10": [{"ozellik": o, "ort_mutlak_shap": float(v), "grup": G.get(o, "?"),
                       "secilme_orani": sel.get(o, n) / n if o not in CAL_COLS else 1.0}
                      for o, v in s.sort_values(ascending=False).head(10).items()]}
    so = pd.Series(sel) / n
    out["secilme"] = {"farkli_ozellik": int(len(so)), "her_zaman_secilen": int((so >= 0.999).sum()),
                      "yarisindan_fazla": int((so > 0.5).sum()),
                      "log_ozellik_secilme_payi": float(sum(v for o, v in sel.items() if G.get(o) == "log")
                                                        / max(sum(sel.values()), 1))}
    return out


def main() -> None:
    res = {}
    for r in C.RESOURCES:
        res[r] = {p: shap_resource(r, p) for p in C.POOLS}
        res[r]["secilen_havuz"] = chosen_pool(r)
    (C.STAGE3_DIR / "shap.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    for r in C.RESOURCES:
        for p in C.POOLS:
            o = res[r][p]
            g = o["ufuklar"][30]["grup_payi"]
            print(f"{r:7s} {p:11s} h30 grup payı {g} | ilk 3: "
                  f"{[x['ozellik'] for x in o['ufuklar'][30]['ilk10'][:3]]} | log seçilme payı "
                  f"{o['secilme']['log_ozellik_secilme_payi']:.2f}")


if __name__ == "__main__":
    main()
