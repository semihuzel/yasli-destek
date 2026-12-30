"""HTTP API. Yetki kuralları rapor 5.1'deki matrise göredir."""
import math
import re
import secrets
import sqlite3
from functools import wraps

from flask import Blueprint, abort, current_app, g, jsonify, make_response, request
from werkzeug.security import check_password_hash, generate_password_hash

from . import olaylar, push
from .db import AYARLAR, HASSASIYET, al, ayarlar, islem, iso, ozet, seviye_esikleri, simdi

api = Blueprint("api", __name__, url_prefix="/api")
CEREZ = "oturum"
OTURUM_SURESI = 90 * 86400
DAVET_SURESI = 7 * 86400
DAVET_HARF = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
SAHTE_OZET = generate_password_hash("zamanlama farkını gizlemek için")


# --- Girdi yardımcıları ---------------------------------------------------
def govde():
    # JSON zorunluluğu aynı zamanda CSRF engelidir: başka site bu türü izinsiz gönderemez.
    if not request.is_json:
        abort(415, "İstek JSON olmalı.")
    v = request.get_json(silent=True)
    if not isinstance(v, dict):
        abort(400, "Geçersiz istek.")
    return v


def metin(v, ad, etiket, en_cok, zorunlu=True):
    d = v.get(ad, "")
    if not isinstance(d, str):
        abort(400, f"{etiket} geçersiz.")
    d = " ".join(d.split())
    if zorunlu and not d:
        abort(400, f"{etiket} boş bırakılamaz.")
    if len(d) > en_cok:
        abort(400, f"{etiket} en fazla {en_cok} karakter olabilir.")
    return d


def telefon(v, zorunlu=True):
    d = re.sub(r"[\s()\-.]", "", metin(v, "telefon", "Telefon", 30, zorunlu))
    if d and not re.fullmatch(r"\+?[0-9]{7,15}", d):
        abort(400, "Telefon numarasını kontrol edin. Örnek: 0532 123 45 67")
    return d


def eposta(v, zorunlu=True):
    d = metin(v, "eposta", "E-posta", 120, zorunlu).lower()
    if d and not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", d):
        abort(400, "E-posta adresini kontrol edin.")
    return d


def parola(v, ad="parola"):
    d = v.get(ad)
    if not isinstance(d, str) or not 8 <= len(d) <= 200:
        abort(400, "Parola en az 8 karakter olmalı.")
    return d


def sayi(d, en_az, en_cok, etiket):
    if isinstance(d, bool) or not isinstance(d, (int, float)) or not math.isfinite(d) or not en_az <= d <= en_cok:
        abort(400, f"{etiket} {en_az} ile {en_cok} arasında olmalı.")
    return d


def mantik(d, etiket):
    if not isinstance(d, bool):
        abort(400, f"{etiket} geçersiz.")
    return int(d)


def konum(v):
    if v.get("enlem") is None or v.get("boylam") is None:
        return None
    return sayi(v["enlem"], -90, 90, "Enlem"), sayi(v["boylam"], -180, 180, "Boylam")


def guncelle(tablo, kosul, degerler, alanlar):
    """alanlar yalnızca kod içinden gelir; kullanıcı girdisi sütun adına karışmaz."""
    if alanlar:
        al().execute(f"UPDATE {tablo} SET {', '.join(a + '=?' for a in alanlar)} WHERE {kosul}",
                     (*alanlar.values(), *degerler))


# --- Kimlik ---------------------------------------------------------------
def oturum_sahibi():
    token = request.cookies.get(CEREZ)
    if not token:
        return None
    return al().execute(
        "SELECT k.* FROM Oturum o JOIN Kullanici k USING (kullanici_id)"
        " WHERE token_hash=? AND bitis>? AND aktif=1", (ozet(token), simdi())).fetchone()


def giris_gerek(*roller):
    def sar(f):
        @wraps(f)
        def ic(*a, **k):
            g.ben = oturum_sahibi()
            if g.ben is None:
                abort(401, "Giriş yapmanız gerekiyor.")
            if roller and g.ben["rol"] not in roller:
                abort(403, "Bu işlem için yetkiniz yok.")
            if request.method != "GET" and not request.is_json:
                abort(415, "İstek JSON olmalı.")
            return f(*a, **k)
        return ic
    return sar


