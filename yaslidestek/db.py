"""SQLite bağlantısı, zaman yardımcıları ve sistem ayarları."""
import hashlib
import sqlite3
import time
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

from flask import current_app, g

# ad: (varsayılan, en az, en çok)
AYARLAR = {
    "iptal_suresi_sn": (20, 10, 60),
    "acil_suresi_sn": (5, 3, 20),
    "serbest_dusme_g": (0.5, 0.1, 0.9),
    "carpma_g": (2.5, 1.5, 7),
    "durus_acisi": (45, 10, 90),
    "hareketsizlik_std_g": (0.15, 0.02, 0.5),
    "kritik_pil": (15, 5, 50),
    "olay_saklama_gun": (365, 1, 3650),
    "sensor_saklama_gun": (30, 1, 365),
}


def simdi():
    return int(time.time())


def iso(epoch=None):
    an = datetime.fromtimestamp(simdi() if epoch is None else epoch, timezone.utc)
    return an.strftime("%Y-%m-%dT%H:%M:%SZ")


def ozet(gizli):
    """Rastgele üretilmiş uzun anahtarlar için özet (parolalar için değil)."""
    return hashlib.sha256(gizli.encode()).hexdigest()


def baglan(yol):
    # WAL bilerek kapalı: PythonAnywhere diski ağ üzerinden bağlı, WAL orada güvenli değil.
    db = sqlite3.connect(yol, timeout=10, isolation_level=None)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys = ON")
    return db


def al():
    if "db" not in g:
        g.db = baglan(current_app.config["VERITABANI"])
    return g.db


@contextmanager
def islem(db):
    db.execute("BEGIN IMMEDIATE")
    try:
        yield db
    except BaseException:
        db.execute("ROLLBACK")
        raise
    db.execute("COMMIT")


def kur(app):
    Path(app.config["VERITABANI"]).parent.mkdir(parents=True, exist_ok=True)
    db = baglan(app.config["VERITABANI"])
    db.executescript((Path(__file__).parent / "sema.sql").read_text(encoding="utf-8"))
    db.close()

    @app.teardown_appcontext
    def kapat(_):
        acik = g.pop("db", None)
        if acik is not None:
            acik.close()


def ayarlar(db):
    sonuc = {ad: v[0] for ad, v in AYARLAR.items()}
    sonuc.update({r["ad"]: r["deger"] for r in db.execute("SELECT ad, deger FROM Ayar") if r["ad"] in AYARLAR})
    return sonuc


def hata_yaz(db, kaynak, mesaj):
    db.execute("INSERT INTO HataKaydi (zaman, kaynak, mesaj) VALUES (?,?,?)", (iso(), kaynak, str(mesaj)[:500]))
