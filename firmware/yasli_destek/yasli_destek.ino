// Yaşlı Destek cihazı: ESP32 + MPU6050 + buzzer + LED + düğme
//
// Çekirdek 1 (loop): sensör, düğme ve sesli alarm. Ağdan bağımsız çalışır.
// Çekirdek 0 (agGorevi): Wi-Fi ve sunucu. Ağ takılsa da alarm susmaz.
#include <ArduinoJson.h>
#include <HTTPClient.h>
#include <WiFi.h>
#include <WiFiClientSecure.h>
#include <Wire.h>

#include "gizli.h"
#include "sertifika.h"
#include "tespit.h"

constexpr int PIN_BUZZER = 25, PIN_LED = 26, PIN_DUGME = 27, PIN_PIL = 34;
constexpr uint8_t MPU = 0x68;
constexpr uint32_t ORNEK_MS = 20;        // 50 Hz
constexpr uint32_t DURUM_MS = 60000;     // sunucuya "buradayım" bilgisi
constexpr int IZ_BOYU = 100;             // olayla gönderilen son 10 sn (10 Hz)

enum Asama { BOS, SAYIM, DOLDU, IPTAL };
struct Olay {
  Asama asama = BOS;
  bool elle = false;
  uint32_t baslangic = 0;
  uint32_t no = 0;       // bu açılıştaki sıra
  long sunucuId = 0;
  bool gonderildi = false;
};

Tespit tespit;
Olay olay;                      // kilit ile korunur
SemaphoreHandle_t kilit;
uint32_t acilisKodu, olaySayaci = 0;
volatile bool sensorTamam = false;
volatile int pil = 100;
volatile uint32_t iptalSuresi = 20000, acilSuresi = 5000;
volatile int kritikPil = 15;
int16_t iz[IZ_BOYU][3];         // mili-g
int izSira = 0, izSayi = 0;

struct Kilitle {
  Kilitle() { xSemaphoreTake(kilit, portMAX_DELAY); }
  ~Kilitle() { xSemaphoreGive(kilit); }
};

// --- Sensör ---------------------------------------------------------------
bool mpuYaz(uint8_t kayit, uint8_t deger) {
  Wire.beginTransmission(MPU);
  Wire.write(kayit);
  Wire.write(deger);
  return Wire.endTransmission() == 0;
}

bool sensorBaslat() {
  return mpuYaz(0x6B, 0x00)      // uykudan çıkar
         && mpuYaz(0x1C, 0x10)   // ±8 g (varsayılan ±2 g çarpmayı kırpar)
         && mpuYaz(0x1A, 0x02);  // ~94 Hz alçak geçiren süzgeç
}

bool sensorOku(float &x, float &y, float &z) {
  Wire.beginTransmission(MPU);
  Wire.write(0x3B);
  if (Wire.endTransmission(false) != 0 || Wire.requestFrom((int)MPU, 6) != 6) return false;
  int16_t h[3];
  for (auto &v : h) {
    const int ust = Wire.read();
    v = (int16_t)((ust << 8) | Wire.read());
  }
  if (!h[0] && !h[1] && !h[2]) return false;  // yeniden başlamış sensör sıfır döndürür
  x = h[0] / 4096.0f; y = h[1] / 4096.0f; z = h[2] / 4096.0f;
  return true;
}

int pilOku() {  // 1:1 gerilim bölücü, tek hücre Li-ion: 3.3 V boş, 4.2 V dolu
  const float v = analogReadMilliVolts(PIN_PIL) * 2 / 1000.0f;
  return constrain((int)((v - 3.3f) / 0.9f * 100), 0, 100);
}

// --- Olay -----------------------------------------------------------------
void olayBaslat(bool elle) {
  Kilitle k;
  if (olay.asama == SAYIM) {
    if (elle && !olay.elle) { olay.elle = true; olay.baslangic = millis(); }
    return;
  }
  // Önceki olay sunucuya henüz ulaşmadıysa onu ezme; yakın zaten ondan haber alacak.
  if (olay.asama == DOLDU && !olay.gonderildi) return;
  olay = Olay();
  olay.asama = SAYIM;
  olay.elle = elle;
  olay.baslangic = millis();
  olay.no = ++olaySayaci;
}

void olayIptal() {
  Kilitle k;
  if (olay.asama == SAYIM || olay.asama == DOLDU) olay.asama = IPTAL;
}

