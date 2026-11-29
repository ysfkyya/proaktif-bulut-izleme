"""Aşama 1a — Ham OpenStack loglarının Drain ile şablonlara ayrıştırılması.

Adımlar
1. raw_line'dan başlık (zaman, pid, seviye, logger, istek bağlamı) ayıklanır,
   geriye yalnız ileti metni kalır; çok satırlı iletiler tek satıra indirilir.
2. Değişken parçalar maskelenir (UUID, 32 haneli kimlik, IP, host adı, sayı).
3. Drain YALNIZ EĞİTİM dönemi iletileriyle eğitilir. Doğrulama ve test
   satırları yalnız eşleştirilir; eşleşmeyenler -1 ("yeni şablon") alır.
   Böylece model gelecekteki log türlerini önceden görmüş olmaz.
4. Hazır `category` sütunu yalnız karşılaştırma (şablon saflığı) için tutulur;
   `event_id` sütunu (olay etiketi → sızıntı) bu aşamada ATILIR.

Çıktılar: data/interim/logs_parsed.parquet, results/tables/log_sablonlar.csv,
results/log_ayristirma_ozet.json
"""
from __future__ import annotations

import json
import re
import time

import numpy as np
import pandas as pd
from drain3 import TemplateMiner
from drain3.masking import MaskingInstruction
from drain3.template_miner_config import TemplateMinerConfig

from cloudmon import config as C
from cloudmon.audit import period_of

HEADER = re.compile(r"^\S+ \S+ \d+ \w+ \S+ (?:\[[^\]]*\] )?(.*)$", re.S)
HOST_GROUP = re.compile(r"^([a-z]+(?:-[a-z])?)-\d+$")

# Sıra önemlidir: önce uzun/özgül kalıplar, en son genel sayı.
MASKS = [
    (r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}", "UUID"),
    (r"\b[0-9a-f]{32}\b", "HEX"),
    (r"\b\d{1,3}(?:\.\d{1,3}){3}(?::\d+)?\b", "IP"),
    (r"\b(?:cmp-[abc]|ctl|api|net|stor)-\d+\b", "HOST"),
    (r"(?<![\w.])-?\d+(?:\.\d+)?(?:ms|s|MB|GB|TB|%)?(?![\w.])", "NUM"),
]


def extract_message(raw: pd.Series) -> pd.Series:
    msg = raw.str.extract(HEADER)[0]
    return msg.str.replace(r"\s+", " ", regex=True).str.strip()


def make_miner() -> TemplateMiner:
    cfg = TemplateMinerConfig()
    cfg.drain_sim_th = C.DRAIN_SIM_TH
    cfg.drain_depth = C.DRAIN_DEPTH
    cfg.parametrize_numeric_tokens = True
    cfg.masking_instructions = [MaskingInstruction(p, n) for p, n in MASKS]
    return TemplateMiner(config=cfg)


