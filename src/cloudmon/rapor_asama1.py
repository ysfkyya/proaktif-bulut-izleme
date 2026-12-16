"""Aşama 1 raporu: log ayrıştırma ve özellik havuzu özetleri (otomatik).

Çıktılar: results/asama1_raporu.md, results/tables/ozellik_gruplari_{gunluk,saatlik}.csv,
results/figures/asama1_yeni_sablon.png
"""
from __future__ import annotations

import json

import pandas as pd

from cloudmon import config as C
from cloudmon.sekil import duzenle  # noqa: E402
from cloudmon.audit import PERIOD_TR, fmt, load_events


def group_table(level: str) -> pd.DataFrame:
    D = pd.read_csv(C.TABLES / f"ozellik_sozlugu_{level}.csv")
    D["alt_grup"] = D["temel_seri"].where(D["grup"] != "log",
                                          D["temel_seri"].str.extract(r"^(sablon|servis|seviye|host|toplam)")[0])
    D.loc[(D.grup == "log") & (D.temel_seri.isin(["sablon_nadir", "sablon_yeni"])), "alt_grup"] = "sablon (nadir/yeni)"
    D.loc[D.grup == "metrik", "alt_grup"] = "metrik serisi"
    D.loc[D.grup == "takvim", "alt_grup"] = "takvim"
    D.loc[D.grup == "kapasite", "alt_grup"] = "kapasite"
    t = (D.groupby(["grup", "alt_grup"])
         .agg(temel_seri=("temel_seri", "nunique"), ozellik=("ozellik", "size"),
              donusumler=("donusum", lambda s: ", ".join(sorted(set(x for x in s if isinstance(x, str) and x)))))
         .reset_index())
    t.to_csv(C.TABLES / f"ozellik_gruplari_{level}.csv", index=False)
    return t


def figure_new_templates() -> str:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import matplotlib.dates as mdates

    X = pd.read_parquet(C.FEATURES_DAILY)
    X = X.reindex(columns=["l_sablon_yeni__deger", "l_sablon_nadir__deger"]).fillna(0)   # nadir şablon olmayabilir
    e = load_events()
    fails = e[e["kind"].isin(["incident", "degradation"])]
    fig, axs = plt.subplots(2, 1, figsize=(7.5, 4.2), sharex=True)
    for ax, (c, lab) in zip(axs, [("l_sablon_yeni__deger", "Eğitimde görülmemiş\nşablon (satır/gün)"),
                                  ("l_sablon_nadir__deger", "Nadir şablon\n(satır/gün)")]):
        for p, col in [("dogrulama", "#f2f2f2"), ("test", "#e3e3e3")]:
            a, b = C.PERIODS[p]
            ax.axvspan(pd.Timestamp(a), pd.Timestamp(b), color=col, lw=0, zorder=0)
        for a, b in zip(fails["start"], fails["end"]):
            ax.axvspan(a, b, color="#ec4647", alpha=.2, lw=0, zorder=1)
        ax.plot(X.index, X[c], color="#257de0", lw=1, zorder=2)
        ax.set_ylabel(lab, fontsize=8)
        ax.spines[["top", "right"]].set_visible(False)
        ax.grid(color="#e6e6e6", lw=.6)
    axs[1].xaxis.set_major_formatter(mdates.DateFormatter("%m.%Y"))
    axs[1].text(1, -.3, "Kırmızı bantlar: arıza/bozulma olayları; gri: doğrulama ve test dönemleri.",
                transform=axs[1].transAxes, ha="right", fontsize=8, color="#666666")
    fig.tight_layout()
    f = C.FIGURES / "asama1_yeni_sablon.png"
    duzenle(fig).savefig(f, dpi=150); plt.close(fig)
    return f.name


