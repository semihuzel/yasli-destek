"""Raporun ana senaryoları (5.2, 5.3, 5.4) ve işlevsel gereksinimler."""
import json

import pytest

from yaslidestek import db

PUSH = {"endpoint": "https://fcm.googleapis.com/fcm/send/abc", "keys": {"p256dh": "x", "auth": "y"}}


def bildirimler(yakin):
    return yakin("GET", "/izlenenler")[1]["kisiler"][0]["bildirimler"]


def test_sure_icinde_iptal(cift, giden):
    yasli, yakin = cift
    yakin("POST", "/push/abone", **PUSH)
    kod, o = yasli("POST", "/olaylar", tur="olasi_dusme")
    assert kod == 201 and o["durum"] == "geri_sayim" and 18 <= o["kalan_sn"] <= 20  # FR-04
    _, o = yasli("POST", f"/olaylar/{o['olay_id']}/iptal")
    assert o["durum"] == "iptal_edildi"
    assert bildirimler(yakin) == [] and giden == []


def test_yanit_yoksa_yakina_gider(cift, giden, saat):
    yasli, yakin = cift
    yakin("POST", "/push/abone", **PUSH)
    _, o = yasli("POST", "/olaylar", tur="olasi_dusme")
    saat(22)
    assert bildirimler(yakin) == []  # cihazın kendi isteği için ek süre
    saat(5)
    b = bildirimler(yakin)[0]  # cihaz sussa da sunucu gönderir (FR-05)
    assert b["olay_turu"] == "olasi_dusme" and not b["test"]
    assert [u for u, _ in giden] == [PUSH["endpoint"]]
    assert json.loads(giden[0][1])["baslik"] == "Olası düşme algılandı"
    assert yakin("POST", f"/bildirimler/{b['bildirim_id']}/goruldu")[0] == 200
    _, o = yasli("GET", f"/olaylar/{o['olay_id']}")
    assert o["durum"] == "bildirim_gonderildi"
    assert any(x["goruldu_zamani"] for x in o["bildirimler"])


def test_gonder_iki_kez_tek_bildirim(cift):
    yasli, yakin = cift
    _, o = yasli("POST", "/olaylar", tur="acil_yardim")
    assert o["kalan_sn"] <= 5
    for _ in range(3):
        yasli("POST", f"/olaylar/{o['olay_id']}/gonder")
    assert len(bildirimler(yakin)) == 1


def test_gonderildikten_sonra_iyiyim(cift, giden):
    yasli, yakin = cift
    yakin("POST", "/push/abone", **PUSH)
    ilk = yasli("POST", "/olaylar", tur="olasi_dusme")[1]["olay_id"]
    yasli("POST", f"/olaylar/{ilk}/gonder")
    ikinci = yasli("POST", "/olaylar", tur="acil_yardim")[1]["olay_id"]
    assert ikinci != ilk
    yasli("POST", f"/olaylar/{ikinci}/gonder")
    yasli("POST", f"/olaylar/{ikinci}/iptal")
    assert yasli("GET", "/olaylar/aktif")[1] is None  # eski uyarı da kapanır
    assert "iyi olduğunu" in json.loads(giden[-1][1])["baslik"]


def test_cevrimdisi_iptal_bildirim_dogurmaz(cift, giden):
    """İnternet yokken iptal edilen olay sonradan yalnızca kayda geçer."""
    yasli, yakin = cift
    _, o = yasli("POST", "/olaylar", tur="olasi_dusme", gecen_sn=3600, iptal=True, istemci_id="a1")
    assert o["durum"] == "iptal_edildi"
    assert bildirimler(yakin) == [] and giden == []


def test_cevrimdisi_olay_tekrar_gonderilince_cift_kayit_olmaz(cift):
    yasli, yakin = cift
    a = yasli("POST", "/olaylar", tur="olasi_dusme", gecen_sn=600, istemci_id="a1")[1]
    b = yasli("POST", "/olaylar", tur="olasi_dusme", gecen_sn=630, istemci_id="a1")[1]
    assert a["olay_id"] == b["olay_id"]
    assert len(bildirimler(yakin)) == 1


def test_iki_cihaz_ayni_dusme(cift):
    yasli, _ = cift
    a = yasli("POST", "/olaylar", tur="olasi_dusme", istemci_id="telefon")[1]
    b = yasli("POST", "/olaylar", tur="acil_yardim", istemci_id="bileklik")[1]
    assert a["olay_id"] == b["olay_id"] and b["olay_turu"] == "acil_yardim" and b["kalan_sn"] <= 5


def test_test_bildirimi_olay_olusturmaz(cift, giden):
    yasli, yakin = cift
    yakin("POST", "/push/abone", **PUSH)
    assert yasli("POST", "/test-bildirimi")[1] == {"ulasan": 1}
    assert bildirimler(yakin)[0]["test"] == 1
    assert json.loads(giden[0][1])["baslik"].startswith("TEST")
    assert yasli("GET", "/olaylar")[1] == []


def test_bagli_yakin_yoksa_hata(istemci):
    yasli = istemci("kullanici")
    yasli("POST", "/yakinlar", ad="Can", telefon="05551112233")
    _, o = yasli("POST", "/olaylar", tur="acil_yardim")
    _, o = yasli("POST", f"/olaylar/{o['olay_id']}/gonder")
    assert o["durum"] == "bildirim_hatasi"
    assert o["bildirimler"][0]["hata_mesaji"] == "Yakın daveti henüz kabul etmedi"


