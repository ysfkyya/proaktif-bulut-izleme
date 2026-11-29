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
| vCPU | Lasso | Yalnız metrik | Karşılıklı bilgi | 50 | 0,847 | **0,925** | 0,877 | 1,099 | 1,038 | 0,685 |
| Bellek | Lasso | Yalnız metrik | Lasso katsayısı | 25 | 0,673 | **0,800** | 0,860 | 1,000 | 0,730 | 0,609 |
| Disk | Ridge | Yalnız metrik | Pearson | 25 | 0,553 | **0,562** | 0,992 | 0,577 | 0,406 | 0,273 |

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
| Ridge | 0,951 | 1,030 | 0,990 | 1,027 |
| Lasso | 0,934 | 0,925 | 0,952 | 1,023 |
| LightGBM | 1,247 | 1,263 | 1,266 | 1,263 |
| XGBoost | 1,345 | 1,391 | 1,427 | 1,422 |
| CatBoost | 1,179 | 1,156 | 1,118 | 1,135 |

**Bellek**

| Model | 25 | 50 | 100 | Tümü |
|---|---|---|---|---|
| Ridge | 0,861 | 0,860 | 0,880 | 0,915 |
| Lasso | 0,800 | 0,897 | 0,896 | 0,896 |
| LightGBM | 1,161 | 1,182 | 1,143 | 1,164 |
| XGBoost | 1,187 | 1,180 | 1,076 | 1,148 |
| CatBoost | 0,983 | 0,943 | 0,930 | 0,942 |

**Disk**

| Model | 25 | 50 | 100 | Tümü |
|---|---|---|---|---|
| Ridge | 0,562 | 0,580 | 0,606 | 0,690 |
| Lasso | 0,626 | 0,578 | 0,578 | 0,578 |
| LightGBM | 1,203 | 1,068 | 0,914 | 0,809 |
| XGBoost | 0,728 | 0,756 | 0,773 | 0,826 |
| CatBoost | 0,776 | 0,784 | 0,660 | 0,717 |

## 5. Model ailesi (kaynak başına en iyi MASE'lerin ortalaması)

| Model | Ortalama |
|---|---|
| Lasso | 0,768 |
| Ridge | 0,791 |
| CatBoost | 0,903 |
| XGBoost | 1,050 |
| LightGBM | 1,067 |

Tek aile seçilirse: **Lasso**.

## 6. Nihai aile (Lasso) × k × havuz

| Kaynak | Havuz | 25 | 50 | 100 | Tümü |
|---|---|---|---|---|---|
| vCPU | Yalnız metrik | 0,934 | 0,925 | 1,023 | 1,023 |
| vCPU | Metrik + log | 1,066 | 1,030 | 0,952 | 1,023 |
| Bellek | Yalnız metrik | 0,800 | 0,897 | 0,896 | 0,896 |
| Bellek | Metrik + log | 0,972 | 0,921 | 0,899 | 0,899 |
| Disk | Yalnız metrik | 0,626 | 0,578 | 0,578 | 0,578 |
| Disk | Metrik + log | 0,626 | 0,626 | 0,626 | 0,626 |

## 7. Genel eğilimler (medyan doğrulama MASE)

| Kaynak | k=25 | k=50 | k=100 | k=Tümü | Pearson | Karşılıklı bilgi | Lasso katsayısı | Ağaç önemi | Yalnız metrik | Metrik + log |
|---|---|---|---|---|---|---|---|---|---|---|
| vCPU | 1,269 | 1,223 | 1,243 | 1,264 | 1,270 | 1,243 | 1,269 | 1,192 | 1,254 | 1,274 |
| Bellek | 1,189 | 1,136 | 1,063 | 1,039 | 1,074 | 1,167 | 1,095 | 1,007 | 1,101 | 1,078 |
| Disk | 0,843 | 0,813 | 0,770 | 0,794 | 0,794 | 0,812 | 0,868 | 0,779 | 0,794 | 0,795 |

- En iyi k sayımı (120 kaynak×havuz×model×yöntem grubunda en iyi k; eşitlikte ilk sıradaki): 25: 25, 50: 18, 100: 37, Tümü: 40
- Seçim kararlılığı (katmanlar arası ort. Jaccard): vCPU k=25 0,38, k=50 0,44, k=100 0,51, k=Tümü 0,67; Bellek k=25 0,28, k=50 0,31, k=100 0,42, k=Tümü 0,66; Disk k=25 0,19, k=50 0,25, k=100 0,34, k=Tümü 0,61
- Seçilen özellikler içindeki log payı (metrik + log havuzu, ort.): vCPU k=25 %40, k=50 %48, k=100 %44, k=Tümü %61; Bellek k=25 %31, k=50 %29, k=100 %34, k=Tümü %61; Disk k=25 %19, k=50 %26, k=100 %31, k=Tümü %61
- İç CV ile doğrulama MASE arasındaki Spearman sıra korelasyonu: Disk -0,18, Bellek 0,62, vCPU 0,67

## 8. Şekiller

- `results/figures/asama2_model_k.png`
- `results/figures/asama2_ufuk.png`
