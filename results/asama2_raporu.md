# Aşama 2 — Özellik Seçimi ve Model × k Karşılaştırması (Doğrulama)

> `python -m cloudmon.rapor_asama2` ile otomatik üretilir; elle düzenlemeyin.
> Tüm sayılar DOĞRULAMA dönemindendir (2026-01–03); test dönemine bakılmamıştır.
> Veri SENTETİKTİR. Doğrulama döneminde vCPU (08.01.2026) ve bellek (09.01.2026) kapasitesi genişletilmiştir.

- Deney sayısı: 480 (3 kaynak × 2 havuz × 5 model × 4 seçim yöntemi × 4 k); hepsi tamam, yinelenen (k ≥ havuz) deney yok.
- Birincil metrik: h ∈ {1, 7, 14, 30} gün ufuklarında MASE ortalaması (< 1: eğitimdeki naif hatadan iyi).

## 1. Ön eleme (tüm eğitim verisinde, nihai seçim için)

| Kaynak | Havuz | Başlangıç | Sabit | Korelasyon (|r|>0,95) | Kalan |
|---|---|---|---|---|---|
| vCPU | Yalnız metrik | 299 | 0 | 141 | 158 |
| vCPU | Metrik + log | 685 | 6 | 244 | 435 |
| Bellek | Yalnız metrik | 299 | 0 | 139 | 160 |
| Bellek | Metrik + log | 685 | 6 | 241 | 438 |
| Disk | Yalnız metrik | 299 | 0 | 138 | 161 |
| Disk | Metrik + log | 685 | 6 | 242 | 437 |

## 2. Kaynak başına en iyi kombinasyon

| Kaynak | Model | Havuz | Seçim | k | CV MASE | Doğrulama MASE | h1 | h7 | h14 | h30 |
|---|---|---|---|---|---|---|---|---|---|---|
| vCPU | Ridge | Metrik + log | Lasso katsayısı | 50 | 0,460 | **0,612** | 1,115 | 0,690 | 0,412 | 0,230 |
| Bellek | XGBoost | Metrik + log | Ağaç önemi | 25 | 0,540 | **0,646** | 1,263 | 0,590 | 0,383 | 0,349 |
| Disk | CatBoost | Metrik + log | Lasso katsayısı | Tümü | 0,531 | **0,445** | 0,806 | 0,435 | 0,335 | 0,204 |

## 3. Taban çizgileri (özelliksiz)

| Kaynak | Yöntem | W | Doğrulama MASE | h1 | h7 | h14 | h30 | Başarısız kestirim |
|---|---|---|---|---|---|---|---|---|
| Disk | SARIMA | — | 0,709 | 0,893 | 0,612 | 0,651 | 0,682 | 0 |
| Disk | ETS | — | 0,717 | 0,895 | 0,589 | 0,633 | 0,751 | 0 |
| Disk | Naif | — | 1,258 | 1,353 | 1,306 | 1,274 | 1,100 | 0 |
| Disk | Doğrusal trend | 30 | 1,505 | 3,026 | 1,064 | 0,977 | 0,952 | 0 |
| Disk | Theil–Sen | 30 | 1,856 | 4,173 | 1,230 | 1,031 | 0,992 | 0 |
| Disk | Mevsimsel naif | — | 3,009 | 8,161 | 1,306 | 1,274 | 1,295 | 0 |
| Bellek | ETS | — | 0,803 | 1,210 | 0,642 | 0,598 | 0,762 | 0 |
| Bellek | Doğrusal trend | 30 | 1,146 | 2,271 | 0,918 | 0,698 | 0,696 | 0 |
| Bellek | Theil–Sen | 30 | 1,319 | 2,854 | 0,993 | 0,728 | 0,702 | 0 |
| Bellek | SARIMA | — | 1,718 | 4,188 | 1,270 | 0,700 | 0,712 | 1 |
| Bellek | Naif | — | 2,294 | 1,932 | 2,311 | 2,379 | 2,554 | 0 |
| Bellek | Mevsimsel naif | — | 4,016 | 8,466 | 2,311 | 2,379 | 2,908 | 0 |
| vCPU | SARIMA | — | 0,727 | 0,936 | 0,815 | 0,669 | 0,489 | 0 |
| vCPU | ETS | — | 0,769 | 0,944 | 0,821 | 0,680 | 0,632 | 0 |
| vCPU | Doğrusal trend | 30 | 1,204 | 1,931 | 1,188 | 0,900 | 0,796 | 0 |
| vCPU | Theil–Sen | 30 | 1,270 | 2,150 | 1,236 | 0,914 | 0,781 | 0 |
| vCPU | Naif | — | 1,557 | 1,743 | 1,472 | 1,410 | 1,604 | 0 |
| vCPU | Mevsimsel naif | — | 2,020 | 3,374 | 1,472 | 1,410 | 1,822 | 0 |

