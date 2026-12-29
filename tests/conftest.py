import pytest

from yaslidestek import create_app, db


@pytest.fixture
def giden():
    return []


@pytest.fixture
def app(tmp_path, giden):
    return create_app(VERITABANI=str(tmp_path / "t.db"), VAPID_DOSYASI=str(tmp_path / "v.pem"), GUVENLI_CEREZ=False,
                      ARKA_PLAN=False, SUPURME_ARALIGI=0, PUSH_GONDER=lambda a, v: giden.append((a["endpoint"], v)))


@pytest.fixture
def saat(monkeypatch):
    """Zamanı ileri almak için: saat(25)"""
    import yaslidestek.api as a
    import yaslidestek.olaylar as o
    kayma = [0]
    gercek = db.simdi
    for m in (db, a, o):
        monkeypatch.setattr(m, "simdi", lambda: gercek() + kayma[0])
    return lambda sn: kayma.__setitem__(0, kayma[0] + sn)


class Istemci:
    def __init__(self, app, rol=None, ad="Ayşe"):
        self.c = app.test_client()
        self.eposta = f"{ad.lower()}@ornek.test"
        if rol:
            assert self("POST", "/kayit", ad=ad, soyad="Yılmaz", telefon="0532 123 45 67", eposta=self.eposta,
                        parola="gizli-parola", rol=rol, riza=True)[0] == 201

    def __call__(self, yontem, yol, basliklar=None, **v):
        y = self.c.open(f"/api{yol}", method=yontem, json=None if yontem == "GET" else v, headers=basliklar)
        return y.status_code, y.get_json()


@pytest.fixture
def istemci(app):
    return lambda *a, **k: Istemci(app, *a, **k)


@pytest.fixture
def cift(istemci):
    """Birbirine bağlı yaşlı kullanıcı ve yakın."""
    yasli, yakin = istemci("kullanici", "Ayşe"), istemci("yakin", "Kerem")
    _, y = yasli("POST", "/yakinlar", ad="Kerem", telefon="05551112233")
    assert yakin("POST", "/davet/kabul", kod=y["davet_kodu"])[0] == 200
    yasli.yakin_id = y["yakin_id"]
    return yasli, yakin


@pytest.fixture
def yonetici(app, istemci):
    from werkzeug.security import generate_password_hash
    with app.app_context():
        db.al().execute("INSERT INTO Kullanici (ad, soyad, eposta, parola_hash, rol, riza_zamani, olusturma_tarihi)"
                        " VALUES ('Y','Y','y@ornek.test',?,'yonetici',?,?)", (generate_password_hash("yonetici-parola"), db.iso(), db.iso()))
    i = istemci()
    assert i("POST", "/giris", eposta="y@ornek.test", parola="yonetici-parola")[0] == 200
    return i
