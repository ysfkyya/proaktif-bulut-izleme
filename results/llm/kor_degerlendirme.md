# Kör karşılaştırma formu

Her durumda iki öneri listesi vardır; hangisinin hangi yönteme ait olduğu gizlidir.
Her listeye 1 (çok kötü) – 5 (çok iyi) puan verin: doğruluk, öncelik sırası, uygulanabilirlik.
Anahtar dosyasına (kor_degerlendirme_anahtar.json) form bitmeden bakmayın.

## S01 — 2026-04-25 17:00 (cumartesi)

- vCPU: doluluk %65,7, eşik %85, eşiğe kalan 90 günden fazla
- bellek: doluluk %74,0, eşik %80, eşiğe kalan 49 gün
- disk: doluluk %64,4, eşik %75, eşiğe kalan 90 günden fazla
- Log anomalileri: yok
- Arıza olasılığı: %2,2 (uyarı yok; model güvenilir değil)

Liste A:

1. İzleme: bellek

Liste B:

1. Kapasite genişletme: bellek
2. Tahmin doğrulama: platform
3. İzleme: platform

| Liste | Doğruluk | Öncelik | Uygulanabilirlik |
|---|---|---|---|
| A | | | |
| B | | | |

## S02 — 2026-05-29 09:00 (cuma)

- vCPU: doluluk %48,2, eşik %85, eşiğe kalan 90 günden fazla
- bellek: doluluk %69,5, eşik %80, eşiğe kalan 53 gün
- disk: doluluk %66,5, eşik %75, eşiğe kalan 90 günden fazla
- Log anomalileri: yok
- Arıza olasılığı: %41,9 (uyarı var; model güvenilir değil)

Liste A:

1. Kapasite genişletme: bellek
2. Tahmin doğrulama: platform
3. İzleme: disk
4. İzleme: platform

Liste B:

1. İzleme: bellek
2. İzleme: platform

| Liste | Doğruluk | Öncelik | Uygulanabilirlik |
|---|---|---|---|
| A | | | |
| B | | | |

## S03 — 2026-06-08 19:00 (pazartesi)

- vCPU: doluluk %50,5, eşik %85, eşiğe kalan 90 günden fazla
- bellek: doluluk %70,6, eşik %80, eşiğe kalan 37 gün
- disk: doluluk %67,4, eşik %75, eşiğe kalan 87 gün
- Log anomalileri: yok
- Arıza olasılığı: %5,4 (uyarı yok; model güvenilir değil)

Liste A:

1. İzleme: bellek
2. İzleme: disk

Liste B:

1. Kapasite genişletme: bellek
2. İzleme: bellek
3. İzleme: disk
4. İzleme: vCPU
5. Tahmin doğrulama: platform

| Liste | Doğruluk | Öncelik | Uygulanabilirlik |
|---|---|---|---|
| A | | | |
| B | | | |

## S04 — 2026-06-10 16:00 (çarşamba)

- vCPU: doluluk %76,9, eşik %85, eşiğe kalan 90 günden fazla
- bellek: doluluk %76,7, eşik %80, eşiğe kalan 37 gün
- disk: doluluk %67,3, eşik %75, eşiğe kalan 90 günden fazla
- Log anomalileri: yok
- Arıza olasılığı: %2,0 (uyarı yok; model güvenilir değil)

Liste A:

1. İzleme: bellek

Liste B:

1. Kapasite genişletme: bellek
2. İzleme: vCPU
3. İzleme: disk
4. Tahmin doğrulama: platform

| Liste | Doğruluk | Öncelik | Uygulanabilirlik |
|---|---|---|---|
| A | | | |
| B | | | |

## S05 — 2026-06-17 07:00 (çarşamba)

- vCPU: doluluk %68,6, eşik %85, eşiğe kalan 90 günden fazla
- bellek: doluluk %76,9, eşik %80, eşiğe kalan 37 gün
- disk: doluluk %67,7, eşik %75, eşiğe kalan 90 günden fazla
- Log anomalileri: yok
- Arıza olasılığı: %2,0 (uyarı yok; model güvenilir değil)

Liste A:

1. Kapasite genişletme: bellek
2. Tahmin doğrulama: platform
3. İzleme: disk

Liste B:

1. İzleme: bellek

| Liste | Doğruluk | Öncelik | Uygulanabilirlik |
|---|---|---|---|
| A | | | |
| B | | | |

## S06 — 2026-06-18 21:00 (perşembe)

- vCPU: doluluk %69,5, eşik %85, eşiğe kalan 90 günden fazla
- bellek: doluluk %77,0, eşik %80, eşiğe kalan 42 gün
- disk: doluluk %67,8, eşik %75, eşiğe kalan 86 gün
- Log anomalileri: yok
- Arıza olasılığı: %0,7 (uyarı yok; model güvenilir değil)

Liste A:

1. İzleme: bellek
2. İzleme: disk

Liste B:

1. Kapasite genişletme: bellek
2. Kaynak geri kazanımı: bellek
3. Tahmin doğrulama: platform
4. Kapasite genişletme: disk
5. İzleme: vCPU

| Liste | Doğruluk | Öncelik | Uygulanabilirlik |
|---|---|---|---|
| A | | | |
| B | | | |

## S07 — 2026-04-08 10:00 (çarşamba)

