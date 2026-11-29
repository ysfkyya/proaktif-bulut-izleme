# DURUM — Tez İlerleme Dosyası

> Yönergeler §3 gereği: her oturuma bu dosya okunarak başlanır, her aşama sonunda güncellenir.
> Yetkili görev tanımı: `yönergeler.md`. Resmî konu: `Tez Konusu Bildirimi Formu.docx`.

## Şu anki durum
- **Aşama:** Hazırlık (H) TAMAMLANDI — ortam, iskelet, config, eşik kararı.
- **Sıradaki adım:** Aşama 0 — Veri denetimi (yönergeler §4).
- **Onay bekleyen:** Kullanıcı SSH anahtarını GitHub'a ekleyecek → ilk push → yeni klasörde yeni oturum → Aşama 0.

## Tez kimliği
- Başlık (formda onaylı): "Bulut Platformlarında Log ve Metrik Korelasyonuna Dayalı Yapay Zekâ Destekli Proaktif Sağlık ve Kapasite Yönetimi"
- Formdaki iki problem: (1) kapasite tükenme zamanının tahmini, (2) log–metrik korelasyonu ile bozulma/hata artışının önceden tespiti; + SHAP açıklanabilirlik + operasyonel öneri.
- Yönergelerdeki karşılığı: S1 (TTT), S2 (log ablasyonu), S3 (arıza öngörüsü), S4 (LLM öneri).

## Adım planı (yönergeler §4–§12)
| # | Aşama | Çıktı | Durum |
|---|---|---|---|
| H | Hazırlık: proje iskeleti, ortam (venv, lock), git, DURUM.md | çalışan ortam | tamam |
| 0 | Veri denetimi | tanımlayıcı tablolar, genel bakış şekilleri, denetim raporu | — |
| H0/H1 | Hipotezlerin deneyden ÖNCE yazılması (S1–S4) | bu dosyada "Hipotezler" | — |
| 1 | Log ayrıştırma (Drain+regex) ve özellik üretimi | saatlik özellik matrisi, eşleşmeme oranı | — |
| 2 | Özellik seçimi + model × k karşılaştırması | CSV/JSON, tablo, grafik | — |
| 3 | ANA: Eşiğe kalan süre (TTT) [S1, S2] | TTT sonuçları, ablasyon, SHAP | — |
| 3b | (isteğe bağlı) 24 saatlik kısa vadeli tahmin | — | karar bekliyor |
| 4 | Log anomalisi ve arıza öngörüsü [S3] | olay düzeyi P/R/F1, öncül süre | — |
| 5 | LLM öneri katmanı [S4] | results/llm/, olgu tutarlılığı | API anahtarı gerekli |
| 6 | Tekrarlanabilirlik: `make all`, otomatik .tex parçaları | temiz klonda çalışan hat | — |
| 7 | Kod/sonuç dondurma → tez yazımı (bölüm bölüm, her bölüm sonrası derleme) | ≥70 sayfa PDF | LaTeX kurulumu gerekli |
| 8 | Özet/Abstract (en son), kontrol listesi denetimi | — | — |
| 9 | (important.md) makale + ~100 slaytlık sunum | — | sonra |

