# Aşama 0 — Veri Denetimi Raporu

> Bu dosya `python -m cloudmon.audit` ile otomatik üretilir; elle düzenlemeyin.
> Kaynak: SENTETİK veri (sentetik-veri/uretec/uret.py); gerçek ortamdan alınmamıştır.

## 1. metrics.csv
- 13.104 satır, beklenen 13.104 saat; eksik saat 0, tekrar eden zaman damgası 0, eksik değer 0, sıralı: True.
- Dönem: 2025-01-01 00:00:00 → 2026-06-30 23:00:00.
- Saat dilimi: dosyada ofset bilgisi yok. Avrupa yaz saati geçiş günlerindeki satır sayıları {'2025-03-30': 24, '2025-10-26': 24, '2026-03-29': 24} (24 = tekrar/boşluk yok) → yaz saati kayması izi yok; zaman ekseni sabit ofsetli (UTC ya da UTC+3) kabul edilir. API tepe saati 14:00, dip saati 2:00.
- Yüzde tutarlılığı (kullanılan/kapasite×100 − yüzde, maks. mutlak fark): vCPU 0.0002 pp, Bellek 0.0001 pp, Disk 0.0002 pp; %0–100 dışı değer ve kapasiteyi aşan kullanım: vCPU 0/0, Bellek 0/0, Disk 0/0.

### Ölçekler (eşiklerin göreli/öğrenilmiş olması gerektiğinin kanıtı)
| Sütun | min | medyan | maks | maks/min | maks/medyan | medyan (eğitim / doğrulama / test) |
|---|---|---|---|---|---|---|
| api_requests_per_hour | 47.147,3 | 69.149,0 | 139.904,5 | 3,0 | 2,0 | 65.085 / 72.880 / 76.496 |
| api_latency_ms | 74,2 | 87,4 | 245,8 | 3,3 | 2,8 | 87 / 87 / 88 |
| error_rate_percent | 0,0132 | 0,0359 | 2,2 | 163,9 | 60,2 | 0,04 / 0,04 / 0,04 |
| network_in_mbps | 333,4 | 452,8 | 1.297,3 | 3,9 | 2,9 | 453 / 452 / 451 |
| network_out_mbps | 390,4 | 726,3 | 2.386,0 | 6,1 | 3,3 | 729 / 721 / 717 |
| vm_count | 1.408,0 | 3.256,0 | 7.225,0 | 5,1 | 2,2 | 2.375 / 4.687 / 5.716 |

### Aykırı değerler (betimsel; robust z > 5, IQR×3)
| Sütun | robust z aşan | oran | IQR dışı |
|---|---|---|---|
| vcpu_used | 0 | %0,00 | 0 |
| vcpu_usage_percent | 0 | %0,00 | 0 |
| memory_used_gb | 0 | %0,00 | 0 |
| memory_total_gb | 0 | %0,00 | 0 |
| memory_usage_percent | 0 | %0,00 | 0 |
| disk_used_tb | 0 | %0,00 | 0 |
| disk_total_tb | 0 | %0,00 | 0 |
| disk_usage_percent | 0 | %0,00 | 0 |
| api_requests_per_hour | 13 | %0,10 | 0 |
| api_latency_ms | 605 | %4,62 | 602 |
| error_rate_percent | 805 | %6,14 | 806 |
| network_in_mbps | 1101 | %8,40 | 4 |
| network_out_mbps | 354 | %2,70 | 35 |
| vm_count | 0 | %0,00 | 0 |

### Kapasite basamakları (metriklerden; ≤24 saat arayla gelen değişimler birleştirildi)
Saatlik ham değişimler `denetim_kapasite_degisimleri.csv` dosyasındadır.