def cihaz_veya_kullanici(f):
    """ESP32 cihaz anahtarıyla, telefon oturum çereziyle gelir."""
    @wraps(f)
    def ic(*a, **k):
        anahtar = request.headers.get("X-Cihaz-Anahtari")
        g.cihaz = None
        if anahtar:
            g.cihaz = al().execute(
                "SELECT c.* FROM Cihaz c JOIN Kullanici k USING (kullanici_id)"
                " WHERE anahtar_hash=? AND c.aktif=1 AND k.aktif=1", (ozet(anahtar),)).fetchone()
            if g.cihaz is None:
                abort(401, "Cihaz anahtarı geçersiz ya da iptal edilmiş.")
            g.kullanici_id = g.cihaz["kullanici_id"]
            return f(*a, **k)
        g.ben = oturum_sahibi()
        if g.ben is None:
            abort(401, "Giriş yapmanız gerekiyor.")
        if g.ben["rol"] != "kullanici":
            abort(403, "Bu işlem için yetkiniz yok.")
        if request.method != "GET":
            cid = govde().get("cihaz_id")
            if cid is not None:
                g.cihaz = al().execute("SELECT * FROM Cihaz WHERE cihaz_id=? AND kullanici_id=? AND aktif=1",
                                       (sayi(cid, 1, 2**53, "Cihaz"), g.ben["kullanici_id"])).fetchone()
        g.kullanici_id = g.ben["kullanici_id"]
        return f(*a, **k)
    return ic


def sinirla(anahtar, en_cok, pencere=900):
    if al().execute("SELECT COUNT(*) FROM Deneme WHERE anahtar=? AND zaman>?",
                    (anahtar, simdi() - pencere)).fetchone()[0] >= en_cok:
        abort(429, "Çok fazla deneme yapıldı. 15 dakika sonra tekrar deneyin.")


def deneme_yaz(*anahtarlar):
    al().executemany("INSERT INTO Deneme VALUES (?,?)", [(a, simdi()) for a in anahtarlar])


def oturum_ac(kullanici_id, kod=200):
    token = secrets.token_urlsafe(32)
    al().execute("INSERT INTO Oturum VALUES (?,?,?)", (ozet(token), kullanici_id, simdi() + OTURUM_SURESI))
    yanit = make_response(jsonify(profil(kullanici_id)), kod)
    yanit.set_cookie(CEREZ, token, max_age=OTURUM_SURESI, httponly=True, samesite="Lax",
                     secure=current_app.config["GUVENLI_CEREZ"])
    return yanit


def profil(kullanici_id):
    return dict(al().execute(
        "SELECT kullanici_id, ad, soyad, telefon, eposta, rol, ses_seviyesi, konum_izni, hareketsizlik_dk, hassasiyet"
        " FROM Kullanici WHERE kullanici_id=?", (kullanici_id,)).fetchone())


@api.get("/saglik")
def saglik():
    al().execute("SELECT 1 FROM Kullanici LIMIT 1")
    return jsonify(durum="tamam")


@api.post("/kayit")
def kayit():
    v, ip = govde(), f"kayit:{request.remote_addr}"
    sinirla(ip, 20)
    if v.get("rol") not in ("kullanici", "yakin"):  # yönetici yalnızca yonet.py ile oluşturulur
        abort(400, "Hesap türünü seçin.")
    if v.get("riza") is not True:
        abort(400, "Devam etmek için aydınlatma metnini onaylayın.")
    alan = (metin(v, "ad", "Ad", 60), metin(v, "soyad", "Soyad", 60), telefon(v), eposta(v),
            generate_password_hash(parola(v)), v["rol"], iso(), iso())
    deneme_yaz(ip)
    try:
        kid = al().execute("INSERT INTO Kullanici (ad, soyad, telefon, eposta, parola_hash, rol, riza_zamani,"
                           " olusturma_tarihi) VALUES (?,?,?,?,?,?,?,?)", alan).lastrowid
    except sqlite3.IntegrityError:
        abort(409, "Bu e-posta ile bir hesap var. Giriş yapmayı deneyin.")
    return oturum_ac(kid, 201)


