# Aşama 1 — Log Ayrıştırma ve Özellik Üretimi Raporu

> `make features` ile otomatik üretilir; elle düzenlemeyin.

## 1. Drain ile log ayrıştırma
- 273.104 log satırı; başlık (zaman, pid, seviye, logger, istek bağlamı) ayıklandı, değişken parçalar maskelendi: UUID, HEX, IP, HOST, NUM.
- Drain (benzerlik eşiği 0,4, derinlik 4) YALNIZ eğitim dönemi satırlarıyla eğitildi → **99 şablon**; doğrulama/test satırları yalnız eşleştirildi.
- Eşleşmeyen (eğitimde görülmemiş şablona düşen) satır oranı: Eğitim %0,00 (0 satır), Doğrulama %0,00 (0 satır), Test %0,00 (0 satır).
- Hazır `category` etiketiyle karşılaştırma: eğitimde satır ağırlıklı şablon saflığı %100,00; bir şablon en çok 1 kategoriye düşüyor. Kategori başına şablon sayısı: auth_failure 6, cascade_indicator 11, connection_pool_warn 5, db_connection 12, disk_io_degradation 7, io_error 11, memory_pressure 4, network_error 9, quota_pressure 2, scheduler_degradation 5, scheduler_error 3, slow_response 6, timeout 18.
- Nadir şablon (eğitimde < 5 farklı gün): 0. Bunlar çoğunlukla arızaya özgü iletilerdir; ayrı ayrı özellik olarak tutuldu, ayrıca toplamları `sablon_nadir` serisini oluşturur.
- `event_id` sütunu (olay etiketi) bu aşamada atıldı (sızıntı önlemi). Süre: 16,3 sn.

### En sık 15 şablon (eğitim)
| Kimlik | Eğitim | Doğrulama | Test | Seviye | Servis | Şablon |
|---|---|---|---|---|---|---|
| 7 | 15.238 | 3.770 | 3.926 | WARNING | nova_api | `<IP> <*> <*> HTTP/<NUM>" status: <NUM> len: <NUM> time: <NUM>` |
| 17 | 14.869 | 4.095 | 3.836 | WARNING | neutron | `Function <*> run outlasted interval by <NUM> sec` |
| 5 | 11.613 | 2.722 | 2.931 | WARNING | nova_api | `QueuePool overflow in use: <NUM>/<NUM> connections (pool_size=<NUM>, checked out <NUM>)` |
| 2 | 8.933 | 2.229 | 2.886 | WARNING | nova_api | `Project <HEX> is at <NUM> of its <*> quota <*>` |
| 8 | 6.989 | 1.689 | 1.748 | WARNING | nova_api | `Connection pool is full, discarding connection: <*> Connection pool size: <NUM>` |
| 4 | 5.979 | 1.189 | 1.404 | WARNING | nova_compute | `[instance: <UUID>] Disk vda latency high: avg write latency <NUM> ms over last <NUM> (rbd ` |
| 24 | 5.591 | 1.990 | 1.568 | WARNING | neutron | `[<UUID>] A recoverable connection/channel error occurred, trying to reconnect: [Errno <NUM` |
| 6 | 5.440 | 1.466 | 1.418 | WARNING | nova_scheduler | `Number of call queues is <NUM>, greater than warning threshold: <*> There could be a leak.` |
| 9 | 5.196 | 1.549 | 1.997 | WARNING | nova_compute | `Host <HOST> under memory pressure: ksmd sharing <NUM> pages, kswapd active, MemAvailable <` |
| 15 | 5.120 | 1.170 | 1.238 | WARNING | cinder | `Ceph pool 'volumes' is at <NUM> of usable capacity (nearfull_ratio=<NUM>)` |
| 21 | 4.716 | 1.519 | 1.864 | WARNING | nova_scheduler | `Over capacity for MEMORY_MB on resource provider <HOST>. Needed: <NUM>, Used: <NUM>, Capac` |
| 18 | 4.332 | 1.077 | 743 | WARNING | keystone | `Slow request: <*> /v3/auth/tokens took <NUM>` |
| 14 | 4.282 | 830 | 1.456 | WARNING | nova_scheduler | `Filtering removed all hosts for the request with instance ID '<UUID>'. Filter results: ['A` |
| 10 | 4.108 | 732 | 950 | WARNING | cinder | `Backup <UUID> of volume <UUID> is progressing slowly: <NUM> MB/s (expected >= <NUM> MB/s)` |
| 1 | 3.467 | 634 | 1.140 | WARNING | nova_scheduler | `Scheduling took <NUM> for request <UUID>; placement returned <NUM> allocation candidates` |