- vCPU: doluluk %73,0, eşik %85, eşiğe kalan 90 günden fazla
- bellek: doluluk %72,0, eşik %80, eşiğe kalan 55 gün
- disk: doluluk %63,4, eşik %75, eşiğe kalan 90 günden fazla
- Log anomalileri: yok
- Arıza olasılığı: %0,0 (uyarı yok; model güvenilir değil)

Liste A:

1. İzleme: bellek

Liste B:

1. Kapasite genişletme: bellek
2. Tahmin doğrulama: bellek
3. İzleme: vCPU
4. İzleme: platform
5. İzleme: disk

| Liste | Doğruluk | Öncelik | Uygulanabilirlik |
|---|---|---|---|
| A | | | |
| B | | | |

## S08 — 2026-04-28 20:00 (salı)

- vCPU: doluluk %76,8, eşik %85, eşiğe kalan 90 günden fazla
- bellek: doluluk %73,3, eşik %80, eşiğe kalan 53 gün
- disk: doluluk %64,5, eşik %75, eşiğe kalan 90 günden fazla
- Log anomalileri: yok
- Arıza olasılığı: %11,1 (uyarı yok; model güvenilir değil)

Liste A:

1. İzleme: bellek

Liste B:

1. Kapasite genişletme: bellek
2. Tahmin doğrulama: bellek
3. İzleme: vCPU
4. İzleme: disk
5. Tahmin doğrulama: platform

| Liste | Doğruluk | Öncelik | Uygulanabilirlik |
|---|---|---|---|
| A | | | |
| B | | | |

## S09 — 2026-06-22 00:00 (pazartesi)

- vCPU: doluluk %55,1, eşik %85, eşiğe kalan 90 günden fazla
- bellek: doluluk %71,4, eşik %80, eşiğe kalan 37 gün
- disk: doluluk %68,0, eşik %75, eşiğe kalan 83 gün
- Log anomalileri: yok
- Arıza olasılığı: %14,3 (uyarı yok; model güvenilir değil)

Liste A:

1. Kapasite genişletme: bellek
2. İzleme: bellek
3. Kapasite genişletme: disk
4. İzleme: vCPU
5. Tahmin doğrulama: platform

Liste B:

1. İzleme: bellek
2. İzleme: disk

| Liste | Doğruluk | Öncelik | Uygulanabilirlik |
|---|---|---|---|
| A | | | |
| B | | | |

## S10 — 2026-04-17 16:00 (cuma)

- vCPU: doluluk %66,2, eşik %85, eşiğe kalan 90 günden fazla
- bellek: doluluk %72,8, eşik %80, eşiğe kalan 49 gün
- disk: doluluk %64,0, eşik %75, eşiğe kalan 90 günden fazla
- Log anomalileri: yeni_sablonlar (z 107,0), error_duzeyi (z 55,6), sunucu_api (z 49,4), tum_loglar (z 45,5), neutron (z 40,1), sunucu_ctl (z 35,8), warning_duzeyi (z 35,3), nova_api (z 33,0), nova_scheduler (z 29,1), keystone (z 21,7), sunucu_cmp_a (z 15,5), nova_compute (z 15,4)
- Arıza olasılığı: %0,7 (uyarı yok; model güvenilir değil)

Liste A:

1. Olay yönetimi: platform
2. Sunucu inceleme: sunucu_api
3. Kapasite genişletme: bellek
4. Tahmin doğrulama: bellek
5. İzleme: disk

Liste B:

1. Olay yönetimi: platform
2. Servis inceleme: neutron
3. Servis inceleme: nova_api
4. Servis inceleme: nova_scheduler
5. Servis inceleme: keystone
6. Servis inceleme: nova_compute
7. Sunucu inceleme: sunucu_api
8. Sunucu inceleme: sunucu_ctl
9. Sunucu inceleme: sunucu_cmp_a
10. İzleme: bellek

| Liste | Doğruluk | Öncelik | Uygulanabilirlik |
|---|---|---|---|
| A | | | |
| B | | | |

## S11 — 2026-05-18 18:00 (pazartesi)

- vCPU: doluluk %55,9, eşik %85, eşiğe kalan 90 günden fazla
- bellek: doluluk %68,7, eşik %80, eşiğe kalan 51 gün
- disk: doluluk %66,0, eşik %75, eşiğe kalan 90 günden fazla
- Log anomalileri: yok
- Arıza olasılığı: %42,0 (uyarı var; model güvenilir değil)

Liste A:

1. İzleme: platform
2. Kapasite genişletme: bellek
3. Tahmin doğrulama: platform
4. İzleme: disk

Liste B:

1. İzleme: bellek
2. İzleme: platform

| Liste | Doğruluk | Öncelik | Uygulanabilirlik |
|---|---|---|---|
| A | | | |
| B | | | |

## S12 — 2026-07-01 00:00 (çarşamba)

- vCPU: doluluk %83,9, eşik %85, eşiğe kalan 90 günden fazla
- bellek: doluluk %77,7, eşik %80, eşiğe kalan 34 gün
- disk: doluluk %68,6, eşik %75, eşiğe kalan 80 gün
- Log anomalileri: yok
- Arıza olasılığı: %0,3 (uyarı yok; model güvenilir değil)

Liste A:

1. İzleme: vCPU
2. İzleme: bellek
3. İzleme: disk

Liste B:

1. İzleme: vCPU
2. Kapasite genişletme: bellek
3. Tahmin doğrulama: platform
4. İzleme: disk
5. İzleme: platform

| Liste | Doğruluk | Öncelik | Uygulanabilirlik |
|---|---|---|---|
| A | | | |
| B | | | |