void dugmeIsle(uint32_t t) {
  static bool basili = false, uzunIslendi = false;
  static uint32_t basma = 0, degisim = 0;
  const bool simdi = digitalRead(PIN_DUGME) == LOW;
  if (simdi != basili && t - degisim > 40) {
    degisim = t;
    basili = simdi;
    if (basili) {
      basma = t;
      uzunIslendi = false;
    } else if (!uzunIslendi) {
      olayIptal();                       // kısa basış: iyiyim
    }
  }
  if (basili && !uzunIslendi && t - basma > 2000) {
    uzunIslendi = true;
    olayBaslat(true);                    // 2 sn basılı tutma: acil yardım
  }
}

void sesIsle(uint32_t t, Asama asama) {
  bool ses = false, isik = false;
  if (asama == SAYIM) ses = isik = (t / 250) % 2;                 // hızlı alarm
  else if (asama == DOLDU) { ses = t % 3000 < 150; isik = true; }  // bildirim yolda/gitti
  else if (!sensorTamam) ses = isik = t % 30000 < 900 && (t / 150) % 2;
  else if (pil <= kritikPil) ses = isik = t % 60000 < 400;
  digitalWrite(PIN_BUZZER, ses);
  digitalWrite(PIN_LED, isik);
}

// --- Ağ -------------------------------------------------------------------
int istek(const char *yontem, const String &yol, const String &govde, JsonDocument &cevap) {
  WiFiClientSecure guvenli;
  guvenli.setCACert(KOK_SERTIFIKA);
  HTTPClient http;
  http.setConnectTimeout(5000);
  http.setTimeout(5000);
  if (!http.begin(guvenli, String(SUNUCU) + yol)) return -1;
  http.addHeader("Content-Type", "application/json");
  http.addHeader("X-Cihaz-Anahtari", CIHAZ_ANAHTARI);
  const int kod = http.sendRequest(yontem, govde);
  if (kod > 0) deserializeJson(cevap, http.getString());
  if (kod < 200 || kod >= 300) Serial.printf("%s %s -> %d\n", yontem, yol.c_str(), kod);
  http.end();
  return kod;
}

void olayAc(const Olay &o) {
  JsonDocument d, c;
  d["tur"] = o.elle ? "acil_yardim" : "olasi_dusme";
  d["istemci_id"] = String(acilisKodu, HEX) + "-" + o.no;
  d["gecen_sn"] = (millis() - o.baslangic) / 1000;
  if (o.asama == IPTAL) d["iptal"] = true;  // çevrimdışıyken iptal edildi: yalnızca kaydet
  JsonArray ornekler = d["ornekler"].to<JsonArray>();
  {
    Kilitle k;
    for (int i = 0; i < izSayi; i++) {
      const int16_t *s = iz[(izSira - izSayi + i + IZ_BOYU) % IZ_BOYU];
      JsonArray satir = ornekler.add<JsonArray>();
      for (int j = 0; j < 3; j++) satir.add(s[j] / 1000.0f);
    }
  }
  String govde;
  serializeJson(d, govde);
  if (istek("POST", "/api/olaylar", govde, c) != 201) return;
  Kilitle k;
  if (olay.no == o.no) olay.sunucuId = c["olay_id"];
}

void olayEsitle() {
  Olay o;
  { Kilitle k; o = olay; }
  if (o.asama == BOS) return;
  if (!o.sunucuId) return olayAc(o);

  const String yol = "/api/olaylar/" + String(o.sunucuId);
  JsonDocument c;
  if (o.asama == IPTAL) {
    if (istek("POST", yol + "/iptal", "{\"neden\":\"Cihaz düğmesi\"}", c) == 200) {
      Kilitle k;
      if (olay.no == o.no) olay = Olay();
    }
    return;
  }
  if (o.asama == DOLDU && !o.gonderildi) {
    if (istek("POST", yol + "/gonder", "{}", c) == 200) {
      Kilitle k;
      if (olay.no == o.no) olay.gonderildi = true;
    }
    return;
  }
  // Telefondan iptal edildiyse cihaz da sussun.
  if (istek("GET", yol, "", c) == 200) {
    const String durum = c["durum"] | "";
    if (durum == "iptal_edildi" || durum == "kullanici_iyi") {
      Kilitle k;
      if (olay.no == o.no) olay = Olay();
    }
  }
}

