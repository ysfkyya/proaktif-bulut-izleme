# Aşama 1 — Log Ayrıştırma ve Özellik Üretimi Raporu

> `make features` ile otomatik üretilir; elle düzenlemeyin.

## 1. Drain ile log ayrıştırma
- 770.410 log satırı; başlık (zaman, pid, seviye, logger, istek bağlamı) ayıklandı, değişken parçalar maskelendi: UUID, HEX, IP, HOST, NUM.
- Drain (benzerlik eşiği 0,4, derinlik 4) YALNIZ eğitim dönemi satırlarıyla eğitildi → **103 şablon**; doğrulama/test satırları yalnız eşleştirildi.
- Eşleşmeyen (eğitimde görülmemiş şablona düşen) satır oranı: Eğitim %0,00 (0 satır), Doğrulama %2,81 (5.239 satır), Test %0,10 (113 satır).
- Hazır `category` etiketiyle karşılaştırma: eğitimde satır ağırlıklı şablon saflığı %99,93; bir şablon en çok 2 kategoriye düşüyor. Kategori başına şablon sayısı: auth_failure 7, cascade_indicator 11, connection_pool_warn 5, db_connection 7, disk_io_degradation 7, io_error 12, memory_pressure 4, network_error 9, quota_exceeded 4, quota_pressure 2, resource_exhausted 5, scheduler_degradation 4, scheduler_error 3, slow_response 6, timeout 18.
- Nadir şablon (eğitimde < 5 farklı gün): 16. Bunlar çoğunlukla arızaya özgü iletilerdir; ayrı ayrı özellik olarak tutuldu, ayrıca toplamları `sablon_nadir` serisini oluşturur.
- `event_id` sütunu (olay etiketi) bu aşamada atıldı (sızıntı önlemi). Süre: 35,7 sn.

### En sık 15 şablon (eğitim)
| Kimlik | Eğitim | Doğrulama | Test | Seviye | Servis | Şablon |
|---|---|---|---|---|---|---|
| 14 | 38.966 | 9.366 | 8.795 | WARNING | nova_api | `<IP> <*> <*> HTTP/<NUM>" status: <NUM> len: <NUM> time: <NUM>` |
| 7 | 37.554 | 9.533 | 7.520 | WARNING | neutron | `Function <*> run outlasted interval by <NUM> sec` |
| 21 | 29.414 | 9.496 | 7.043 | ERROR | keystone | `Authorization failed. The request you have made requires authentication. from <IP>` |
| 23 | 26.535 | 9.712 | 6.344 | WARNING | cinder | `Backup <UUID> of volume <UUID> is progressing slowly: <NUM> MB/s (expected >= <NUM> MB/s)` |
| 15 | 26.373 | 9.957 | 6.463 | WARNING | cinder | `Ceph cluster <UUID> is HEALTH_WARN: <NUM> slow ops, oldest one blocked for <NUM> sec, daem` |
| 83 | 23.172 | 7.254 | 5.271 | ERROR | keystone | `Unable to authenticate application credential <HEX>: Application credential has expired. f` |
| 8 | 21.519 | 5.180 | 5.101 | WARNING | nova_compute | `[<UUID>] A recoverable connection/channel error occurred, trying to reconnect: [Errno <NUM` |
| 12 | 19.144 | 4.856 | 4.372 | WARNING | nova_api | `QueuePool overflow in use: <NUM>/<NUM> connections (pool_size=<NUM>, checked out <NUM>)` |
| 16 | 18.036 | 6.534 | 4.142 | WARNING | nova_compute | `[instance: <UUID>] RBD clone of image <UUID> for instance took <NUM>` |
| 2 | 17.982 | 6.639 | 4.240 | WARNING | nova_compute | `[instance: <UUID>] Disk vda latency high: avg write latency <NUM> ms over last <NUM> (rbd ` |
| 19 | 16.495 | 3.731 | 3.686 | WARNING | nova_api | `Connection pool is full, discarding connection: <*> Connection pool size: <NUM>` |
| 17 | 13.048 | 10.164 | 2.640 | WARNING | nova_scheduler | `[instance: <UUID>] Rescheduling instance <UUID> after build failure on <HOST>: attempt <NU` |
| 4 | 12.665 | 10.306 | 2.705 | WARNING | nova_scheduler | `Got no allocation candidates from the Placement API. This could be due to insufficient res` |
| 28 | 12.561 | 10.135 | 2.767 | WARNING | nova_scheduler | `Filtering removed all hosts for the request with instance ID '<UUID>'. Filter results: ['A` |
| 18 | 12.533 | 10.153 | 2.673 | WARNING | nova_scheduler | `Only <NUM> allocation candidates returned for flavor <*> (requested <NUM> VCPU, <NUM> MB);` |

