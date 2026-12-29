"""Eşik tabanlı düşme şüphesi algılayıcısı (referans sürüm).

firmware/yasli_destek/tespit.h ile aynı mantık. Sıra: serbest düşme -> 1 sn içinde
çarpma -> yerleşme -> 2 sn hareketsizlik ve duruş değişimi.
"""
import math

VARSAYILAN = {"serbest_dusme_g": 0.5, "carpma_g": 2.5, "durus_acisi": 45.0, "hareketsizlik_std_g": 0.15}


class Tespit:
    def __init__(self, **esik):
        self.esik = {**VARSAYILAN, **esik}
        self.ref = None
        self.onceki = None
        self.dusme_t = None
        self.carpma_t = None

    def ekle(self, t, x, y, z):
        """İvme g cinsinden, zaman ms. Düşme şüphesi oluştuğunda bir kez True döner."""
        e, g = self.esik, math.sqrt(x * x + y * y + z * z)
        if self.ref is None:
            self.ref, self.onceki = [x, y, z], t
        dt, self.onceki = t - self.onceki, t

        if self.carpma_t is None:
            if g < e["serbest_dusme_g"]:
                self.dusme_t = t
            elif 0.8 < g < 1.2:
                k = min(1, dt / 1000)
                self.ref = [r + (v - r) * k for r, v in zip(self.ref, (x, y, z))]
            if self.dusme_t is not None and t - self.dusme_t > 1000:
                self.dusme_t = None
            if self.dusme_t is not None and g >= e["carpma_g"]:
                self.carpma_t, self.dusme_t, self.pencere = t, None, []
            return False

        gecen = t - self.carpma_t
        if gecen < 1000:
            return False
        if gecen < 3000:
            self.pencere.append((x, y, z, g))
            return False
        self.carpma_t = None
        n = len(self.pencere)
        if n < 10:
            return False
        *ort, g_ort = (sum(s) / n for s in zip(*self.pencere))
        std = math.sqrt(sum((p[3] - g_ort) ** 2 for p in self.pencere) / n)
        return std < e["hareketsizlik_std_g"] and aci(ort, self.ref) >= e["durus_acisi"]


def aci(a, b):
    carpim = math.dist(a, (0, 0, 0)) * math.dist(b, (0, 0, 0))
    if carpim <= 0:
        return 0.0
    return math.degrees(math.acos(max(-1, min(1, sum(p * q for p, q in zip(a, b)) / carpim))))


def tara(iz, **esik):
    """Bir kayıtta düşme şüphesi var mı?"""
    t = Tespit(**esik)
    return any([t.ekle(*ornek) for ornek in iz])