@api.post("/giris")
def giris():
    v = govde()
    posta, p = eposta(v), v.get("parola")
    kisi_ip, kisi = f"giris:{posta}:{request.remote_addr}", f"giris:{posta}"
    sinirla(kisi_ip, 5)
    sinirla(kisi, 50)
    k = al().execute("SELECT * FROM Kullanici WHERE eposta=?", (posta,)).fetchone()
    dogru = check_password_hash(k["parola_hash"] if k else SAHTE_OZET, p if isinstance(p, str) else "")
    if not (k and dogru):
        deneme_yaz(kisi_ip, kisi)
        abort(401, "E-posta veya parola yanlış.")
    if not k["aktif"]:
        abort(403, "Bu hesap kapatılmış. Yöneticiye başvurun.")
    al().execute("DELETE FROM Deneme WHERE anahtar=?", (kisi_ip,))
    return oturum_ac(k["kullanici_id"])


@api.post("/cikis")
@giris_gerek()
def cikis():
    uc = govde().get("push_uc_nokta")
    if isinstance(uc, str):  # paylaşılan telefonda bir sonraki kişiye bildirim gitmesin
        al().execute("DELETE FROM Abonelik WHERE uc_nokta=? AND kullanici_id=?", (uc, g.ben["kullanici_id"]))
    al().execute("DELETE FROM Oturum WHERE token_hash=?", (ozet(request.cookies[CEREZ]),))
    yanit = jsonify(tamam=True)
    yanit.delete_cookie(CEREZ)
    return yanit


@api.get("/ben")
@giris_gerek()
def ben():
    return jsonify(profil(g.ben["kullanici_id"]))


@api.patch("/ben")
@giris_gerek()
def ben_guncelle():
    v, a, kid = govde(), {}, g.ben["kullanici_id"]
    if "ad" in v: a["ad"] = metin(v, "ad", "Ad", 60)
    if "soyad" in v: a["soyad"] = metin(v, "soyad", "Soyad", 60)
    if "telefon" in v: a["telefon"] = telefon(v)
    if "ses_seviyesi" in v: a["ses_seviyesi"] = int(sayi(v["ses_seviyesi"], 20, 100, "Ses"))
    if "konum_izni" in v: a["konum_izni"] = mantik(v["konum_izni"], "Konum izni")
    if "hareketsizlik_dk" in v: a["hareketsizlik_dk"] = int(sayi(v["hareketsizlik_dk"], 0, 720, "Süre"))
    if "hassasiyet" in v:
        if v["hassasiyet"] not in HASSASIYET:
            abort(400, "Hassasiyet geçersiz.")
        a["hassasiyet"] = v["hassasiyet"]
    with islem(al()):
        guncelle("Kullanici", "kullanici_id=?", (kid,), a)
        if "telefon" in a:  # yakın kendi numarasını değiştirince arama düğmeleri de güncellensin
            al().execute("UPDATE Yakin SET telefon=? WHERE hesap_id=?", (a["telefon"], kid))
    return jsonify(profil(kid))


@api.post("/ben/parola")
@giris_gerek()
def parola_degistir():
    v = govde()
    parola_dogrula(v.get("eski"))
    yeni = generate_password_hash(parola(v, "yeni"))
    with islem(al()):
        al().execute("UPDATE Kullanici SET parola_hash=? WHERE kullanici_id=?", (yeni, g.ben["kullanici_id"]))
        al().execute("DELETE FROM Oturum WHERE kullanici_id=? AND token_hash<>?",
                     (g.ben["kullanici_id"], ozet(request.cookies[CEREZ])))
    return jsonify(tamam=True)


def parola_dogrula(p):
    anahtar = f"parola:{g.ben['kullanici_id']}"
    sinirla(anahtar, 5)
    if not check_password_hash(g.ben["parola_hash"], p if isinstance(p, str) else ""):
        deneme_yaz(anahtar)
        abort(403, "Parola yanlış.")


@api.get("/ben/veri")
@giris_gerek()
def verilerim():
    kid, sec = g.ben["kullanici_id"], lambda s, *p: [dict(r) for r in al().execute(s, p)]
    yanit = jsonify(
        profil=profil(kid) | {"olusturma_tarihi": g.ben["olusturma_tarihi"], "riza_zamani": g.ben["riza_zamani"]},
        yakinlar=sec("SELECT ad, telefon, eposta, iliski_turu, bildirim_izni, gecmis_izni FROM Yakin WHERE kullanici_id=?", kid),
        cihazlar=sec("SELECT seri_no, cihaz_turu, pil_durumu, son_baglanti, aktif FROM Cihaz WHERE kullanici_id=?", kid),
        olaylar=sec("SELECT olay_id, olay_turu, olay_zamani, enlem, boylam, durum, iptal_nedeni FROM Olay WHERE kullanici_id=?", kid),
        sensor_verileri=sec("SELECT s.olay_id, ivme_x, ivme_y, ivme_z, olcum_zamani FROM SensorVerisi s"
                            " JOIN Cihaz c USING (cihaz_id) WHERE c.kullanici_id=?", kid))
    yanit.headers["Content-Disposition"] = "attachment; filename=yasli-destek-verilerim.json"
    return yanit