void durumGonder() {
  JsonDocument d, c;
  d["pil"] = (int)pil;
  d["sensor_tamam"] = (bool)sensorTamam;
  d["izliyor"] = (bool)sensorTamam;
  String govde;
  serializeJson(d, govde);
  if (istek("POST", "/api/cihaz/durum", govde, c) != 200) return;
  JsonObject a = c["esikler"];
  if (a.isNull()) return;
  Kilitle k;
  tespit.esik.serbest_dusme_g = a["serbest_dusme_g"] | tespit.esik.serbest_dusme_g;
  tespit.esik.carpma_g = a["carpma_g"] | tespit.esik.carpma_g;
  tespit.esik.durus_acisi = a["durus_acisi"] | tespit.esik.durus_acisi;
  tespit.esik.hareketsizlik_std_g = a["hareketsizlik_std_g"] | tespit.esik.hareketsizlik_std_g;
  iptalSuresi = (uint32_t)((a["iptal_suresi_sn"] | 20.0f) * 1000);
  acilSuresi = (uint32_t)((a["acil_suresi_sn"] | 5.0f) * 1000);
  kritikPil = (int)(a["kritik_pil"] | 15.0f);
}

void agGorevi(void *) {
  uint32_t sonDurum = 0;
  bool ilk = true, oncekiSensor = false;
  WiFi.mode(WIFI_STA);
  WiFi.setAutoReconnect(true);
  WiFi.begin(WIFI_AD, WIFI_PAROLA);
  configTime(0, 0, "pool.ntp.org", "time.google.com");  // TLS sertifika tarihi için
  for (;;) {
    if (WiFi.status() == WL_CONNECTED && time(nullptr) > 1700000000) {
      olayEsitle();
      if (ilk || millis() - sonDurum > DURUM_MS || oncekiSensor != sensorTamam) {
        ilk = false;
        oncekiSensor = sensorTamam;
        sonDurum = millis();
        durumGonder();
      }
    }
    vTaskDelay(pdMS_TO_TICKS(1000));
  }
}

// --- Ana döngü ------------------------------------------------------------
void setup() {
  Serial.begin(115200);
  pinMode(PIN_BUZZER, OUTPUT);
  pinMode(PIN_LED, OUTPUT);
  pinMode(PIN_DUGME, INPUT_PULLUP);
  kilit = xSemaphoreCreateMutex();
  acilisKodu = esp_random();
  Wire.begin(21, 22, 400000U);
  Wire.setTimeOut(50);
  sensorTamam = sensorBaslat();
  if (!sensorTamam) Serial.println("MPU6050 bulunamadi, baglantiyi kontrol edin");
  pil = pilOku();
  xTaskCreatePinnedToCore(agGorevi, "ag", 12288, nullptr, 1, nullptr, 0);
}

void loop() {
  static uint32_t sonOrnek = 0, sonPil = 0, sonDeneme = 0;
  static int hataSayisi = 0, atla = 0;
  const uint32_t t = millis();

  if (t - sonOrnek >= ORNEK_MS) {
    sonOrnek = t;
    float x, y, z;
    if (sensorTamam && sensorOku(x, y, z)) {
      hataSayisi = 0;
      bool dusme;
      {
        Kilitle k;
        dusme = tespit.ekle(t, x, y, z);
        if (++atla >= 5) {
          atla = 0;
          const float v[3] = {x, y, z};
          for (int j = 0; j < 3; j++) iz[izSira][j] = (int16_t)(v[j] * 1000);
          izSira = (izSira + 1) % IZ_BOYU;
          if (izSayi < IZ_BOYU) izSayi++;
        }
      }
      if (dusme) olayBaslat(false);
    } else if (sensorTamam && ++hataSayisi > 25) {  // yarım saniye okunamadı
      sensorTamam = false;
    } else if (!sensorTamam && t - sonDeneme > 5000) {
      sonDeneme = t;
      hataSayisi = 0;
      sensorTamam = sensorBaslat();
    }
  }
  if (t - sonPil > 30000) {
    sonPil = t;
    pil = pilOku();
  }

  dugmeIsle(t);
  Asama asama;
  {
    Kilitle k;
    if (olay.asama == SAYIM && millis() - olay.baslangic >= (olay.elle ? acilSuresi : iptalSuresi))
      olay.asama = DOLDU;
    asama = olay.asama;
  }
  sesIsle(t, asama);
  delay(1);
}
