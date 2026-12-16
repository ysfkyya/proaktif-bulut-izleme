# Aşama 0 — Veri Denetimi Raporu

> Bu dosya `python -m cloudmon.audit` ile otomatik üretilir; elle düzenlemeyin.
> Kaynak: Safir Bulut (OpenStack) — metrikler Thanos, loglar OpenSearch, olaylar olay kayıtları.

## 1. metrics.csv
- 13.104 satır, beklenen 13.104 saat; eksik saat 0, tekrar eden zaman damgası 0, eksik değer 0, sıralı: True.
- Dönem: 2025-01-01 00:00:00 → 2026-06-30 23:00:00.
- Saat dilimi: dosyada ofset bilgisi yok. Avrupa yaz saati geçiş günlerindeki satır sayıları {'2025-03-30': 24, '2025-10-26': 24, '2026-03-29': 24} (24 = tekrar/boşluk yok) → yaz saati kayması izi yok; zaman ekseni sabit ofsetli (UTC ya da UTC+3) kabul edilir. API tepe saati 11:00, dip saati 4:00.
- Yüzde tutarlılığı (kullanılan/kapasite×100 − yüzde, maks. mutlak fark): vCPU 0.0091 pp, Bellek 0.0001 pp, Disk 0.0002 pp; %0–100 dışı değer ve kapasiteyi aşan kullanım: vCPU 0/0, Bellek 0/0, Disk 0/0.

### Ölçekler (eşiklerin göreli/öğrenilmiş olması gerektiğinin kanıtı)
| Sütun | min | medyan | maks | maks/min | maks/medyan | medyan (eğitim / doğrulama / test) |
|---|---|---|---|---|---|---|
| api_requests_per_hour | 68.351,2 | 102.947,1 | 295.558,1 | 4,3 | 2,9 | 94.344 / 108.698 / 111.441 |
| api_latency_ms | 71,5 | 90,7 | 1.903,6 | 26,6 | 21,0 | 89 / 93 / 95 |
| error_rate_percent | 0,0059 | 0,0513 | 44,1 | 7.474,7 | 859,7 | 0,05 / 0,05 / 0,05 |
| network_in_mbps | 520,0 | 1.160,6 | 3.447,5 | 6,6 | 3,0 | 1.043 / 1.335 / 1.434 |
| network_out_mbps | 634,1 | 1.541,2 | 4.330,7 | 6,8 | 2,8 | 1.409 / 1.915 / 2.076 |
| vm_count | 1.097,0 | 1.671,5 | 2.575,0 | 2,3 | 1,5 | 1.476 / 1.992 / 2.143 |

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
| api_requests_per_hour | 47 | %0,36 | 37 |
| api_latency_ms | 235 | %1,79 | 256 |
| error_rate_percent | 330 | %2,52 | 338 |
| network_in_mbps | 0 | %0,00 | 0 |
| network_out_mbps | 9 | %0,07 | 10 |
| vm_count | 0 | %0,00 | 0 |

### Kapasite basamakları (metriklerden; ≤24 saat arayla gelen değişimler birleştirildi)
Saatlik ham değişimler `denetim_kapasite_degisimleri.csv` dosyasındadır.