@api.delete("/ben")
@giris_gerek()
def hesap_sil():
    parola_dogrula(govde().get("parola"))
    if g.ben["rol"] == "yonetici":
        abort(403, "Yönetici hesabı uygulamadan silinemez.")
    al().execute("DELETE FROM Kullanici WHERE kullanici_id=?", (g.ben["kullanici_id"],))
    yanit = jsonify(tamam=True)
    yanit.delete_cookie(CEREZ)
    return yanit


# --- Yakınlar -------------------------------------------------------------
def yakinim(yakin_id):
    y = al().execute("SELECT * FROM Yakin WHERE yakin_id=? AND kullanici_id=?",
                     (yakin_id, g.ben["kullanici_id"])).fetchone()
    return y or abort(404, "Yakın bulunamadı.")


def davet_uret(yakin_id):
    kod = "".join(secrets.choice(DAVET_HARF) for _ in range(10))
    al().execute("UPDATE Yakin SET davet_hash=?, davet_bitis=? WHERE yakin_id=?",
                 (ozet(kod), simdi() + DAVET_SURESI, yakin_id))
    return kod


@api.get("/yakinlar")
@giris_gerek("kullanici")
def yakin_liste():
    return jsonify([dict(r) for r in al().execute(
        "SELECT yakin_id, ad, telefon, eposta, iliski_turu, bildirim_izni, gecmis_izni, hesap_id IS NOT NULL AS bagli,"
        " COALESCE(davet_bitis>?, 0) AS davet_acik FROM Yakin WHERE kullanici_id=? ORDER BY yakin_id",
        (simdi(), g.ben["kullanici_id"]))])


@api.post("/yakinlar")
@giris_gerek("kullanici")
def yakin_ekle():
    v, kid = govde(), g.ben["kullanici_id"]
    alan = (kid, metin(v, "ad", "Ad", 60), telefon(v), eposta(v, False),
            metin(v, "iliski_turu", "Yakınlık", 30, False), mantik(v.get("gecmis_izni", False), "Geçmiş izni"))
    if al().execute("SELECT COUNT(*) FROM Yakin WHERE kullanici_id=?", (kid,)).fetchone()[0] >= 10:
        abort(400, "En fazla 10 yakın ekleyebilirsiniz.")
    yid = al().execute("INSERT INTO Yakin (kullanici_id, ad, telefon, eposta, iliski_turu, gecmis_izni)"
                       " VALUES (?,?,?,?,?,?)", alan).lastrowid
    return jsonify(yakin_id=yid, davet_kodu=davet_uret(yid)), 201


@api.patch("/yakinlar/<int:yid>")
@giris_gerek("kullanici")
def yakin_guncelle(yid):
    yakinim(yid)
    v, a = govde(), {}
    if "ad" in v: a["ad"] = metin(v, "ad", "Ad", 60)
    if "telefon" in v: a["telefon"] = telefon(v)
    if "eposta" in v: a["eposta"] = eposta(v, False)
    if "iliski_turu" in v: a["iliski_turu"] = metin(v, "iliski_turu", "Yakınlık", 30, False)
    if "bildirim_izni" in v: a["bildirim_izni"] = mantik(v["bildirim_izni"], "Bildirim izni")
    if "gecmis_izni" in v: a["gecmis_izni"] = mantik(v["gecmis_izni"], "Geçmiş izni")
    guncelle("Yakin", "yakin_id=?", (yid,), a)
    return jsonify(tamam=True)


@api.delete("/yakinlar/<int:yid>")
@giris_gerek("kullanici")
def yakin_sil(yid):
    yakinim(yid)
    al().execute("DELETE FROM Yakin WHERE yakin_id=?", (yid,))
    return jsonify(tamam=True)


