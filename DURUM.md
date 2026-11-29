# DURUM — Tez İlerleme Dosyası

> Yönergeler §3 gereği: her oturuma bu dosya okunarak başlanır, her aşama sonunda güncellenir.
> Yetkili görev tanımı: `yönergeler.md`. Resmî konu: `Tez Konusu Bildirimi Formu.docx`.

## Şu anki durum
- **Aşama:** Aşama 0 (veri denetimi) TAMAMLANDI — rapor `results/denetim_raporu.md`.
- **Sıradaki adım:** Hipotezlerin (H0/H1) deneylerden önce yazılması → Aşama 1 (log ayrıştırma + özellikler).
- **Onay bekleyen:** — (Aşama 0 onaylandı, açık sorulara Claude karar verdi; hipotezler yazılıyor).

## Tez kimliği
- Başlık (formda onaylı): "Bulut Platformlarında Log ve Metrik Korelasyonuna Dayalı Yapay Zekâ Destekli Proaktif Sağlık ve Kapasite Yönetimi"
- Formdaki iki problem: (1) kapasite tükenme zamanının tahmini, (2) log–metrik korelasyonu ile bozulma/hata artışının önceden tespiti; + SHAP açıklanabilirlik + operasyonel öneri.
- Yönergelerdeki karşılığı: S1 (TTT), S2 (log ablasyonu), S3 (arıza öngörüsü), S4 (LLM öneri).

