# Gereksinim karşılıkları

| Kod | Karşılığı | Doğrulama |
|---|---|---|
| FR-01 | `nobet.js` başlatınca, ESP32 açılınca okur | Tarayıcıda denendi, kartta denenmedi |
| FR-02 | ESP32 50 Hz; telefon tarayıcının verdiği hızda | Derlendi, kartta ölçülmedi |
| FR-03 | Karar anında yerel alarm | Tarayıcıda örnek hareketle denendi |
| FR-04 | 20 sn iptal penceresi, yönetici 10-60 sn arası ayarlar | `test_sure_icinde_iptal` |
| FR-05 | Süre dolunca cihaz, cihaz susarsa sunucu gönderir | `test_yanit_yoksa_yakina_gider` |
| FR-06 | `Olay` tablosu | `test_olay.py` |
| FR-07 | Yakın ekleme, düzenleme, silme, davetle onay | `test_yetki.py` |
| FR-08 | Pil, bağlantı ve sensör uyarısı | `test_esp32_akisi` |
| FR-09 | Test bildirimi ve tatbikat, olay kaydı açmaz | `test_test_bildirimi_olay_olusturmaz` |

## Rapordan farklar

- Android (Kotlin) yerine telefona kurulabilen web uygulaması yapıldı (raporun "prototip arayüz" seçeneği).
- `Kullanici` tablosuna rol ve tercihler, `Yakin` tablosuna davet ve hesap bağı, `Bildirim` tablosuna test işareti ve tekrar deneme alanları eklendi.
- `SensorVerisi` sürekli akışı değil, yalnızca uyarıdan önceki 10 saniyeyi saklar (asgari veri ilkesi).