## 4. Model × k (yöntem ve havuz üzerinden en iyi doğrulama MASE)

**vCPU**

| Model | 25 | 50 | 100 | Tümü |
|---|---|---|---|---|
| Ridge | 0,620 | 0,612 | 0,633 | 0,672 |
| Lasso | 0,629 | 0,640 | 0,645 | 0,691 |
| LightGBM | 0,704 | 0,773 | 0,798 | 0,799 |
| XGBoost | 0,711 | 0,720 | 0,700 | 0,751 |
| CatBoost | 0,644 | 0,646 | 0,671 | 0,667 |

**Bellek**

| Model | 25 | 50 | 100 | Tümü |
|---|---|---|---|---|
| Ridge | 0,845 | 0,832 | 0,918 | 0,971 |
| Lasso | 0,937 | 0,921 | 0,971 | 1,019 |
| LightGBM | 0,679 | 0,667 | 0,666 | 0,732 |
| XGBoost | 0,646 | 0,721 | 0,654 | 0,760 |
| CatBoost | 0,725 | 0,718 | 0,764 | 0,745 |

**Disk**

| Model | 25 | 50 | 100 | Tümü |
|---|---|---|---|---|
| Ridge | 0,531 | 0,476 | 0,466 | 0,500 |
| Lasso | 0,550 | 0,514 | 0,495 | 0,528 |
| LightGBM | 0,533 | 0,492 | 0,454 | 0,473 |
| XGBoost | 0,519 | 0,518 | 0,494 | 0,476 |
| CatBoost | 0,507 | 0,521 | 0,468 | 0,445 |

## 5. Model ailesi (kaynak başına en iyi MASE'lerin ortalaması)

| Model | Ortalama |
|---|---|
| CatBoost | 0,602 |
| XGBoost | 0,607 |
| LightGBM | 0,608 |
| Ridge | 0,637 |
| Lasso | 0,681 |

Tek aile seçilirse: **CatBoost**.

## 6. Nihai aile (CatBoost) × k × havuz

| Kaynak | Havuz | 25 | 50 | 100 | Tümü |
|---|---|---|---|---|---|
| vCPU | Yalnız metrik | 0,654 | 0,689 | 0,712 | 0,700 |
| vCPU | Metrik + log | 0,644 | 0,646 | 0,671 | 0,667 |
| Bellek | Yalnız metrik | 0,799 | 0,785 | 0,835 | 0,810 |
| Bellek | Metrik + log | 0,725 | 0,718 | 0,764 | 0,745 |
| Disk | Yalnız metrik | 0,507 | 0,521 | 0,530 | 0,497 |
| Disk | Metrik + log | 0,514 | 0,540 | 0,468 | 0,445 |

## 7. Genel eğilimler (medyan doğrulama MASE)

| Kaynak | k=25 | k=50 | k=100 | k=Tümü | Pearson | Karşılıklı bilgi | Lasso katsayısı | Ağaç önemi | Yalnız metrik | Metrik + log |
|---|---|---|---|---|---|---|---|---|---|---|
| vCPU | 0,725 | 0,733 | 0,716 | 0,725 | 0,733 | 0,713 | 0,731 | 0,725 | 0,719 | 0,731 |
| Bellek | 0,903 | 0,862 | 0,898 | 0,914 | 0,840 | 0,910 | 0,848 | 0,915 | 0,918 | 0,846 |
| Disk | 0,563 | 0,542 | 0,525 | 0,514 | 0,540 | 0,535 | 0,537 | 0,533 | 0,540 | 0,530 |

- En iyi k sayımı (120 kaynak×havuz×model×yöntem grubunda en iyi k; eşitlikte ilk sıradaki): 25: 31, 50: 31, 100: 29, Tümü: 29
- Seçim kararlılığı (katmanlar arası ort. Jaccard): vCPU k=25 0,20, k=50 0,30, k=100 0,40, k=Tümü 0,72; Bellek k=25 0,19, k=50 0,25, k=100 0,38, k=Tümü 0,69; Disk k=25 0,24, k=50 0,29, k=100 0,42, k=Tümü 0,71
- Seçilen özellikler içindeki log payı (metrik + log havuzu, ort.): vCPU k=25 %21, k=50 %25, k=100 %34, k=Tümü %64; Bellek k=25 %11, k=50 %20, k=100 %36, k=Tümü %63; Disk k=25 %29, k=50 %39, k=100 %47, k=Tümü %63
- İç CV ile doğrulama MASE arasındaki Spearman sıra korelasyonu: Disk 0,17, Bellek 0,08, vCPU -0,23

## 9. Şekiller

- `results/figures/asama2_model_k.png`
- `results/figures/asama2_ufuk.png`
