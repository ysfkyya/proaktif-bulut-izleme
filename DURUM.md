# DURUM — Tez İlerleme Dosyası

> Yönergeler §3 gereği: her oturuma bu dosya okunarak başlanır, her aşama sonunda güncellenir.
> Yetkili görev tanımı: `yönergeler.md`. Resmî konu: `Tez Konusu Bildirimi Formu.docx`.

## Şu anki durum
- **2026-12-16 SON DURUM:** Kullanıcı "eksik kısımları ilerlet" dedi. (1) Giriş/Tezin Düzeni güncellemesi yapılmış (commit yapıldı). (2) Aşama 3 tasarımında olup yapılmadığı fark edilen RSF/Cox (doğrudan TTT, tamamlayıcı) yazıldı: `src/cloudmon/sagkalim.py`, `tests/test_sagkalim.py`. İlk koşunun COX sonuçları GEÇERSİZ: scikit-survival'ın temel tehlike hesabı yuvarlama nedeniyle negatif değer (S > 1) veriyordu → log ölçeğinde kararlı hesapla düzeltildi. Düzeltilmiş koşu TAMAM: MAE (gün) Cox/RSF vCPU 34,7/38,1 (Ridge 43,0), bellek 32,6/38,9 (33,0), disk 15,0/27,8 (21,0); yanlış alarm çok yüksek (Cox %38/%60/%78, RSF %84/%94/%100), doğrulama C-indeksi 0,93–0,99 testin bütününde 0,25–0,78'e düşüyor. S1/S2 yanıtları ve Ridge ana sonucu DEĞİŞMEDİ. Teze eklendi (§3.9.3, §4.8.10, 3 kaynak Crossref'ten doğrulandı), `make asama3` eklendi. Commit yapıldı (push kullanıcıda). **Sıradaki: Aşama 4 (S3).** Not: test öncesi yalnız 17 olayda öncül başlangıç kayıtlı → recall ≥ 0,5 güç olabilir. ICNES 2026 son başvurusu (13.12.2026) geçti.
- **2026-12-04 SON DURUM:** Aşama 3 tez metni teze bağlandı ve derlendi (PDF 76 sayfa, 0 ek hatası, yeni bölümlerde taşma yok): Malzeme ve Yöntem §3.9 `ttt_yontem.tex`, Bulgular §4.8 `bulgular_ttt.tex` (11 alt bölüm, Tablo 4.8–4.18, Şekil 4.3). **Sıradaki:** Giriş taslak notu + Tezin Düzeni güncellemesi (Aşama 3) → kullanıcı okuması → Aşama 3 kapanışı ve commit (kullanıcı) → Aşama 4 (S3).
- **Aşama:** Aşama 2 TAMAM (v2; 2026-12-02). **Aşama 3 BAŞLADI (2026-12-03)**: tasarım onaylandı. Kullanıcının kod+tez incelemesi sürüyor; biçim düzeltmeleri (Açık sorunlar #11) inceleme notlarıyla birlikte yapılacak.
- **v2 sonucu (doğrulama MASE, en iyi kombinasyon / ETS):** vCPU 0,767 (Ridge) / 0,675; bellek 0,655 (CatBoost) / 0,655; disk 0,532 (Ridge) / 0,534. v1→v2: eşleşen 480 deneyin %86'sında iyileşme; medyan vCPU 1,263→0,946, bellek 1,078→0,816, disk 0,795→0,856 (disk kötüleşti: haftalık döngü yok, hafta sonu sapması %0,1; ağaç modelleri ek girdilere aşırı uydu). vCPU'da ETS farkı h7/h14'te (h1 ve h30'da eşit) → yeniden kestirim varsayımı Aşama 3'te sınanacak.
- **Nihai model ailesi: Ridge** (önceden belirlenen kural: kaynak başına en iyi MASE ortalaması; Ridge 0,659, Lasso 0,668).
- **Aşama 3 tasarımı (2026-12-03 ONAYLANDI; diğer 4 aile ek tablo olarak hesaplanacak):** kayan başlangıç 15.07.2025–veri sonu, her gün yeniden eğitim (seçim dahil), Aşama 2 ayarları sabit, ufuk başına Ridge 1–90, ilk kesişim = TTT; ortak kayan konformal aralık (%80/%95) + trend için blok bootstrap; başlangıçta eşik zaten aşılmışsa TTT değerlendirmesinden çıkar; sansürsüz başlangıç vCPU 236 / bellek 98 / disk 98 ama bağımsız aşım olayı az (bellek 2025-12/2026-01, disk 2025-07, 2026-01) → olay olay tablo + sınırlılık. Açık soru: diğer 4 aile TTT ek tablosu olarak (ağaçlar haftalık yeniden eğitim) hesaplansın mı? Önceki kısa özet — Ridge ile kayan başlangıçlı (her başlangıçta yeniden eğitim) kullanım/TTT tahmini; S1 karşılaştırması en iyi trend (doğrusal/Theil–Sen) ile, ETS ek taban çizgisi; S2 ablasyonu (yalnız metrik vs metrik+log, aynı protokol); SHAP; RSF/Cox tamamlayıcı.
- **Tez:** Başarı Ölçütü (MASE) alt bölümü genişletildi: neden MAE/RMSE/MAPE değil, payda seçimi (yalnız eğitim, ufuk başına; MASE paydası tablosu), yorum, doğrulamada naifin >1 olması, h ∈ {1,7,14,30} gerekçesi. PDF 56 sayfa. v1/v2 anlatımı Bulgular §4.5–4.5.1'e, takvim girdileri Malzeme ve Yöntem §3.7.1'e eklendi; PDF 54 sayfa, 0 ek hatası. Commit yapıldı (2026-12-02, push kullanıcıda).

## Arka plan koşuları (kullanıcı "devam edelim" deyince ÖNCE buraya bak)
- **Aşama 3 tahmin koşusu TAMAM (2026-12-03, 19 dk, 234/234, 0 hata):** `python -m cloudmon.asama3 tahmin --isler 8` → `results/asama3/tahmin/*.parquet|json`. Ek tablo (diğer 4 aile): `... tahmin --ek` (156 iş, henüz başlatılmadı). İlerleme: `make durum`.
- **TTT değerlendirmesi TAMAM (ilk sonuç):** `python -m cloudmon.ttt` (~3 dk) → `results/asama3/ttt_sonuclar.json`, `ttt_baslangic_<kaynak>.csv`. Önceden belirlenen kurallarla yanıtlar: **S1 = kısmen** (yalnız vCPU: MAE 43,0 vs Theil–Sen 52,4 gün, p_Holm 0,003, güvenilirlik de sağlandı; bellek: Ridge 33,0 vs Theil–Sen 30,3, anlamsız; disk: 21,0 vs doğrusal 22,4, p_Holm 0,11). **S2 = hayır** (log katkısı TTT'de ve DM h1/7/30'da anlamlı değil). Ortak bulgu: bütün yöntemler sistematik GEÇ (geç oranı 0,79–1,00, medyan hata +13…+57 gün) — aşımlar trendle değil sıçramalarla geliyor (vCPU günlük tepe; bellek Ara 2025–Oca 2026). Konformal %80 kapsama nominalin altında (vCPU 0,64, bellek 0,31, disk 0,43; trend bootstrap 0,61/0,59/0,48) → hata dağılımı durağan değil (kapasite değişimleri). C-index: disk ~0,85, bellek Theil–Sen 0,69 > Ridge 0,53. Kullanım MASE (h1/7/30/90) vCPU Ridge 0,48/1,08/0,40/0,61, ETS'e yakın. NOT: sonuçlar henüz kullanıcıyla yorumlanmadı; hipotez sonrası ayar YAPILMAYACAK (önceden kayıt), bulgular tartışmada.
- **Ek aileler TTT'ye katıldı (2026-12-04):** ek koşu 156/156 bitti; `ttt`, `ileri`, `aciklama`, `rapor_asama3` yeniden koşuldu (`tablo_asama3_ek.tex` güncel). S1/S2 yanıtları DEĞİŞMEDİ (testler yalnız Ridge ile). TTT MAE (gün) en iyiler: vCPU XGBoost 32,3 / CatBoost 34,0 (Ridge 43,0, Theil–Sen 52,4); bellek CatBoost 21,5 (Theil–Sen 30,3, Ridge 33,0); disk CatBoost 16,1 / LightGBM 16,3 / XGBoost 16,4 (Theil–Sen 17,9, Ridge 21,0). AMA ağaçların üstünlüğü daha iyi kullanım tahmininden gelmiyor: h90 kullanım MASE'si vCPU'da 2,4–2,9 (Ridge 0,61); ağaçlar daha oynak/yukarı taşan tahminle eşiği daha erken kesiyor → geç oranı düşük (0,67–0,79), erken oranı ve sansürlü başlangıçta yanlış alarm yüksek (vCPU 0,33–0,42, bellek CatBoost 0,49; Ridge 0,01/0,30), "30 gün içinde aşım" uyarı isabeti vCPU'da 0,48–0,53 (Ridge 0,86). Disk istisna: ağaçlar yanlış alarm 0–0,14 ile hem daha doğru hem güvenilir. Yorum: tüm yöntemler sistematik geç olduğundan yukarı yanlı/gürültülü tahmin TTT MAE'sini düşürüyor (yanlılık telafisi), bu model üstünlüğü olarak sunulmaz.
- **Son günden (30.06.2026) bütün yöntemlerin tahmini (2026-12-04, kullanıcı isteği):** `ileri.py` → `ileri_tahmin.json` içinde `tum_yontemler` (her yöntem son günde aynı ayarla yeniden eğitilir/kestirilir; kendi geriye dönük hatalarıyla konformal %80/%95; trendlere ek blok bootstrap). Tez tablosu `uretilen/tablo_asama3_ileri_tum.tex` (henüz bölüme bağlanmadı), CSV `results/tables/asama3_ileri_tum.csv`. Ridge ana sonucu değişmedi. Sonuç (gün): vCPU Ridge >90, Ridge+log 90, Lasso/LightGBM/trend/ETS >90, XGBoost ve CatBoost 6 (06.07.2026; ikisi de geçmişte %37–42 yanlış alarm); bellek tüm öğrenen modeller 28–34 (28.07–03.08.2026), Theil–Sen 41, ETS 48, doğrusal 61; disk Ridge 79–80 (17–18.09.2026), diğerleri >90 (alt sınırlar 52–64).
- **>>> KONTROL NOKTASI (2026-12-03 ~23:40) — SABAH "devam edelim" DENİNCE BURADAN <<<**
  - Kullanıcı gece için şunu istedi: acele etmeden, güvenilirliği özenle ele alarak Aşama 3'ü bitir ve tezi KOÜ biçimine uygun yaz; commit'i sabah kullanıcı atacak.
  - **Bekleyen commit (kullanıcı atacak):** 1. commit stage'de hazırdı (Aşama 3 tahmin + ttt); izin denetleyicisi Claude'un commit atmasını engelledi. Sabah `git status` ile bak; gece yapılanlar da eklenecek (tek ya da iki commit).
  - **Tamamlananlar:** (1) ana tahmin koşusu 234/234; (2) `ttt.py` — S1 güvenilirlik kapsaması artık İKİ aralığın da bulunduğu ORTAK başlangıçlarda karşılaştırılıyor (önceki sürüm farklı başlangıç kümelerini karşılaştırıyordu → düzeltildi); ek (sonradan, hipotez dışı) güvenilirlik analizi: gerçek TTT dilimlerine göre (1–7, 8–30, 31–60, 61–90) MAE/geç oranı ve "w gün içinde aşım" uyarısının isabet/yakalama oranı (w = 7, 14, 30); (3) `ileri.py` — son günden (30.06.2026) operasyonel tahmin → `results/asama3/ileri_tahmin.json` (Ridge: vCPU >90 gün, bellek 34 gün = 03.08.2026, disk 80 gün = 18.09.2026; trend uzatması vCPU 232 gün); (4) `aciklama.py` — doğrusal SHAP (φ = β·z) → `results/asama3/shap.json` (h30 log payı metrik+log havuzunda vCPU %10, bellek %18, disk %24); (5) `rapor_asama3.py` — tez makroları `uretilen/asama3.tex` + `tablo_asama3_*.tex` (sayilar, ttt, mase, kapsama, s1, s2, olay, ileri, shap, ek) + şekil `asama3_ttt_zaman.png` (kalın/italik yok); (6) `kaynaklar-tez.bib`'e 9 kaynak eklendi (vovk2005, angelopoulos2023, gibbs2021, stankeviciute2021, harrell1982, holm1979, hoerl1970, efron1993, cawley2010); (7) birim testleri 16/16.
  - **Doğrulama kontrolü (güvenilirlik):** kayan testin doğrulama dönemindeki MASE'si ETS ve naifte Aşama 2 ile BİREBİR aynı (hat doğru); Ridge'de yakın (vCPU 0,768 vs 0,767), bellekte 0,793 vs 0,678 → Aşama 2'deki seçim yanlılığı (160 ayardan doğrulamada en iyisi seçildi; cawley2010) — tezde anlatılacak.
  - **Arka planda çalışan:** ek aileler `python -m cloudmon.asama3 tahmin --ek --isler 7` (156 iş; `make durum` ile bak; log `logs/asama3_ek.out`). Bitince: `python -m cloudmon.ttt && python -m cloudmon.ileri && python -m cloudmon.aciklama && python -m cloudmon.rapor_asama3` (ttt ek aileleri dosyaları tamsa otomatik ekler).
  - **[2026-12-04 YAPILDI: bağlandı ve derlendi]** Yazılan tez metni: `kou-fbe-latex-tez/bolumler/yeni/ttt_yontem.tex` — Malzeme ve Yöntem için "Eşiğe Kalan Süre Tahmini ve Değerlendirme Protokolü" bölümünün TAM taslağı (TTT tanımı, kayan başlangıç, konformal/bootstrap aralık, ölçütler + ek analiz, S1/S2 testleri, ileri tahmin, SHAP; 7 denklem). DİKKAT: henüz `malzemeveyontem.tex` sonuna `\input{bolumler/yeni/ttt_yontem.tex}` eklenmedi ve `tez.tex`'e `\input{uretilen/asama3.tex}` eklenmedi → ilk iş bu ikisi + `make tez`.
  - **TTT değerlendirmesi yeniden koşuldu (23:4x, ortak başlangıç kapsaması + ek analiz):** S1 = kısmen (yalnız vCPU iki ölçütü sağlıyor; ortak başlangıçlarda %80 kapsama vCPU model 0,64 / trend 0,57; bellek 0,31 / 0,60; disk 0,43 / 0,39), S2 = hayır — önceki yanıtlar değişmedi. Ek analizden tezde vurgulanacak bulgu: vCPU'da trend ve ETS "30 gün içinde aşım" uyarısını HİÇ vermiyor (yakalama 0), Ridge ise %23 yakalıyor ve uyarılarının %86'sı doğru; bütün yöntemlerin hatası en çok 8–60 gün diliminde, 1–7 gün diliminde bellek/diskte 5–6 gün.
  - **[2026-12-04 büyük bölümü YAPILDI; kalan: Giriş notu + Tezin Düzeni]** Sıradaki (sabah kontrol et): tez metni — Malzeme ve Yöntem'e yeni bölüm "Eşiğe Kalan Süre Tahmini ve Değerlendirme Protokolü" (tanımlar + denklemler, kayan başlangıç, konformal/bootstrap aralık, ölçütler, S1/S2 testleri, ileri tahmin, SHAP); Bulgular'a yeni bölüm (başlangıç sayıları, TTT doğruluğu + şekil, aşım öncesi davranış/olay tablosu, aralık güvenilirliği, hipotez testleri, seçim yanlılığı, log/SHAP, ek aileler, ileri tahmin); Giriş taslak notu ve Tezin Düzeni güncellemesi. Yeni metinde KOÜ kuralları: başlık dışı kalın/italik yok, açıklama sonu nokta yok, "Denklem (3.x)" atfı, madde listesi yok, taşma yok. Sonra `make tez` + kenar boşluğu ölçümü + `scripts/ek_denetimi.py`.
  - Eski metindeki biçim hataları (Açık sorunlar #11) kullanıcının inceleme notlarıyla birlikte düzeltilecek — gece DOKUNULMAYACAK.
- Durum komutu: `make durum` (= `.venv/bin/python -m cloudmon.durum`) — biten/toplam, kalan süre, hata sayısı.
- Aşama 2 deneyleri v2: `nohup setsid .venv/bin/python -m cloudmon.asama2 deney --isler 8` (2026-11-30 ~10:50 başlatıldı; v1 2026-11-29'da); çıktı `logs/asama2_deney.out`, kayıt `logs/asama2.log`, biten iş işaretleri `logs/asama2/*.done`, sonuçlar `results/asama2/runs/*.json`. Yarıda kalırsa aynı komut kaldığı yerden devam eder.
- Taban çizgileri: 18/18 TAMAM (düzeltme sonrası SARIMA: vCPU 0,771 / bellek 1,525 / disk 0,702, başarısız kestirim 2/2/0) (2026-11-29, `nohup nice -n 10 .venv/bin/python -m cloudmon.taban > logs/taban.log`; eski dosyalar `results/asama2/taban_eski/`) → iş başına `results/asama2/taban/*.json` (18 iş, kaldığı yerden devam), birleşik `results/asama2/taban.json`. ETS/SARIMA her başlangıçta yeniden kestirildiği için ~1,5 saat. İlk koşu 89 dk sonra SARIMA/ETS "LU decomposition error" ile çökmüş, hiçbir sonuç yazılmamıştı.
- Seçim önbelleği tamam: `results/asama2/secim/*.json` (24 dosya).

## Mezuniyet şartı: yayın (2026-12-03 araştırıldı)
- Kaynak: KOÜ FBE Uygulama Esasları (2026 PDF) Md. 16.4; tezli YL süreç akış şeması. Tez teslimi/savunma için şunlardan BİRİ: **sunulmuş bildiri** (bildiri kitabında özet ya da tam metin, danışman seçer; öğrenci ilk isim, danışman yazar; yüz yüze ya da çevrimiçi; katılım belgesi şart) / makale (yayımlanmış ya da DOI'li kabul) / patent başvurusu. Bütün yayınlar "Kocaeli Üniversitesi Fen Bilimleri Enstitüsü" adresli. Benzerlik: tek kaynak ≤ %3, toplam ≤ %20 (tezden üretilen yayınlar hariç). Diğer: ≥ 7 ders + seminer, ≥ 120 AKTS, 4–6 yarıyıl, savunmadan sonra 2 ay içinde teslim.
- `referanslar/important.md` "makale" diyor; yönetmeliğe göre bildiri yeterli.
- Aday kongre: **ICNES 2026** (11th Int. Conf. on Natural and Engineering Sciences; 26–27.12.2026, çevrimiçi, ücretsiz; özet/tam metin son tarih 13.12.2026; "Systems and Software Engineering" başlığı var; kurullarda ~12 KOÜ öğretim üyesi). Açık: katılım belgesi verilip verilmediği (icnes41@gmail.com'a sorulacak). Danışman onayı gerekli. MEETCON-Future (9–11.12.2026 Gaziantep, 2000 TL, özet son tarihi 04.12) önerilmedi: süre 1 gün, ticari kongre ağı, KOÜ bağı yok.
- Durum: kullanıcı "aklımızda olsun" dedi; karar danışmanla verilecek. Onay gelirse Aşama 2 sonuçlarından İngilizce özet hazırlanacak.

## Tez kimliği
- Başlık (formda onaylı): "Bulut Platformlarında Log ve Metrik Korelasyonuna Dayalı Yapay Zekâ Destekli Proaktif Sağlık ve Kapasite Yönetimi"
- Formdaki iki problem: (1) kapasite tükenme zamanının tahmini, (2) log–metrik korelasyonu ile bozulma/hata artışının önceden tespiti; + SHAP açıklanabilirlik + operasyonel öneri.
- Yönergelerdeki karşılığı: S1 (TTT), S2 (log ablasyonu), S3 (arıza öngörüsü), S4 (LLM öneri).

## Tezin üç ana bileşeni ↔ yönergelerdeki aşamalar
Kullanıcının tez tasarımı üç bileşenden oluşur; "Aşama" numaraları yönergelerdeki iş adımlarıdır (karışmasın diye ayrı adlandırılır).
| Bileşen | Soru | Yönergeler aşamaları |
|---|---|---|
| ortak hazırlık | — | Aşama 0 (veri denetimi), Aşama 1 (log ayrıştırma + metrik/log özellik üretimi) |
| **Bileşen 1 — Kapasite tahmini (eşiğe kalan gün)** | S1, S2 | Aşama 2 (özellik + model seçimi), Aşama 3 (TTT, ablasyon, SHAP) |
| **Bileşen 2 — Loglardan arıza/hata öngörüsü (erken uyarı)** | S3 | Aşama 4 (anomali + sonraki H saatte arıza sınıflandırması) |
| **Bileşen 3 — LLM ile proaktif öneri** | S4 | Aşama 5 (Bileşen 1–2 çıktıları → LLM → öneriler; kural motoruyla kıyas) |

## Adım planı (yönergeler §4–§12)
| # | Aşama | Çıktı | Durum |
|---|---|---|---|
| H | Hazırlık: proje iskeleti, ortam (venv, lock), git, DURUM.md | çalışan ortam | tamam |
| 0 | Veri denetimi | tanımlayıcı tablolar, genel bakış şekilleri, denetim raporu | tamam |
| H0/H1 | Hipotezlerin deneyden ÖNCE yazılması (S1–S4) | bu dosyada "Hipotezler" | tamam (onaylandı) |
| 1 | Log ayrıştırma (Drain+regex) ve özellik üretimi | saatlik özellik matrisi, eşleşmeme oranı | tamam (onay bekliyor) |
| 2 | Özellik seçimi + model × k karşılaştırması | CSV/JSON, tablo, grafik | tamam (v2; aile Ridge) |
| 3 | ANA: Eşiğe kalan süre (TTT) [S1, S2] | TTT sonuçları, ablasyon, SHAP | — |
| 3b | (isteğe bağlı) 24 saatlik kısa vadeli tahmin | — | karar bekliyor |
| 4 | Log anomalisi ve arıza öngörüsü [S3] | olay düzeyi P/R/F1, öncül süre | — |
| 5 | LLM öneri katmanı [S4] | results/llm/, olgu tutarlılığı | API anahtarı gerekli |
| 6 | Tekrarlanabilirlik: `make all`, otomatik .tex parçaları | temiz klonda çalışan hat | — |
| 7 | Kod/sonuç dondurma → tez yazımı (bölüm bölüm, her bölüm sonrası derleme) | ≥70 sayfa PDF | LaTeX kurulumu gerekli |
| 8 | Özet/Abstract (en son), kontrol listesi denetimi | — | — |
| 9 | (important.md) makale + ~100 slaytlık sunum | — | sonra |

## Hipotezler (deneylerden ÖNCE yazıldı: 2026-11-29, Aşama 0 sonrası, hiçbir model çalıştırılmadan)
Genel: anlamlılık düzeyi α = 0,05; üç kaynak (vCPU, bellek, disk) için yapılan testlerde Holm düzeltmesi.
Ardışık başlangıçların hataları otokorelasyonlu olduğundan fark testleri blok bootstrap (blok = 30 gün,
2000 yineleme, seed 42) ile yapılır; ufuk bazlı karşılaştırmalarda Diebold–Mariano (HLN). Yanıt kuralı her
soru için aşağıdadır; sonuç ne çıkarsa çıksın "evet / hayır / kısmen" olarak yazılır.

### S1 — Eşiğe kalan süre (TTT), basit trendden daha doğru ve güvenilir mi?
- Tanım: günlük MAKSİMUM kullanım; gerçek TTT = mutlak kullanımın, başlangıçtaki kurulu kapasite × eşiği ilk aştığı güne kadar geçen gün (≤ 90); aşılmazsa sansürlü.
- Karşılaştırma: doğrulamada seçilen TEK model vs en iyi basit trend taban çizgisi (doğrusal ya da Theil–Sen; hangisinin "en iyi" olduğu da doğrulamada belirlenir).
- H0: Modelin TTT mutlak hata ortalaması (MAE, gün) taban çizgisininkinden küçük değildir.
- H1: Modelin TTT MAE'si taban çizgisininkinden küçüktür (tek yönlü, blok bootstrap güven aralığının üst sınırı < 0).
- Güvenilirlik ölçütü (önceden belirlendi): %80 aralığın ampirik kapsamı ile 0,80 arasındaki mutlak fark taban çizgisininkinden küçük ve geç tahmin oranı taban çizgisininkinden yüksek değil.
- Değerlendirme kümesi: tüm zaman çizgisinde kayan başlangıçlı geriye dönük test (sansürsüz başlangıçlar MAE; sansürlüler C-index) + sabit test dönemi ayrıca.
- Yanıt: evet = doğruluk H1 kabul + güvenilirlik ölçütü sağlandı (en az iki kaynakta, diğerinde kötüleşme yok); kısmen = yalnız biri ya da yalnız bazı kaynaklarda; hayır = hiçbiri.
- Önceden bilinen sınırlılık: test döneminde bellek/disk aşımı yok, vCPU yalnız 1 gün → sabit testte TTT çoğunlukla sansürlü; S1'in ana kanıtı kayan başlangıçlı testtir.

### S2 — Log özellikleri metrik tabanlı tahmine anlamlı katkı sağlar mı? (ablasyon)
- Koşullar: yalnız metrik vs metrik+log; AYNI model ailesi, AYNI seçim protokolü (k ∈ {25, 50, 100, tümü}, aynı arama bütçesi).
- H0: Metrik+log koşulunun hatası yalnız metrik koşulununkinden küçük değildir.
- H1: Metrik+log koşulunun hatası daha küçüktür.
- Testler: kullanım tahmininde 1, 7, 30 gün ufuklarında DM (HLN, tek yönlü); TTT MAE farkı için blok bootstrap.
- Yanıt: evet = en az iki kaynakta TTT MAE'de anlamlı iyileşme ya da en az iki ufukta anlamlı DM; kısmen = tek kaynak/ufukta anlamlı; hayır = hiçbirinde. Ek kanıt: seçilen özellikler içindeki log payı ve SHAP payı (yorum için, karar ölçütü değil).

### S3 — Ham loglardan, kabul edilebilir yanlış alarmla arıza öncesi erken uyarı kurulabilir mi?
- Hedef olaylar: events.csv incident + degradation (71; eğitim 44 / doğrulama 17 / test 10). Bakım ve değişiklikler hedef değildir. capacity_exhaustion dahil; onsuz sonuç duyarlılık analizi olarak ayrıca raporlanır.
- Ana ufuk H = 24 saat (6 ve 72 saat ikincil). Bir olay, başlangıcından önceki H saat içinde (başlangıçtan önce) en az bir uyarı varsa "önceden yakalanmış" sayılır.
- Kabul edilebilir yanlış alarm (önceden belirlendi): günde en çok 1 yanlış alarm epizodu (ardışık uyarı saatleri tek epizot sayılır).
- H0: Modelin olay düzeyi PR-AUC değeri robust z-skor (medyan–MAD) taban çizgisininkinden büyük değildir ve yanlış alarm ≤ 1/gün koşulunda olay düzeyi duyarlılık (recall) < 0,5'tir.
- H1: Yanlış alarm ≤ 1/gün koşulunda olay düzeyi recall ≥ 0,5, medyan öncül süre ≥ 1 saat ve PR-AUC taban çizgisinden yüksek (olaylar üzerinde bootstrap).
- Eşik ve hiperparametre eğitim+doğrulamada; test bir kez.
- Yanıt: evet = H1'in üç koşulu; kısmen = recall ≥ 0,5 ancak yanlış alarm ya da öncül süre koşulu sağlanmıyor, ya da yalnız bazı olay türlerinde; hayır = recall < 0,5.
- Önceden bilinen sınırlılık: test döneminde yalnız 10 olay → güven aralıkları geniş olacak.

### S4 — LLM, olgulara dayalı, önceliklendirilmiş, uygulanabilir öneri üretebilir mi; kural motorundan yararlı mı?
- Olgu tutarlılığı: önerideki her sayı/bileşen/tarih girdi JSON'unda var mı (otomatik). H1a: uydurma oranı ≤ %5.
- Kararlılık: sıcaklık 0'da 5 tekrar; öneri başlıklarının ortalama Jaccard benzerliği ≥ 0,8 (H1b).
- Yararlılık: kural motorunun önerilerini kapsama oranı ≥ 0,8 VE kural motorunda olmayan, olgu tutarlı ek öneri ≥ 1 (senaryo başına ortalama) (H1c). Ayrıca kör ikili karşılaştırma (doğruluk, öncelik, uygulanabilirlik ölçeği) ikincil olarak raporlanır.
- H0: H1a–H1c'den en az biri sağlanmaz.
- Yanıt: evet = H1a, H1b, H1c; kısmen = H1a sağlanıyor ama H1b ya da H1c sağlanmıyor; hayır = H1a sağlanmıyor (uydurma > %5).

### Model seçimi için önceden belirlenen birincil doğrulama metrikleri (Aşama 2–4)
- Kullanım/TTT modelleri: doğrulama dönemindeki başlangıçlardan, hedefi yine doğrulama içinde kalan ufuklarda
  (h ∈ {1, 7, 14, 30} gün) günlük maks. kullanılan miktar tahmininin ortalama MASE değeri (üç kaynak ayrı; ortak
  model ailesi gerekirse üç kaynağın ortalaması). Gerekçe: doğrulamada az sayıda eşik aşımı var, TTT MAE tek başına
  kararsız olur; TTT doğrulama MAE'si (gerçek TTT doğrulama sonunda sansürlenerek, teste bakılmadan) ikincil.
- Arıza öngörüsü: doğrulamada saatlik PR-AUC; uyarı eşiği, yanlış alarm ≤ 1/gün koşulunda olay düzeyi F1'i
  en büyükleyen değer olarak doğrulamada seçilir.

## Tez yazım notları (kullanıcı istekleri)
- Özelliklerin NASIL ve NEDEN oluştuğu Malzeme ve Yöntem'de açık, sade, örnekli anlatılacak: 15 ham metrik → günlük toplama → dönüşümler (gecikme, kayan ortalama/std, eğim) tek metrik örneği (memory_used_gb → 12 özellik) üzerinden tablo ile; log özellikleri Drain şablonu örneğiyle; grup bazında sayı tablosu (eleme öncesi/sonrası).
- Özellik seçimi adım adım ve ayrıntılı anlatılacak: korelasyon elemesi, filtre (Pearson, MI), gömülü (Lasso, ağaç önemi), k ∈ {25, 50, 100, tümü}, yalnız eğitim verisinde seçim (sızıntı kuralı), akış şeması ile.

- Terimler (tezde tutarlı kullanılacak): ham değişken (kaynaktaki sütun / log satırı) → temel seri (gün/saat başına toplanmış seri) → türetilmiş özellik (temel seriye dönüşüm) → aday özellik havuzu (hepsi) → seçilmiş özellikler (Top-k).
- TASLAK yazıldı: `kou-fbe-latex-tez/bolumler/yeni/ozellik_uretimi.tex` (Malzeme ve Yöntem → Özellik Üretimi; 9 tablo/şekil/denklem referanslı; sayılar `uretilen/asama1.tex` makrolarından). Henüz tez.tex'e bağlanmadı (yeni Malzeme ve Yöntem bölümü kurulunca \input edilecek; önsöze `\input{uretilen/asama1.tex}`). LaTeX kurulu olmadığından derlenmedi.
- Tez ekine özellik sözlüğü (results/tables/ozellik_sozlugu_*.csv'den otomatik tablo) eklenecek.
- Özellik seçimi bölümü Aşama 2 sonunda aynı ayrıntıda yazılacak.

## Açık sorunlar / riskler
1. **Test döneminde eşik aşımı yok (çözüm kararlaştırıldı):** Eski 90/88/85 eşiklerinde bellek ve disk hiç aşılmıyordu. Yeni olay-temelli 85/80/75 eşiklerinde de test döneminde (genişletmeler sonrası; test maks: vCPU %86,3 saatlik, bellek %77,9, disk %68,7) aşım neredeyse yok. Çözüm: S1 kayan başlangıçlı geriye dönük testle tüm zaman çizgisinde değerlendirilir + sabit test ayrıca raporlanır. Eşik seçimi ve aşım sayıları Malzeme ve Yöntem'de yazılır.
2. Kapasite değişikliklerinin tamamı eğitim (11.06.2025, 25.09.2025) ve doğrulama (28.01.2026, 18–20.02.2026, 12.03.2026) dönemlerinde; test döneminde değişiklik yok → doğrulama–test farkı beklenmeli.
3. ~~LaTeX yok~~ → 2026-11-29 kuruldu (texlive + biber + latexmk + poppler-utils); `make tez` derler ve ek denetimi yapar.
4. LLM aşaması için Claude API anahtarı gerekli.
5. **Sızıntı riski (Aşama 0):** raw_logs `event_id` sütunu 140.665 satırda (%18,3) dolu ve 80 olaya bağlı → olay etiketinin kendisi; özellik üretiminde KULLANILMAYACAK. Hazır `category` sütunu yalnız Drain çıktısıyla karşılaştırma için.
6. ~~TTT günlük toplama türü~~ → karar verildi: günlük MAKSİMUM (karar günlüğüne bkz.).
7. Saat dilimi → karar verildi: Türkiye yerel saati (UTC+3, sabit) varsayımı; Sınırlılıklar'da belirtilecek.
8. **"RAM allocation" farkı (yorum kararı verildi, Sınırlılıklar'a yazılacak):** capacity_order kayıtlarında "7 günlük tepe RAM ayırma %84,6 / %85,0 / %84,8", metriklerde aynı pencerede bellek maks. %77,3 / %77,6 / %77,4 (~7 pp sistematik fark) → kayıttaki ölçüt Placement ayırması olabilir. Eşik kararını etkilemez (bellek eşiği CAP olaylarındaki METRİK değerlerinden türetildi) ama tezde açıklanmalı.
9. Disk genişlemelerinin (25.09.2025, 12.03.2026) devreye alma kaydı yok; yalnız ~2 ay önceki siparişler (CHG-003, CHG-008) var.
11. **Biçim denetimi (2026-12-03, PDF 56 sayfa; KOÜ TYK + tez kontrol listesiyle):** Yetkili kılavuz `referanslar/tez-yazim-kilavuzu.pdf` (kapakta "2021" yazsa da PDF 2024'te oluşturulmuş, 16.01.2026'da güncellenmiş). Şablondaki `kou-fbe-latex-tez/tyk2021.pdf` ESKİ sürüm (2021/2022). Yeni sürümde eklenen kurallar: denklemlere de atıf zorunlu, özgeçmişte doğum yeri/tarihi yasak, başlık sayfanın son satırı olamaz, Romen numarası Etik Beyan'dan başlar, onay sayfası 14 punto kalın, denklem öncesi/sonrası 12 nk, kısaltma açıklamasında önce yabancı açılım sonra parantez içinde Türkçe, son anahtar kelimeden sonra nokta, kaynaklarda dergi/kitap/sempozyum adı italik. düzeltilecekler: (a) özgeçmişte doğum yeri/yılı (KVKK gereği yasak) ve "AGNO: 3.03" (ondalık virgül); (b) Anahtar Kelimeler alfabetik değil → Eşiğe Kalan Süre, Kapasite Tahmini, Log Analizi, OpenStack, Özellik Seçimi (Keywords aynı sırada); (c) 24 tablo/şekil açıklamasının sonunda nokta var (TYK 3.6: nokta konmaz), uzun açıklamalar dizinlere kısa biçimle girmeli; (d) 10 denkleme metinde "Denklem (3.x)" atfı yok; (e) madde listeleri girintili (TYK Ek-11f: girinti yok) ve madde başlarında/paragraf başlarında kalın yazı (S1–S4, "Tanım.", "Yorum." vb.), Tablo 4.2/4.4'te kalın, Tablo 3.2'de italik (TYK: başlık dışında kalın/italik yok); (f) taşmalar: Tablo 3.2 (s. 9), s. 11'de bir satır (~1,1 cm), Tablo 4.3 (s. 32); (g) kaynaklarda cilt sonrası virgül eksik ("191 192–213"), DOI biçimi tutarsız ve Kraskov'da bölünmüş; (h) Önsöz tarihi "- 2026" (ay eksik), onay sayfasında jüri/tarih yer tutucu; (i) Özet, Abstract, Genel Bilgiler, Sonuçlar taslak notu; Kişisel Yayın boş (bildiri sonrası dolacak); kaynak sayısı 12 (Genel Bilgiler yazılınca artacak). Uygun olanlar: A4, 3 cm kenar boşlukları (taşmalar dışında), Times (Nimbus/mathptmx), sayfa numaraları (Etik Beyan'dan i, Giriş'ten 1, alt orta), bölüm sırası ve başlık yapısı (≤ 3. derece, numaralı, Giriş → Sonuçlar ve Öneriler), yazar-yıl atıf, ondalık virgül, kısaltma/simge dizini.
10. Test döneminde arıza+bozulma yalnız 10 (eğitim 44, doğrulama 17) → S3 test gücü sınırlı; öncül başlangıç yalnız 21/71 olayda dolu.

## Karar günlüğü
| Tarih | Karar | Neden |
|---|---|---|
| 2026-12-03 | TTT'de mevsimsel naif ve SARIMA kullanılmaz (taban: naif, doğrusal trend, Theil–Sen, ETS) | Mevsimsel naif geçen haftayı tekrarlar, eşik aşımı öngöremez; SARIMA Aşama 2'de bellekte zayıf (MASE 1,5) ve yavaş; ETS istatistiksel taban çizgisi olarak yeterli |
| 2026-12-03 | Tezin Bileşen 1 çıktısı iki parçalı: (1) son günden ileriye dönük TTT tahmini (operatöre/LLM'e giden çıktı), (2) aynı tahminin güvenilirliği için kayan başlangıçlı geriye dönük test (S1/S2 bu ölçümle) | Kullanıcıyla netleştirildi; gelecek doğrulanamadığı için güvenilirlik geçmişte ölçülür |
| 2026-12-03 | **Aşama 3 tasarımı onaylandı**: kayan başlangıç 15.07.2025–veri sonu, her gün yeniden eğitim (seçim dahil), Aşama 2 ayarları sabit, ufuk başına Ridge 1–90, ilk kesişim = TTT; kayan konformal aralık (%80/%95), trend için blok bootstrap; başlangıçta eşik aşılmışsa TTT dışı; S1 en iyi trend + ETS, S2 ablasyon, SHAP, RSF/Cox tamamlayıcı | Kullanıcı onayı (önerilen tasarım) |
| 2026-12-03 | Diğer 4 aile (Lasso, LightGBM, XGBoost, CatBoost) için TTT ek tablo olarak hesaplanacak; ağaç modelleri haftalık yeniden eğitim. Ana sonuç ve hipotez testi yine yalnız Ridge | Kullanıcı tercihi: jüriye ek kanıt; önceden belirlenen tek model kuralı bozulmaz |
| 2026-12-03 | Biçim düzeltmeleri kullanıcının inceleme notlarıyla birlikte yapılacak | Aynı dosyalarda çakışma olmasın |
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
| 2026-11-29 | Hipotezler ve karar ölçütleri deneylerden önce sabitlendi (bkz. "Hipotezler") | Yönergeler §2: sonuca göre ölçüt ayarlanmasını önlemek |
| 2026-11-29 | Kullanım/TTT model seçiminde birincil metrik: doğrulamada h ∈ {1,7,14,30} ortalama MASE | Doğrulamada az eşik aşımı → TTT MAE kararsız; hedefler doğrulama içinde kalır, teste bakılmaz |
| 2026-11-29 | S3 kabul edilebilir yanlış alarm: ≤ 1 epizot/gün; ana ufuk 24 s | Önceden sabit operasyonel ölçüt; 6/72 s ikincil |
| 2026-11-29 | Geniş aday özellik havuzu (≈600: metrik ≈290 + kapasite ≈9 + takvim ≈6 + log ≈300; gerçek sayı Aşama 1'de) | Kullanıcı öneriye bıraktı; özellik seçiminin etkisini (Top-25/50/100/tümü) göstermek için geniş havuz gerekli; |r|>0,95 eleme ve seçim zorunlu (n≈250 satır < p) |
| 2026-11-29 | Kullanım modellerinde hedef: h gün sonraki kullanılan miktar − bugünkü miktar (birim vCPU/GB/TB); tahmin bugünkü değere eklenerek miktara döner | Bellek/disk kullanımı doğrulama/testte eğitim aralığının üstünde; ağaç modelleri düzey tahmininde aralık dışına çıkamaz |
| 2026-11-29 | Çok ufuk (1–90 gün): Ridge/Lasso her ufka ayrı; ağaç modelleri ufku özellik olarak alan tek model | 90 ayrı ağaç modeli × k × yöntem × kaynak hesaplama olarak ağır; ara ufuk enterpolasyonu kesişim gününü kaydırır |
| 2026-11-29 | Model seçimi akışı: Aşama 2'de dolaylı modeller (Ridge, Lasso, LightGBM, XGBoost, CatBoost) × k × seçim yöntemi doğrulama MASE ile → tek model; Aşama 3'te bu modelle TTT + taban çizgileriyle karşılaştırma. RSF/Cox doğrudan TTT yaklaşımı olarak aynı havuz/seçimle ayrıca kurulur, doğrulamada C-index ile ayarlanır, S1'de tamamlayıcı karşılaştırma olarak raporlanır | Doğrudan modeller kullanım tahmini üretmez, MASE ile kıyaslanamaz; doğrulamada az aşım olduğundan TTT MAE ile seçim kararsız |
| 2026-11-29 | Drain yalnız EĞİTİM loglarıyla eğitilir; doğrulama/test yalnız eşleştirilir, eşleşmeyen → "yeni şablon" (-1) | Gelecekteki log türlerini önceden görmemek (sızıntı); eşleşmeyen oran raporlanır ve "yeni şablon" sayısı kendisi bir uyarı sinyalidir |
| 2026-11-29 | Drain ayarları: drain3 varsayılanları (benzerlik 0,4, derinlik 4) + maskeler UUID, 32-hex, IP, host, sayı | Varsayılanlar 103 şablon ve %99,9 kategori saflığı verdi; ayar teste bakılmadan, eğitim saflığına göre kabul edildi |
| 2026-11-29 | Nadir şablonlar (eğitimde < 5 gün) ELENMEZ; ayrıca toplamları "sablon_nadir" özelliği | Elenmeye aday 16 şablonun çoğu arızaya özgü (router failover, compute down, memcached dead) → S3 için en değerli sinyal |
| 2026-11-29 | Hazır `category` sütunu özellik olarak KULLANILMAZ; özellikler Drain şablonu + servis + seviye + host grubundan | Yöntem baştan sona kontrolümüzde; category yalnız şablon saflığı karşılaştırması |
| 2026-11-29 | Günlük havuz: 12 metrik × (günlük maks., ort.) × 12 dönüşüm; şablonlar 3 dönüşüm (değer, ort7, rz28), toplu log serileri 6 dönüşüm (değer, fark, oran, ort7, std7, rz28) | Şablonlarda oran/fark/std çoğunlukla değer ile aynı bilgi → havuzu gereksiz şişirmemek |
| 2026-11-29 | Robust z-skor: geçmiş pencerenin (o adım HARİÇ) medyanı ve IQR/1,349 ölçeği; sayımlarda ölçek+1 | Rolling MAD yavaş; IQR/1,349 normalde std'ye eşit ve robust; sıfır yoğun sayımlarda bölme patlamasını önler |
| 2026-11-29 | Kayan pencereler en az %50 dolulukla başlar (ısınma: günlük 44 gün → 14.02.2025; saatlik 84 saat) | 90 günlük eğim tam pencere beklerse eğitimin dörtte biri kaybolurdu |
| 2026-11-29 | "Son kapasite değişiminden beri geçen süre" özelliği ÇIKARILDI | Veri başından önce bilinmiyor (vCPU/bellek Haziran, disk Eylül 2025'e kadar boş); zaman indeksi gibi davranıp dışa tahmin riskini artırır; kapasitenin kendisi zaten özellik |
| 2026-11-29 | `holidays` paketi eklendi (Türkiye resmî tatilleri); python-dateutil 3.0.0 → 2.9.0.post0 düştü (holidays bağımlılığı), lock güncellendi, testler geçti | Bayram dönemlerinde yük değişimi takvim özelliğiyle yakalanabilsin |
| 2026-11-29 | Tez sayıları için `src/cloudmon/tex.py` → `kou-fbe-latex-tez/uretilen/` (makrolar + tablo gövdeleri); `make features` sonunda üretilir | Yönergeler §11: tezde elle sayı yok |
| 2026-11-29 | Tez taslak bölümleri `bolumler/yeni/` altında; eski malzemeveyontem.tex'e dokunulmadı | Eski metin önceki projeye ait (24/72 saat); yeni bölüm sıfırdan kurulurken taslaklar birleştirilecek |
| 2026-11-29 | k ∈ {25, 50, 100, tümü} — "tümü" KALIR | Kullanıcı önce çıkarmak istedi; yönergeler §6/§13 zorunlu tuttuğu ve "daha çok özellik daha iyi değil" kanıtı için gerektiğinden kullanıcı "tümü kalsın" seçti |
| 2026-11-29 | Hedef: oran = (U[d+h] − U[d]) / h (günlük ort. değişim hızı), U = günlük maks. kullanılan miktar; tahmin Û(d+h) = U[d] + h·oran̂ | Oran ufuklar arasında durağan → ağaç modelleri tek modelle tüm ufukları öğrenebilir; doğrusal modellerde ufuk başına ayrı model olduğundan eşdeğer |
| 2026-11-29 | MASE ölçeği: eğitim döneminde aynı ufukta "değişmez" naif tahminin MAE'si (kaynak × ufuk) | Ufuklar arası karşılaştırılabilir; < 1 = eğitimdeki naif hata düzeyinden iyi. Not: doğrulamada naifin kendisi 1,2–1,5 (doğrulama eğitimden zor) |
| 2026-11-29 | Eğitim içi CV: 3 blok (20.07–02.09, 03.09–17.10, 18.10–01.12.2025), arındırma: eğitim hedef günü blok başından önce; HPO bu CV'de, doğrulama yalnız kombinasyonlar arası seçimde | 480 × 20 ayarı doğrudan 90 günlük doğrulamada yarıştırmak doğrulamaya aşırı uyum riski |
| 2026-11-29 | HPO: model başına önceden sabit 20 rastgele aday (ParameterSampler, seed 42), tüm k/yöntem/havuz için AYNI adaylar | Yönergeler §6: eşit arama bütçesi |
| 2026-11-29 | Ön eleme ilgililiği: H_RANK = {7, 30, 90} ufuklarında |Spearman| ortalaması; sıralama da bu üç ufkun sıra ortalaması | Tek ufka yanlılığı önlemek |
| 2026-11-29 | Ağaç modelleri: (başlangıç, ufuk) yığılmış satırlar, her başlangıçta 15 ufuk sabit tohumla örneklenir; "ufuk" yapısal girdi (k'ya sayılmaz) | 90 ufkun tamamı 90× satır ve süre; örnekleme tüm ufukları kapsar, kesişim günü kaymasın diye ara ufuk enterpolasyonu yok |
| 2026-11-29 | Taban çizgileri: naif, mevsimsel naif (7), doğrusal trend ve Theil–Sen (W ∈ {30,60,90} iç CV ile), ETS (sönümlü trend + 7 günlük mevsim), SARIMA(1,1,1)(1,0,1)7 + sürüklenme; biçimler sabit | Özelliksiz klasik karşılaştırma; biçimler önceden sabit, teste bakılmadan |
| 2026-11-29 | Uzun koşular nohup ile oturumdan bağımsız; durum `make durum` | Kullanıcı talebi |
| 2026-11-29 | Kapasite değişimleri metriklerden basamak olarak saptanır; 14 gün içinde geri dönen düşüşler "geçici" (host arızası) | Tüm geçici düşüşler compute_host_failure olaylarıyla eşleşti; kalıcı olanlar CHG-002/009/011 ve iki disk genişlemesi |
| 2026-11-29 | Tez artık yalnız `bolumler/yeni/` bölümlerini derler (Giriş, Genel Bilgiler [yer tutucu], Malzeme ve Yöntem, Bulgular ve Tartışma, Sonuçlar [yer tutucu]); eski proje bölümleri `bolumler/*.tex` içinde duruyor ama kullanılmıyor; şablon kılavuzu `sablon_kilavuzu.pdf` olarak saklandı | Eski metinler önceki projeye ait (24/72 saat, R² vb.) ve okuyucuyu yanıltır; kullanıcı yapılanları tezden okumak istedi |
| 2026-11-29 | LaTeX düzeltmeleri: `\hypersetup{linktoc=page}` (şablon içindekiler başlığını \MakeUppercase ile yazınca bağlantı kodu bozuluyordu; özgün tez.tex de bu makinede derlenmiyordu), Türkçe atıf adları `\extrasturkish`'e eklendi ("Figure" → "Şekil"), tablolarda `\tabloinput` (ilkel \input; \hline çakışması) | Derleme hataları; şablonun kendisinden kaynaklı |
| 2026-11-29 | `scripts/ek_denetimi.py`: PDF'te atıf numarası + bulunma eki uyumu denetimi (`make tez` sonunda) | Numaralar bölüm eklendikçe kayıyor; "Tablo 3.3'da" gibi hatalar elle yakalanamaz |
| 2026-11-29 | Aşama 2 sonuçları `cloudmon.rapor_asama2` ile: `results/asama2_raporu.md`, `results/tables/asama2_*.csv`, 2 şekil, `uretilen/asama2.tex` + 6 tablo; Aşama 0 makroları `cloudmon.tex.asama0` | Yönergeler §11: tezde elle sayı yok |
| 2026-11-29 | Taban çizgilerinde kestirimi başarısız olan başlangıçlarda (yakınsamama, LU hatası, sonlu olmayan ya da fiziksel olarak olanaksız tahmin: Û < 0 veya Û > 2 × o güne kadarki en yüksek U) naif tahmine düşülür; sayı `basarisiz_kestirim` olarak raporlanır | İlk koşu tek bir LU hatasıyla çöktü; ikinci koşuda bellek SARIMA 23.03 ve 29.03.2026 başlangıçlarında ıraksayıp −1e14/−1e17 üretti (MASE 3,4e12). Kural tüm yöntemlere aynı, önceden sabit ve şeffaf; etkilenen yalnız sarima__memory (2 başlangıç) ve sarima__vcpu (1+1) yeniden koşturuldu, diğer 16 iş taramada değişmedi. Başarısız sayısı tezde verilecek |
| 2026-11-30 | Tezde saat dilimi tek cümle: "Zaman damgaları Türkiye saatidir (UTC+3)." | Kullanıcı isteği; yaz saati/iş saati gerekçesi tezden çıkarıldı (karar günlüğünde duruyor) |
| 2026-11-30 | Tezde arıza/bozulma türleri tablosu (`tablo_olay_turleri.tex`, `tex.OLAY_TURU_ACIKLAMA`) ve S3 hedefinin açıklaması eklendi: tür tahmini YOK, "24 saat içinde herhangi bir arıza/bozulma başlayacak mı"; sonuçlar tür bazında da raporlanacak | Kullanıcı olay türlerinin ne anlama geldiğini ve log öngörüsünün neyi tahmin ettiğini sordu; tür başına eğitimde 0–9 örnek → tür sınıflandırması olanaksız |
| 2026-11-30 | Kayan başlangıçlı geriye dönük test tezde tanımlandı (tashman2000); Tablo eşik aşımları için sütun açıklaması ve sıfırların nedeni yazıldı; test dönemi en yüksek kullanım makroları `TestMaks*` | Kullanıcı anlaşılmadığını belirtti |
| 2026-11-30 | Şekil 3.3 ve 3.4 yeniden çizildi (sabit `text width`, etiketler kutu dışı); `\mathrm{tümü}` → metin ("tm" olarak bozuluyordu) | Kutularda taşma |
| 2026-11-30 | **S3: olay sürerken geçen saatler (start–end arası) eğitim ve değerlendirmeden çıkarılır**; tezde gerekçesiyle yazılacak | Bu saatlerde loglar zaten hata dolu: negatif etiketlenirse model karışır, pozitif etiketlenirse öngörü yerine devam eden arızayı tanımayı öğrenir. Kullanıcı onayladı |
| 2026-11-30 | **Aşama 2 v2: yapısal takvim girdileri** — başlangıç ve hedef günün haftanın günü (one-hot 7+7) + resmî tatil (2); k'ya sayılmaz, tüm modellere aynı (`C.HEDEF_TAKVIM`, `asama2.takvim_yapisal`); seçim önbelleği ve taban çizgileri değişmedi; v1 silinmedi (`runs_v1`) | Hedef oran (U[d+h]−U[d])/h iki günün haftalık konumuna bağlı; v1'de yalnız d'nin takvimi (0–6 sayısal) vardı → doğrusal model haftalık etkiyi temsil edemiyordu. Takvim önceden bilinir → sızıntı yok. Kullanıcı onayladı. |

| 2026-12-02 | **Nihai model ailesi Ridge** (Lasso önerisi geri çekildi) | Önceden belirlenen kural (kaynak başına en iyi doğrulama MASE ortalaması) v2'de Ridge 0,659 < Lasso 0,668 verdi; fark küçük ama kurala sonuç görüldükten sonra dokunulmaz. Not: CV ile seçilen kombinasyonda Lasso daha kararlı (0,552/0,733/0,817 vs Ridge 0,560/0,742/1,022) — tezde duyarlılık notu olarak kullanılabilir |
| 2026-12-02 | Bulgular'da v1 (takvimsiz) ve v2 ayrı ayrı raporlanır; v1/v2 tablosu ve makroları `rapor_asama2.v1_karsilastir` ile otomatik (`tablo_asama2_v1_v2.tex`, `results/tables/asama2_v1_v2.csv`); haftalık döngü genliği `haftalik_dongu` (yalnız eğitim verisi) | Değişiklik doğrulama bulgusuna dayanarak yapıldı → şeffaflık için iki koşu da yazılır, doğrulama sonuçlarının iyimser olabileceği belirtilir; test her iki koşuda da görülmedi |
| 2026-12-02 | ETS ile "aynı düzey" model üstünlüğü olarak yorumlanmaz | En iyi model 480 kombinasyondan doğrulamada seçildi (iyimser), ETS tek ve önceden sabit |

| 2026-12-02 | Birincil ölçüt ufukları {1,7,14,30} gerekçesi tezde: ertesi gün, haftalık döngüde aynı gün, iki hafta, aylık planlama; 90 alınmadı çünkü doğrulama 90 gün → hedefi doğrulamada kalan başlangıç yok | Kullanıcı MASE'nin neden seçildiğini ve nasıl yorumlandığını sordu; gerekçe karar günlüğünde yoktu, tezde açıkça yazıldı |
| 2026-12-02 | MASE paydası (eğitimde naif MAE, ufuk başına) tezde tablo olarak (`Olcek*` makroları, `rapor_asama2`) | vCPU'da h1 naif hatası h7'den büyük (haftalık döngü) → ufuk başına ölçeğin gerekçesi somut örnekle |
| 2026-12-04 | Ridge ana model olarak KALIR; ağaç ailelerinin daha düşük TTT MAE'si Bulgular'da ek tablo + tartışma olarak verilir, S1/S2 yeniden test edilmez | Aile Aşama 2'de önceden belirlenen kuralla seçildi; sonuç görüldükten sonra değiştirmek önceden kaydı bozar. Ayrıca ağaçların TTT kazancı kullanım tahmini kötüyken yanlış alarm pahasına geliyor (vCPU/bellek); disk istisnası tartışmada belirtilecek |
| 2026-12-04 | Bulgular §4.8 'Eşiğe Kalan Süre Tahmininin Sonuçları' yazıldı; seçim yanlılığı (kayan testin doğrulama dönemi skoru vs Aşama 2) `rapor_asama3.validation_mase` ile koda alındı ve makrolaştı; ek aile tablosu sütunları: MAE, geç, yanlış alarm, 30 gün uyarı isabeti, MASE h30/h90; Aşama 2 'Ara Değerlendirme' başlığı 'Özellik ve Model Seçiminin Ara Değerlendirmesi' oldu; Aşama 2'deki 'varsayım Aşama 3'te sınanacak' cümlesi sonuca bağlandı (desteklenmedi: vCPU Ridge 0,77 = 0,77, ETS 0,68) | Tezde elle sayı yok kuralı (gece elle yapılan kontrol tekrarlanabilir değildi); ağaçların TTT üstünlüğünün yanlış alarm kaynaklı olduğunu tabloda göstermek için; Bulgular'da iki 'Ara Değerlendirme' başlığı karışmasın |
| 2026-12-16 | Sağkalım (Cox, RSF) kararları, ilk sonuç görülmeden: havuz ve seçim yöntemi Aşama 2 Ridge yapılandırmasından; k × 20 rastgele aday doğrulamada C-indeksi (90 günle sınırlı beklenen süre) ile; yapısal girdiler eşiğe göreli pay + başlangıç takvimi; nokta tahmini medyan sağkalım; Cox her gün, RSF 7 günde bir yeniden kurulur; S1/S2 testine girmez | Onaylı Aşama 3 tasarımı ve yönergeler §8; dolaylı yöntemlerle aynı protokol |
| 2026-12-16 | Cox temel tehlikesi kendi log ölçekli Breslow hesabımızla; S ∉ [0, 1] ise hata verilir | Kütüphane hesabı uç risk skorlarında negatif tehlike üretti; düzeltme sayısaldır, ılımlı skorlarda kütüphaneyle aynı (birim testi) |
## Tamamlanan işler
- 2026-11-29: Mevcut tez klasörü ve ham veri incelendi; eski "sentetik" anlatımı `malzemeveyontem.tex`'ten çıkarıldı (eski metin sıfırdan yazımda yeniden ele alınacak).
- 2026-11-29: `yönergeler.md` ve Tez Konusu Bildirimi Formu okundu; adım planı çıkarıldı.
- 2026-11-29 (Hazırlık): `.venv` (Python 3.10; numpy 2.2.6, pandas 2.3.3, scikit-learn 1.7.2, statsmodels 0.15.0, lightgbm 4.7.0, xgboost 3.2.0, catboost 1.2.10, scikit-survival 0.25.0, shap 0.49.1, drain3 0.9.11, anthropic 2.14.0), `requirements-lock.txt`, `pyproject.toml`, `src/cloudmon/config.py` (yollar, seed, dönemler, eşikler), yeni kök `Makefile` (eski cloudmon Makefile'ı değiştirildi), klasörler: src/ tests/ results/{tables,figures,llm} data/{interim,processed} logs/ scripts/.

- 2026-11-29 (Aşama 0): `src/cloudmon/audit.py` + `tests/test_audit.py` (3 test geçti) + `make audit`. Çıktılar: `results/denetim_raporu.md`, `results/denetim_ozet.json`, 14 tablo `results/tables/denetim_*.csv`, 6 şekil `results/figures/denetim_*.png`. config.py'ye PERIODS ve AUDIT_* parametreleri eklendi.

- 2026-11-29 (Aşama 1): `src/cloudmon/logparse.py` (Drain), `src/cloudmon/features.py` (günlük + saatlik havuz), `src/cloudmon/rapor_asama1.py`, `tests/test_features.py` (sızıntı testi dahil; toplam 9 test geçti), `make features`. Çıktılar: `results/asama1_raporu.md`, `results/log_ayristirma_ozet.json`, `results/ozellik_ozet.json`, `results/tables/{log_sablonlar,ozellik_sozlugu_*,ozellik_gruplari_*}.csv`, `results/figures/asama1_yeni_sablon.png`; matrisler `data/processed/` (git dışı).

- 2026-11-29 (Aşama 2, devam ediyor): `src/cloudmon/{secim,asama2,taban,durum}.py`; seçim önbelleği tamam (ön eleme sonrası havuz: yalnız metrik ≈ 164–170, metrik+log ≈ 406–422; korelasyon elemesi ≈ 130–300 özellik). Deneme koşusu (bellek, metrik+log, pearson, k=25): Ridge 0,98, Lasso 1,04, LightGBM 1,22, CatBoost 1,25, XGBoost 1,35 MASE; naif tahmin doğrulamada bellek ≈ 1,39.

- 2026-12-02 (Aşama 2 kapanış): v2 480/480 (0 hata, 104 dk); `rapor_asama2` v1/v2 karşılaştırması + haftalık döngü makroları; tez Malzeme ve Yöntem (takvim girdileri) ve Bulgular (v2 sonuçları, §4.5.1 ilk koşu bulgusu, ara değerlendirme) güncellendi; v2 ile çelişen cümleler düzeltildi (doğrusal>ağaç, seçim yöntemi medyanı, log havuzu, Lasso k).
- 2026-11-29 (Aşama 2 raporu + tez taslağı): `src/cloudmon/rapor_asama2.py`, `tex.py` (asama0), `scripts/ek_denetimi.py`, Makefile (`make tez`); tez bölümleri `kou-fbe-latex-tez/bolumler/yeni/{giris,genelbilgiler,malzemeveyontem,bulgular,sonuclar,ozet,abstract,kisaltmalar,simgeler}.tex`; `tez.tex` yeni bölümlere bağlandı; PDF 49 sayfa, 0 ek hatası.

- 2026-12-04 (Aşama 3 yazım): ek aileler TTT'ye katıldı; `ileri.py` bütün yöntemlerin son gün tahmini; `rapor_asama3` yeni makrolar (seçim yanlılığı, uyarı, dilim, ek aile, ileri_tum) + `tablo_asama3_ileri_tum.tex`; `bulgular_ttt.tex` yazıldı; `ttt_yontem.tex` ve `bulgular_ttt.tex` teze bağlandı; `tez.tex` → `\input{uretilen/asama3.tex}`; testler 16/16.

## Veriden doğrulanmış olgular (safir-data/)
- Dönem: 2025-01-01 00:00 → 2026-06-30 23:00, saatlik 13.104 satır, metrik ve log tablolarında eksik değer yok, zaman ekseni kesintisiz.
- metrics.csv 15 sütun; log_features.csv 26 sayısal sütun; raw_logs.csv.gz 770.410 WARNING/ERROR/CRITICAL satırı (15 kategori; toplamlar log_features ile birebir); events.csv 101 olay (45 incident, 26 degradation, 18 maintenance, 12 change); incidents.csv 71 satır (incident+degradation).
- Kapasite değişiklikleri: 11.06.2025 vCPU 3072→4608, RAM 24576→36864 GB; 25.09.2025 disk 420→560 TB; 28.01.2026 vCPU →6656, RAM →53248; 18–20.02.2026 söküm vCPU →6144, RAM →49152; 12.03.2026 disk →720 TB.
- Altyapı (log host'ları): 3 ctl, 2 api (Eki 2025), 3 net, hesaplama 48 gen-a + 16 gen-b + 16 gen-c.
- (Aşama 0) metrics: eksik saat 0, tekrar 0, yüzde = kullanılan/kapasite (maks. fark 0,009 pp); kaynak kullanım sütunlarında aykırı değer yok; aykırılar API gecikmesi (%1,8), hata oranı (%2,5), API isteği (%0,4) — olay dönemleriyle örtüşüyor.
- (Aşama 0) Ölçek: API istek 68 bin–296 bin/saat (maks/min 4,3), gecikme 72–1.904 ms (26,6×), hata oranı %0,006–%44,1 (7.475×) → mutlak eşik anlamsız, göreli/öğrenilmiş eşik zorunlu.
- (Aşama 0) raw_logs: 770.410 satır, WARNING 596.099 / ERROR 174.243 / CRITICAL 68; logsuz saat 0; saatlik 13–3.825 satır (medyan 41); 24 log_features sütunu ham logla saat saat birebir.
- (Aşama 1) Drain: 103 şablon (16 nadir); eşleşmeyen satır eğitim %0, doğrulama %2,81 (5.239; çoğu TLS/SSL keystone hatası ve Galera/QueuePool limit hataları), test %0,10 (113); kategori saflığı %99,93.
- (Aşama 1) Havuzlar: GÜNLÜK 546 × 712 (metrik 288, log 413, kapasite 6, takvim 5); SAATLİK 13.104 × 560 (metrik 120, log 430, kapasite 6, takvim 4). Eğitimde sabit özellik: günlük 9, saatlik 10 (hepsi log; Aşama 2'de elenecek).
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
