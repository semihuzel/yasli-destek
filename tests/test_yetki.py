"""Rapor 5.1 yetki matrisi ve 13.2 güvenlik önlemleri."""
import pytest

from yaslidestek import db, push


@pytest.mark.parametrize("yol", ["/ben", "/yakinlar", "/olaylar", "/izlenenler", "/cihazlar", "/yonetim/kullanicilar",
                                 "/yonetim/ayarlar", "/ben/veri", "/olaylar/aktif"])
def test_girissiz_erisim_yok(istemci, yol):
    assert istemci()("GET", yol)[0] == 401


def test_rol_sinirlari(cift, yonetici):
    yasli, yakin = cift
    for c in (yasli, yakin):
        for y in ("kullanicilar", "olaylar", "ayarlar", "hatalar"):
            assert c("GET", f"/yonetim/{y}")[0] == 403
        assert c("PATCH", "/yonetim/kullanicilar/1", rol="yonetici")[0] == 403
    assert yakin("POST", "/olaylar", tur="acil_yardim")[0] == 403
    assert yakin("GET", "/yakinlar")[0] == 403
    assert yasli("GET", "/izlenenler")[0] == 403
    assert yonetici("GET", "/yonetim/kullanicilar")[0] == 200


def test_yonetici_olarak_kayit_olunamaz(istemci):
    assert istemci()("POST", "/kayit", ad="a", soyad="b", telefon="05551112233", eposta="a@b.co", parola="12345678",
                     rol="yonetici", riza=True)[0] == 400


def test_baskasinin_verisi(cift, istemci):
    yasli, yakin = cift
    baska, baska_yakin = istemci("kullanici", "Can"), istemci("yakin", "Deniz")
    oid = yasli("POST", "/olaylar", tur="acil_yardim")[1]["olay_id"]
    yasli("POST", f"/olaylar/{oid}/gonder")
    bid = yakin("GET", "/izlenenler")[1]["kisiler"][0]["bildirimler"][0]["bildirim_id"]
    assert baska("GET", f"/olaylar/{oid}")[0] == 404
    assert baska("POST", f"/olaylar/{oid}/iptal")[0] == 404
    assert baska("PATCH", f"/yakinlar/{yasli.yakin_id}", ad="X")[0] == 404
    assert baska("DELETE", f"/yakinlar/{yasli.yakin_id}")[0] == 404
    assert baska_yakin("GET", "/izlenenler")[1]["kisiler"] == []
    assert baska_yakin("POST", f"/bildirimler/{bid}/goruldu")[0] == 404
    assert baska_yakin("GET", f"/izlenenler/{yasli.yakin_id}/olaylar")[0] == 404


def test_gecmis_izni(cift):
    yasli, yakin = cift
    yol = f"/izlenenler/{yasli.yakin_id}/olaylar"
    assert yakin("GET", yol)[0] == 403
    yasli("PATCH", f"/yakinlar/{yasli.yakin_id}", gecmis_izni=True)
    assert yakin("GET", yol)[0] == 200


def test_davet_tek_kullanimlik_ve_sureli(istemci, saat):
    yasli, a, b = istemci("kullanici", "Ali"), istemci("yakin", "Bora"), istemci("yakin", "Cem")
    kod = yasli("POST", "/yakinlar", ad="Bora", telefon="05551112233")[1]["davet_kodu"]
    assert a("POST", "/davet/kabul", kod=kod.lower())[0] == 200
    assert b("POST", "/davet/kabul", kod=kod)[0] == 404
    kod = yasli("POST", "/yakinlar", ad="Cem", telefon="05551112233")[1]["davet_kodu"]
    saat(8 * 86400)
    assert b("POST", "/davet/kabul", kod=kod)[0] == 404


def test_parola_acik_saklanmaz_ve_deneme_sinirli(app, istemci):
    i = istemci("kullanici")
    with app.app_context():
        assert db.al().execute("SELECT parola_hash FROM Kullanici").fetchone()[0].startswith("scrypt:")
    y = istemci()
    kodlar = [y("POST", "/giris", eposta=i.eposta, parola="yanlis")[0] for _ in range(6)]
    assert kodlar == [401] * 5 + [429]
    assert y("POST", "/giris", eposta=i.eposta, parola="gizli-parola")[0] == 429