### Eğitimde görülmemiş iletilerden örnekler (doğrulama/test)
- 3.770 × `Unable to validate token: SSL exception connecting to https://keystone-int.cloud.internal:5000/v3/auth/tokens: HTTPSConn`
- 302 × `Failed to notify nova on events: keystoneauth1.exceptions.connection.SSLError: SSL exception connecting to https://keyst`
- 150 × `POST failed.: sqlalchemy.exc.TimeoutError: QueuePool limit of size 10 overflow 20 reached, connection timed out, timeout`
- 147 × `Placement API unexpected error: (pymysql.err.OperationalError) (1047, 'WSREP has not yet prepared node for application u`
- 137 × `Placement API unexpected error: QueuePool limit of size 10 overflow 20 reached, connection timed out, timeout 30.00`
- 129 × `GET failed.: sqlalchemy.exc.TimeoutError: QueuePool limit of size 10 overflow 20 reached, connection timed out, timeout `
- 106 × `Unexpected exception in API method: sqlalchemy.exc.TimeoutError: QueuePool limit of size 10 overflow 20 reached, connect`
- 26 × `Placement API unexpected error: QueuePool limit of size 30 overflow 60 reached, connection timed out, timeout 30.00`
- 21 × `GET failed.: sqlalchemy.exc.TimeoutError: QueuePool limit of size 30 overflow 60 reached, connection timed out, timeout `
- 17 × `POST failed.: sqlalchemy.exc.TimeoutError: QueuePool limit of size 30 overflow 60 reached, connection timed out, timeout`

## 2. Aday özellik havuzları
Satır = zaman adımı; her özellik yalnız o adımın sonuna kadarki veriyi kullanır (ileriye bakan özellik yok; `tests/test_features.py` veriyi keserek sınar).

### Günlük havuz (Bileşen 1: kapasite / eşiğe kalan gün)
- 546 satır × **712 özellik**: log 413, metrik 288, kapasite 6, takvim 5.
- Tüm özelliklerin dolu olduğu ilk zaman: 2025-02-14 00:00:00 (ısınma: kayan pencereler en az %50 dolulukla başlar); eğitimde sabit (tek değerli) özellik: 9 {'log': 9} → Aşama 2'de elenecek.

| Grup | Alt grup | Temel seri | Özellik | Dönüşümler |
|---|---|---|---|---|
| kapasite | kapasite | 3 | 6 | esige_pay, kapasite |
| log | host | 6 | 36 | deger, fark1, oran, ort7, rz28, std7 |
| log | sablon | 103 | 309 | deger, ort7, rz28 |
| log | sablon (nadir/yeni) | 2 | 9 | deger, fark1, oran, ort7, rz28, std7 |
| log | servis | 6 | 36 | deger, fark1, oran, ort7, rz28, std7 |
| log | seviye | 3 | 18 | deger, fark1, oran, ort7, rz28, std7 |
| log | toplam | 1 | 5 | deger, fark1, ort7, rz28, std7 |
| metrik | metrik serisi | 24 | 288 | deger, egim30, egim7, egim90, gecikme1, gecikme14, gecikme28, gecikme7, ort30, ort7, std30, std7 |
| takvim | takvim | 5 | 5 |  |

### Saatlik havuz (Bileşen 2: arıza öngörüsü)
- 13.104 satır × **560 özellik**: log 430, metrik 120, kapasite 6, takvim 4.
- Tüm özelliklerin dolu olduğu ilk zaman: 2025-01-04 12:00:00 (ısınma: kayan pencereler en az %50 dolulukla başlar); eğitimde sabit (tek değerli) özellik: 10 {'log': 10} → Aşama 2'de elenecek.

| Grup | Alt grup | Temel seri | Özellik | Dönüşümler |
|---|---|---|---|---|
| kapasite | kapasite | 3 | 6 | esige_pay, kapasite |
| log | host | 6 | 42 | deger, fark1, oran, ort24, ort6, rz168, std24 |
| log | sablon | 103 | 309 | deger, ort24, rz168 |
| log | sablon (nadir/yeni) | 2 | 10 | deger, fark1, oran, ort24, ort6, rz168, std24 |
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
