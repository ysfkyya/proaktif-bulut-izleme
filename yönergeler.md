


# GÖREV: Bulut altyapısında eşiğe kalan süre tahmini, log tabanlı arıza öngörüsü ve
# LLM destekli öneri sistemi — kod + yüksek lisans tezi

## 0. Bağlam ve rolün
Kocaeli Üniversitesi Fen Bilimleri Enstitüsü'nde yüksek lisans tezi hazırlıyorum. Sen hem
araştırma mühendisi (veri, kod, deney) hem de tez yazım asistanısın.
Temel ilkeler:
- Akademik dürüstlük ve tekrarlanabilirlik, "iyi görünen sonuç"tan önce gelir.
- Olumsuz sonuçlar da sonuçtur; gizleme, yumuşatma, yöntemi ya da veriyi sonuca göre ayarlama.
- Beklenmedik bir sonuçta önce hata ara (sızıntı, ölçek, tarih kayması, birim);
  hata yoksa sonucu olduğu gibi kabul et ve tartış.

## 1. Veri
Veri kaynağı: Safir Bulut ortamı 
Klasör: `safir-data/` — saatlik, 2025-01-01 00:00 – 2026-06-30 23:00 (18 ay, ~13 100 nokta)
- metrics.csv     : vcpu_used/total/%, memory_used_gb/total_gb/%, disk_used_tb/total_tb/%,
                    api_requests_per_hour, api_latency_ms, error_rate_percent,
                    network_in/out_mbps, vm_count
- raw_logs.csv.gz : zaman damgalı ham OpenStack logları (nova, neutron, cinder, keystone…)
- events.csv      : olay kayıtları (incident, degradation, bakım, kapasite genişletmesi…)


- Veri toplama süreci, kapsamı, kaynakları ve ön işleme yöntemleri Malzeme ve Yöntem'de anlatılır.


## 2. Araştırma soruları ve hipotezler
S1 (ANA). Kaynak kullanımının (vCPU, bellek, disk) belirlenen eşiğe kaç gün sonra
    ulaşacağı, basit trend yöntemlerinden daha doğru ve güvenilir bir aralıkla tahmin
    edilebilir mi?
S2. Log özellikleri, metrik tabanlı tahmine anlamlı katkı sağlar mı? (ablasyon)
S3. Ham loglardan, arızaları önceden ve kabul edilebilir yanlış alarm oranıyla haber
    veren bir erken uyarı mekanizması kurulabilir mi?
S4. S1–S3 çıktılarını girdi alan bir LLM, olgulara dayalı (uydurma içermeyen),
    önceliklendirilmiş ve uygulanabilir öneriler üretebilir mi; kural tabanlı motordan
    daha yararlı mıdır?
Her soru için hipotezi deneylerden ÖNCE yaz (H0/H1) ve DURUM.md'ye kaydet.
Sonuç ne çıkarsa çıksın her soruya "evet / hayır / kısmen" yanıtı ve kanıtı verilecek.

## 3. Çalışma düzeni (ZORUNLU)
- Aşamalarla ilerle; her aşama sonunda kısa rapor ver (ne yapıldı, sayılar, sorunlar)
  ve onayımı bekle.
- Kök dizinde `DURUM.md` tut: tamamlananlar, güncel sayılar, açık sorunlar, sıradaki adım.
  Her oturuma bu dosyayı okuyarak başla.
- Sormadan commit/push yapma.
- Uzun koşular: arka planda, kaldığı yerden devam eden betik (`.done` işaretleri, log).
- Bir bileşen çalışmazsa (ör. API anahtarı yok) SESSİZCE ATLAMA; hata ver ve bildir.
- Kararsız kaldığın tasarım kararlarında seçenekleri ve önerini sun, bana sor.

## 4. Aşama 0 — Veri denetimi (model kodundan önce)
- Sütunlar, birimler, eksik saatler, tekrar eden kayıtlar, saat dilimi, aykırı değerler.
- Ölçekler (ör. API istek/saat aralığı): bu, tüm eşiklerin göreli ya da öğrenilmiş
  olması gerektiğinin kanıtıdır.