| Kaynak | Başlangıç | Bitiş | Önceki | Sonraki | Net | Tür | Dönem | Eşleşen olay |
|---|---|---|---|---|---|---|---|---|
| vCPU | 24.04.2025 10:00 | 24.04.2025 10:00 | 3.072 | 3.840 | +768 | artış | Eğitim | CHG-0004 (compute_expansion) |
| vCPU | 13.07.2025 10:00 | 13.07.2025 10:00 | 3.840 | 5.120 | +1.280 | artış | Eğitim | CHG-0009 (compute_expansion) |
| vCPU | 10.10.2025 10:00 | 10.10.2025 10:00 | 5.120 | 6.784 | +1.664 | artış | Eğitim | CHG-0014 (compute_expansion) |
| vCPU | 08.01.2026 10:00 | 08.01.2026 10:00 | 6.784 | 8.704 | +1.920 | artış | Doğrulama | CHG-0019 (compute_expansion), EV-0134 (compute_host_failure), CHG-0020 (compute_expansion) |
| vCPU | 24.04.2026 10:00 | 24.04.2026 10:00 | 8.704 | 11.136 | +2.432 | artış | Test | CHG-0026 (compute_expansion) |
| Bellek | 07.06.2025 10:00 | 07.06.2025 10:00 | 24.576 | 32.256 | +7.680 | artış | Eğitim | CHG-0006 (compute_expansion) |
| Bellek | 20.09.2025 10:00 | 20.09.2025 10:00 | 32.256 | 43.008 | +10.752 | artış | Eğitim | CHG-0013 (compute_expansion) |
| Bellek | 09.01.2026 10:00 | 09.01.2026 10:00 | 43.008 | 58.368 | +15.360 | artış | Doğrulama | CHG-0019 (compute_expansion), EV-0134 (compute_host_failure), CHG-0020 (compute_expansion) |
| Bellek | 08.04.2026 10:00 | 08.04.2026 10:00 | 58.368 | 78.336 | +19.968 | artış | Test | CHG-0025 (compute_expansion) |
| Disk | 19.03.2025 10:00 | 19.03.2025 10:00 | 420 | 540 | +120 | artış | Eğitim | CHG-0002 (storage_expansion) |
| Disk | 28.07.2025 10:00 | 28.07.2025 10:00 | 540 | 720 | +180 | artış | Eğitim | CHG-0010 (storage_expansion) |
| Disk | 21.11.2025 10:00 | 21.11.2025 10:00 | 720 | 900 | +180 | artış | Eğitim | CHG-0016 (storage_expansion) |
| Disk | 05.04.2026 10:00 | 05.04.2026 10:00 | 900 | 1.180 | +280 | artış | Test | CHG-0024 (storage_expansion) |

## 2. Eşik aşımları (vCPU %85, bellek %80, disk %75)
Yaklaşma bandı: eşik − 5 pp ≤ değer < eşik.

| Kaynak | Dönem | Saat ≥ eşik | Saat yaklaşma | Gün (ort. ≥ eşik) | Gün (maks. ≥ eşik) | Maks. % (zaman) |
|---|---|---|---|---|---|---|
| vCPU | Tümü | 3383 | 2408 | 137 | 173 | 93,3 (07.10.2025 15:00) |
| vCPU | Eğitim | 2118 | 1479 | 85 | 107 | 93,3 (07.10.2025 15:00) |
| vCPU | Doğrulama | 329 | 624 | 13 | 23 | 91,0 (06.01.2026 13:00) |
| vCPU | Test | 936 | 305 | 39 | 43 | 93,2 (30.06.2026 14:00) |
| Bellek | Tümü | 4218 | 1829 | 176 | 185 | 91,4 (30.06.2026 15:00) |
| Bellek | Eğitim | 2514 | 1162 | 105 | 110 | 88,9 (16.09.2025 13:00) |
| Bellek | Doğrulama | 904 | 376 | 38 | 39 | 89,8 (08.01.2026 15:00) |
| Bellek | Test | 800 | 291 | 33 | 36 | 91,4 (30.06.2026 15:00) |
| Disk | Tümü | 3033 | 4000 | 126 | 132 | 80,9 (28.07.2025 06:00) |
| Disk | Eğitim | 2288 | 1800 | 95 | 99 | 80,9 (28.07.2025 06:00) |
| Disk | Doğrulama | 503 | 1253 | 21 | 21 | 79,3 (31.03.2026 12:00) |
| Disk | Test | 242 | 947 | 10 | 12 | 80,4 (05.04.2026 03:00) |

