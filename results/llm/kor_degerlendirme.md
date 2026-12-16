# Kör karşılaştırma formu

Her durumda iki öneri listesi vardır; hangisinin hangi yönteme ait olduğu gizlidir.
Her listeye 1 (çok kötü) – 5 (çok iyi) puan verin: doğruluk, öncelik sırası, uygulanabilirlik.
Anahtar dosyasına (kor_degerlendirme_anahtar.json) form bitmeden bakmayın.

## S01 — 2026-04-25 18:00 (cumartesi)

- vCPU: doluluk %71,0, eşik %85, eşiğe kalan 66 gün
- bellek: doluluk %69,3, eşik %80, eşiğe kalan 54 gün
- disk: doluluk %65,9, eşik %75, eşiğe kalan 42 gün
- Log anomalileri: yok
- Arıza olasılığı: %25,5 (uyarı yok; model testte 22/29 olayı yakaladı)

Liste A:

1. İzleme: vCPU
2. İzleme: bellek
3. İzleme: disk

Liste B:

1. Kapasite genişletme: disk
2. Tahmin doğrulama: disk
3. Kapasite genişletme: bellek
4. İzleme: vCPU

| Liste | Doğruluk | Öncelik | Uygulanabilirlik |
|---|---|---|---|
| A | | | |
| B | | | |

## S02 — 2026-04-29 02:00 (çarşamba)

- vCPU: doluluk %71,8, eşik %85, eşiğe kalan 55 gün
- bellek: doluluk %70,2, eşik %80, eşiğe kalan 45 gün
- disk: doluluk %66,7, eşik %75, eşiğe kalan 45 gün
- Log anomalileri: yok
- Arıza olasılığı: %42,1 (uyarı yok; model testte 22/29 olayı yakaladı)

Liste A:

1. Kapasite genişletme: bellek
2. Kapasite genişletme: disk
3. Tahmin doğrulama: disk
4. Kapasite genişletme: vCPU

Liste B:

1. İzleme: vCPU
2. İzleme: bellek
3. İzleme: disk

| Liste | Doğruluk | Öncelik | Uygulanabilirlik |
|---|---|---|---|
| A | | | |
| B | | | |

## S03 — 2026-05-04 15:00 (pazartesi)

- vCPU: doluluk %71,4, eşik %85, eşiğe kalan 80 gün
- bellek: doluluk %70,1, eşik %80, eşiğe kalan 45 gün
- disk: doluluk %67,6, eşik %75, eşiğe kalan 37 gün
- Log anomalileri: yok
- Arıza olasılığı: %25,4 (uyarı yok; model testte 22/29 olayı yakaladı)

Liste A:

1. İzleme: vCPU
2. İzleme: bellek
3. İzleme: disk

Liste B:

1. Kapasite genişletme: disk
2. Tahmin doğrulama: disk
3. Kapasite genişletme: bellek
4. İzleme: vCPU

| Liste | Doğruluk | Öncelik | Uygulanabilirlik |
|---|---|---|---|
| A | | | |
| B | | | |

## S04 — 2026-04-22 11:00 (çarşamba)

- vCPU: doluluk %90,4, eşik %85, eşiğe kalan eşik aşıldı
- bellek: doluluk %68,9, eşik %80, eşiğe kalan 55 gün
- disk: doluluk %65,0, eşik %75, eşiğe kalan 69 gün
- Log anomalileri: yok
- Arıza olasılığı: %27,2 (uyarı yok; model testte 22/29 olayı yakaladı)

Liste A:

1. Kapasite genişletme: vCPU
2. İzleme: bellek
3. İzleme: disk

Liste B:

1. Kapasite genişletme: vCPU
2. Kaynak geri kazanımı: vCPU
3. Kapasite genişletme: bellek
4. Tahmin doğrulama: disk

| Liste | Doğruluk | Öncelik | Uygulanabilirlik |
|---|---|---|---|
| A | | | |
| B | | | |

## S05 — 2026-05-27 23:00 (çarşamba)

- vCPU: doluluk %78,7, eşik %85, eşiğe kalan 13 gün
- bellek: doluluk %77,2, eşik %80, eşiğe kalan 6 gün
- disk: doluluk %71,2, eşik %75, eşiğe kalan 33 gün
- Log anomalileri: yok
- Arıza olasılığı: %50,9 (uyarı yok; model testte 22/29 olayı yakaladı)

Liste A:

1. Kaynak geri kazanımı: bellek
2. Kapasite genişletme: bellek
3. Kapasite genişletme: vCPU
4. Tahmin doğrulama: disk

Liste B:

1. Kapasite genişletme: vCPU
2. Kapasite genişletme: bellek
3. İzleme: disk

| Liste | Doğruluk | Öncelik | Uygulanabilirlik |
|---|---|---|---|
| A | | | |
| B | | | |

## S06 — 2026-05-31 07:00 (pazar)

- vCPU: doluluk %79,4, eşik %85, eşiğe kalan 13 gün
- bellek: doluluk %78,2, eşik %80, eşiğe kalan 3 gün
- disk: doluluk %71,6, eşik %75, eşiğe kalan 29 gün
- Log anomalileri: yok
- Arıza olasılığı: %26,5 (uyarı yok; model testte 22/29 olayı yakaladı)

Liste A:

1. Kapasite genişletme: vCPU
2. Kapasite genişletme: bellek
3. Kapasite genişletme: disk

Liste B:

1. Kaynak geri kazanımı: bellek
2. Kapasite genişletme: bellek
3. Kapasite genişletme: vCPU
4. Tahmin doğrulama: disk