@api.post("/yakinlar/<int:yid>/davet")
@giris_gerek("kullanici")
def davet_yenile(yid):
    if yakinim(yid)["hesap_id"]:
        abort(409, "Bu yakın zaten bağlı.")
    return jsonify(davet_kodu=davet_uret(yid))


@api.post("/davet/kabul")
@giris_gerek("yakin")
def davet_kabul():
    kod = re.sub(r"[\s-]", "", metin(govde(), "kod", "Davet kodu", 30)).upper()
    anahtar = f"davet:{g.ben['kullanici_id']}"
    sinirla(anahtar, 10)
    try:
        # Tek kullanımlık: koşullu UPDATE aynı kodun iki kez kabulünü engeller.
        tamam = al().execute(
            "UPDATE Yakin SET hesap_id=?, telefon=?, davet_hash=NULL, davet_bitis=NULL"
            " WHERE davet_hash=? AND davet_bitis>? AND hesap_id IS NULL",
            (g.ben["kullanici_id"], g.ben["telefon"], ozet(kod), simdi())).rowcount
    except sqlite3.IntegrityError:
        abort(409, "Bu kişiye zaten bağlısınız.")
    if not tamam:
        deneme_yaz(anahtar)
        abort(404, "Davet kodu geçersiz ya da süresi dolmuş. Yakınınızdan yeni kod isteyin.")
    return jsonify(tamam=True)


# --- Cihazlar -------------------------------------------------------------
@api.get("/cihazlar")
@giris_gerek("kullanici")
def cihaz_liste():
    return jsonify([dict(r) for r in al().execute(
        "SELECT cihaz_id, seri_no, cihaz_turu, pil_durumu, sensor_tamam, izliyor, son_baglanti FROM Cihaz"
        " WHERE kullanici_id=? AND aktif=1 ORDER BY cihaz_id", (g.ben["kullanici_id"],))])


@api.post("/cihazlar")
@giris_gerek("kullanici")
def cihaz_ekle():
    v, kid = govde(), g.ben["kullanici_id"]
    tur = v.get("cihaz_turu")
    if tur not in ("telefon", "esp32"):
        abort(400, "Cihaz türü geçersiz.")
    seri = metin(v, "seri_no", "Cihaz adı", 50)
    var = al().execute("SELECT * FROM Cihaz WHERE kullanici_id=? AND seri_no=?", (kid, seri)).fetchone()
    if var and (var["cihaz_turu"] != tur or (tur == "esp32" and var["aktif"])):
        abort(409, "Bu adda bir cihaz var. Başka bir ad verin.")
    if not var and al().execute("SELECT COUNT(*) FROM Cihaz WHERE kullanici_id=?", (kid,)).fetchone()[0] >= 20:
        abort(400, "Cihaz sınırına ulaşıldı.")
    anahtar = secrets.token_urlsafe(32) if tur == "esp32" else None
    h = ozet(anahtar) if anahtar else None
    if var:
        cid = var["cihaz_id"]
        al().execute("UPDATE Cihaz SET aktif=1, anahtar_hash=? WHERE cihaz_id=?", (h, cid))
    else:
        cid = al().execute("INSERT INTO Cihaz (kullanici_id, seri_no, cihaz_turu, anahtar_hash) VALUES (?,?,?,?)",
                           (kid, seri, tur, h)).lastrowid
    return jsonify(cihaz_id=cid, anahtar=anahtar), 201


@api.delete("/cihazlar/<int:cid>")
@giris_gerek("kullanici")
def cihaz_iptal(cid):
    """Kayıp cihazın erişimini keser. Olay geçmişi korunur."""
    if not al().execute("UPDATE Cihaz SET aktif=0, izliyor=0, anahtar_hash=NULL WHERE cihaz_id=? AND kullanici_id=?",
                        (cid, g.ben["kullanici_id"])).rowcount:
        abort(404, "Cihaz bulunamadı.")
    return jsonify(tamam=True)