### Eğitimde görülmemiş iletilerden örnekler (doğrulama/test)

## 2. Aday özellik havuzları
Satır = zaman adımı; her özellik yalnız o adımın sonuna kadarki veriyi kullanır (ileriye bakan özellik yok; `tests/test_features.py` veriyi keserek sınar).

### Günlük havuz (Bileşen 1: kapasite / eşiğe kalan gün)
- 546 satır × **685 özellik**: log 386, metrik 288, kapasite 6, takvim 5.
- Tüm özelliklerin dolu olduğu ilk zaman: 2025-02-14 00:00:00 (ısınma: kayan pencereler en az %50 dolulukla başlar); eğitimde sabit (tek değerli) özellik: 6 {'log': 6} → Aşama 2'de elenecek.

| Grup | Alt grup | Temel seri | Özellik | Dönüşümler |
|---|---|---|---|---|
| kapasite | kapasite | 3 | 6 | esige_pay, kapasite |
| log | host | 4 | 24 | deger, fark1, oran, ort7, rz28, std7 |
| log | sablon | 99 | 297 | deger, ort7, rz28 |
| log | sablon (nadir/yeni) | 1 | 6 | deger, fark1, oran, ort7, rz28, std7 |
| log | servis | 6 | 36 | deger, fark1, oran, ort7, rz28, std7 |
| log | seviye | 3 | 18 | deger, fark1, oran, ort7, rz28, std7 |
| log | toplam | 1 | 5 | deger, fark1, ort7, rz28, std7 |
| metrik | metrik serisi | 24 | 288 | deger, egim30, egim7, egim90, gecikme1, gecikme14, gecikme28, gecikme7, ort30, ort7, std30, std7 |
| takvim | takvim | 5 | 5 |  |

### Saatlik havuz (Bileşen 2: arıza öngörüsü)
- 13.104 satır × **531 özellik**: log 401, metrik 120, kapasite 6, takvim 4.
- Tüm özelliklerin dolu olduğu ilk zaman: 2025-01-04 12:00:00 (ısınma: kayan pencereler en az %50 dolulukla başlar); eğitimde sabit (tek değerli) özellik: 7 {'log': 7} → Aşama 2'de elenecek.

| Grup | Alt grup | Temel seri | Özellik | Dönüşümler |
|---|---|---|---|---|
| kapasite | kapasite | 3 | 6 | esige_pay, kapasite |
| log | host | 4 | 28 | deger, fark1, oran, ort24, ort6, rz168, std24 |
| log | sablon | 99 | 297 | deger, ort24, rz168 |
| log | sablon (nadir/yeni) | 1 | 7 | deger, fark1, oran, ort24, ort6, rz168, std24 |
| log | servis | 6 | 42 | deger, fark1, oran, ort24, ort6, rz168, std24 |
| log | seviye | 3 | 21 | deger, fark1, oran, ort24, ort6, rz168, std24 |
| log | toplam | 1 | 6 | deger, fark1, ort24, ort6, rz168, std24 |
| metrik | metrik serisi | 12 | 120 | deger, egim24, fark1, gecikme1, gecikme24, ort24, ort6, rz168, std24, std6 |
| takvim | takvim | 4 | 4 |  |

## 3. Şekiller ve dosyalar
- `results/figures/asama1_yeni_sablon.png` — eğitimde görülmemiş ve nadir şablon sayıları ile olaylar
- Özellik sözlükleri (her özelliğin Türkçe açıklaması): `results/tables/ozellik_sozlugu_gunluk.csv`, `results/tables/ozellik_sozlugu_saatlik.csv`
- Şablon tablosu: `results/tables/log_sablonlar.csv`
- Matrisler (git dışı, yeniden üretilebilir): `data/processed/features_daily.parquet`, `data/processed/features_hourly.parquet`