| Liste | Doğruluk | Öncelik | Uygulanabilirlik |
|---|---|---|---|
| A | | | |
| B | | | |

## S07 — 2026-04-30 07:00 (perşembe)

- vCPU: doluluk %72,7, eşik %85, eşiğe kalan 33 gün
- bellek: doluluk %70,5, eşik %80, eşiğe kalan 40 gün
- disk: doluluk %66,7, eşik %75, eşiğe kalan 55 gün
- Log anomalileri: yok
- Arıza olasılığı: %35,0 (uyarı yok; model testte 22/29 olayı yakaladı)

Liste A:

1. İzleme: vCPU
2. İzleme: bellek
3. İzleme: disk

Liste B:

1. Kapasite genişletme: vCPU
2. Kapasite genişletme: bellek
3. Tahmin doğrulama: disk

| Liste | Doğruluk | Öncelik | Uygulanabilirlik |
|---|---|---|---|
| A | | | |
| B | | | |

## S08 — 2026-06-02 21:00 (salı)

- vCPU: doluluk %81,2, eşik %85, eşiğe kalan 11 gün
- bellek: doluluk %79,5, eşik %80, eşiğe kalan 2 gün
- disk: doluluk %71,9, eşik %75, eşiğe kalan 23 gün
- Log anomalileri: yok
- Arıza olasılığı: %71,7 (uyarı var; model testte 22/29 olayı yakaladı)

Liste A:

1. Kapasite genişletme: vCPU
2. Kapasite genişletme: bellek
3. Kapasite genişletme: disk
4. İzleme: platform

Liste B:

1. Kaynak geri kazanımı: bellek
2. İzleme: platform
3. Kapasite genişletme: bellek
4. Kapasite genişletme: vCPU
5. Tahmin doğrulama: disk

| Liste | Doğruluk | Öncelik | Uygulanabilirlik |
|---|---|---|---|
| A | | | |
| B | | | |

## S09 — 2026-06-20 06:00 (cumartesi)

- vCPU: doluluk %88,3, eşik %85, eşiğe kalan eşik aşıldı
- bellek: doluluk %86,2, eşik %80, eşiğe kalan eşik aşıldı
- disk: doluluk %73,9, eşik %75, eşiğe kalan 8 gün
- Log anomalileri: yok
- Arıza olasılığı: %72,6 (uyarı var; model testte 22/29 olayı yakaladı)

Liste A:

1. İzleme: platform
2. Kapasite genişletme: bellek
3. Kapasite genişletme: vCPU
4. Kapasite genişletme: disk

Liste B:

1. Kapasite genişletme: vCPU
2. Kapasite genişletme: bellek
3. Kapasite genişletme: disk
4. İzleme: platform

| Liste | Doğruluk | Öncelik | Uygulanabilirlik |
|---|---|---|---|
| A | | | |
| B | | | |

## S10 — 2026-05-14 00:00 (perşembe)

- vCPU: doluluk %74,7, eşik %85, eşiğe kalan 42 gün
- bellek: doluluk %72,4, eşik %80, eşiğe kalan 47 gün
- disk: doluluk %69,6, eşik %75, eşiğe kalan 45 gün
- Log anomalileri: error_duzeyi (z 8,1)
- Arıza olasılığı: %3,6 (uyarı yok; model testte 22/29 olayı yakaladı)

Liste A:

1. Log inceleme: platform
2. Kapasite genişletme: disk
3. Kapasite genişletme: vCPU
4. Kapasite genişletme: bellek
5. Tahmin doğrulama: disk

Liste B:

1. Log inceleme: platform
2. İzleme: vCPU
3. İzleme: bellek
4. İzleme: disk

| Liste | Doğruluk | Öncelik | Uygulanabilirlik |
|---|---|---|---|
| A | | | |
| B | | | |

## S11 — 2026-06-23 21:00 (salı)

- vCPU: doluluk %89,4, eşik %85, eşiğe kalan eşik aşıldı
- bellek: doluluk %88,2, eşik %80, eşiğe kalan eşik aşıldı
- disk: doluluk %74,6, eşik %75, eşiğe kalan 2 gün
- Log anomalileri: yok
- Arıza olasılığı: %65,1 (uyarı yok; model testte 22/29 olayı yakaladı)

Liste A:

1. Kapasite genişletme: bellek
2. Kapasite genişletme: vCPU
3. Kaynak geri kazanımı: platform
4. Kapasite genişletme: disk
5. İzleme: platform

Liste B:

1. Kapasite genişletme: vCPU
2. Kapasite genişletme: bellek
3. Kapasite genişletme: disk

| Liste | Doğruluk | Öncelik | Uygulanabilirlik |
|---|---|---|---|
| A | | | |
| B | | | |

## S12 — 2026-07-01 00:00 (çarşamba)

- vCPU: doluluk %93,2, eşik %85, eşiğe kalan eşik aşıldı
- bellek: doluluk %91,4, eşik %80, eşiğe kalan eşik aşıldı
- disk: doluluk %76,3, eşik %75, eşiğe kalan eşik aşıldı
- Log anomalileri: yok
- Arıza olasılığı: %24,5 (uyarı yok; model testte 22/29 olayı yakaladı)

Liste A:

1. Kapasite genişletme: vCPU
2. Kapasite genişletme: bellek
3. Kapasite genişletme: disk

Liste B:

1. Kapasite genişletme: vCPU
2. Kapasite genişletme: bellek
3. Kaynak geri kazanımı: platform
4. Tahmin doğrulama: platform
5. Kapasite genişletme: disk

| Liste | Doğruluk | Öncelik | Uygulanabilirlik |
|---|---|---|---|
| A | | | |
| B | | | |