def main() -> None:
    t0 = time.time()
    lg = pd.read_csv(C.RAW_LOGS_CSV)
    lg["timestamp"] = pd.to_datetime(lg["timestamp"], format="%Y-%m-%d %H:%M:%S.%f")
    lg = lg.drop(columns=["event_id"])          # sızıntı: olay etiketinin kendisi
    lg["msg"] = extract_message(lg["raw_line"])
    if lg["msg"].isna().any():
        raise ValueError(f"{int(lg['msg'].isna().sum())} satırın başlığı ayrıştırılamadı")
    lg["host_group"] = lg["host"].str.extract(HOST_GROUP)[0]
    lg["donem"] = period_of(lg["timestamp"])

    miner = make_miner()
    train = (lg["donem"] == "egitim").to_numpy()
    ids = np.full(len(lg), -1, dtype=np.int32)
    t1 = time.time()
    msgs = lg["msg"].to_numpy()
    for i in np.flatnonzero(train):
        ids[i] = miner.add_log_message(msgs[i])["cluster_id"]
    t_train = time.time() - t1
    for i in np.flatnonzero(~train):
        c = miner.match(msgs[i])
        ids[i] = c.cluster_id if c is not None else -1
    lg["template_id"] = ids

    # Şablon tablosu
    tpl = {c.cluster_id: c.get_template() for c in miner.drain.clusters}
    lg["gun"] = lg["timestamp"].dt.floor("D")
    g = lg.groupby("template_id")
    cnt = pd.crosstab(lg["template_id"], lg["donem"]).reindex(columns=list(C.PERIODS), fill_value=0)
    days = lg[lg["donem"] == "egitim"].groupby("template_id")["gun"].nunique()
    tab = pd.DataFrame({
        "sablon": pd.Series(tpl),
        "n_egitim": cnt["egitim"], "n_dogrulama": cnt["dogrulama"], "n_test": cnt["test"],
        "gun_egitim": days,
        "baskin_seviye": g["level"].agg(lambda s: s.value_counts().index[0]),
        "baskin_servis": g["service_group"].agg(lambda s: s.value_counts().index[0]),
        "baskin_kategori": g["category"].agg(lambda s: s.value_counts().index[0]),
        "kategori_safligi": g["category"].agg(lambda s: s.value_counts(normalize=True).iloc[0]),
    })
    tab.loc[-1, "sablon"] = "<eğitimde görülmemiş şablon>"
    tab = tab.fillna({"n_egitim": 0, "n_dogrulama": 0, "n_test": 0, "gun_egitim": 0})
    # Nadir şablon: eğitimde az sayıda günde görülen (çoğu arızaya özgü) şablonlar.
    # Hepsi ayrı özellik olarak KALIR; ayrıca toplamları "nadir" özelliğini oluşturur.
    tab["nadir"] = (tab["gun_egitim"] < C.LOG_TEMPLATE_MIN_DAYS) & (tab.index >= 0)
    tab.index.name = "template_id"
    tab = tab.sort_values("n_egitim", ascending=False)
    C.TABLES.mkdir(parents=True, exist_ok=True)
    tab.reset_index().to_csv(C.TABLES / "log_sablonlar.csv", index=False)

    # Özet
    tr = lg[lg["donem"] == "egitim"]
    sz = tr["template_id"].value_counts()
    pur = tab.loc[sz.index, "kategori_safligi"]
    S = {
        "satir": len(lg),
        "drain": {"sim_th": C.DRAIN_SIM_TH, "depth": C.DRAIN_DEPTH,
                  "maskeler": [n for _, n in MASKS], "egitim_suresi_sn": round(t_train, 1)},
        "sablon_sayisi": len(tpl),
        "nadir_sablon": int(tab["nadir"].sum()),
        "min_gun": C.LOG_TEMPLATE_MIN_DAYS,
        "eslesmeyen_oran": {p: float((lg.loc[lg["donem"] == p, "template_id"] == -1).mean())
                            for p in C.PERIODS},
        "eslesmeyen_satir": {p: int((lg.loc[lg["donem"] == p, "template_id"] == -1).sum())
                             for p in C.PERIODS},
        "agirlikli_kategori_safligi_egitim": float((pur * sz / sz.sum()).sum()),
        "sablon_basina_kategori_sayisi_maks": int(lg[lg.template_id >= 0]
                                                  .groupby("template_id")["category"].nunique().max()),
        "kategori_basina_sablon": lg[lg.template_id >= 0].groupby("category")["template_id"]
                                    .nunique().to_dict(),
        "sure_sn": round(time.time() - t0, 1),
    }
    unk = lg[lg["template_id"] == -1]
    S["eslesmeyen_ornekler"] = (unk["msg"].str.slice(0, 160).value_counts().head(10).to_dict())
    (C.RESULTS / "log_ayristirma_ozet.json").write_text(
        json.dumps(S, ensure_ascii=False, indent=2), encoding="utf-8")

    C.DATA_INTERIM.mkdir(parents=True, exist_ok=True)
    keep = ["timestamp", "host", "host_group", "program", "service_group", "level",
            "template_id", "category", "donem"]
    lg[keep].to_parquet(C.LOGS_PARSED, index=False)
    print(f"tamam: {len(tpl)} şablon ({S['nadir_sablon']} nadir), eşleşmeyen "
          + ", ".join(f"{p} %{100 * v:.2f}" for p, v in S["eslesmeyen_oran"].items())
          + f", {S['sure_sn']} sn")


if __name__ == "__main__":
    main()