### Aşım epizotları (ardışık günler, günlük maks. ≥ eşik)
| Kaynak | Başlangıç | Bitiş | Gün | Tepe % | Dönem |
|---|---|---|---|---|---|
| vCPU | 26.03.2025 | 24.04.2025 | 30 | 88,7 | Eğitim |
| vCPU | 17.06.2025 | 17.06.2025 | 1 | 85,1 | Eğitim |
| vCPU | 23.06.2025 | 13.07.2025 | 21 | 93,3 | Eğitim |
| vCPU | 08.09.2025 | 10.10.2025 | 33 | 93,3 | Eğitim |
| vCPU | 08.12.2025 | 12.12.2025 | 5 | 85,9 | Eğitim |
| vCPU | 15.12.2025 | 08.01.2026 | 25 | 91,0 | Eğitim |
| vCPU | 12.03.2026 | 13.03.2026 | 2 | 85,4 | Doğrulama |
| vCPU | 16.03.2026 | 16.03.2026 | 1 | 86,2 | Doğrulama |
| vCPU | 18.03.2026 | 20.03.2026 | 3 | 86,1 | Doğrulama |
| vCPU | 23.03.2026 | 24.04.2026 | 33 | 91,1 | Doğrulama |
| vCPU | 11.06.2026 | 12.06.2026 | 2 | 85,4 | Test |
| vCPU | 14.06.2026 | 30.06.2026 | 17 | 93,2 | Test |
| Bellek | 24.04.2025 | 07.06.2025 | 45 | 85,8 | Eğitim |
| Bellek | 11.08.2025 | 20.09.2025 | 41 | 88,9 | Eğitim |
| Bellek | 08.12.2025 | 09.01.2026 | 33 | 89,8 | Eğitim |
| Bellek | 02.03.2026 | 08.04.2026 | 38 | 89,6 | Doğrulama |
| Bellek | 03.06.2026 | 30.06.2026 | 28 | 91,4 | Test |
| Disk | 24.02.2025 | 19.03.2025 | 24 | 78,0 | Eğitim |
| Disk | 01.07.2025 | 28.07.2025 | 28 | 80,9 | Eğitim |
| Disk | 06.10.2025 | 21.11.2025 | 47 | 77,5 | Eğitim |
| Disk | 11.03.2026 | 05.04.2026 | 26 | 80,4 | Doğrulama |
| Disk | 24.06.2026 | 30.06.2026 | 7 | 76,3 | Test |

Epizot sayıları: vcpu_gunluk_maks = 12, vcpu_gunluk_ort = 8, memory_gunluk_maks = 5, memory_gunluk_ort = 5, disk_gunluk_maks = 5, disk_gunluk_ort = 5.

## 3. events.csv
- 227 olay; türler: {'incident': 152, 'change': 29, 'degradation': 28, 'maintenance': 18}; şiddet: {'SEV3': 78, 'SEV4': 53, 'SEV2': 49, 'CHANGE': 29, 'MAINT': 18}.
- Tutarlılık: tekrar eden kimlik 0, bitiş<başlangıç 0, süre alanı tutarsız 0, veri aralığı dışı 0.
- Arıza+bozulma: 180 (dönem: {'egitim': 119, 'dogrulama': 32, 'test': 29}); bakımla çakışan: 0.
- Öncül başlangıç (precursor_start) yalnız 133/180 arıza/bozulmada dolu; öncül→başlangıç süresi (dk) min 501, medyan 1.149, maks 1.797; öncülün başlangıçtan sonra olduğu kayıt: 0.
- incidents.csv: 180 satır; events.csv arıza+bozulma kimlikleriyle aynı küme: True.

| Tür | Olay tipi | Sayı | Öncül dolu | Medyan süre (dk) |
|---|---|---|---|---|
| change | capacity_order | 11 | 0 | 6 |
| change | compute_expansion | 9 | 0 | 360 |
| change | storage_expansion | 4 | 0 | 360 |
| change | storage_order | 5 | 0 | 6 |
| degradation | libvirt_hang | 28 | 22 | 134 |
| incident | ceph_slow_ops | 27 | 16 | 162 |
| incident | compute_host_failure | 22 | 16 | 147 |
| incident | galera_pool_exhaustion | 25 | 17 | 142 |
| incident | keystone_cache_failure | 20 | 17 | 182 |
| incident | l3_ha_failover | 18 | 12 | 160 |
| incident | neutron_ovs_agent_failure | 22 | 18 | 166 |
| incident | rabbitmq_partition | 18 | 15 | 156 |
| maintenance | maintenance_window | 18 | 0 | 330 |