| Kaynak | Başlangıç | Bitiş | Önceki | Sonraki | Net | Tür | Dönem | Eşleşen olay |
|---|---|---|---|---|---|---|---|---|
| vCPU | 11.06.2025 00:00 | 11.06.2025 14:00 | 3.072 | 4.608 | +1.536 | artış | Eğitim | CHG-002 (compute_expansion) |
| vCPU | 16.06.2025 16:00 | 16.06.2025 17:00 | 4.608 | 4.544 | -64 | geçici düşüş | Eğitim | EV-0021 (compute_host_failure) |
| vCPU | 19.06.2025 15:00 | 19.06.2025 16:00 | 4.544 | 4.608 | +64 | geri dönüş | Eğitim | — |
| vCPU | 27.06.2025 06:00 | 27.06.2025 07:00 | 4.608 | 4.544 | -64 | geçici düşüş | Eğitim | EV-0024 (compute_host_failure) |
| vCPU | 30.06.2025 20:00 | 30.06.2025 21:00 | 4.544 | 4.608 | +64 | geri dönüş | Eğitim | — |
| vCPU | 05.09.2025 09:00 | 05.09.2025 10:00 | 4.608 | 4.544 | -64 | geçici düşüş | Eğitim | EV-0034 (compute_host_failure) |
| vCPU | 06.09.2025 21:00 | 06.09.2025 22:00 | 4.544 | 4.608 | +64 | geri dönüş | Eğitim | — |
| vCPU | 03.11.2025 10:00 | 03.11.2025 11:00 | 4.608 | 4.544 | -64 | geçici düşüş | Eğitim | EV-0046 (compute_host_failure) |
| vCPU | 06.11.2025 20:00 | 06.11.2025 21:00 | 4.544 | 4.608 | +64 | geri dönüş | Eğitim | — |
| vCPU | 28.01.2026 00:00 | 28.01.2026 15:00 | 4.608 | 6.656 | +2.048 | artış | Doğrulama | CHG-009 (compute_expansion) |
| vCPU | 04.02.2026 00:00 | 04.02.2026 01:00 | 6.656 | 6.592 | -64 | geçici düşüş | Doğrulama | EV-0058 (compute_host_failure) |
| vCPU | 07.02.2026 19:00 | 07.02.2026 20:00 | 6.592 | 6.656 | +64 | geri dönüş | Doğrulama | — |
| vCPU | 18.02.2026 12:00 | 20.02.2026 12:00 | 6.656 | 6.144 | -512 | kalıcı düşüş | Doğrulama | CHG-011 (compute_decommission) |
| vCPU | 21.04.2026 01:00 | 21.04.2026 01:00 | 6.144 | 6.048 | -96 | geçici düşüş | Test | EV-0071 (compute_host_failure) |
| vCPU | 25.04.2026 00:00 | 25.04.2026 01:00 | 6.048 | 6.144 | +96 | geri dönüş | Test | — |
| vCPU | 24.05.2026 05:00 | 24.05.2026 06:00 | 6.144 | 6.048 | -96 | geçici düşüş | Test | EV-0078 (compute_host_failure) |
| vCPU | 27.05.2026 14:00 | 27.05.2026 15:00 | 6.048 | 6.144 | +96 | geri dönüş | Test | — |
| Bellek | 11.06.2025 00:00 | 11.06.2025 14:00 | 24.576 | 36.864 | +12.288 | artış | Eğitim | CHG-002 (compute_expansion) |
| Bellek | 16.06.2025 16:00 | 16.06.2025 17:00 | 36.864 | 36.352 | -512 | geçici düşüş | Eğitim | EV-0021 (compute_host_failure) |
| Bellek | 19.06.2025 15:00 | 19.06.2025 16:00 | 36.352 | 36.864 | +512 | geri dönüş | Eğitim | — |
| Bellek | 27.06.2025 06:00 | 27.06.2025 07:00 | 36.864 | 36.352 | -512 | geçici düşüş | Eğitim | EV-0024 (compute_host_failure) |
| Bellek | 30.06.2025 20:00 | 30.06.2025 21:00 | 36.352 | 36.864 | +512 | geri dönüş | Eğitim | — |
| Bellek | 05.09.2025 09:00 | 05.09.2025 10:00 | 36.864 | 36.352 | -512 | geçici düşüş | Eğitim | EV-0034 (compute_host_failure) |
| Bellek | 06.09.2025 21:00 | 06.09.2025 22:00 | 36.352 | 36.864 | +512 | geri dönüş | Eğitim | — |
| Bellek | 03.11.2025 10:00 | 03.11.2025 11:00 | 36.864 | 36.352 | -512 | geçici düşüş | Eğitim | EV-0046 (compute_host_failure) |
| Bellek | 06.11.2025 20:00 | 06.11.2025 21:00 | 36.352 | 36.864 | +512 | geri dönüş | Eğitim | — |
| Bellek | 28.01.2026 00:00 | 28.01.2026 15:00 | 36.864 | 53.248 | +16.384 | artış | Doğrulama | CHG-009 (compute_expansion) |
| Bellek | 04.02.2026 00:00 | 04.02.2026 01:00 | 53.248 | 52.736 | -512 | geçici düşüş | Doğrulama | EV-0058 (compute_host_failure) |
| Bellek | 07.02.2026 19:00 | 07.02.2026 20:00 | 52.736 | 53.248 | +512 | geri dönüş | Doğrulama | — |
| Bellek | 18.02.2026 12:00 | 20.02.2026 12:00 | 53.248 | 49.152 | -4.096 | kalıcı düşüş | Doğrulama | CHG-011 (compute_decommission) |
| Bellek | 21.04.2026 01:00 | 21.04.2026 02:00 | 49.152 | 48.384 | -768 | geçici düşüş | Test | EV-0071 (compute_host_failure) |
| Bellek | 25.04.2026 00:00 | 25.04.2026 01:00 | 48.384 | 49.152 | +768 | geri dönüş | Test | — |
| Bellek | 24.05.2026 05:00 | 24.05.2026 06:00 | 49.152 | 48.384 | -768 | geçici düşüş | Test | EV-0078 (compute_host_failure) |
| Bellek | 27.05.2026 14:00 | 27.05.2026 15:00 | 48.384 | 49.152 | +768 | geri dönüş | Test | — |
| Disk | 25.09.2025 00:00 | 25.09.2025 00:00 | 420 | 560 | +140 | artış | Eğitim | — |
| Disk | 12.03.2026 00:00 | 12.03.2026 00:00 | 560 | 720 | +160 | artış | Doğrulama | — |