- events.csv: olay türleri ve sayıları, arıza/bozulma sayısı, öncül başlangıcı var mı,
  KAPASİTE GENİŞLETMELERİNİN tarihleri ve hangi döneme düştükleri.
- Eşiklerin veri içinde kaç kez yaklaşıldığı/aşıldığı (S1'in test edilebilirliği için).
- Çıktı: tanımlayıcı istatistik tablosu, genel bakış şekilleri, denetim raporu.

## 5. Aşama 1 — Log ayrıştırma ve özellik üretimi
- Ham loglar: Drain (şablon çıkarma) + gerekirse regex; servis, seviye, olay türü.
  Eşleşmeyen satır oranını raporla.
- Log özellikleri (saatlik): tür bazında sayım, oran, değişim, kayan ortalama/std, z-skor.
- Metrik özellikleri: gecikmeler (lag), kayan ortalama/std/eğim, takvim (saat, gün,
  hafta sonu, ay).
- İleriye bakan özellik YOK: hedef zaman t+h ise tüm özellikler ≤ t.
- Aday havuzunun grup bazında boyutunu raporla (metrik / log / takvim).

## 6. Aşama 2 — Özellik seçimi
- Yöntemler (karşılaştırmalı): filtre (Pearson, karşılıklı bilgi), gömülü (Lasso
  katsayıları, ağaç önem skorları); isteğe bağlı sarmalayıcı (RFE).
- Çoklu doğrusallık: |r| > 0,95 olan çiftlerden birini ele (eğitim verisiyle).
- SIZINTI KURALI: seçim YALNIZCA ilgili eğitim verisinde yapılır (CV'de her katmanın
  eğitim kısmında). Tüm veride bir kez seçip sonra değerlendirmek YASAK.
- k (özellik sayısı) hiperparametredir: {25, 50, 100, tümü}, doğrulama ile seçilir.

### Özellik sayısının model performansına etkisi (ZORUNLU)
- Özellik üretimi sonucunda elde edilen toplam özellik sayısını, eleme öncesi ve sonrası raporla.
- Özellikleri ilgili eğitim verisinde öğrenilen önem skorlarına göre sırala.
- Özellik seçimine uygun HER aday modeli Top-25, Top-50, Top-100 ve tüm özellikler
  ile ayrı ayrı, sıfırdan eğit ve doğrulama döneminde değerlendir. Tüm özellikler
  koşulu, ilgili deneydeki eleme sonrası aday havuzunun tamamını ifade eder.
- Aday havuzu ilgili k değerinden küçükse mevcut özelliklerin tamamını kullan;
  aynı özellik kümesine karşılık gelen yinelenen deneyleri çalıştırma ve bunu raporla.
- Her model ve özellik sayısı kombinasyonu için aynı arama bütçesiyle hiperparametre
  optimizasyonu yap. Özellik seçimine uygun olmayan klasik taban çizgilerini ayrıca
  değerlendir; uygulanamayan kombinasyonları gerekçesiyle belirt.
- Model, özellik seçimi yöntemi, özellik sayısı ve hiperparametreleri birlikte,
  önceden belirlenen birincil doğrulama metriğine göre seç.
- Her model için en başarılı özellik sayısını ve performansını belirle.
- Nihai model ailesi belirlendikten sonra bu modelin Top-25, Top-50, Top-100 ve tüm
  özellikler koşullarındaki doğrulama sonuçlarını ayrıca karşılaştır; gerekirse
  aynı protokolle yeniden eğiterek karşılaştırmayı tamamla. En iyi sonucu kaç
  özellikle aldığını açıkça belirt. Bu aşamada test verisine bakma.
- Model × özellik sayısı karşılaştırma tablosu ve performans grafiği oluştur.
  Her kombinasyon için gerçek özellik sayısı, doğrulama metrikleri, eğitim süresi,
  tahmin süresi ve hiperparametreleri CSV/JSON dosyalarına kaydet.
- Daha fazla özelliğin performansa etkisini, gereksiz özelliklerin etkisini ve
  optimum özellik sayısını tartış; en yüksek özellik sayısının en iyi olacağını varsayma.
- Nihai modeli seçilen k ve hiperparametrelerle eğitim+doğrulama verisinde yeniden
  eğit; özellik sıralamasını da bu birleşik veri üzerinde yeniden öğren.
  Bağımsız test sonucunu yalnızca nihai seçim dondurulduktan sonra raporla.
- Ablasyon deneylerinde yalnız metrik ve metrik+log koşullarına aynı seçim
  protokolünü uygula; özellik havuzlarının farklı büyüklüklerini raporla.

- Raporla: seçimin katmanlar arası kararlılığı, log özelliklerinin seçilenler içindeki
  payı, yöntemler arası fark.

## 7. Model seçim protokolü (tüm tahmin görevleri için)
- Üç dönemli kronolojik bölme:
    Eğitim     2025-01 – 2025-12
    Doğrulama  2026-01 – 2026-03
    Test       2026-04 – 2026-06
- Hiperparametre, k, özellik seçimi yöntemi ve model DOĞRULAMA döneminde birlikte seçilir (Aşama 2). Eğitim içinde ayrıca
  TimeSeriesSplit (katmanlar arası boşluk = ufuk, purge) kullanılabilir.
- Her görev için TEK MODEL seçilir (istenirse tüm kaynaklar için tek model ailesi:
  doğrulamadaki ortalama başarıya göre). Seçilen model eğitim+doğrulama ile yeniden
  eğitilir (özellik seçimi de yeniden yapılır), test BİR KEZ raporlanır.
- Teste bakarak model, k ya da hiperparametre DEĞİŞTİRİLMEZ. Test ile doğrulama
  çelişirse bu bir bulgudur: nedenini analiz et (ör. genişletme dönemleri), Sınırlılıklar'a yaz.
- Hangi dönemin kapasite genişletmesi içerdiğini her tabloda belirt.

## 8. Aşama 3 — ANA ÇIKTI: Eşiğe kalan süre (Time-to-Threshold, TTT)  [S1, S2]
Tanımlar:
- Eşikler config'de: vCPU %85, bellek %80, disk %75. (2026-11-29 kararı: yalnız EĞİTİM dönemindeki
  olay kayıtlarından türetilmiştir — VM oluşturma hataları bellek %80,5–85,5 ve vCPU %88–91'de
  başlamış; Ceph genişletme siparişleri disk %75'te verilmiştir. Gerekçe Malzeme ve Yöntem'de yazılır.)