@api.post("/cihaz/durum")
@cihaz_veya_kullanici
def cihaz_durum():
    v = govde()
    if g.cihaz is None:
        abort(404, "Cihaz kayıtlı değil.")
    pil = v.get("pil")
    if pil is not None:
        pil = int(sayi(pil, 0, 100, "Pil"))
    al().execute("UPDATE Cihaz SET pil_durumu=?, sensor_tamam=?, izliyor=?, son_baglanti=? WHERE cihaz_id=?",
                 (pil, mantik(v.get("sensor_tamam", False), "Sensör"), mantik(v.get("izliyor", False), "Durum"),
                  iso(), g.cihaz["cihaz_id"]))
    ayar = ayarlar(al())
    seviye = al().execute("SELECT hassasiyet FROM Kullanici WHERE kullanici_id=?", (g.kullanici_id,)).fetchone()[0]
    seviyeler = {s: seviye_esikleri(ayar, s) for s in HASSASIYET}
    return jsonify(esikler=ayar | seviyeler[seviye], seviyeler=seviyeler)


# --- Olaylar --------------------------------------------------------------
def olay_json(o):
    d = {k: o[k] for k in ("olay_id", "olay_turu", "olay_zamani", "enlem", "boylam", "durum", "iptal_nedeni")}
    d["kalan_sn"] = max(0, o["son_tarih"] - simdi()) if o["durum"] == "geri_sayim" else 0
    d["bildirimler"] = [dict(r) for r in al().execute(
        "SELECT y.ad, y.telefon, b.kanal, b.gonderim_durumu, b.hata_mesaji, b.goruldu_zamani FROM Bildirim b"
        " JOIN Yakin y USING (yakin_id) WHERE olay_id=? ORDER BY bildirim_id", (o["olay_id"],))]
    return d


def olayim(olay_id):
    o = al().execute("SELECT * FROM Olay WHERE olay_id=? AND kullanici_id=?", (olay_id, g.kullanici_id)).fetchone()
    return o or abort(404, "Olay bulunamadı.")


@api.post("/olaylar")
@cihaz_veya_kullanici
def olay_ekle():
    v = govde()
    if v.get("tur") not in olaylar.TURLER:
        abort(400, "Olay türü geçersiz.")
    ornekler = v.get("ornekler", [])
    if not isinstance(ornekler, list) or len(ornekler) > 200 or not all(
            isinstance(o, list) and len(o) == 3 for o in ornekler):
        abort(400, "Sensör örnekleri geçersiz.")
    ornekler = [[sayi(x, -32, 32, "İvme") for x in o] for o in ornekler]
    oid = olaylar.olustur(
        al(), g.kullanici_id, v["tur"], g.cihaz["cihaz_id"] if g.cihaz else None,
        metin(v, "istemci_id", "İstemci kimliği", 64, False) or None,
        int(sayi(v.get("gecen_sn", 0), 0, 86400, "Geçen süre")), konum(v), ornekler,
        (metin(v, "neden", "Neden", 120, False) or "Cihazda iptal edildi") if v.get("iptal") is True else None)
    return jsonify(olay_json(olayim(oid))), 201


@api.get("/olaylar")
@giris_gerek("kullanici")
def olay_gecmisi():
    return jsonify([olay_json(o) for o in al().execute(
        "SELECT * FROM Olay WHERE kullanici_id=? ORDER BY olay_id DESC LIMIT 50", (g.ben["kullanici_id"],))])


@api.get("/olaylar/aktif")
@cihaz_veya_kullanici
def olay_aktif():
    o = al().execute(
        "SELECT * FROM Olay WHERE kullanici_id=? AND (durum='geri_sayim' OR"
        " (durum IN ('bildirim_gonderildi','bildirim_hatasi') AND olay_zamani>?)) ORDER BY olay_id DESC LIMIT 1",
        (g.kullanici_id, iso(simdi() - 86400))).fetchone()
    return jsonify(olay_json(o) if o else None)


@api.get("/olaylar/<int:oid>")
@cihaz_veya_kullanici
def olay_getir(oid):
    return jsonify(olay_json(olayim(oid)))


@api.post("/olaylar/<int:oid>/iptal")
@cihaz_veya_kullanici
def olay_iptal(oid):
    olayim(oid)
    olaylar.iptal(al(), oid, metin(govde(), "neden", "Neden", 120, False) or "Kullanıcı iyi olduğunu bildirdi")
    return jsonify(olay_json(olayim(oid)))


@api.post("/olaylar/<int:oid>/gonder")
@cihaz_veya_kullanici
def olay_gonder(oid):
    olayim(oid)
    olaylar.konum_yaz(al(), oid, konum(govde()))
    olaylar.bildir(al(), oid)
    return jsonify(olay_json(olayim(oid)))