## 2. Eşik aşımları (vCPU %85, bellek %80, disk %75)
Yaklaşma bandı: eşik − 5 pp ≤ değer < eşik.

| Kaynak | Dönem | Saat ≥ eşik | Saat yaklaşma | Gün (ort. ≥ eşik) | Gün (maks. ≥ eşik) | Maks. % (zaman) |
|---|---|---|---|---|---|---|
| vCPU | Tümü | 343 | 388 | 0 | 73 | 98,5 (29.04.2025 14:00) |
| vCPU | Eğitim | 333 | 354 | 0 | 69 | 98,5 (29.04.2025 14:00) |
| vCPU | Doğrulama | 7 | 20 | 0 | 3 | 86,3 (09.01.2026 11:00) |
| vCPU | Test | 3 | 14 | 0 | 1 | 86,3 (29.06.2026 15:00) |
| Bellek | Tümü | 340 | 954 | 6 | 40 | 87,2 (27.01.2026 11:00) |
| Bellek | Eğitim | 135 | 526 | 0 | 20 | 84,1 (10.06.2025 10:00) |
| Bellek | Doğrulama | 205 | 238 | 6 | 20 | 87,2 (27.01.2026 11:00) |
| Bellek | Test | 0 | 190 | 0 | 0 | 77,9 (26.06.2026 11:00) |
| Disk | Tümü | 2542 | 2346 | 106 | 113 | 82,4 (20.09.2025 22:00) |
| Disk | Eğitim | 1448 | 1760 | 61 | 64 | 82,4 (20.09.2025 22:00) |
| Disk | Doğrulama | 1094 | 586 | 45 | 49 | 80,1 (11.03.2026 17:00) |
| Disk | Test | 0 | 0 | 0 | 0 | 68,7 (29.06.2026 18:00) |