def test_push_hatasi_kaydedilir_ve_tekrar_denenir(app, cift, saat):
    yasli, yakin = cift
    yakin("POST", "/push/abone", **PUSH)
    deneme = []

    def bozuk(a, v):
        deneme.append(1)
        if len(deneme) < 3:
            raise ConnectionError("ağ yok")
    app.config["PUSH_GONDER"] = bozuk
    _, o = yasli("POST", "/olaylar", tur="acil_yardim")
    _, o = yasli("POST", f"/olaylar/{o['olay_id']}/gonder")
    durum = lambda: next(b for b in yasli("GET", f"/olaylar/{o['olay_id']}")[1]["bildirimler"] if b["kanal"] == "web_push")
    assert durum()["gonderim_durumu"] == "hata" and "ConnectionError" in durum()["hata_mesaji"]
    saat(31); durum()
    saat(61)
    assert durum()["gonderim_durumu"] == "gonderildi" and len(deneme) == 3
    saat(600); durum()
    assert len(deneme) == 3


def test_konum_yalnizca_izinle(cift):
    yasli, _ = cift
    gonder = lambda: yasli("POST", f"/olaylar/{yasli('POST', '/olaylar', tur='acil_yardim', enlem=41.0, boylam=29.0)[1]['olay_id']}/gonder", enlem=41.0, boylam=29.0)[1]
    assert gonder()["enlem"] is None
    yasli("PATCH", "/ben", konum_izni=True)
    assert gonder()["enlem"] == 41.0


def test_esp32_akisi(cift, saat):
    yasli, yakin = cift
    _, c = yasli("POST", "/cihazlar", cihaz_turu="esp32", seri_no="Bileklik")
    b = {"X-Cihaz-Anahtari": c["anahtar"]}
    kod, y = yasli("POST", "/cihaz/durum", b, pil=12, sensor_tamam=True, izliyor=True)
    assert kod == 200 and y["esikler"]["iptal_suresi_sn"] == 20
    assert yakin("GET", "/izlenenler")[1]["kisiler"][0]["cihaz"]["pil_durumu"] == 12  # FR-08
    _, o = yasli("POST", "/olaylar", b, tur="olasi_dusme", istemci_id="x-1", gecen_sn=1, ornekler=[[0, 1, 0]] * 100)
    assert yasli("GET", "/olaylar/aktif")[1]["olay_id"] == o["olay_id"]
    assert len(yasli("GET", "/ben/veri")[1]["sensor_verileri"]) == 100
    yasli("DELETE", f"/cihazlar/{c['cihaz_id']}")  # kayıp cihaz
    assert yasli("POST", "/cihaz/durum", b, pil=12)[0] == 401


def test_saklama_suresi(app, cift, saat):
    from yaslidestek.olaylar import temizle
    yasli, _ = cift
    yasli("POST", f"/olaylar/{yasli('POST', '/olaylar', tur='olasi_dusme')[1]['olay_id']}/iptal")
    saat(366 * 86400)
    with app.app_context():
        temizle(db.al())
        assert db.al().execute("SELECT COUNT(*) FROM Olay").fetchone()[0] == 0


@pytest.mark.parametrize("v", [{"tur": "yok"}, {"tur": "olasi_dusme", "gecen_sn": -1}, {"tur": "olasi_dusme", "gecen_sn": True},
                               {"tur": "olasi_dusme", "ornekler": [[1, 2]]}, {"tur": "olasi_dusme", "ornekler": [["a", 1, 1]]},
                               {"tur": "olasi_dusme", "enlem": 200, "boylam": 1}])
def test_gecersiz_olay(cift, v):
    assert cift[0]("POST", "/olaylar", **v)[0] == 400


def test_hassasiyet_esikleri_degistirir(cift):
    yasli, _ = cift
    cid = yasli("POST", "/cihazlar", cihaz_turu="telefon", seri_no="t1")[1]["cihaz_id"]
    carpma = {}
    for s in ("dusuk", "orta", "yuksek"):
        assert yasli("PATCH", "/ben", hassasiyet=s)[1]["hassasiyet"] == s
        _, y = yasli("POST", "/cihaz/durum", cihaz_id=cid)
        carpma[s] = y["esikler"]["carpma_g"]
        assert y["seviyeler"][s]["carpma_g"] == carpma[s] and y["esikler"]["iptal_suresi_sn"] == 20
    assert carpma["dusuk"] == 2.5 and carpma["dusuk"] > carpma["orta"] > carpma["yuksek"]
    assert yasli("PATCH", "/ben", hassasiyet="cok")[0] == 400


def test_eski_veritabani_yukseltilir(tmp_path):
    """Canlıdaki veritabanı veri kaybetmeden yeni sütunu alır."""
    from pathlib import Path
    from yaslidestek import create_app
    yol = str(tmp_path / "eski.db")
    sema = (Path(db.__file__).parent / "sema.sql").read_text(encoding="utf-8")
    eski = db.baglan(yol)
    eski.executescript(sema.replace("  hassasiyet VARCHAR(10) NOT NULL DEFAULT 'orta',\n", ""))
    eski.execute("INSERT INTO Kullanici (ad, soyad, eposta, parola_hash, rol, riza_zamani, olusturma_tarihi)"
                 " VALUES ('A','B','a@b.co','x','kullanici','z','z')")
    eski.close()
    for _ in range(2):
        app = create_app(VERITABANI=yol, VAPID_DOSYASI=str(tmp_path / "v.pem"), ARKA_PLAN=False)
    with app.app_context():
        assert tuple(db.al().execute("SELECT ad, hassasiyet FROM Kullanici").fetchone()) == ("A", "orta")