- S1 değerlendirmesi: sabit test dönemine EK OLARAK tüm zaman çizgisi üzerinde kayan başlangıçlı
  geriye dönük test (her başlangıçta model yalnız geçmiş veriyle eğitilir). Model/k/hiperparametre
  seçimi yine yalnız doğrulama döneminde yapılır.
- Hedef değişken kullanılan MİKTARDIR (vCPU, GB, TB); kurulu kapasite bilinen dışsal
  değişkendir. Yüzde = tahmin / kapasite. (Genişletme anındaki yüzde sıçraması böylece
  modeli bozmaz; ağaç modellerinin aralık dışına tahmin yapamaması ayrıca tartışılır.)
- Gerçek TTT (t başlangıcı için): mutlak kullanımın, t anındaki kurulu kapasitenin eşik
  katını İLK aştığı ana kadar geçen gün. Veri sonuna kadar aşılmazsa SANSÜRLÜ gözlemdir.
- TTT için veri günlük düzeye toplanabilir (gerekçesini yaz); ufuk en çok 90 gün.
Yöntemler (karşılaştırmalı):
- Taban çizgileri: doğrusal trend, Theil–Sen trend (+ blok bootstrap güven aralığı).
- Dolaylı: çok ufuklu doğrudan tahmin (1–90 gün) ile ileri yol → ilk kesişim günü.
  Modeller: naif/mevsimsel naif, ETS/SARIMA, Ridge/Lasso, LightGBM, XGBoost/CatBoost.
  Aralık: kantil regresyon (LightGBM quantile) ya da konformal tahmin.