@api.post("/test-bildirimi")
@giris_gerek("kullanici", "yonetici")
def test_bildirimi():
    v, hedef = govde(), g.ben["kullanici_id"]
    if g.ben["rol"] == "yonetici":
        hedef = sayi(v.get("kullanici_id"), 1, 2**53, "Kullanıcı")
    anahtar = f"test:{g.ben['kullanici_id']}"
    sinirla(anahtar, 10)
    deneme_yaz(anahtar)
    return jsonify(ulasan=olaylar.test_bildir(al(), hedef))


# --- Yakın ekranı ---------------------------------------------------------
@api.get("/izlenenler")
@giris_gerek("yakin")
def izlenenler():
    """Yakının bağlı olduğu kişiler, cihaz durumları ve son bildirimler."""
    db, kid, sonuc = al(), g.ben["kullanici_id"], []
    for y in db.execute("SELECT y.*, k.ad AS k_ad, k.soyad AS k_soyad, k.telefon AS k_tel FROM Yakin y"
                        " JOIN Kullanici k ON k.kullanici_id=y.kullanici_id AND k.aktif=1 WHERE hesap_id=?",
                        (kid,)).fetchall():
        bildirimler = db.execute(
            "SELECT b.*, o.olay_turu, o.olay_zamani, o.enlem, o.boylam, o.durum FROM Bildirim b"
            " LEFT JOIN Olay o USING (olay_id) WHERE yakin_id=? AND kanal='uygulama' AND gonderim_zamani>?"
            " ORDER BY bildirim_id DESC LIMIT 10", (y["yakin_id"], iso(simdi() - 7 * 86400))).fetchall()
        db.execute("UPDATE Bildirim SET gonderim_durumu='iletildi' WHERE yakin_id=? AND kanal='uygulama'"
                   " AND gonderim_durumu='bekliyor'", (y["yakin_id"],))
        cihaz = db.execute("SELECT cihaz_turu, pil_durumu, sensor_tamam, izliyor, son_baglanti FROM Cihaz"
                           " WHERE kullanici_id=? AND aktif=1 AND son_baglanti IS NOT NULL"
                           " ORDER BY son_baglanti DESC LIMIT 1", (y["kullanici_id"],)).fetchone()
        sonuc.append({
            "yakin_id": y["yakin_id"], "ad": y["k_ad"], "soyad": y["k_soyad"], "telefon": y["k_tel"],
            "bildirim_izni": y["bildirim_izni"], "gecmis_izni": y["gecmis_izni"],
            "cihaz": dict(cihaz) if cihaz else None,
            "bildirimler": [{k: b[k] for k in ("bildirim_id", "test", "olay_turu", "olay_zamani", "gonderim_zamani",
                                               "enlem", "boylam", "durum", "goruldu_zamani")} for b in bildirimler]})
    return jsonify(kisiler=sonuc, simdi=iso())


@api.post("/bildirimler/<int:bid>/goruldu")
@giris_gerek("yakin")
def goruldu(bid):
    b = al().execute("SELECT b.* FROM Bildirim b JOIN Yakin y USING (yakin_id) WHERE bildirim_id=? AND hesap_id=?",
                     (bid, g.ben["kullanici_id"])).fetchone() or abort(404, "Bildirim bulunamadı.")
    al().execute("UPDATE Bildirim SET gonderim_durumu='goruldu', goruldu_zamani=?"
                 " WHERE bildirim_id=? AND goruldu_zamani IS NULL", (iso(), b["bildirim_id"]))
    return jsonify(tamam=True)


@api.get("/izlenenler/<int:yid>/olaylar")
@giris_gerek("yakin")
def izlenen_gecmisi(yid):
    y = al().execute("SELECT * FROM Yakin WHERE yakin_id=? AND hesap_id=?",
                     (yid, g.ben["kullanici_id"])).fetchone() or abort(404, "Kişi bulunamadı.")
    if not y["gecmis_izni"]:
        abort(403, "Geçmişi görmeniz için izin verilmemiş.")
    return jsonify([dict(r) for r in al().execute(
        "SELECT olay_id, olay_turu, olay_zamani, durum, iptal_nedeni FROM Olay WHERE kullanici_id=?"
        " ORDER BY olay_id DESC LIMIT 50", (y["kullanici_id"],))])


