# Veri talep listesi

Amaç: bulut altyapısında kapasite eşiğine kalan süre, arıza öngörüsü ve öneri üretimi üzerine yüksek lisans tezi.
Veri, çalışan bir ortamdan **olduğu gibi** dışa aktarılmalıdır: satır seçilmez, düzeltilmez, boşluk doldurulmaz.
"En az" sütunu yöntemin çalışması için, "hedef" sütunu güçlü sonuç için istenendir; sayılar deneyime dayalı hedeflerdir.

| Konu | En az | Hedef |
|---|---|---|
| Dönem (bütün dosyalarda aynı, kesintisiz) | 12 ay | 24–36 ay |
| Metrik aralığı | 1 saat | 1–5 dakika |
| Arıza ve bozulma kaydı | 70 | 200+ (her türden 20+) |
| Ortam | 1 küme | 2+ küme ya da bölge, ayrı ayrı |

## 1. metrics.csv — kapasite (Aşama 1–3)
Satır: zaman (ve varsa küme).
- Zorunlu: `timestamp, vcpu_used, vcpu_total, memory_used_gb, memory_total_gb, disk_used_tb, disk_total_tb, vm_count`
- İstenen: `api_requests_per_hour, api_latency_ms, error_rate_percent, network_in_mbps, network_out_mbps`
- `*_total` o andaki gerçek kurulu kapasite olmalı (donanım eklenince değişmeli).
- "Kullanılan" değerin tanımı yazılmalı: VM'lere ayrılan mı, fiilen tüketilen mi? Fazla tahsis (overcommit) oranı nedir?

## 2. kapasite_plan.csv — sıçramaların nedeni (Aşama 3, en değerli ek)
- `kayit_zamani, planlanan_tarih, gerceklesen_tarih, tur, kaynak, miktar, aciklama`
- Türler: donanım ekleme/sökme, sipariş, yeni proje, kota artışı, büyük VM talebi, taşıma.
- `kayit_zamani` şart: model yalnız o gün bilinen planı kullanabilir.

## 3. proje_kullanim.csv — büyümeyi kimin yarattığı (Aşama 3)
- `tarih, proje_kodu, vcpu, memory_gb, disk_tb, vm_count` (günlük; proje adı yerine kod)

## 4. altyapi_metrikleri (Aşama 4) — 1–5 dakikalık
- Sunucu: işlemci, bellek, yük, disk gecikmesi, dolu disk, ağ hata/kayıp sayacı, ECC hatası, sıcaklık, SMART
- Ceph: OSD durumu, gecikme, yavaş istek, yeniden dengeleme
- RabbitMQ: kuyruk uzunluğu, bağlantı; Galera/MySQL: bağlantı sayısı ve sınırı, küme durumu
- Hizmetler: servis ve ajan durumu, sertifika bitiş tarihi, boş IP sayısı

## 5. raw_logs.csv.gz — ham loglar (Aşama 1, 4)
- `timestamp (milisaniye), host, program, level, logger, raw_line`
- Düzeyler: INFO, WARNING, ERROR, CRITICAL. INFO çok büyükse dakika × servis × sunucu başına INFO sayısı yeterli.
- Servisler: Nova, Neutron, Cinder, Keystone, Glance, Placement + Ceph, RabbitMQ, MySQL/Galera, HAProxy, libvirt, kernel
- İstek kimliği (req-...) mesajda korunmalı. Loglara sonradan olay etiketi EKLENMEMELİ.

## 6. events.csv — arızalar ve bakımlar (Aşama 4, en kritik dosya)
- `event_id, event_type, kind (incident/degradation/maintenance/change), severity, precursor_start, start, detected_at, end, affected_services, affected_hosts, root_cause, description`
- `start`: arızanın gerçekten başladığı an; `detected_at`: ekibin fark ettiği an. İkisi ayrı olmalı.
- `precursor_start`: ilk belirti; bilinmiyorsa BOŞ bırakılır, tahmin yazılmaz.
- Küçük ve kendiliğinden düzelen arızalar dahil bütün kayıtlar; yalnız büyük arızalar seçilmemeli.
- Bu alanları kimin, hangi kaynaktan (ticket, nöbet kaydı, uyarı sistemi) doldurduğu yazılmalı.

## 7. mudahaleler.csv — öneri katmanı (Aşama 5)
- `event_id, zaman, yapilan_islem, sonuc (çözdü/çözmedi), oncelik`
- Ayrıca önerileri puanlayabilecek 2–3 sistem yöneticisi (kişi başı yaklaşık 1 saat)

## Birlikte istenen bilgiler
- Saat dilimi, OpenStack sürümü, sunucu sayısı, toplama aracı ve sorgular
- Bilinen veri boşlukları ve izleme kesintileri
- Kurumun tezde kullanım izni (yazılı) ve kurum adının geçip geçemeyeceği

## Gizlilik
- IP, kullanıcı adı, e-posta, müşteri ve proje adları tutarlı kodlarla değiştirilir (aynı ad → aynı kod).
- Parola, token ve anahtar içeren satırlar maskelenir. Zamanlar kaydırılmaz.
- Önce 1 günlük örnek gönderilir; biçim uygunsa tamamı aktarılır.
