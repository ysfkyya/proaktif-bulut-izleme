# Sentetik bulut izleme verisi

**Bu veri sentetiktir; hiçbir gerçek ortamdan alınmamıştır.** Tezde, sunumda ve yayında böyle belirtilmelidir.
Üreten: `uretec/uret.py` (tohum 20261216). Aynı komut aynı dosyaları bayt bayt yeniden üretir (denendi):
`.venv/bin/python sentetik-veri/uretec/uret.py`

## Dosyalar (dönem: 2025-01-01 – 2026-06-30, saatlik 13.104 satır)
| Dosya | İçerik | Model girdisi mi? |
|---|---|---|
| metrics.csv | vCPU, bellek, disk, API, ağ, VM sayısı | evet |
| raw_logs.csv.gz | 273.104 OpenStack biçimli WARNING/ERROR/CRITICAL satırı | evet (`event_id` sütunu bilerek boş) |
| events.csv | 180 arıza/bozulma, 18 bakım, 29 değişiklik | yalnız hedef |
| incidents.csv, log_features.csv | çapraz kontrol | hayır |
| kapasite_plan.csv, mudahaleler.csv | plan ve müdahale kayıtları; mevcut kod kullanmıyor | hayır |
| tasarim_gercegi.json | üretecin gizli gerçeği (talep eğrisi, yanlış alarmlar) | **asla** |

## Bilerek yerleştirilen ilişkiler
Güçlü sonuç beklenen yerler veriye **tasarımla** konmuştur. Bu yüzden olumlu bir sonuç "yöntem, böyle bir ilişki varsa onu
bulabiliyor" demektir; gerçek bulutlarda bu ilişkinin var olduğunu göstermez.

1. **Talep → log → kullanım:** büyüme hızı 25–70 günlük dönemlerle değişir. Talep, kota/bellek/zamanlayıcı/disk uyarılarında
   hemen, kullanımda 14 gün sonra görünür.
2. **Öncül → arıza:** 180 arızanın 133'ünden 8–30 saat önce ilgili servisin uyarıları giderek artar.
3. **Kapasite döngüsü:** eşik (vCPU 85, bellek 80, disk 75) aşılınca sipariş verilir, 20–40 gün sonra kapasite artar.
4. Arıza sırasında gecikme, hata oranı ve ilgili servisin hata logları yükselir.

## Bilerek bırakılan zorluklar
- 47 arıza öncülsüz, aniden gelir.
- 60 yanlış alarm: uyarılar artar ama arıza olmaz.
- Günlük/haftalık döngü, tatiller, özilintili gürültü, ani proje taşımaları, aşırı dağınık log sayıları, aylık bakım.

## Sınırlılıklar
- Tek küme, tek tohum. Arıza türleri birbirinden bağımsız; kapasite doluluğu arıza olasılığını artırmaz.
- Öncül süresi ve uyarı artışı gerçek ölçümlere değil, tasarım varsayımlarına dayanır.
- İleti kalıpları OpenStack projelerinin biçimleri örnek alınarak hazırlanmış `uretec/sablonlar.py` dosyasından gelir
  (`datav2` üretecinden kopyalandı). Kimlik, adres ve sunucu adları rastgeledir.

## Üretim günlüğü (2026-12-16)
İlk iki denemede genişletmenin hemen ardından ikinci bir sipariş veriliyordu (yüzde eski kapasiteye göre hesaplanıyordu).
Mantık hatası düzeltilip veri yeniden üretildi. Bu aşamada **hiçbir model çalıştırılmadı**; ilişkilerin yerinde olup olmadığına
betimsel olarak bakıldı (bellek uyarıları ile sonraki 14 günün büyümesi arasında eğitimde r = 0,86; arızadan önceki saatte
uyarı medyanı öncüllüde 26, öncülsüzde 14, genelde 14).
**Kural:** bu sürüm dondurulmuştur. Test sonucuna bakılarak veri ya da parametre değiştirilmez; sonuç neyse o yazılır.
