"""Olay yaşam döngüsü: geri sayım -> iptal | bildirim, tekrar deneme ve veri saklama.

Durumlar: geri_sayim, iptal_edildi, bildirim_gonderildi, bildirim_hatasi, kullanici_iyi
"""
from . import push
from .db import ayarlar, islem, iso, simdi

TURLER = {"olasi_dusme": "Olası düşme algılandı", "acil_yardim": "Acil yardım istendi",
          "hareketsizlik": "Uzun süredir hareket yok"}
EK_SURE = 5  # cihazın kendi "gönder" isteği gelmezse sunucunun bekleyeceği ek süre
EN_COK_DENEME = 5


def olustur(db, kullanici_id, tur, cihaz_id=None, istemci_id=None, gecen_sn=0, konum=None, ornekler=(),
            iptal_nedeni=None):
    """Yeni olay açar. Aynı anda süren bir geri sayım varsa ona bağlanır.

    iptal_nedeni: olay çevrimdışıyken cihazda iptal edildiyse; yalnızca kayda geçer, bildirim doğurmaz.
    """
    ayar = ayarlar(db)
    sure = int(ayar["acil_suresi_sn" if tur == "acil_yardim" else "iptal_suresi_sn"])
    baslangic = simdi() - gecen_sn
    son = baslangic + sure
    with islem(db):
        if istemci_id:
            var = db.execute("SELECT olay_id FROM Olay WHERE kullanici_id=? AND istemci_id=?",
                             (kullanici_id, istemci_id)).fetchone()
            if var:
                return var["olay_id"]
        suren = db.execute("SELECT olay_id, son_tarih FROM Olay WHERE kullanici_id=? AND durum='geri_sayim'",
                           (kullanici_id,)).fetchone()
        if suren and not iptal_nedeni:
            if tur == "acil_yardim":  # elle istenen yardım, süren geri sayımı kısaltır
                db.execute("UPDATE Olay SET olay_turu=?, son_tarih=MIN(son_tarih, ?) WHERE olay_id=?",
                           (tur, son, suren["olay_id"]))
            return suren["olay_id"]
        olay_id = db.execute(
            "INSERT INTO Olay (kullanici_id, cihaz_id, istemci_id, olay_turu, olay_zamani, durum, iptal_nedeni, son_tarih)"
            " VALUES (?,?,?,?,?,?,?,?)",
            (kullanici_id, cihaz_id, istemci_id, tur, iso(baslangic),
             "iptal_edildi" if iptal_nedeni else "geri_sayim", iptal_nedeni, son)).lastrowid
        if cihaz_id:
            db.executemany(
                "INSERT INTO SensorVerisi (cihaz_id, olay_id, ivme_x, ivme_y, ivme_z, olcum_zamani) VALUES (?,?,?,?,?,?)",
                [(cihaz_id, olay_id, x, y, z, iso(baslangic)) for x, y, z in ornekler])
    konum_yaz(db, olay_id, konum)
    return olay_id


def konum_yaz(db, olay_id, konum):
    """Konum yalnızca kullanıcının izni açıksa kaydedilir."""
    if konum:
        db.execute("UPDATE Olay SET enlem=?, boylam=? WHERE olay_id=? AND"
                   " (SELECT konum_izni FROM Kullanici k WHERE k.kullanici_id=Olay.kullanici_id)=1", (*konum, olay_id))


def iptal(db, olay_id, neden):
    """Geri sayımda iptal eder; bildirim gittiyse yakınlara 'iyiyim' bilgisi yollar."""
    if db.execute("UPDATE Olay SET durum='iptal_edildi', iptal_nedeni=? WHERE olay_id=? AND durum='geri_sayim'",
                  (neden, olay_id)).rowcount:
        return
    if db.execute("UPDATE Olay SET durum='kullanici_iyi', iptal_nedeni=? WHERE olay_id=?"
                  " AND durum IN ('bildirim_gonderildi','bildirim_hatasi')", (neden, olay_id)).rowcount:
        olay = _olay(db, olay_id)
        # Kişi iyi olduğunu söyledi: daha eski açık uyarılar da kapanır.
        db.execute("UPDATE Olay SET durum='kullanici_iyi', iptal_nedeni=? WHERE kullanici_id=? AND olay_id<?"
                   " AND durum IN ('bildirim_gonderildi','bildirim_hatasi')", (neden, olay["kullanici_id"], olay_id))
        for y in _yakinlar(db, olay["kullanici_id"]):
            if y["hesap_id"]:
                push.gonder(db, y["hesap_id"], {"tur": "iyi", "olay_id": olay_id,
                            "baslik": f"{olay['ad']} iyi olduğunu bildirdi",
                            "metin": "Az önceki uyarıyı kendisi kapattı."})


def bildir(db, olay_id):
    """Olayı yakınlara iletir. Aynı olay için yalnızca bir kez çalışır."""
    with islem(db):
        if not db.execute("UPDATE Olay SET durum='bildirim_gonderildi' WHERE olay_id=? AND durum='geri_sayim'",
                          (olay_id,)).rowcount:
            return
        olay = _olay(db, olay_id)
        yakinlar = _yakinlar(db, olay["kullanici_id"])
        ulasilan = [y for y in yakinlar if y["hesap_id"]]
        if not ulasilan:
            db.execute("UPDATE Olay SET durum='bildirim_hatasi' WHERE olay_id=?", (olay_id,))
        idler = _kayitlar(db, yakinlar, olay_id, 0)
    for bid in idler:
        push_dene(db, bid)


