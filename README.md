# Yaşlı Destek

Olası düşmeyi algılayan, önce kullanıcıya soran, 20 saniye içinde yanıt gelmezse yakınlarına haber veren acil durum sistemi.

> **Eğitim amaçlı prototiptir.** Düşmeyi kesin olarak saptamaz, tıbbi teşhis koymaz, 112'yi aramaz. Tek güvenlik önlemi olarak kullanılmamalıdır.

**Canlı:** https://semihuzel.pythonanywhere.com

Proje ekibi: Furkan Genç, Semih Uzel, Kerem Bayrak (Robotik ve Yapay Zekâ)

## Nasıl çalışır

1. Telefon ya da ESP32 cihazı ivmeyi 50 Hz ile izler. Sıra şudur: serbest düşme, çarpma, hareketsizlik, duruş değişimi.
2. Şüphe oluşunca sesli alarm ve geri sayım başlar. Bu adım internet istemez.
3. "İyiyim" denirse olay iptal olarak kaydedilir. Denmezse yakınlara bildirim gider.
4. Yakın "Gördüm" deyince kullanıcının ekranında da görünür.

| Klasör | İçerik |
|---|---|
| `yaslidestek/` | Flask sunucusu, SQLite şeması ve telefona kurulabilen web uygulaması (`static/`) |
| `firmware/` | ESP32 + MPU6050 cihaz yazılımı |
| `algoritma/` | Algılama algoritmasının Python sürümü, sentetik veri ve değerlendirme |
| `tests/` | API, yetki ve algoritma testleri |
| `docs/` | [Yayına alma](docs/yayin.md), [donanım](docs/donanim.md), [gereksinim karşılıkları](docs/gereksinimler.md) |

## Bilgisayarda çalıştırma

Python 3.11 veya üstü gerekir.

```
python -m venv .venv
.venv\Scripts\activate          (Linux/macOS: source .venv/bin/activate)
pip install -r requirements-dev.txt
python yonet.py calistir        http://localhost:8000
python yonet.py yonetici ben@ornek.com
python -m pytest -n auto
python -m algoritma.degerlendir
```

Telefon sensörleri yalnızca HTTPS üzerinde çalışır; telefonda denemek için yayındaki adresi kullanın.

## Bilinen sınırlar

- **Telefon ekranı açık kalmalı.** Tarayıcı, ekran kapanınca sensörü durdurur. Sürekli izleme için ESP32 cihazı gerekir.
- **Başarı oranı ölçülmedi.** `algoritma.degerlendir` sentetik veri kullanır ve gerçek hayattaki başarıyı göstermez. Tutunarak yavaş düşmelerin önemli kısmını kaçırır, cihazın yere düşmesini düşme sanabilir.
- **Hassasiyet bir dengedir.** Ayarlar'daki düşük, orta (varsayılan) ve yüksek seçenekleri yumuşak düşmeleri yakalama ile yanlış alarm arasında seçim yapar. "Telefonumda ölçüm yap" gerçek telefonda hangi ölçütün yetersiz kaldığını gösterir ve kaydı CSV olarak indirir.
- **Yapay zekâ modeli canlıda kullanılmıyor.** Lojistik regresyon yalnızca karşılaştırma içindir; gerçek etiketli veri toplanınca `python -m algoritma.degerlendir kayitlar/` ile eğitilip ölçülebilir.
- **SMS yok.** Bildirim, uygulama içi ve web push ile gider. iPhone'da push için uygulama ana ekrana eklenmelidir.
- **Donanım denenmedi.** Cihaz yazılımı derlendi, gerçek kart üzerinde henüz çalıştırılmadı.