### Olay türü × dönem
| Tür | Eğitim | Doğrulama | Test |
|---|---|---|---|
| change | 18 | 5 | 6 |
| degradation | 19 | 5 | 4 |
| incident | 100 | 27 | 25 |
| maintenance | 12 | 3 | 3 |

### Değişiklik kayıtları ve kayıttaki yüzdelerin metriklerle kıyası
| Kimlik | Tip | Başlangıç | Dönem | Kayıttaki % | Metrik (7 g maks. bellek / vCPU ya da anlık disk) |
|---|---|---|---|---|---|
| CHG-0001 | storage_order | 27.02.2025 | Eğitim | 75,5 | 75,5 |
| CHG-0002 | storage_expansion | 19.03.2025 | Eğitim | — | — |
| CHG-0003 | capacity_order | 27.03.2025 | Eğitim | — | — |
| CHG-0004 | compute_expansion | 24.04.2025 | Eğitim | — | — |
| CHG-0005 | capacity_order | 28.04.2025 | Eğitim | 81,6 | 81,6 / 88,7 |
| CHG-0006 | compute_expansion | 07.06.2025 | Eğitim | — | — |
| CHG-0007 | capacity_order | 23.06.2025 | Eğitim | — | — |
| CHG-0008 | storage_order | 04.07.2025 | Eğitim | 75,6 | 75,6 |
| CHG-0009 | compute_expansion | 13.07.2025 | Eğitim | — | — |
| CHG-0010 | storage_expansion | 28.07.2025 | Eğitim | — | — |
| CHG-0011 | capacity_order | 11.08.2025 | Eğitim | 80,9 | 80,9 / 79,0 |
| CHG-0012 | capacity_order | 09.09.2025 | Eğitim | — | — |
| CHG-0013 | compute_expansion | 20.09.2025 | Eğitim | — | — |
| CHG-0014 | compute_expansion | 10.10.2025 | Eğitim | — | — |
| CHG-0015 | storage_order | 13.10.2025 | Eğitim | 75,6 | 75,6 |
| CHG-0016 | storage_expansion | 21.11.2025 | Eğitim | — | — |
| CHG-0017 | capacity_order | 08.12.2025 | Eğitim | 80,7 | 80,7 / 85,1 |
| CHG-0018 | capacity_order | 09.12.2025 | Eğitim | — | — |
| CHG-0019 | compute_expansion | 08.01.2026 | Doğrulama | — | — |
| CHG-0020 | compute_expansion | 09.01.2026 | Doğrulama | — | — |
| CHG-0021 | capacity_order | 02.03.2026 | Doğrulama | 80,7 | 80,7 / 83,2 |
| CHG-0022 | storage_order | 12.03.2026 | Doğrulama | 75,4 | 75,4 |
| CHG-0023 | capacity_order | 16.03.2026 | Doğrulama | — | — |
| CHG-0024 | storage_expansion | 05.04.2026 | Test | — | — |
| CHG-0025 | compute_expansion | 08.04.2026 | Test | — | — |
| CHG-0026 | compute_expansion | 24.04.2026 | Test | — | — |
| CHG-0027 | capacity_order | 05.06.2026 | Test | 80,8 | 80,8 / 82,6 |
| CHG-0028 | capacity_order | 15.06.2026 | Test | — | — |
| CHG-0029 | storage_order | 28.06.2026 | Test | 75,6 | 75,6 |

### Kapasite tükenmesi olayları ve olay sırasındaki maks. kullanım
| Kimlik | Başlangıç | Bitiş | Dönem | Bellek maks. % | vCPU maks. % |
|---|---|---|---|---|---|

