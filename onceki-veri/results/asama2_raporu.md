# Aşama 2 — Özellik Seçimi ve Model × k Karşılaştırması (Doğrulama)

> `python -m cloudmon.rapor_asama2` ile otomatik üretilir; elle düzenlemeyin.
> Tüm sayılar DOĞRULAMA dönemindendir (2026-01–03); test dönemine bakılmamıştır.
> Doğrulama dönemi kapasite değişikliği içerir: 28.01.2026 genişletme, 18–20.02.2026 söküm, 12.03.2026 disk.

- Deney sayısı: 480 (3 kaynak × 2 havuz × 5 model × 4 seçim yöntemi × 4 k); hepsi tamam, yinelenen (k ≥ havuz) deney yok.
- Birincil metrik: h ∈ {1, 7, 14, 30} gün ufuklarında MASE ortalaması (< 1: eğitimdeki naif hatadan iyi).

## 1. Ön eleme (tüm eğitim verisinde, nihai seçim için)

| Kaynak | Havuz | Başlangıç | Sabit | Korelasyon (|r|>0,95) | Kalan |
|---|---|---|---|---|---|
| vCPU | Yalnız metrik | 299 | 0 | 135 | 164 |
| vCPU | Metrik + log | 712 | 9 | 282 | 421 |
| Bellek | Yalnız metrik | 299 | 0 | 133 | 166 |
| Bellek | Metrik + log | 712 | 9 | 281 | 422 |
| Disk | Yalnız metrik | 299 | 0 | 134 | 165 |
| Disk | Metrik + log | 712 | 9 | 281 | 422 |

## 2. Kaynak başına en iyi kombinasyon

| Kaynak | Model | Havuz | Seçim | k | CV MASE | Doğrulama MASE | h1 | h7 | h14 | h30 |
|---|---|---|---|---|---|---|---|---|---|---|
| vCPU | Ridge | Yalnız metrik | Pearson | 25 | 0,700 | **0,767** | 0,476 | 1,186 | 1,012 | 0,393 |
| Bellek | CatBoost | Yalnız metrik | Pearson | 100 | 0,586 | **0,655** | 0,431 | 0,946 | 0,730 | 0,513 |
| Disk | Ridge | Metrik + log | Lasso katsayısı | 25 | 0,558 | **0,532** | 0,875 | 0,582 | 0,413 | 0,257 |

## 3. Taban çizgileri (özelliksiz)

| Kaynak | Yöntem | W | Doğrulama MASE | h1 | h7 | h14 | h30 | Başarısız kestirim |
|---|---|---|---|---|---|---|---|---|
| Disk | ETS | — | 0,534 | 0,808 | 0,607 | 0,460 | 0,262 | 0 |
| Disk | SARIMA | — | 0,702 | 0,855 | 0,755 | 0,644 | 0,553 | 0 |
| Disk | Doğrusal trend | 60 | 1,054 | 2,241 | 0,842 | 0,634 | 0,497 | 0 |
| Disk | Naif | — | 1,297 | 1,148 | 1,228 | 1,386 | 1,424 | 0 |
| Disk | Theil–Sen | 30 | 1,331 | 3,124 | 1,070 | 0,614 | 0,518 | 0 |
| Disk | Mevsimsel naif | — | 2,157 | 4,335 | 1,228 | 1,386 | 1,677 | 0 |
| Bellek | ETS | — | 0,655 | 0,378 | 0,939 | 0,790 | 0,512 | 0 |
| Bellek | Mevsimsel naif | — | 1,233 | 0,716 | 1,319 | 1,539 | 1,359 | 0 |
| Bellek | Naif | — | 1,386 | 1,230 | 1,319 | 1,539 | 1,458 | 0 |
| Bellek | SARIMA | — | 1,525 | 0,543 | 1,956 | 2,064 | 1,538 | 2 |
| Bellek | Theil–Sen | 30 | 1,614 | 1,376 | 2,455 | 1,715 | 0,911 | 0 |
| Bellek | Doğrusal trend | 90 | 1,986 | 1,544 | 3,025 | 2,317 | 1,059 | 0 |
| vCPU | ETS | — | 0,675 | 0,476 | 0,906 | 0,922 | 0,397 | 0 |
| vCPU | SARIMA | — | 0,771 | 0,504 | 0,981 | 1,132 | 0,468 | 2 |
| vCPU | Mevsimsel naif | — | 0,874 | 0,622 | 1,223 | 1,197 | 0,453 | 0 |
| vCPU | Naif | — | 1,247 | 1,247 | 1,223 | 1,197 | 1,323 | 0 |
| vCPU | Theil–Sen | 90 | 1,672 | 1,191 | 2,346 | 2,341 | 0,810 | 0 |
| vCPU | Doğrusal trend | 90 | 1,916 | 1,393 | 2,677 | 2,642 | 0,950 | 0 |

## 4. Model × k (yöntem ve havuz üzerinden en iyi doğrulama MASE)

**vCPU**

| Model | 25 | 50 | 100 | Tümü |
|---|---|---|---|---|
| Ridge | 0,767 | 0,870 | 0,847 | 0,941 |
| Lasso | 0,779 | 0,819 | 0,807 | 0,911 |
| LightGBM | 0,933 | 0,975 | 0,969 | 0,967 |
| XGBoost | 0,822 | 0,931 | 0,942 | 0,964 |
| CatBoost | 0,836 | 0,826 | 0,829 | 0,791 |

**Bellek**