- Doğrudan: Random Survival Forest ve/veya Cox (sansürlü hedefi doğru ele alır).
Değerlendirme (geçmişe dönük, çok başlangıçlı):
- Test dönemindeki her başlangıç noktası için TTT tahmini ile gerçek TTT karşılaştırılır.
- Metrikler: gün cinsinden MAE ve medyan hata, erken/geç tahmin oranı (geç tahmin daha
  tehlikelidir, ayrıca raporla), güven aralığının kapsama oranı (%80/%95), sansürlü
  gözlemler için C-index.
- Ufuk bazlı doğruluk: tahmin edilen kullanımın 1, 7, 30, 90 gün ufkunda MAE/RMSE/MASE;
  naife karşı Diebold–Mariano (HLN düzeltmeli; özdeş tahminlerde testi atla).
- Ablasyon (S2): yalnız metrik vs metrik+log, AYNI seçim prosedürüyle; fark DM ile.
- Açıklanabilirlik: seçilen model için SHAP (ilk özellikler, log özelliklerinin payı).
- Eğer veri içinde eşik aşımı çok azsa bunu açıkça yaz; S1'in test gücünün sınırlı
  olduğunu belirt, örnekleri tek tek tablola.

İsteğe bağlı ikincil görev — kısa vadeli operasyonel tahmin:
- 24 saat sonrası kullanım tahmini, aynı protokol ve modellerle; naif ve mevsimsel naif
  taban çizgileriyle karşılaştırılır. (İstenmezse bu kısım çıkarılır.)

## 9. Aşama 4 — Log anomalisi ve arıza öngörüsü  [S3]
- Anomali: robust z-skor (medyan–MAD) taban çizgisi; Isolation Forest (çok değişkenli).
  Ek olarak örüntü ve zincirleme (cascade, birden çok servisin eşzamanlı bozulması) tespiti.
- Arıza öngörüsü: "sonraki H saat içinde arıza/bozulma başlayacak mı?" ikili
  sınıflandırması (H önceden belirlenir, ör. 6/24/72 s); lojistik regresyon ve LightGBM.
  Etiketler events.csv'den; sınıf dengesizliği raporlanır.
- TÜM eşikler göreli ya da eğitim döneminde öğrenilmiş olacak; sabit mutlak sayı YOK.
- Eşik ve hiperparametre ayarı eğitim+doğrulamada; raporlama testte.
- Değerlendirme (OLAY DÜZEYİNDE): precision, recall, F1; PR-AUC; uyarının olaydan
  ne kadar önce geldiği (medyan öncül süre); günlük yanlış alarm sayısı/oranı.
- Çıktı metinlerinde iç tutarlılık: "artış" denen anomalide oran > 1 ve değişim > 0
  olmalı vb. Birim testleriyle güvenceye al.

## 10. Aşama 5 — LLM tabanlı öneri  [S4]
- Girdi: Aşama 3–4'ün yapılandırılmış JSON özeti (TTT ve güven aralıkları, kısa vadeli
  tahmin, SHAP ilk özellikler, aktif anomaliler, arıza olasılıkları). Ham log verilmez.
- Model: güncel bir Claude modeli (model kimliğini resmi dokümantasyondan doğrula),
  sıcaklık 0, JSON şemalı çıktı: öncelik, başlık, gerekçe, kanıt alanları, aksiyonlar.