### Aşım epizotları (ardışık günler, günlük maks. ≥ eşik)
| Kaynak | Başlangıç | Bitiş | Gün | Tepe % | Dönem |
|---|---|---|---|---|---|
| vCPU | 23.01.2025 | 23.01.2025 | 1 | 88,0 | Eğitim |
| vCPU | 30.01.2025 | 31.01.2025 | 2 | 89,2 | Eğitim |
| vCPU | 03.02.2025 | 07.02.2025 | 5 | 91,4 | Eğitim |
| vCPU | 26.02.2025 | 28.02.2025 | 3 | 94,6 | Eğitim |
| vCPU | 03.03.2025 | 03.03.2025 | 1 | 90,9 | Eğitim |
| vCPU | 07.03.2025 | 07.03.2025 | 1 | 88,0 | Eğitim |
| vCPU | 17.03.2025 | 20.03.2025 | 4 | 91,2 | Eğitim |
| vCPU | 24.03.2025 | 28.03.2025 | 5 | 93,8 | Eğitim |
| vCPU | 02.04.2025 | 02.04.2025 | 1 | 93,7 | Eğitim |
| vCPU | 04.04.2025 | 04.04.2025 | 1 | 92,8 | Eğitim |
| vCPU | 07.04.2025 | 11.04.2025 | 5 | 94,7 | Eğitim |
| vCPU | 14.04.2025 | 18.04.2025 | 5 | 88,6 | Eğitim |
| vCPU | 21.04.2025 | 22.04.2025 | 2 | 88,4 | Eğitim |
| vCPU | 24.04.2025 | 25.04.2025 | 2 | 87,7 | Eğitim |
| vCPU | 28.04.2025 | 30.04.2025 | 3 | 98,5 | Eğitim |
| vCPU | 02.05.2025 | 02.05.2025 | 1 | 95,6 | Eğitim |
| vCPU | 05.05.2025 | 09.05.2025 | 5 | 89,0 | Eğitim |
| vCPU | 12.05.2025 | 16.05.2025 | 5 | 98,1 | Eğitim |
| vCPU | 20.05.2025 | 23.05.2025 | 4 | 95,7 | Eğitim |
| vCPU | 26.05.2025 | 30.05.2025 | 5 | 98,5 | Eğitim |
| vCPU | 02.06.2025 | 05.06.2025 | 4 | 98,5 | Eğitim |
| vCPU | 10.06.2025 | 10.06.2025 | 1 | 91,1 | Eğitim |
| vCPU | 27.11.2025 | 28.11.2025 | 2 | 95,7 | Eğitim |
| vCPU | 01.12.2025 | 01.12.2025 | 1 | 87,6 | Eğitim |
| vCPU | 09.01.2026 | 09.01.2026 | 1 | 86,3 | Doğrulama |
| vCPU | 21.01.2026 | 22.01.2026 | 2 | 85,8 | Doğrulama |
| vCPU | 29.06.2026 | 29.06.2026 | 1 | 86,3 | Test |
| Bellek | 12.05.2025 | 16.05.2025 | 5 | 80,8 | Eğitim |
| Bellek | 20.05.2025 | 23.05.2025 | 4 | 83,1 | Eğitim |
| Bellek | 26.05.2025 | 30.05.2025 | 5 | 83,5 | Eğitim |
| Bellek | 02.06.2025 | 05.06.2025 | 4 | 83,5 | Eğitim |
| Bellek | 10.06.2025 | 10.06.2025 | 1 | 84,1 | Eğitim |
| Bellek | 30.12.2025 | 30.12.2025 | 1 | 80,0 | Eğitim |
| Bellek | 02.01.2026 | 02.01.2026 | 1 | 80,7 | Doğrulama |
| Bellek | 05.01.2026 | 09.01.2026 | 5 | 82,4 | Doğrulama |
| Bellek | 12.01.2026 | 16.01.2026 | 5 | 83,1 | Doğrulama |
| Bellek | 19.01.2026 | 27.01.2026 | 9 | 87,2 | Doğrulama |
| Disk | 19.07.2025 | 19.07.2025 | 1 | 75,1 | Eğitim |
| Disk | 23.07.2025 | 26.07.2025 | 4 | 75,2 | Eğitim |
| Disk | 28.07.2025 | 24.09.2025 | 59 | 82,4 | Eğitim |
| Disk | 22.01.2026 | 11.03.2026 | 49 | 80,1 | Doğrulama |

Epizot sayıları: vcpu_gunluk_maks = 27, vcpu_gunluk_ort = 0, memory_gunluk_maks = 10, memory_gunluk_ort = 2, disk_gunluk_maks = 4, disk_gunluk_ort = 4.

## 3. events.csv
- 101 olay; türler: {'incident': 45, 'degradation': 26, 'maintenance': 18, 'change': 12}; şiddet: {'SEV4': 38, 'SEV3': 23, 'MAINT': 18, 'CHANGE': 12, 'SEV2': 9, 'SEV1': 1}.
- Tutarlılık: tekrar eden kimlik 0, bitiş<başlangıç 0, süre alanı tutarsız 0, veri aralığı dışı 0.
- Arıza+bozulma: 71 (dönem: {'egitim': 44, 'dogrulama': 17, 'test': 10}); bakımla çakışan: 5.
- Öncül başlangıç (precursor_start) yalnız 21/71 arıza/bozulmada dolu; öncül→başlangıç süresi (dk) min 24, medyan 69, maks 383; öncülün başlangıçtan sonra olduğu kayıt: 0.
- incidents.csv: 71 satır; events.csv arıza+bozulma kimlikleriyle aynı küme: True.

