"""Kontrollü sentetik ivme kayıtları.

Gerçek kişilerden toplanmış veri DEĞİLDİR. Akışı güvenle denemek içindir; buradaki
başarı yüzdeleri gerçek hayattaki başarıyı göstermez.
"""
import numpy as np

HZ = 50
DUSMELER = ("one_dusme", "yana_dusme", "yavas_dusme")
GUNLUK = ("ayakta", "yurume", "oturma", "hizli_uzanma", "merdiven", "ziplama", "cihaz_dusurme")


def _yon(rng, egim):
    """Dikeyden 'egim' derece sapmış birim vektör."""
    a, b = np.radians(egim), rng.uniform(0, 2 * np.pi)
    return np.array([np.sin(a) * np.cos(b), np.cos(a), np.sin(a) * np.sin(b)])


def _sabit(yon, sn, gurultu, rng):
    n = int(sn * HZ)
    return yon * np.ones((n, 1)) + rng.normal(0, gurultu, (n, 3))


def _gecis(a, b, sn, rng, gurultu=0.06):
    k = np.linspace(0, 1, max(2, int(sn * HZ)))[:, None]
    return a * (1 - k) + b * k + rng.normal(0, gurultu, (len(k), 3))


def _salinim(yon, sn, genlik, hz, rng):
    t = np.arange(int(sn * HZ)) / HZ
    dalga = genlik * np.sin(2 * np.pi * hz * t + rng.uniform(0, 6)) + genlik / 3 * np.sin(4 * np.pi * hz * t)
    return yon * (1 + dalga)[:, None] + rng.normal(0, 0.08, (len(t), 3))


def _carpma(yon, tepe, rng):
    zarf = np.array([0.6, 1.0, 0.55, 0.3])[:, None]
    return yon * tepe * zarf + rng.normal(0, 0.15, (4, 3))


def uret(tur, rng):
    dik = _yon(rng, rng.uniform(0, 12))
    yatik = _yon(rng, rng.uniform(65, 100))
    bas = _salinim(dik, rng.uniform(2, 4), 0.2, 1.8, rng) if rng.random() < 0.5 else _sabit(dik, 3, 0.03, rng)
    sakin = lambda y: _sabit(y, 5, rng.uniform(0.01, 0.08), rng)
    if tur in ("one_dusme", "yana_dusme"):
        p = [bas, _gecis(dik, dik * 0.2, 0.15, rng), _sabit(dik * rng.uniform(0.1, 0.4), rng.uniform(0.15, 0.4), 0.05, rng),
             _carpma(yatik, rng.uniform(2.6, 6), rng), sakin(yatik)]
    elif tur == "yavas_dusme":  # tutunarak düşme: serbest düşme ve çarpma zayıf, zor örnek
        p = [bas, _gecis(dik, yatik * 0.6, 0.5, rng), _sabit(yatik * rng.uniform(0.35, 0.65), 0.15, 0.05, rng),
             _carpma(yatik, rng.uniform(1.8, 3.2), rng), sakin(yatik)]
    elif tur == "ayakta":
        p = [_sabit(dik, 9, 0.03, rng)]
    elif tur == "yurume":
        p = [_salinim(dik, 9, rng.uniform(0.2, 0.45), rng.uniform(1.5, 2.2), rng)]
    elif tur == "merdiven":
        p = [_salinim(dik, 9, rng.uniform(0.4, 0.8), rng.uniform(1.6, 2.4), rng)]
    elif tur == "oturma":
        otur = _yon(rng, rng.uniform(10, 40))
        p = [bas, _gecis(dik, otur * 0.7, 0.5, rng), _carpma(otur, rng.uniform(1.3, 2.4), rng), sakin(otur)]
    elif tur == "hizli_uzanma":
        p = [bas, _gecis(dik, yatik * rng.uniform(0.45, 0.8), 0.6, rng), _carpma(yatik, rng.uniform(1.3, 2.8), rng), sakin(yatik)]
    elif tur == "ziplama":
        p = [bas, *[x for _ in range(4) for x in (_sabit(dik * 0.1, 0.3, 0.05, rng), _carpma(dik, rng.uniform(2.5, 4.5), rng), _sabit(dik, 0.3, 0.1, rng))], sakin(dik)]
    elif tur == "cihaz_dusurme":  # ivmesi gerçek düşmeye benzer; yanlış alarmın bilinen kaynağı
        yer = _yon(rng, rng.uniform(0, 100))
        p = [_sabit(dik, 3, 0.03, rng), _sabit(dik * 0.05, 0.4, 0.03, rng), _carpma(yer, rng.uniform(5, 8), rng), _sabit(yer, 5, 0.005, rng)]
    else:
        raise ValueError(tur)
    v = np.clip(np.vstack(p), -8, 8)
    return [(i * 1000 // HZ, *map(float, o)) for i, o in enumerate(v)]


def kume(adet, tohum):
    rng = np.random.default_rng(tohum)
    return [(tur, tur in DUSMELER, uret(tur, rng)) for tur in DUSMELER + GUNLUK for _ in range(adet)]