def test_json_olmayan_istek_reddedilir(app, istemci):
    """Başka siteden form gönderimi (CSRF) işlem yapamaz."""
    i = istemci("kullanici")
    for yol in ("/api/cikis", "/api/olaylar", "/api/test-bildirimi"):
        assert i.c.post(yol, data="{}", content_type="text/plain").status_code == 415
    assert i("GET", "/ben")[0] == 200


def test_hesap_kapatma_ve_silme(app, cift, yonetici):
    yasli, yakin = cift
    kid = yakin("GET", "/ben")[1]["kullanici_id"]
    yonetici("PATCH", f"/yonetim/kullanicilar/{kid}", aktif=False)
    assert yakin("GET", "/ben")[0] == 401
    assert yakin("POST", "/giris", eposta=yakin.eposta, parola="gizli-parola")[0] == 403
    assert yasli("DELETE", "/ben", parola="yanlis")[0] == 403
    assert yasli("DELETE", "/ben", parola="gizli-parola")[0] == 200
    with app.app_context():
        assert db.al().execute("SELECT COUNT(*) FROM Yakin").fetchone()[0] == 0


def test_parola_degisince_diger_oturumlar_kapanir(istemci):
    i, diger = istemci("kullanici"), istemci()
    diger("POST", "/giris", eposta=i.eposta, parola="gizli-parola")
    assert i("POST", "/ben/parola", eski="gizli-parola", yeni="yepyeni-parola")[0] == 200
    assert i("GET", "/ben")[0] == 200 and diger("GET", "/ben")[0] == 401


def test_ayarlar_sinirli(yonetici):
    assert yonetici("PATCH", "/yonetim/ayarlar", iptal_suresi_sn=30)[1]["iptal_suresi_sn"]["deger"] == 30
    assert yonetici("PATCH", "/yonetim/ayarlar", iptal_suresi_sn=1)[0] == 400
    assert yonetici("PATCH", "/yonetim/ayarlar", bilinmeyen=1)[0] == 400


@pytest.mark.parametrize("url,beklenen", [
    ("https://fcm.googleapis.com/x", True), ("https://updates.push.services.mozilla.com/x", True), ("https://web.push.apple.com/x", True),
    ("http://fcm.googleapis.com/x", False), ("https://localhost/x", False), ("https://169.254.169.254/", False),
    ("https://fcm.googleapis.com.kotu.test/", False), ("https://a@fcm.googleapis.com/", False), ("https://kotufcm.googleapis.com/", False)])
def test_push_adresi(url, beklenen):
    assert push.gecerli_adres(url) is beklenen


def test_basliklar(app):
    y = app.test_client().get("/")
    assert y.status_code == 200 and "default-src 'self'" in y.headers["Content-Security-Policy"]


def test_gercek_push_sifrelemesi(app, monkeypatch):
    """Ağ dışında gerçek yol: şifreleme ve VAPID imzası üretilebiliyor mu?"""
    import base64
    import os
    import pywebpush
    from cryptography.hazmat.primitives.asymmetric import ec
    from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat
    b64 = lambda b: base64.urlsafe_b64encode(b).rstrip(b"=").decode()
    acik = ec.generate_private_key(ec.SECP256R1()).public_key().public_bytes(Encoding.X962, PublicFormat.UncompressedPoint)
    giden = {}

    class Yanit:
        status_code, text, reason, headers = 201, "", "", {}
    monkeypatch.setattr(pywebpush.requests, "post", lambda url, **k: giden.update(url=url, **k) or Yanit())
    with app.app_context():
        push.gercek_gonder({"endpoint": "https://fcm.googleapis.com/x", "keys": {"p256dh": b64(acik), "auth": b64(os.urandom(16))}}, "merhaba")
        assert len(push.acik_anahtar()) == 87
    assert giden["timeout"] == 5 and b"merhaba" not in giden["data"]
    assert any(k.lower() == "authorization" for k in giden["headers"])