| Tür | Olay tipi | Sayı | Öncül dolu | Medyan süre (dk) |
|---|---|---|---|---|
| change | api_scaleout | 1 | 0 | 150 |
| change | api_scaleout_order | 1 | 0 | 1 |
| change | capacity_order | 3 | 0 | 1 |
| change | compute_decommission | 1 | 0 | 3.720 |
| change | compute_expansion | 2 | 0 | 1.800 |
| change | db_pool_tuning | 1 | 0 | 45 |
| change | snapshot_retention_change | 1 | 0 | 30 |
| change | storage_order | 2 | 0 | 1 |
| degradation | api_flood | 4 | 0 | 11.724 |
| degradation | ceph_rebalance | 2 | 0 | 4.013 |
| degradation | libvirt_hang | 11 | 7 | 145 |
| degradation | stale_app_credential | 6 | 0 | 9.493 |
| degradation | subnet_ip_exhaustion | 3 | 0 | 3.753 |
| incident | capacity_exhaustion | 9 | 0 | 4.440 |
| incident | ceph_slow_ops | 6 | 3 | 304 |
| incident | compute_host_failure | 7 | 3 | 124 |
| incident | galera_pool_exhaustion | 3 | 3 | 33 |
| incident | keystone_cache_failure | 3 | 0 | 54 |
| incident | l3_ha_failover | 3 | 0 | 9 |
| incident | neutron_ovs_agent_failure | 7 | 4 | 80 |
| incident | post_upgrade_rpc_regression | 1 | 0 | 1.995 |
| incident | rabbitmq_partition | 5 | 1 | 78 |
| incident | tls_cert_expiry | 1 | 0 | 85 |
| maintenance | maintenance_window | 17 | 0 | 330 |
| maintenance | release_upgrade | 1 | 0 | 370 |

### Olay türü × dönem
| Tür | Eğitim | Doğrulama | Test |
|---|---|---|---|
| change | 7 | 4 | 1 |
| degradation | 19 | 3 | 4 |
| incident | 25 | 14 | 6 |
| maintenance | 12 | 3 | 3 |

### Değişiklik kayıtları ve kayıttaki yüzdelerin metriklerle kıyası
| Kimlik | Tip | Başlangıç | Dönem | Kayıttaki % | Metrik (7 g maks. bellek / vCPU ya da anlık disk) |
|---|---|---|---|---|---|
| CHG-001 | capacity_order | 04.04.2025 | Eğitim | 84,6 | 77,3 / 93,8 |
| CHG-002 | compute_expansion | 10.06.2025 | Eğitim | — | — |
| CHG-003 | storage_order | 25.07.2025 | Eğitim | 75,0 | 74,9 |
| CHG-004 | api_scaleout_order | 18.09.2025 | Eğitim | — | — |
| CHG-005 | snapshot_retention_change | 22.09.2025 | Eğitim | — | — |
| CHG-006 | api_scaleout | 14.10.2025 | Eğitim | — | — |
| CHG-007 | capacity_order | 23.12.2025 | Eğitim | 85,0 | 77,6 / 76,9 |
| CHG-008 | storage_order | 24.01.2026 | Doğrulama | 75,1 | 75,1 |
| CHG-009 | compute_expansion | 27.01.2026 | Doğrulama | — | — |
| CHG-010 | db_pool_tuning | 09.02.2026 | Doğrulama | — | — |
| CHG-011 | compute_decommission | 18.02.2026 | Doğrulama | — | — |
| CHG-012 | capacity_order | 25.06.2026 | Test | 84,8 | 77,4 / 82,3 |

### Kapasite tükenmesi olayları ve olay sırasındaki maks. kullanım
| Kimlik | Başlangıç | Bitiş | Dönem | Bellek maks. % | vCPU maks. % |
|---|---|---|---|---|---|
| CAP-001 | 20.05.2025 12:00 | 23.05.2025 18:00 | Eğitim | 83,1 | 93,4 |
| CAP-002 | 26.05.2025 11:00 | 30.05.2025 18:00 | Eğitim | 83,4 | 98,5 |
| CAP-003 | 02.06.2025 11:00 | 05.06.2025 13:00 | Eğitim | 83,5 | 98,5 |
| CAP-004 | 10.06.2025 10:00 | 10.06.2025 18:00 | Eğitim | 84,1 | 91,1 |
| CAP-005 | 05.01.2026 12:00 | 06.01.2026 17:00 | Doğrulama | 82,1 | 77,6 |
| CAP-006 | 09.01.2026 11:00 | 09.01.2026 17:00 | Doğrulama | 82,4 | 86,3 |
| CAP-007 | 12.01.2026 12:00 | 16.01.2026 17:00 | Doğrulama | 83,1 | 79,7 |
| CAP-008 | 19.01.2026 10:00 | 24.01.2026 10:00 | Doğrulama | 86,7 | 85,8 |
| CAP-009 | 26.01.2026 09:00 | 27.01.2026 19:00 | Doğrulama | 87,2 | 79,4 |