## Hipotezler (deneylerden önce yazılacak)
_(Aşama 0 sonrasında, Aşama 1'den önce doldurulacak)_

## Açık sorunlar / riskler
1. **Test döneminde eşik aşımı yok (çözüm kararlaştırıldı):** Eski 90/88/85 eşiklerinde bellek ve disk hiç aşılmıyordu. Yeni olay-temelli 85/80/75 eşiklerinde de test döneminde (genişletmeler sonrası; test maks: vCPU %86,3 saatlik, bellek %77,9, disk %68,7) aşım neredeyse yok. Çözüm: S1 kayan başlangıçlı geriye dönük testle tüm zaman çizgisinde değerlendirilir + sabit test ayrıca raporlanır. Eşik seçimi ve aşım sayıları Malzeme ve Yöntem'de yazılır.
2. Kapasite değişikliklerinin tamamı eğitim (11.06.2025, 25.09.2025) ve doğrulama (28.01.2026, 18–20.02.2026, 12.03.2026) dönemlerinde; test döneminde değişiklik yok → doğrulama–test farkı beklenmeli.
3. LaTeX ve pdftotext yok (tez yazımı aşamasında kullanıcıya sorulacak).
4. LLM aşaması için Claude API anahtarı gerekli.

## Karar günlüğü
| Tarih | Karar | Neden |
|---|---|---|
| 2026-11-29 | Veri gerçek Safir Bulut verisi olarak anlatılır | Kullanıcı teyidi |
| 2026-11-29 | Tez ve kod sıfırdan, aşama aşama, her aşama sonunda onayla | Kullanıcı talebi + yönergeler §3 |
| 2026-11-29 | Durum dosyası adı `DURUM.md` | Yönergeler §3 |
| 2026-11-29 | ~~Eşikler 90/88/85~~ → **vCPU %85, bellek %80, disk %75** | Kullanıcı eşiklerin düşürülmesini istedi. Teste bakmadan, yalnız EĞİTİM dönemi olaylarından türetildi: VM oluşturma hataları bellek %80,5–85,5 / vCPU %88–91'de; Ceph siparişleri disk %75'te. Test aşımı verecek kadar düşük eşikler (≈70/74/68) test sızıntısı ve operasyonel anlamsızlık nedeniyle reddedildi. yönergeler.md §8 güncellendi. |
| 2026-11-29 | S1: kayan başlangıçlı geriye dönük test (tüm zaman çizgisi) + sabit test | Test döneminde savunulabilir hiçbir eşikte aşım yok; gerçek aşımlar (2025 May–Haz, Eyl; 2026 Oca) ancak böyle ölçülür. Model seçimi yine yalnız doğrulamada. |
| 2026-11-29 | Veri klasörü `raw/` → `safir-data/` | Yönergelerle birebir uyum |
| 2026-11-29 | log_features.csv ve incidents.csv yalnız çapraz kontrol; özellikler raw_logs'tan, etiketler events.csv'den üretilir | Yöntem baştan sona kontrolümüzde olsun; Drain adımı anlamlı kalsın |
| 2026-11-29 | Python ortamı: apt ile python3.10-venv + pip, projede `.venv`; paket `src/cloudmon` (pip -e) | Kullanıcı tercihi; standart ve hafif |
| 2026-11-29 | Proje klasörü `Tez2` → `proaktif-bulut-izleme-tez` (geçici `~/Tez2` symlink'i var, yeni oturumdan sonra silinebilir) | Kullanıcı talebi |
| 2026-11-29 | git init (yerel); commit yalnız onayla, push yok; safir-data/ .gitignore'da | İzlenebilirlik + kurumsal verinin depoya girmemesi |
| 2026-11-29 | Uzak depo github.com/ysfkyya/proaktif-bulut-izleme (main, herkese açık); kimlik Yusuf Kaya <ysfkyya@gmail.com>; commit'lerde Claude atfı YOK; SSH ssh.github.com:443 | Kullanıcı talebi; port 22 kapalı |
| 2026-11-29 | CV ve Tez Konusu Formu .gitignore'da | Kişisel adres/telefon herkese açık depoya girmesin |
| 2026-11-29 | Bölme: Eğitim 2025-01–12, Doğrulama 2026-01–03, Test 2026-04–06 | Yönergeler §7 |

## Tamamlanan işler
- 2026-11-29: Mevcut tez klasörü ve ham veri incelendi; eski "sentetik" anlatımı `malzemeveyontem.tex`'ten çıkarıldı (eski metin sıfırdan yazımda yeniden ele alınacak).
- 2026-11-29: `yönergeler.md` ve Tez Konusu Bildirimi Formu okundu; adım planı çıkarıldı.
- 2026-11-29 (Hazırlık): `.venv` (Python 3.10; numpy 2.2.6, pandas 2.3.3, scikit-learn 1.7.2, statsmodels 0.15.0, lightgbm 4.7.0, xgboost 3.2.0, catboost 1.2.10, scikit-survival 0.25.0, shap 0.49.1, drain3 0.9.11, anthropic 2.14.0), `requirements-lock.txt`, `pyproject.toml`, `src/cloudmon/config.py` (yollar, seed, dönemler, eşikler), yeni kök `Makefile` (eski cloudmon Makefile'ı değiştirildi), klasörler: src/ tests/ results/{tables,figures,llm} data/{interim,processed} logs/ scripts/.

## Veriden doğrulanmış olgular (safir-data/)
- Dönem: 2025-01-01 00:00 → 2026-06-30 23:00, saatlik 13.104 satır, metrik ve log tablolarında eksik değer yok, zaman ekseni kesintisiz.
- metrics.csv 15 sütun; log_features.csv 26 sayısal sütun; raw_logs.csv.gz 770.410 WARNING/ERROR/CRITICAL satırı (15 kategori; toplamlar log_features ile birebir); events.csv 101 olay (45 incident, 26 degradation, 18 maintenance, 12 change); incidents.csv 71 satır (incident+degradation).
- Kapasite değişiklikleri: 11.06.2025 vCPU 3072→4608, RAM 24576→36864 GB; 25.09.2025 disk 420→560 TB; 28.01.2026 vCPU →6656, RAM →53248; 18–20.02.2026 söküm vCPU →6144, RAM →49152; 12.03.2026 disk →720 TB.
- Altyapı (log host'ları): 3 ctl, 2 api (Eki 2025), 3 net, hesaplama 48 gen-a + 16 gen-b + 16 gen-c.

## Eşik aşım özeti (85/80/75, gün sayısı: günlük ort. / günlük maks.)
- vCPU %85: eğitim 0/~70, doğrulama 0/~2, test 0/1
- Bellek %80: eğitim 0/20, doğrulama 6/20, test 0/0
- Disk %75: eğitim ~50/~52, doğrulama ~35/~37, test 0/0
- (Kesin sayılar Aşama 0 denetim raporunda üretilecek.)

## Ortam notları
- Python 3.10.12, 8 çekirdek, 31 GB RAM, ~15 GB boş disk. Git deposu açıldı; ilk commit atıldı (henüz push edilmedi).
- Eski `cloudmon/` kodu bu dizinde yok (sıfırdan yazılacak).
