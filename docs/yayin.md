# Yayına alma (PythonAnywhere)

SQLite kalıcı disk ister. Render gibi servislerin ücretsiz planında dosyalar her yeniden başlatmada silindiği için PythonAnywhere seçildi.

1. **Web** sekmesinde *Add a new web app*, *Manual configuration*, Python 3.11 veya üstü.
2. **Bash** konsolunda:
   ```
   git clone https://github.com/semihuzel/yasli-destek.git
   python3.11 -m venv ~/venv && ~/venv/bin/pip install -r ~/yasli-destek/requirements.txt
   ```
3. **Web** sekmesinde *Virtualenv* alanına `~/venv` yazın, *Force HTTPS* seçeneğini açın.
4. WSGI dosyasının içeriğini şununla değiştirin (`KULLANICI` yerine hesap adınız):
   ```python
   import os, sys
   sys.path.insert(0, "/home/KULLANICI/yasli-destek")
   os.environ["VERI_DIZINI"] = "/home/KULLANICI/veri"
   os.environ["VEKIL_ARKASI"] = "1"
   os.environ["ARKA_PLAN"] = "0"
   os.environ["VAPID_ILETISIM"] = "https://KULLANICI.pythonanywhere.com"
   from wsgi import application
   ```
5. *Reload*. `https://KULLANICI.pythonanywhere.com/api/saglik` adresi `tamam` dönmeli.
6. Yönetici hesabı: `cd ~/yasli-destek && VERI_DIZINI=~/veri ~/venv/bin/python yonet.py yonetici E-POSTA`

Güncelleme: `cd ~/yasli-destek && git pull`, ardından *Reload*.

## Bilinmesi gerekenler

- Veritabanı ve bildirim anahtarı `~/veri` içindedir. `vapid.pem` silinirse yakınların bildirimleri yeniden açması gerekir.
- Bu platformda arka plan iş parçacığı çalışmaz. Süresi dolan geri sayımlar gelen her istekte denetlenir. Kullanıcının cihazı geri sayım sırasında tamamen kapanırsa ve o an uygulamayı açan kimse yoksa bildirim, bir sonraki isteğe kadar gecikir. Kesintisiz çalışan bir sunucuda `ARKA_PLAN=1` bu boşluğu kapatır.
- **Ücretsiz site ayda bir yenilenmelidir.** Web sekmesindeki *Run until 1 month from today* düğmesine basılmazsa site kapanır.
- Ücretsiz hesap yalnızca izin listesindeki adreslere bağlanabilir. Google, Mozilla, Apple ve Microsoft push servislerine erişim 30 Aralık 2026'da doğrulandı.

## Ortam değişkenleri

| Ad | Varsayılan | Anlamı |
|---|---|---|
| `VERI_DIZINI` | `instance/` | Veritabanı ve anahtar klasörü |
| `GUVENLI_CEREZ` | `1` | Çerez yalnızca HTTPS ile gider |
| `VEKIL_ARKASI` | `0` | Yalnızca ters vekil arkasında `1` yapın |
| `ARKA_PLAN` | `1` | Arka plan geri sayım denetimi |
| `VAPID_ILETISIM` | | Push servislerine bildirilen iletişim adresi |
