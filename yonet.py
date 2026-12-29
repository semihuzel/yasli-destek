"""Komut satırı araçları.

  python yonet.py calistir            Yerel sunucu (http://localhost:8000)
  python yonet.py yonetici E-POSTA    Yönetici hesabı oluşturur, parolayı sorar
"""
import getpass
import os
import sys


def main():
    if sys.argv[1:] == ["calistir"]:
        os.environ.setdefault("GUVENLI_CEREZ", "0")  # yerelde HTTPS yok
        from waitress import serve
        from yaslidestek import create_app
        port = int(os.environ.get("PORT", 8000))
        print(f"http://localhost:{port}")
        serve(create_app(), host="127.0.0.1", port=port)
    elif len(sys.argv) == 3 and sys.argv[1] == "yonetici":
        from werkzeug.security import generate_password_hash
        from yaslidestek import create_app, db
        parola = getpass.getpass("Parola (en az 12 karakter): ")
        if len(parola) < 12 or parola != getpass.getpass("Tekrar: "):
            sys.exit("Parola çok kısa ya da eşleşmiyor.")
        app = create_app(ARKA_PLAN=False)
        with app.app_context():
            db.al().execute(
                "INSERT INTO Kullanici (ad, soyad, eposta, parola_hash, rol, riza_zamani, olusturma_tarihi)"
                " VALUES ('Sistem','Yöneticisi',?,?,'yonetici',?,?)",
                (sys.argv[2].lower(), generate_password_hash(parola), db.iso(), db.iso()))
        print("Yönetici oluşturuldu.")
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main()
