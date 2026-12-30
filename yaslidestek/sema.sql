-- Rapor bölüm 8.2'deki altı ana tablo + oturum, ayar ve kayıt için yardımcı tablolar.
CREATE TABLE IF NOT EXISTS Kullanici (
  kullanici_id INTEGER PRIMARY KEY,
  ad VARCHAR(60) NOT NULL,
  soyad VARCHAR(60) NOT NULL,
  telefon VARCHAR(20) NOT NULL DEFAULT '',
  eposta VARCHAR(120) NOT NULL UNIQUE COLLATE NOCASE,
  parola_hash VARCHAR(255) NOT NULL,
  rol VARCHAR(12) NOT NULL CHECK (rol IN ('kullanici','yakin','yonetici')),
  ses_seviyesi INTEGER NOT NULL DEFAULT 80,
  konum_izni BOOLEAN NOT NULL DEFAULT 0,
  hareketsizlik_dk INTEGER NOT NULL DEFAULT 0,
  hassasiyet VARCHAR(10) NOT NULL DEFAULT 'orta',
  riza_zamani DATETIME NOT NULL,
  olusturma_tarihi DATETIME NOT NULL,
  aktif BOOLEAN NOT NULL DEFAULT 1
);
CREATE TABLE IF NOT EXISTS Yakin (
  yakin_id INTEGER PRIMARY KEY,
  kullanici_id INTEGER NOT NULL REFERENCES Kullanici ON DELETE CASCADE,
  hesap_id INTEGER REFERENCES Kullanici ON DELETE SET NULL, -- davet kabul edilince dolar
  ad VARCHAR(60) NOT NULL,
  telefon VARCHAR(20) NOT NULL,
  eposta VARCHAR(120) NOT NULL DEFAULT '',
  iliski_turu VARCHAR(30) NOT NULL DEFAULT '',
  bildirim_izni BOOLEAN NOT NULL DEFAULT 1,
  gecmis_izni BOOLEAN NOT NULL DEFAULT 0,
  davet_hash VARCHAR(64),
  davet_bitis INTEGER,
  UNIQUE (kullanici_id, hesap_id)
);
CREATE TABLE IF NOT EXISTS Cihaz (
  cihaz_id INTEGER PRIMARY KEY,
  kullanici_id INTEGER NOT NULL REFERENCES Kullanici ON DELETE CASCADE,
  seri_no VARCHAR(50) NOT NULL,
  cihaz_turu VARCHAR(30) NOT NULL,
  anahtar_hash VARCHAR(64) UNIQUE,
  pil_durumu INTEGER,
  sensor_tamam BOOLEAN,
  izliyor BOOLEAN NOT NULL DEFAULT 0,
  son_baglanti DATETIME,
  aktif BOOLEAN NOT NULL DEFAULT 1,
  UNIQUE (kullanici_id, seri_no)
);
CREATE TABLE IF NOT EXISTS Olay (
  olay_id INTEGER PRIMARY KEY,
  kullanici_id INTEGER NOT NULL REFERENCES Kullanici ON DELETE CASCADE,
  cihaz_id INTEGER REFERENCES Cihaz ON DELETE SET NULL,
  istemci_id VARCHAR(64),            -- çevrimdışı tekrar gönderimde çift kaydı önler
  olay_turu VARCHAR(30) NOT NULL,
  olay_zamani DATETIME NOT NULL,
  enlem REAL, boylam REAL,
  durum VARCHAR(30) NOT NULL,
  iptal_nedeni VARCHAR(120),
  son_tarih INTEGER NOT NULL,        -- geri sayımın biteceği an (epoch)
  UNIQUE (kullanici_id, istemci_id)
);
CREATE INDEX IF NOT EXISTS ix_olay_durum ON Olay (durum, son_tarih);
CREATE INDEX IF NOT EXISTS ix_olay_kullanici ON Olay (kullanici_id, olay_id);
CREATE TABLE IF NOT EXISTS SensorVerisi (
  veri_id INTEGER PRIMARY KEY,
  cihaz_id INTEGER NOT NULL REFERENCES Cihaz ON DELETE CASCADE,
  olay_id INTEGER REFERENCES Olay ON DELETE CASCADE,
  ivme_x REAL NOT NULL, ivme_y REAL NOT NULL, ivme_z REAL NOT NULL,
  olcum_zamani DATETIME NOT NULL
);
CREATE INDEX IF NOT EXISTS ix_sensor_olay ON SensorVerisi (olay_id);
CREATE TABLE IF NOT EXISTS Bildirim (
  bildirim_id INTEGER PRIMARY KEY,
  olay_id INTEGER REFERENCES Olay ON DELETE CASCADE, -- test bildiriminde boştur
  yakin_id INTEGER NOT NULL REFERENCES Yakin ON DELETE CASCADE,
  test BOOLEAN NOT NULL DEFAULT 0,
  kanal VARCHAR(20) NOT NULL CHECK (kanal IN ('uygulama','web_push')),
  gonderim_zamani DATETIME NOT NULL,
  gonderim_durumu VARCHAR(30) NOT NULL, -- bekliyor | gonderildi | iletildi | goruldu | hata
  hata_mesaji VARCHAR(255),
  deneme INTEGER NOT NULL DEFAULT 0,
  sonraki_deneme INTEGER,
  goruldu_zamani DATETIME
);
CREATE INDEX IF NOT EXISTS ix_bildirim_olay ON Bildirim (olay_id);
CREATE INDEX IF NOT EXISTS ix_bildirim_yakin ON Bildirim (yakin_id, bildirim_id);
CREATE TABLE IF NOT EXISTS Oturum (
  token_hash VARCHAR(64) PRIMARY KEY,
  kullanici_id INTEGER NOT NULL REFERENCES Kullanici ON DELETE CASCADE,
  bitis INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS Abonelik (
  uc_nokta TEXT PRIMARY KEY,
  kullanici_id INTEGER NOT NULL REFERENCES Kullanici ON DELETE CASCADE,
  p256dh TEXT NOT NULL,
  auth TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS Deneme (anahtar TEXT NOT NULL, zaman INTEGER NOT NULL);
CREATE INDEX IF NOT EXISTS ix_deneme ON Deneme (anahtar, zaman);
CREATE TABLE IF NOT EXISTS Ayar (ad TEXT PRIMARY KEY, deger REAL NOT NULL);
CREATE TABLE IF NOT EXISTS HataKaydi (
  hata_id INTEGER PRIMARY KEY, zaman DATETIME NOT NULL, kaynak TEXT NOT NULL, mesaj TEXT NOT NULL
);