- Taban çizgisi: kural tabanlı öneri motoru (göreli eşiklerle).
- Değerlendirme:
  (a) olgu tutarlılığı — öneride geçen her sayı/bileşen/tarih girdide var mı
      (otomatik kontrol, uydurma oranı);
  (b) kural motoruyla örtüşme ve LLM'in eklediği yeni öneriler;
  (c) tekrar çalıştırmada kararlılık;
  (d) birkaç senaryo (normal, eşiğe yakın, arıza öncesi) üzerinde örnek çıktılar.
- İstemler ve ham yanıtlar `results/llm/` altına kaydedilir. API anahtarı yoksa dur
  ve bildir.

## 11. Tekrarlanabilirlik
- Sabit seed; requirements-lock.txt; `make all` tek komutla:
  veri denetimi → özellikler → deneyler → şekiller → tez tabloları.
- Tüm sayılar CSV/JSON'a yazılır.
- TEZDEKİ TABLOLAR VE METİN İÇİ SAYILAR, sonuç dosyalarından OTOMATİK üretilen .tex
  parçalarıyla gelir (`\input{}`); elle sayı yazılmaz. Şekiller results/figures'tan kopyalanır.
- Streamlit panosu isteğe bağlıdır; en sona bırakılır.

## 12. Tez yazımı
- Şablon: kou-fbe-latex-tez.
- Kurallar: referanslar/tez-kontrol-listesi.pdf — başlık dışında kalın/italik yok,
  ondalık virgül, denklemden önceki cümle "," ya da ";" ile biter, "*" kullanılmaz,
  her şekle ve tabloya metinde atıf, en çok 4 başlık düzeyi.
  referanslar/important.md — en az 70 sayfa, bol örnek.
- Bölümler:
  1. Giriş: problem, amaç, araştırma soruları, katkılar, kapsam.
  2. Genel Bilgiler: bulut kapasite planlama, zaman serisi tahmini, eşiğe kalan süre
     ve sağkalım analizi, log analizi ve AIOps, LLM'ler; ilgili çalışmalar tablosu.
  3. Malzeme ve Yöntem: Safir Bulut altyapısı, veri kaynakları, veri toplama ve ön işleme, özellik üretimi ve seçimi, model
     seçim protokolü, TTT, log hattı, LLM katmanı, değerlendirme ölçütleri, yazılım.
  4. Bulgular: S1 → S4 sırasıyla, olumsuz sonuçlar dahil.
  5. Sonuçlar ve Öneriler: soruların yanıtları; sınırlılıklar (veri kapsamı,
     az sayıda eşik aşımı, kapasite değişiklikleri, doğrulama–test farkları); gelecek çalışma
     (farklı bulut ortamlarında doğrulama ve genellenebilirlik).
  Özet / Abstract en son, Bulgular'daki sayılarla birebir.
- Kaynaklar: her biri DOI/Crossref ile doğrulanır; uydurma kaynak YASAK.
- Tez yazımına kod ve sonuçlar DONDURULDUKTAN sonra başlanır. Sonuç değişirse
  etkilenen bölümler aynı gün güncellenir.
- Makinede LaTeX yoksa kurulumu bana sor; her bölümden sonra derle ve kontrol et.

## 13. Bitti tanımı
- [ ] `make all` temiz bir klonda hatasız çalışıyor
- [ ] Tezdeki her sayı bir sonuç dosyasına izlenebiliyor
- [ ] Hiçbir model/k/hiperparametre seçimi test dönemine bakılarak yapılmadı
- [ ] Uygun aday modeller Top-25, Top-50, Top-100 ve tüm özellikler ile karşılaştırıldı
- [ ] Her modelin ve nihai modelin optimum özellik sayısı, doğrulama metrikleri, tablo ve grafiklerle raporlandı
- [ ] Veri kaynağı doğrulanmış; veri kapsamı, toplama ve ön işleme süreçleri açıklanmış
- [ ] S1–S4'ün her birine açık yanıt (evet / hayır / kısmen) ve kanıtı var
- [ ] LLM katmanı gerçekten çalıştırıldı; istem ve yanıtları kayıtlı
- [ ] Kontrol listesine uygun, hatasız derlenen PDF




