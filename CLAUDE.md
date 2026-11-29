# Tez Çalışması — Oturum Başlangıç Talimatı

Bu dizin Yusuf'un KOU FBE Yazılım Mühendisliği yüksek lisans tezidir. Tez ve kod **sıfırdan, adım adım, birlikte** oluşturuluyor.

## Her oturumun başında (zorunlu)
1. `yönergeler.md` dosyasını oku — görev tanımı ve kurallar buradadır (yetkili kaynak).
2. `DURUM.md` dosyasını oku — nerede kaldığımız, alınan kararlar ve sıradaki adım buradadır.
3. Kullanıcıya kısaca "şu adımda kalmıştık, sıradaki adım şu" diye özetle ve onay al.

## Çalışma kuralları
- Adım adım ilerle; bir adım bitmeden diğerine geçme, dallanma yapma.
- Her kararı **nedeniyle** birlikte açıkla ve `DURUM.md` karar günlüğüne yaz.
- Her adımın sonunda `DURUM.md`'yi güncelle (tamamlanan iş, değişen dosyalar, sıradaki adım).
- Veri **gerçektir**: Safir Bulut (OpenStack) — metrikler Thanos, loglar OpenSearch. Asla "sentetik" denmez.
- Ham veri `safir-data/` altındadır ve değiştirilmez.

## Dizin yapısı
- `safir-data/` — ham veri: metrics.csv, raw_logs.csv.gz, events.csv (girdi); log_features.csv ve incidents.csv yalnızca çapraz kontrol
- Git deposu: commit yalnız kullanıcı onayıyla, push yok; safir-data/ .gitignore'da
- `kou-fbe-latex-tez/` — LaTeX tez şablonu (kou.cls)
- `referanslar/` — tez yazım kılavuzu, kontrol listesi, örnek tezler, `important.md`
