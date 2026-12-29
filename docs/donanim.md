# ESP32 cihazı

| Parça | ESP32 ucu |
|---|---|
| MPU6050 SDA / SCL | GPIO 21 / 22 |
| MPU6050 VCC / GND | 3V3 / GND |
| Aktif buzzer (transistörle) | GPIO 25 |
| LED (220 Ω direnç ile) | GPIO 26 |
| Düğme (diğer ucu GND) | GPIO 27 |
| Pil + (iki eşit dirençle, ör. 100 kΩ + 100 kΩ bölünerek) | GPIO 34 |

**GPIO 34'e pili doğrudan bağlamayın**; 4,2 V kartı bozar. Batarya için koruma devreli bir şarj modülü kullanın.

## Kurulum

1. Uygulamada Ayarlar, *ESP32 cihazı ekle* deyin ve verilen anahtarı alın.
2. `firmware/yasli_destek/gizli.ornek.h` dosyasını `gizli.h` adıyla kopyalayıp Wi-Fi, sunucu adresi ve anahtarı yazın.
3. `cd firmware && pio run -t upload` (PlatformIO) ya da Arduino IDE ile yükleyin. Arduino IDE'de ArduinoJson 7 kütüphanesi gerekir.

## Kullanım

- Düğmeye kısa basma: "İyiyim", alarmı kapatır.
- 2 saniye basılı tutma: acil yardım (5 saniye vazgeçme süresi).
- Hızlı bip: geri sayım. Üç saniyede bir bip: haber gönderiliyor ya da gönderildi.
- 30 saniyede bir kısa bip dizisi: sensör arızası. Dakikada bir bip: pil az.

Wi-Fi yoksa alarm yine çalar. Olay bellekte tutulur ve bağlantı gelince iletilir; cihaz o arada kapanırsa kaybolur.

## Güvenli test

Düşmeyi insan üzerinde denemeyin. Cihazı kumaş bir kuklaya bağlayıp yumuşak zemine bırakın.