| Model | 25 | 50 | 100 | Tümü |
|---|---|---|---|---|
| Ridge | 0,678 | 0,681 | 0,785 | 0,822 |
| Lasso | 0,676 | 0,689 | 0,702 | 0,697 |
| LightGBM | 0,834 | 0,886 | 0,852 | 0,859 |
| XGBoost | 0,797 | 0,779 | 0,790 | 0,779 |
| CatBoost | 0,678 | 0,740 | 0,655 | 0,708 |

**Disk**

| Model | 25 | 50 | 100 | Tümü |
|---|---|---|---|---|
| Ridge | 0,532 | 0,561 | 0,586 | 0,671 |
| Lasso | 0,551 | 0,549 | 0,549 | 0,549 |
| LightGBM | 1,223 | 1,080 | 0,960 | 0,992 |
| XGBoost | 0,717 | 0,638 | 0,764 | 0,816 |
| CatBoost | 0,806 | 0,742 | 0,664 | 0,740 |

## 5. Model ailesi (kaynak başına en iyi MASE'lerin ortalaması)

| Model | Ortalama |
|---|---|
| Ridge | 0,659 |
| Lasso | 0,668 |
| CatBoost | 0,703 |
| XGBoost | 0,746 |
| LightGBM | 0,909 |

Tek aile seçilirse: **Ridge**.

## 6. Nihai aile (Ridge) × k × havuz

| Kaynak | Havuz | 25 | 50 | 100 | Tümü |
|---|---|---|---|---|---|
| vCPU | Yalnız metrik | 0,767 | 0,870 | 0,847 | 0,941 |
| vCPU | Metrik + log | 0,906 | 0,885 | 0,925 | 1,053 |
| Bellek | Yalnız metrik | 0,678 | 0,681 | 0,888 | 0,822 |
| Bellek | Metrik + log | 0,742 | 0,726 | 0,785 | 0,885 |
| Disk | Yalnız metrik | 0,543 | 0,563 | 0,596 | 0,671 |
| Disk | Metrik + log | 0,532 | 0,561 | 0,586 | 0,768 |

## 7. Genel eğilimler (medyan doğrulama MASE)

| Kaynak | k=25 | k=50 | k=100 | k=Tümü | Pearson | Karşılıklı bilgi | Lasso katsayısı | Ağaç önemi | Yalnız metrik | Metrik + log |
|---|---|---|---|---|---|---|---|---|---|---|
| vCPU | 0,942 | 0,928 | 0,931 | 0,967 | 0,942 | 0,916 | 0,959 | 0,954 | 0,929 | 0,968 |
| Bellek | 0,833 | 0,825 | 0,810 | 0,814 | 0,836 | 0,814 | 0,822 | 0,798 | 0,816 | 0,816 |
| Disk | 0,864 | 0,908 | 0,778 | 0,863 | 0,790 | 0,859 | 0,934 | 0,814 | 0,799 | 0,921 |

- En iyi k sayımı (120 kaynak×havuz×model×yöntem grubunda en iyi k; eşitlikte ilk sıradaki): 25: 34, 50: 18, 100: 33, Tümü: 35
- Seçim kararlılığı (katmanlar arası ort. Jaccard): vCPU k=25 0,38, k=50 0,44, k=100 0,51, k=Tümü 0,67; Bellek k=25 0,28, k=50 0,31, k=100 0,42, k=Tümü 0,66; Disk k=25 0,19, k=50 0,25, k=100 0,34, k=Tümü 0,61
- Seçilen özellikler içindeki log payı (metrik + log havuzu, ort.): vCPU k=25 %40, k=50 %48, k=100 %44, k=Tümü %61; Bellek k=25 %31, k=50 %29, k=100 %34, k=Tümü %61; Disk k=25 %19, k=50 %26, k=100 %31, k=Tümü %61
- İç CV ile doğrulama MASE arasındaki Spearman sıra korelasyonu: Disk -0,08, Bellek 0,44, vCPU 0,52

## 8. v1 (hedef gün takvimi yok) → v2 (takvim yapısal girdi) karşılaştırması

| Kaynak | v1 en iyi | v2 en iyi | v1 medyan | v2 medyan | v2 daha iyi (eşleşen deney) | ETS |
|---|---|---|---|---|---|---|
| vCPU | 0,925 (Lasso) | 0,767 (Ridge) | 1,263 | 0,946 | %99 | 0,675 |
| Bellek | 0,800 (Lasso) | 0,655 (CatBoost) | 1,078 | 0,816 | %98 | 0,655 |
| Disk | 0,562 (Ridge) | 0,532 (Ridge) | 0,795 | 0,856 | %61 | 0,534 |

- Tüm eşleşen deneylerde v2'nin daha iyi olduğu oran: %86
- En iyi kombinasyonun ufuk bazında MASE değeri (v1 / v2 / ETS):

  - vCPU: h1 0,877 / 0,476 / 0,476; h7 1,099 / 1,186 / 0,906; h14 1,038 / 1,012 / 0,922; h30 0,685 / 0,393 / 0,397
  - Bellek: h1 0,860 / 0,431 / 0,378; h7 1,000 / 0,946 / 0,939; h14 0,730 / 0,730 / 0,790; h30 0,609 / 0,513 / 0,512
  - Disk: h1 0,992 / 0,875 / 0,808; h7 0,577 / 0,582 / 0,607; h14 0,406 / 0,413 / 0,460; h30 0,273 / 0,257 / 0,262

## 9. Şekiller

- `results/figures/asama2_model_k.png`
- `results/figures/asama2_ufuk.png`
