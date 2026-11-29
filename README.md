# proaktif-bulut-izleme

Yüksek lisans tezi (Kocaeli Üniversitesi FBE, Yazılım Mühendisliği):
**Bulut Platformlarında Log ve Metrik Korelasyonuna Dayalı Yapay Zekâ Destekli Proaktif Sağlık ve Kapasite Yönetimi**

OpenStack tabanlı Safir Bulut platformunun metrik (Prometheus/Thanos) ve log (OpenSearch) verileri üzerinde:

1. Kaynak kullanımının (vCPU, bellek, disk) eşiğe kalan süresinin tahmini,
2. Log özelliklerinin tahmine katkısının ölçülmesi,
3. Ham loglardan arıza/bozulma öngörüsü,
4. Bu çıktıları kullanan LLM destekli operasyonel öneri üretimi.

## Kurulum

```bash
make setup   # .venv + sabitlenmiş bağımlılıklar
make test
make all     # tüm hat (aşamalar eklendikçe genişler)
```

Ham veri (`safir-data/`) kurumsal veridir ve depoya dahil değildir.