## Adım planı (yönergeler §4–§12)
| # | Aşama | Çıktı | Durum |
|---|---|---|---|
| H | Hazırlık: proje iskeleti, ortam (venv, lock), git, DURUM.md | çalışan ortam | tamam |
| 0 | Veri denetimi | tanımlayıcı tablolar, genel bakış şekilleri, denetim raporu | tamam |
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
5. **Sızıntı riski (Aşama 0):** raw_logs `event_id` sütunu 140.665 satırda (%18,3) dolu ve 80 olaya bağlı → olay etiketinin kendisi; özellik üretiminde KULLANILMAYACAK. Hazır `category` sütunu yalnız Drain çıktısıyla karşılaştırma için.
6. ~~TTT günlük toplama türü~~ → karar verildi: günlük MAKSİMUM (karar günlüğüne bkz.).
7. Saat dilimi → karar verildi: Türkiye yerel saati (UTC+3, sabit) varsayımı; Sınırlılıklar'da belirtilecek.
8. **"RAM allocation" farkı (yorum kararı verildi, Sınırlılıklar'a yazılacak):** capacity_order kayıtlarında "7 günlük tepe RAM ayırma %84,6 / %85,0 / %84,8", metriklerde aynı pencerede bellek maks. %77,3 / %77,6 / %77,4 (~7 pp sistematik fark) → kayıttaki ölçüt Placement ayırması olabilir. Eşik kararını etkilemez (bellek eşiği CAP olaylarındaki METRİK değerlerinden türetildi) ama tezde açıklanmalı.
9. Disk genişlemelerinin (25.09.2025, 12.03.2026) devreye alma kaydı yok; yalnız ~2 ay önceki siparişler (CHG-003, CHG-008) var.
10. Test döneminde arıza+bozulma yalnız 10 (eğitim 44, doğrulama 17) → S3 test gücü sınırlı; öncül başlangıç yalnız 21/71 olayda dolu.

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
| 2026-11-29 | Denetim modülü `src/cloudmon/audit.py`, `make audit`; rapor otomatik üretilir | Tekrarlanabilirlik (§11): rapordaki her sayı koddan gelir |
| 2026-11-29 | Denetimde betimsel parametreler config'de: yaklaşma bandı 5 pp, robust z > 5, IQR×3 | Yalnız betimleme; model eşiği değildir, sabit sayı kod içinde olmasın |
| 2026-11-29 | raw_logs `event_id` sütunu özellik olarak yasak | Etiket sızıntısı (olay kimliğini doğrudan taşıyor) |
| 2026-11-29 | log_features.csv `total_log_count`/`error_log_ratio` kullanılmaz | Ham logda INFO yok → ham veriden yeniden üretilemez; diğer 24 sütun ham logla birebir eşleşti |
| 2026-11-29 | Aşama 0 onaylandı; sonuç dosyaları (results/) dahil her şey GitHub'a girer | Kullanıcı onayı; results/ yalnız toplulaştırılmış sayılar içerir |
| 2026-11-29 | Alan bilgisi gerektiren açık sorularda Claude gerekçeli karar verir, varsayım olarak işaretler | Kullanıcı bu soruları yanıtlayamayacağını, kararı Claude'a bıraktığını söyledi |
| 2026-11-29 | **TTT günlük MAKSİMUM kullanım üzerinden tanımlanır** (saatlik → günlük maks.) | Kapasite tükenmesi gün içi tepede yaşanır (CAP olaylarında vCPU %86–98,5 saatlik tepe); vCPU günlük ortalamada eşiğe hiç ulaşmıyor → ortalama S1'i vCPU için test edilemez kılar ve riski olduğundan düşük gösterir; p95 ek bir seçim parametresi getirir, maks. operasyonel olarak en yorumlanabilir olanı. Günlük ortalama yalnız duyarlılık analizi olarak raporlanabilir. |
| 2026-11-29 | **Zaman damgaları Türkiye yerel saati (UTC+3, sabit ofset) kabul edilir** | Dosyalarda ofset yok; Avrupa yaz saati geçişlerinde tekrar/boşluk yok (Türkiye 2016'dan beri sabit UTC+3); API yükü 11:00'de tepe, 04:00'te dip — iş saatleri örüntüsü. Metrik, log ve olaylar aynı saat ekseninde olduğundan göreli analizler etkilenmez; yalnız "saat" takvim özelliğinin yorumu bu varsayıma bağlıdır → Sınırlılıklar. |
| 2026-11-29 | **Sipariş kayıtlarındaki "RAM allocation" Placement ayırma oranı olarak yorumlanır; modelde kullanılmaz** | Metrik belleğinden sistematik ~7 pp yüksek (3 kayıtta da); OpenStack'te ayrılmış (allocated) RAM, örneklerin istediği bellek + host rezervidir ve gerçek kullanımdan yüksektir. Eşikler yalnız metriklerden türetildiği için sonuçları etkilemez; tezde varsayım olarak belirtilir. |
| 2026-11-29 | Kapasite değişimleri metriklerden basamak olarak saptanır; 14 gün içinde geri dönen düşüşler "geçici" (host arızası) | Tüm geçici düşüşler compute_host_failure olaylarıyla eşleşti; kalıcı olanlar CHG-002/009/011 ve iki disk genişlemesi |

## Tamamlanan işler
- 2026-11-29: Mevcut tez klasörü ve ham veri incelendi; eski "sentetik" anlatımı `malzemeveyontem.tex`'ten çıkarıldı (eski metin sıfırdan yazımda yeniden ele alınacak).
- 2026-11-29: `yönergeler.md` ve Tez Konusu Bildirimi Formu okundu; adım planı çıkarıldı.
- 2026-11-29 (Hazırlık): `.venv` (Python 3.10; numpy 2.2.6, pandas 2.3.3, scikit-learn 1.7.2, statsmodels 0.15.0, lightgbm 4.7.0, xgboost 3.2.0, catboost 1.2.10, scikit-survival 0.25.0, shap 0.49.1, drain3 0.9.11, anthropic 2.14.0), `requirements-lock.txt`, `pyproject.toml`, `src/cloudmon/config.py` (yollar, seed, dönemler, eşikler), yeni kök `Makefile` (eski cloudmon Makefile'ı değiştirildi), klasörler: src/ tests/ results/{tables,figures,llm} data/{interim,processed} logs/ scripts/.

- 2026-11-29 (Aşama 0): `src/cloudmon/audit.py` + `tests/test_audit.py` (3 test geçti) + `make audit`. Çıktılar: `results/denetim_raporu.md`, `results/denetim_ozet.json`, 14 tablo `results/tables/denetim_*.csv`, 6 şekil `results/figures/denetim_*.png`. config.py'ye PERIODS ve AUDIT_* parametreleri eklendi.

## Veriden doğrulanmış olgular (safir-data/)
- Dönem: 2025-01-01 00:00 → 2026-06-30 23:00, saatlik 13.104 satır, metrik ve log tablolarında eksik değer yok, zaman ekseni kesintisiz.
- metrics.csv 15 sütun; log_features.csv 26 sayısal sütun; raw_logs.csv.gz 770.410 WARNING/ERROR/CRITICAL satırı (15 kategori; toplamlar log_features ile birebir); events.csv 101 olay (45 incident, 26 degradation, 18 maintenance, 12 change); incidents.csv 71 satır (incident+degradation).
- Kapasite değişiklikleri: 11.06.2025 vCPU 3072→4608, RAM 24576→36864 GB; 25.09.2025 disk 420→560 TB; 28.01.2026 vCPU →6656, RAM →53248; 18–20.02.2026 söküm vCPU →6144, RAM →49152; 12.03.2026 disk →720 TB.
- Altyapı (log host'ları): 3 ctl, 2 api (Eki 2025), 3 net, hesaplama 48 gen-a + 16 gen-b + 16 gen-c.
- (Aşama 0) metrics: eksik saat 0, tekrar 0, yüzde = kullanılan/kapasite (maks. fark 0,009 pp); kaynak kullanım sütunlarında aykırı değer yok; aykırılar API gecikmesi (%1,8), hata oranı (%2,5), API isteği (%0,4) — olay dönemleriyle örtüşüyor.
- (Aşama 0) Ölçek: API istek 68 bin–296 bin/saat (maks/min 4,3), gecikme 72–1.904 ms (26,6×), hata oranı %0,006–%44,1 (7.475×) → mutlak eşik anlamsız, göreli/öğrenilmiş eşik zorunlu.
- (Aşama 0) raw_logs: 770.410 satır, WARNING 596.099 / ERROR 174.243 / CRITICAL 68; logsuz saat 0; saatlik 13–3.825 satır (medyan 41); 24 log_features sütunu ham logla saat saat birebir.
- (Aşama 0) events: 71 arıza+bozulma (eğitim 44 / doğrulama 17 / test 10), 9 capacity_exhaustion (4 eğitim May–Haz 2025, 5 doğrulama Oca 2026; test'te yok); bakımla çakışan arıza 5; incidents.csv = events arıza+bozulma kümesi.

## Eşik aşım özeti (85/80/75) — Aşama 0'da kesinleşti (`denetim_esik_asimlari.csv`)
| Kaynak | Dönem | Saat ≥ eşik | Gün (ort. ≥ eşik) | Gün (maks. ≥ eşik) | Maks. % |
|---|---|---|---|---|---|
| vCPU | eğitim / doğrulama / test | 333 / 7 / 3 | 0 / 0 / 0 | 69 / 3 / 1 | 98,5 / 86,3 / 86,3 |
| Bellek | eğitim / doğrulama / test | 135 / 205 / 0 | 0 / 6 / 0 | 20 / 20 / 0 | 84,1 / 87,2 / 77,9 |
| Disk | eğitim / doğrulama / test | 1448 / 1094 / 0 | 61 / 45 / 0 | 64 / 49 / 0 | 82,4 / 80,1 / 68,7 |
- Aşım epizotları (günlük maks.): vCPU 27 (24 eğitim, 2 doğrulama, 1 test), bellek 10 (6 eğitim, 4 doğrulama), disk 4 (3 eğitim, 1 doğrulama).
- vCPU günlük ORTALAMADA eşiğe hiç ulaşmıyor (en yüksek günlük ort. < %85); aşımlar gün içi tepelerde.

## Ortam notları
- Python 3.10.12, 8 çekirdek, 31 GB RAM, ~15 GB boş disk. Git deposu açıldı; ilk commit GitHub'a push edildi (main).
- Eski `cloudmon/` kodu bu dizinde yok (sıfırdan yazılacak).