## 4. raw_logs.csv.gz
- 273.104 satır (2025-01-01 00:33:39.990000 → 2026-06-30 23:59:43.317000); seviye: {'WARNING': 219525, 'ERROR': 51825, 'CRITICAL': 1754}; eksik değer: {'event_id': 273104}.
- Tekrar eden satır (zaman+host+metin) 0; sıralı: True; raw_line içindeki zaman/seviye ile sütun uyuşmazlığı 0/0.
- Logsuz saat 1; saatlik satır min 1, medyan 16, maks 158.
- Host grupları (benzersiz host): {'cmp-a': 48, 'cmp-b': 24, 'ctl': 3, 'net': 3}.
- Ham loglar yalnız WARNING/ERROR/CRITICAL içerir; log_features.csv'deki total_log_count (medyan 92.480/saat, INFO dahil) ham veriden yeniden üretilemez → kullanılmayacak.
- **Sızıntı riski:** `event_id` sütunu 0 satırda (%0,0) dolu; 0 olaya bağlı (events.csv içinde: 0; türler {}). Bu sütun olay etiketinin kendisidir; özellik üretiminde KULLANILMAYACAK. Hazır `category` sütunu da Drain çıktısıyla yalnız karşılaştırma için kullanılacak.

### log_features.csv çapraz kontrolü
| Sütun | Ham toplam | log_features toplam | Eşit saat oranı | Maks. fark |
|---|---|---|---|---|
| auth_failure_count | 8.187 | 8.187 | 1,0000 | 0 |
| cascade_indicator_count | 26.376 | 26.376 | 1,0000 | 0 |
| connection_pool_warn_count | 42.587 | 42.587 | 1,0000 | 0 |
| db_connection_count | 7.545 | 7.545 | 1,0000 | 0 |
| disk_io_degradation_count | 28.544 | 28.544 | 1,0000 | 0 |
| io_error_count | 8.272 | 8.272 | 1,0000 | 0 |
| memory_pressure_count | 21.909 | 21.909 | 1,0000 | 0 |
| network_error_count | 8.792 | 8.792 | 1,0000 | 0 |
| quota_pressure_count | 14.815 | 14.815 | 1,0000 | 0 |
| scheduler_degradation_count | 22.223 | 22.223 | 1,0000 | 0 |
| scheduler_error_count | 4.080 | 4.080 | 1,0000 | 0 |
| slow_response_count | 63.071 | 63.071 | 1,0000 | 0 |
| timeout_count | 16.703 | 16.703 | 1,0000 | 0 |
| total_errors | 53.579 | 53.579 | 1,0000 | 0 |
| total_warning_count | 219.525 | 219.525 | 1,0000 | 0 |
| critical_count | 1.754 | 1.754 | 1,0000 | 0 |
| cinder_errors | 9.242 | 9.242 | 1,0000 | 0 |
| keystone_errors | 7.063 | 7.063 | 1,0000 | 0 |
| neutron_errors | 13.349 | 13.349 | 1,0000 | 0 |
| nova_api_errors | 4.598 | 4.598 | 1,0000 | 0 |
| nova_compute_errors | 10.076 | 10.076 | 1,0000 | 0 |
| nova_scheduler_errors | 9.251 | 9.251 | 1,0000 | 0 |
Ham veriyle karşılaştırılamayan log_features sütunları: ['resource_exhausted_count', 'quota_exceeded_count', 'total_log_count', 'error_log_ratio'].

## 5. Şekiller
- `results/figures/denetim_kullanim_yuzde.png`
- `results/figures/denetim_mutlak_kapasite.png`
- `results/figures/denetim_api_hata.png`
- `results/figures/denetim_log_hacmi.png`
- `results/figures/denetim_olay_zaman_cizelgesi.png`
- `results/figures/denetim_donem_dagilim.png`

## 6. Tablolar
- `results/tables/denetim_tanimlayici.csv`
- `results/tables/denetim_sutunlar.csv`
- `results/tables/denetim_aykiri.csv`
- `results/tables/denetim_kapasite_degisimleri.csv`
- `results/tables/denetim_esik_asimlari.csv`
- `results/tables/denetim_esik_epizotlari.csv`
- `results/tables/denetim_olay_turleri.csv`
- `results/tables/denetim_olay_donem.csv`
- `results/tables/denetim_degisiklikler.csv`
- `results/tables/denetim_kapasite_olaylari.csv`
- `results/tables/denetim_kapasite_basamaklari.csv`
- `results/tables/denetim_log_dagilim.csv`
- `results/tables/denetim_log_kategori.csv`
- `results/tables/denetim_log_capraz_kontrol.csv`