## 4. raw_logs.csv.gz
- 770.410 satır (2025-01-01 00:00:14.361000 → 2026-06-30 23:58:17.100000); seviye: {'WARNING': 596099, 'ERROR': 174243, 'CRITICAL': 68}; eksik değer: {'event_id': 629745}.
- Tekrar eden satır (zaman+host+metin) 0; sıralı: True; raw_line içindeki zaman/seviye ile sütun uyuşmazlığı 0/0.
- Logsuz saat 0; saatlik satır min 13, medyan 41, maks 3825.
- Host grupları (benzersiz host): {'api': 2, 'cmp-a': 48, 'cmp-b': 16, 'cmp-c': 16, 'ctl': 3, 'net': 3}.
- Ham loglar yalnız WARNING/ERROR/CRITICAL içerir; log_features.csv'deki total_log_count (medyan 135.060/saat, INFO dahil) ham veriden yeniden üretilemez → kullanılmayacak.
- **Sızıntı riski:** `event_id` sütunu 140.665 satırda (%18,3) dolu; 80 olaya bağlı (events.csv içinde: 80; türler {'incident': 36, 'degradation': 26, 'maintenance': 18}). Bu sütun olay etiketinin kendisidir; özellik üretiminde KULLANILMAYACAK. Hazır `category` sütunu da Drain çıktısıyla yalnız karşılaştırma için kullanılacak.

### log_features.csv çapraz kontrolü
| Sütun | Ham toplam | log_features toplam | Eşit saat oranı | Maks. fark |
|---|---|---|---|---|
| auth_failure_count | 107.418 | 107.418 | 1,0000 | 0 |
| cascade_indicator_count | 51.583 | 51.583 | 1,0000 | 0 |
| connection_pool_warn_count | 80.306 | 80.306 | 1,0000 | 0 |
| db_connection_count | 8.595 | 8.595 | 1,0000 | 0 |
| disk_io_degradation_count | 150.411 | 150.411 | 1,0000 | 0 |
| io_error_count | 7.969 | 7.969 | 1,0000 | 0 |
| memory_pressure_count | 22.261 | 22.261 | 1,0000 | 0 |
| network_error_count | 14.825 | 14.825 | 1,0000 | 0 |
| quota_exceeded_count | 4.696 | 4.696 | 1,0000 | 0 |
| quota_pressure_count | 23.269 | 23.269 | 1,0000 | 0 |
| resource_exhausted_count | 7.590 | 7.590 | 1,0000 | 0 |
| scheduler_degradation_count | 102.353 | 102.353 | 1,0000 | 0 |
| scheduler_error_count | 8.366 | 8.366 | 1,0000 | 0 |
| slow_response_count | 165.916 | 165.916 | 1,0000 | 0 |
| timeout_count | 14.852 | 14.852 | 1,0000 | 0 |
| total_errors | 174.311 | 174.311 | 1,0000 | 0 |
| total_warning_count | 596.099 | 596.099 | 1,0000 | 0 |
| critical_count | 68 | 68 | 1,0000 | 0 |
| cinder_errors | 12.581 | 12.581 | 1,0000 | 0 |
| keystone_errors | 98.345 | 98.345 | 1,0000 | 0 |
| neutron_errors | 20.265 | 20.265 | 1,0000 | 0 |
| nova_api_errors | 9.119 | 9.119 | 1,0000 | 0 |
| nova_compute_errors | 15.088 | 15.088 | 1,0000 | 0 |
| nova_scheduler_errors | 18.913 | 18.913 | 1,0000 | 0 |
Ham veriyle karşılaştırılamayan log_features sütunları: ['total_log_count', 'error_log_ratio'].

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