def test_bildir(db, kullanici_id):
    """Test bildirimi: Olay kaydı oluşturmaz, her yerde 'test' olarak işaretlenir."""
    with islem(db):
        yakinlar = _yakinlar(db, kullanici_id)
        idler = _kayitlar(db, yakinlar, None, 1)
    for bid in idler:
        push_dene(db, bid)
    return sum(1 for y in yakinlar if y["hesap_id"])


def _olay(db, olay_id):
    return db.execute("SELECT o.*, k.ad, k.soyad FROM Olay o JOIN Kullanici k USING (kullanici_id) WHERE olay_id=?",
                      (olay_id,)).fetchone()


def _yakinlar(db, kullanici_id):
    return db.execute(
        "SELECT y.yakin_id, h.kullanici_id AS hesap_id FROM Yakin y"
        " LEFT JOIN Kullanici h ON h.kullanici_id=y.hesap_id AND h.aktif=1"
        " WHERE y.kullanici_id=? AND y.bildirim_izni=1", (kullanici_id,)).fetchall()


def _kayitlar(db, yakinlar, olay_id, test):
    push_idleri = []
    for y in yakinlar:
        bagli = y["hesap_id"] is not None
        db.execute("INSERT INTO Bildirim (olay_id, yakin_id, test, kanal, gonderim_zamani, gonderim_durumu, hata_mesaji)"
                   " VALUES (?,?,?,'uygulama',?,?,?)",
                   (olay_id, y["yakin_id"], test, iso(), "bekliyor" if bagli else "hata",
                    None if bagli else "Yakın daveti henüz kabul etmedi"))
        if bagli and db.execute("SELECT 1 FROM Abonelik WHERE kullanici_id=?", (y["hesap_id"],)).fetchone():
            push_idleri.append(db.execute(
                "INSERT INTO Bildirim (olay_id, yakin_id, test, kanal, gonderim_zamani, gonderim_durumu, sonraki_deneme)"
                " VALUES (?,?,?,'web_push',?,'bekliyor',?)",
                (olay_id, y["yakin_id"], test, iso(), simdi() + 30)).lastrowid)
    return push_idleri


def push_dene(db, bildirim_id):
    b = db.execute("SELECT b.*, y.hesap_id, y.kullanici_id FROM Bildirim b JOIN Yakin y USING (yakin_id)"
                   " WHERE bildirim_id=?", (bildirim_id,)).fetchone()
    if b is None or b["hesap_id"] is None:
        return
    kisi = db.execute("SELECT ad, soyad FROM Kullanici WHERE kullanici_id=?", (b["kullanici_id"],)).fetchone()
    tam_ad = f"{kisi['ad']} {kisi['soyad']}"
    if b["test"]:
        mesaj = {"tur": "test", "baslik": "TEST bildirimi", "metin": f"{tam_ad} deneme yaptı. Acil durum yok."}
    else:
        olay = _olay(db, b["olay_id"])
        mesaj = {"tur": "acil", "olay_id": b["olay_id"], "baslik": TURLER[olay["olay_turu"]],
                 "metin": f"{tam_ad} yanıt vermedi. Hemen arayın."
                 if olay["olay_turu"] != "acil_yardim" else f"{tam_ad} yardım istiyor. Hemen arayın."}
    tamam, hata = push.gonder(db, b["hesap_id"], mesaj)
    deneme = b["deneme"] + 1
    db.execute("UPDATE Bildirim SET gonderim_durumu=?, hata_mesaji=?, deneme=?, sonraki_deneme=? WHERE bildirim_id=?",
               ("gonderildi" if tamam else "hata", None if tamam else hata[:255], deneme,
                None if tamam or deneme >= EN_COK_DENEME else simdi() + 15 * 2 ** deneme, bildirim_id))


def supur(db):
    """Süresi dolan geri sayımları bildirir, başarısız anlık bildirimleri tekrar dener."""
    for r in db.execute("SELECT olay_id FROM Olay WHERE durum='geri_sayim' AND son_tarih+?<=?",
                        (EK_SURE, simdi())).fetchall():
        bildir(db, r["olay_id"])
    for r in db.execute("SELECT bildirim_id, sonraki_deneme FROM Bildirim WHERE kanal='web_push'"
                        " AND sonraki_deneme<=? LIMIT 20", (simdi(),)).fetchall():
        # Önce sahiplen: iki süreç aynı bildirimi aynı anda denemesin.
        if db.execute("UPDATE Bildirim SET sonraki_deneme=? WHERE bildirim_id=? AND sonraki_deneme=?",
                      (simdi() + 60, r["bildirim_id"], r["sonraki_deneme"])).rowcount:
            push_dene(db, r["bildirim_id"])


def temizle(db):
    """Saklama süresi dolan kayıtları siler (rapor 13.2)."""
    ayar = ayarlar(db)
    sinir = lambda gun: iso(simdi() - int(gun) * 86400)
    db.execute("DELETE FROM SensorVerisi WHERE olcum_zamani<?", (sinir(ayar["sensor_saklama_gun"]),))
    db.execute("DELETE FROM Olay WHERE olay_zamani<?", (sinir(ayar["olay_saklama_gun"]),))
    db.execute("DELETE FROM Bildirim WHERE test=1 AND gonderim_zamani<?", (sinir(30),))
    db.execute("DELETE FROM HataKaydi WHERE zaman<?", (sinir(90),))
    db.execute("DELETE FROM Oturum WHERE bitis<?", (simdi(),))
    db.execute("DELETE FROM Deneme WHERE zaman<?", (simdi() - 86400,))