def main() -> None:
    P = json.loads((C.RESULTS / "log_ayristirma_ozet.json").read_text(encoding="utf-8"))
    F = json.loads((C.RESULTS / "ozellik_ozet.json").read_text(encoding="utf-8"))
    T = pd.read_csv(C.TABLES / "log_sablonlar.csv")
    L = ["# Aşama 1 — Log Ayrıştırma ve Özellik Üretimi Raporu", "",
         "> `make features` ile otomatik üretilir; elle düzenlemeyin.", ""]
    A = L.append
    A("## 1. Drain ile log ayrıştırma")
    A(f"- {fmt(P['satir'])} log satırı; başlık (zaman, pid, seviye, logger, istek bağlamı) ayıklandı, "
      f"değişken parçalar maskelendi: {', '.join(P['drain']['maskeler'])}.")
    A(f"- Drain (benzerlik eşiği {fmt(P['drain']['sim_th'], 1)}, derinlik {P['drain']['depth']}) YALNIZ eğitim "
      f"dönemi satırlarıyla eğitildi → **{P['sablon_sayisi']} şablon**; doğrulama/test satırları yalnız eşleştirildi.")
    A("- Eşleşmeyen (eğitimde görülmemiş şablona düşen) satır oranı: " + ", ".join(
        f"{PERIOD_TR[p]} %{fmt(100 * v, 2)} ({fmt(P['eslesmeyen_satir'][p])} satır)"
        for p, v in P["eslesmeyen_oran"].items()) + ".")
    A(f"- Hazır `category` etiketiyle karşılaştırma: eğitimde satır ağırlıklı şablon saflığı "
      f"%{fmt(100 * P['agirlikli_kategori_safligi_egitim'], 2)}; bir şablon en çok "
      f"{P['sablon_basina_kategori_sayisi_maks']} kategoriye düşüyor. Kategori başına şablon sayısı: "
      + ", ".join(f"{k} {v}" for k, v in P["kategori_basina_sablon"].items()) + ".")
    A(f"- Nadir şablon (eğitimde < {P['min_gun']} farklı gün): {P['nadir_sablon']}. Bunlar çoğunlukla "
      "arızaya özgü iletilerdir; ayrı ayrı özellik olarak tutuldu, ayrıca toplamları `sablon_nadir` serisini oluşturur.")
    A(f"- `event_id` sütunu (olay etiketi) bu aşamada atıldı (sızıntı önlemi). Süre: {fmt(P['sure_sn'], 1)} sn.")
    A("")
    A("### En sık 15 şablon (eğitim)")
    A("| Kimlik | Eğitim | Doğrulama | Test | Seviye | Servis | Şablon |")
    A("|---|---|---|---|---|---|---|")
    for _, r in T[T.template_id >= 0].head(15).iterrows():
        A(f"| {r.template_id} | {fmt(int(r.n_egitim))} | {fmt(int(r.n_dogrulama))} | {fmt(int(r.n_test))} | "
          f"{r.baskin_seviye} | {r.baskin_servis} | `{str(r.sablon)[:90]}` |")
    A("")
    A("### Eğitimde görülmemiş iletilerden örnekler (doğrulama/test)")
    for k, v in P["eslesmeyen_ornekler"].items():
        A(f"- {fmt(int(v))} × `{k[:120]}`")
    A("")

    A("## 2. Aday özellik havuzları")
    A("Satır = zaman adımı; her özellik yalnız o adımın sonuna kadarki veriyi kullanır (ileriye bakan özellik "
      "yok; `tests/test_features.py` veriyi keserek sınar).")
    A("")
    for level, title in [("gunluk", "Günlük havuz (Bileşen 1: kapasite / eşiğe kalan gün)"),
                         ("saatlik", "Saatlik havuz (Bileşen 2: arıza öngörüsü)")]:
        S = F[level]
        g = group_table(level)
        A(f"### {title}")
        A(f"- {fmt(S['satir'])} satır × **{S['ozellik']} özellik**: " + ", ".join(
            f"{k} {v}" for k, v in S["grup"].items()) + ".")
        A(f"- Tüm özelliklerin dolu olduğu ilk zaman: {S['tamamen_dolu_ilk_zaman']} (ısınma: kayan pencereler en az "
          f"%{fmt(100 * C.ROLL_MIN_FRAC, 0)} dolulukla başlar); eğitimde sabit (tek değerli) özellik: "
          f"{S['egitimde_sabit_ozellik']} {S['egitimde_sabit_gruplar']} → Aşama 2'de elenecek.")
        A("")
        A("| Grup | Alt grup | Temel seri | Özellik | Dönüşümler |")
        A("|---|---|---|---|---|")
        for _, r in g.iterrows():
            A(f"| {r.grup} | {r.alt_grup} | {r.temel_seri} | {r.ozellik} | {r.donusumler} |")
        A("")
    A("## 3. Şekiller ve dosyalar")
    A(f"- `results/figures/{figure_new_templates()}` — eğitimde görülmemiş ve nadir şablon sayıları ile olaylar")
    A("- Özellik sözlükleri (her özelliğin Türkçe açıklaması): `results/tables/ozellik_sozlugu_gunluk.csv`, "
      "`results/tables/ozellik_sozlugu_saatlik.csv`")
    A("- Şablon tablosu: `results/tables/log_sablonlar.csv`")
    A("- Matrisler (git dışı, yeniden üretilebilir): `data/processed/features_daily.parquet`, "
      "`data/processed/features_hourly.parquet`")
    (C.RESULTS / "asama1_raporu.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    print("tamam: results/asama1_raporu.md")


if __name__ == "__main__":
    main()
