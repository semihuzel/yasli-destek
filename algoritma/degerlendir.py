"""Eşik yöntemini ve lojistik regresyonu ayrı eğitim/test kümelerinde karşılaştırır.

  python -m algoritma.degerlendir                     sentetik veriyle
  python -m algoritma.degerlendir kayitlar/           gerçek CSV kayıtlarıyla

CSV: t_ms,ivme_x,ivme_y,ivme_z (g). Dosya adı 'dusme_' ile başlıyorsa düşme sayılır.
Aynı kişinin kayıtları iki kümeye de düşmesin diye ad 'dusme_kisi01_03.csv' biçiminde olmalı.
"""
import csv
import sys
import zlib
from pathlib import Path

import numpy as np

from .sentetik import kume
from .tespit import aci, tara


def ozellikler(iz):
    """En büyük çarpma etrafından: tepe, düşüş dibi, ani değişim, sonrası oynaklık, duruş açısı."""
    d = np.array(iz)
    t, v = d[:, 0], d[:, 1:]
    g = np.linalg.norm(v, axis=1)
    k = int(g.argmax())
    once = (t < t[k]) & (t >= t[k] - 1000)
    uzak = (t < t[k] - 800) & (t >= t[k] - 2500)
    sonra = (t >= t[k] + 1000) & (t < t[k] + 3000)
    return [g[k], g[once].min() if once.any() else 1.0, np.abs(np.diff(g)).max(),
            g[sonra].std() if sonra.any() else 1.0,
            aci(v[uzak].mean(0), v[sonra].mean(0)) / 90 if uzak.any() and sonra.any() else 0.0]


def egit(x, y, adim=4000, hiz=0.3, l2=1e-3):
    ort, std = x.mean(0), x.std(0) + 1e-9
    z = np.c_[np.ones(len(x)), (x - ort) / std]
    w = np.zeros(z.shape[1])
    for _ in range(adim):
        p = 1 / (1 + np.exp(-z @ w))
        w -= hiz * (z.T @ (p - y) / len(y) + l2 * np.r_[0, w[1:]])
    return lambda yeni: 1 / (1 + np.exp(-np.c_[np.ones(len(yeni)), (yeni - ort) / std] @ w)) >= 0.5


def olcumler(gercek, tahmin):
    g, t = np.array(gercek, bool), np.array(tahmin, bool)
    oran = lambda a, b: a / b if b else float("nan")
    dp, yn, yp, dn = (g & t).sum(), (g & ~t).sum(), (~g & t).sum(), (~g & ~t).sum()
    return {"dogruluk": oran(dp + dn, len(g)), "duyarlilik": oran(dp, dp + yn),
            "ozgulluk": oran(dn, dn + yp), "yanlis_alarm": oran(yp, dn + yp)}


def csv_oku(klasor):
    egitim, test = [], []
    for yol in sorted(Path(klasor).glob("*.csv")):
        with open(yol, newline="", encoding="utf-8") as f:
            iz = [(float(r["t_ms"]), float(r["ivme_x"]), float(r["ivme_y"]), float(r["ivme_z"])) for r in csv.DictReader(f)]
        parca = yol.stem.split("_")
        kisi = parca[1] if len(parca) > 2 else yol.stem
        (test if zlib.crc32(kisi.encode()) % 10 < 3 else egitim).append((parca[0], parca[0] == "dusme", iz))
    if not egitim or not test:
        sys.exit("Eğitim ve test için yeterli kayıt yok (farklı kişilerden kayıt ekleyin).")
    return egitim, test


def main():
    if len(sys.argv) > 1:
        egitim, test = csv_oku(sys.argv[1])
        kaynak = "gerçek kayıtlar"
    else:
        egitim, test = kume(60, tohum=1), kume(60, tohum=2)
        kaynak = "SENTETİK veri (gerçek hayat başarısını göstermez)"
    gercek = [e for _, e, _ in test]
    esik = [tara(iz) for *_, iz in test]
    model = egit(np.array([ozellikler(iz) for *_, iz in egitim]), np.array([e for _, e, _ in egitim], float))
    lr = model(np.array([ozellikler(iz) for *_, iz in test]))
    print(f"Kaynak: {kaynak}\nEğitim: {len(egitim)} kayıt, test: {len(test)} kayıt\n")
    print(f"{'Yöntem':<22}{'Doğruluk':>10}{'Duyarlılık':>12}{'Özgüllük':>10}{'Yanlış alarm':>14}")
    for ad, t in (("Eşik (kullanılan)", esik), ("Lojistik regresyon", lr)):
        o = olcumler(gercek, t)
        print(f"{ad:<22}{o['dogruluk']:>10.1%}{o['duyarlilik']:>12.1%}{o['ozgulluk']:>10.1%}{o['yanlis_alarm']:>14.1%}")
    print("\nSenaryoya göre alarm oranı (eşik / lojistik regresyon)")
    for tur in dict.fromkeys(t for t, *_ in test):
        s = [i for i, (t, *_) in enumerate(test) if t == tur]
        print(f"  {tur:<16}{np.mean([esik[i] for i in s]):>6.0%}{np.mean([lr[i] for i in s]):>8.0%}")


if __name__ == "__main__":
    main()
