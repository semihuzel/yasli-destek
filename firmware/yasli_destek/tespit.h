// Eşik tabanlı düşme şüphesi algılayıcısı.
// Aynı mantık algoritma/tespit.py ve yaslidestek/static/js/tespit.js içinde de var;
// tests/ altındaki testler üçünün aynı kararı verdiğini denetler.
#pragma once
#include <math.h>
#include <stdint.h>

struct Esikler {
  float serbest_dusme_g = 0.5f;
  float carpma_g = 2.5f;
  float durus_acisi = 45.0f;
  float hareketsizlik_std_g = 0.15f;
};

class Tespit {
 public:
  Esikler esik;

  // İvme g cinsinden, zaman milisaniye. Düşme şüphesi oluştuğunda bir kez true döner.
  bool ekle(uint32_t t, float x, float y, float z) {
    const float g = sqrtf(x * x + y * y + z * z);
    if (!basladi_) {
      basladi_ = true;
      rx_ = x; ry_ = y; rz_ = z;
      onceki_ = t;
    }
    const uint32_t dt = t - onceki_;
    onceki_ = t;

    if (!bekliyor_) {
      if (g < esik.serbest_dusme_g) {
        dusuyor_ = true;
        dusme_t_ = t;
      } else if (g > 0.8f && g < 1.2f) {  // sakin an: referans duruşu güncelle
        const float k = dt >= 1000 ? 1.0f : dt / 1000.0f;
        rx_ += (x - rx_) * k; ry_ += (y - ry_) * k; rz_ += (z - rz_) * k;
      }
      if (dusuyor_ && t - dusme_t_ > 1000) dusuyor_ = false;
      if (dusuyor_ && g >= esik.carpma_g) {
        bekliyor_ = true;
        dusuyor_ = false;
        carpma_t_ = t;
        n_ = 0;
        sx_ = sy_ = sz_ = sg_ = sgg_ = 0;
      }
      return false;
    }

    const uint32_t gecen = t - carpma_t_;
    if (gecen < 1000) return false;  // sekme ve yerleşme
    if (gecen < 3000) {
      n_++;
      sx_ += x; sy_ += y; sz_ += z; sg_ += g; sgg_ += g * g;
      return false;
    }
    bekliyor_ = false;
    if (n_ < 10) return false;
    const float ort = sg_ / n_;
    const float var = sgg_ / n_ - ort * ort;
    const float mx = sx_ / n_, my = sy_ / n_, mz = sz_ / n_;
    const float carpim = sqrtf(mx * mx + my * my + mz * mz) * sqrtf(rx_ * rx_ + ry_ * ry_ + rz_ * rz_);
    if (carpim <= 0) return false;
    float c = (mx * rx_ + my * ry_ + mz * rz_) / carpim;
    c = c > 1 ? 1 : (c < -1 ? -1 : c);
    const float aci = acosf(c) * 57.29578f;
    return sqrtf(var > 0 ? var : 0) < esik.hareketsizlik_std_g && aci >= esik.durus_acisi;
  }

 private:
  bool basladi_ = false, dusuyor_ = false, bekliyor_ = false;
  uint32_t onceki_ = 0, dusme_t_ = 0, carpma_t_ = 0;
  int n_ = 0;
  float rx_ = 0, ry_ = 0, rz_ = 0;
  double sx_ = 0, sy_ = 0, sz_ = 0, sg_ = 0, sgg_ = 0;
};
