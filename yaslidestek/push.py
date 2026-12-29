"""Web Push gönderimi. VAPID anahtarı ilk çalıştırmada instance/ altında üretilir."""
import base64
import json
import os
from pathlib import Path
from urllib.parse import urlsplit

from cryptography.hazmat.primitives import serialization as s
from flask import current_app
from py_vapid import Vapid01
from pywebpush import WebPushException, webpush

# Abonelik adresi istemciden gelir; sunucu yalnızca bilinen push servislerine istek atar.
SERVISLER = ("fcm.googleapis.com", ".push.services.mozilla.com", ".notify.windows.com", ".push.apple.com")


def gecerli_adres(url):
    try:
        p = urlsplit(url)
        host = p.hostname or ""
        return p.scheme == "https" and p.port in (None, 443) and not p.username and any(
            host == x or (x[0] == "." and host.endswith(x)) for x in SERVISLER)
    except ValueError:
        return False


def anahtar_kur(app):
    yol = Path(app.config["VAPID_DOSYASI"])
    if not yol.exists():
        yol.parent.mkdir(parents=True, exist_ok=True)
        v = Vapid01()
        v.generate_keys()
        try:
            fd = os.open(yol, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        except FileExistsError:  # başka bir süreç az önce üretti
            pass
        else:
            with os.fdopen(fd, "wb") as f:
                f.write(v.private_pem())


def acik_anahtar():
    v = Vapid01.from_file(current_app.config["VAPID_DOSYASI"])
    ham = v.public_key.public_bytes(s.Encoding.X962, s.PublicFormat.UncompressedPoint)
    return base64.urlsafe_b64encode(ham).rstrip(b"=").decode()


def gonder(db, kullanici_id, mesaj):
    """(en az bir cihaza ulaştı mı, hata) döndürür. Ölü abonelikleri siler."""
    abonelikler = db.execute("SELECT * FROM Abonelik WHERE kullanici_id=?", (kullanici_id,)).fetchall()
    tamam, hata = False, "Kayıtlı telefon yok"
    for a in abonelikler:
        try:
            current_app.config["PUSH_GONDER"](
                {"endpoint": a["uc_nokta"], "keys": {"p256dh": a["p256dh"], "auth": a["auth"]}}, json.dumps(mesaj))
            tamam = True
        except Exception as e:  # ağ, şifreleme veya servis hatası: kaydet, diğer cihazlara devam et
            kod = getattr(getattr(e, "response", None), "status_code", None)
            hata = f"{type(e).__name__} {kod or ''}".strip()
            if isinstance(e, WebPushException) and kod in (404, 410):
                db.execute("DELETE FROM Abonelik WHERE uc_nokta=?", (a["uc_nokta"],))
    return tamam, hata


def gercek_gonder(abonelik, veri):
    webpush(abonelik, veri, vapid_private_key=current_app.config["VAPID_DOSYASI"],
            vapid_claims={"sub": current_app.config["VAPID_ILETISIM"]}, ttl=3600, timeout=5,
            headers={"Urgency": "high"})