@api.patch("/izlenenler/<int:yid>")
@giris_gerek("yakin")
def bildirim_tercihi(yid):
    izin = mantik(govde().get("bildirim_izni"), "Bildirim tercihi")
    if not al().execute("UPDATE Yakin SET bildirim_izni=? WHERE yakin_id=? AND hesap_id=?",
                        (izin, yid, g.ben["kullanici_id"])).rowcount:
        abort(404, "Kişi bulunamadı.")
    return jsonify(tamam=True)


# --- Anlık bildirim aboneliği ---------------------------------------------
@api.get("/push/anahtar")
@giris_gerek()
def push_anahtar():
    return jsonify(anahtar=push.acik_anahtar())


@api.post("/push/abone")
@giris_gerek("yakin")
def push_abone():
    v = govde()
    uc, k = v.get("endpoint"), v.get("keys")
    if not isinstance(uc, str) or len(uc) > 1000 or not push.gecerli_adres(uc):
        abort(400, "Bu tarayıcının bildirim servisi desteklenmiyor.")
    if not isinstance(k, dict) or not all(isinstance(k.get(a), str) and len(k[a]) < 200 for a in ("p256dh", "auth")):
        abort(400, "Abonelik bilgisi eksik.")
    al().execute("INSERT INTO Abonelik VALUES (?,?,?,?) ON CONFLICT(uc_nokta) DO UPDATE SET"
                 " kullanici_id=excluded.kullanici_id, p256dh=excluded.p256dh, auth=excluded.auth",
                 (uc, g.ben["kullanici_id"], k["p256dh"], k["auth"]))
    return jsonify(tamam=True), 201


# --- Yönetici -------------------------------------------------------------
@api.get("/yonetim/kullanicilar")
@giris_gerek("yonetici")
def y_kullanicilar():
    return jsonify([dict(r) for r in al().execute(
        "SELECT kullanici_id, ad, soyad, eposta, rol, aktif, olusturma_tarihi FROM Kullanici ORDER BY kullanici_id")])


@api.patch("/yonetim/kullanicilar/<int:kid>")
@giris_gerek("yonetici")
def y_kullanici_guncelle(kid):
    if kid == g.ben["kullanici_id"]:
        abort(400, "Kendi hesabınızı buradan değiştiremezsiniz.")
    v, a = govde(), {}
    if "aktif" in v: a["aktif"] = mantik(v["aktif"], "Durum")
    if "rol" in v:
        if v["rol"] not in ("kullanici", "yakin", "yonetici"):
            abort(400, "Rol geçersiz.")
        a["rol"] = v["rol"]
    with islem(al()):
        guncelle("Kullanici", "kullanici_id=?", (kid,), a)
        al().execute("DELETE FROM Oturum WHERE kullanici_id=?", (kid,))
    return jsonify(tamam=True)


@api.get("/yonetim/olaylar")
@giris_gerek("yonetici")
def y_olaylar():
    # Asgari veri: yönetici konumu görmez.
    return jsonify([dict(r) for r in al().execute(
        "SELECT o.olay_id, k.ad, k.soyad, o.olay_turu, o.olay_zamani, o.durum, o.iptal_nedeni,"
        " (SELECT COUNT(*) FROM Bildirim b WHERE b.olay_id=o.olay_id AND gonderim_durumu='hata') AS hatali"
        " FROM Olay o JOIN Kullanici k USING (kullanici_id) ORDER BY olay_id DESC LIMIT 100")])


@api.route("/yonetim/ayarlar", methods=["GET", "PATCH"])
@giris_gerek("yonetici")
def y_ayarlar():
    if request.method == "PATCH":
        v = govde()
        for ad in v:
            if ad not in AYARLAR:
                abort(400, "Bilinmeyen ayar.")
            sayi(v[ad], *AYARLAR[ad][1:], "Değer")
        al().executemany("INSERT INTO Ayar VALUES (?,?) ON CONFLICT(ad) DO UPDATE SET deger=excluded.deger", v.items())
    deger = ayarlar(al())
    return jsonify({ad: {"deger": deger[ad], "en_az": s[1], "en_cok": s[2]} for ad, s in AYARLAR.items()})


@api.get("/yonetim/hatalar")
@giris_gerek("yonetici")
def y_hatalar():
    return jsonify([dict(r) for r in al().execute("SELECT * FROM HataKaydi ORDER BY hata_id DESC LIMIT 50")])
