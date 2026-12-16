# proaktif-bulut-izleme

Yüksek lisans tezi (Kocaeli Üniversitesi FBE, Yazılım Mühendisliği):
**Bulut Platformlarında Log ve Metrik Korelasyonuna Dayalı Yapay Zekâ Destekli Proaktif Sağlık ve Kapasite Yönetimi**

OpenStack tabanlı bir özel bulutu temsil eden, bu tez için üretilmiş **sentetik** metrik, log ve olay verisi (`sentetik-veri/`) üzerinde:

1. Kaynak kullanımının (vCPU, bellek, disk) eşiğe kalan süresinin tahmini,
2. Log özelliklerinin tahmine katkısının ölçülmesi,
3. Ham loglardan arıza/bozulma öngörüsü,
4. Bu çıktıları kullanan LLM destekli operasyonel öneri üretimi.

## Kurulum

```bash
make setup   # .venv + sabitlenmiş bağımlılıklar
make test
make all     # tüm hat
make tez     # tez tabloları + LaTeX
```

Veri `sentetik-veri/uretec/uret.py` ile üretilir (sabit tohum) ve `sentetik-veri/SHA256SUMS` ile dondurulmuştur.
Önceki veri kümesinin sonuçları `onceki-veri/` altında arşivlenmiştir.
