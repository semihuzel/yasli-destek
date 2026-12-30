"""Algılama: senaryolar ve Python / JavaScript / C++ sürümlerinin aynı kararı vermesi."""
import json
import os
import shutil
import subprocess
from pathlib import Path

import pytest

from algoritma.sentetik import kume
from algoritma.tespit import tara

KOK = Path(__file__).parent.parent
VERI = kume(12, tohum=7)
KARAR = [tara(iz) for *_, iz in VERI]


def oran(tur):
    s = [k for (t, *_), k in zip(VERI, KARAR) if t == tur]
    return sum(s) / len(s)


@pytest.mark.parametrize("tur", ["one_dusme", "yana_dusme"])
def test_belirgin_dusme_algilanir(tur):
    assert oran(tur) >= 0.9


@pytest.mark.parametrize("tur", ["ayakta", "yurume", "oturma", "merdiven", "ziplama"])
def test_gunluk_hareket_alarm_vermez(tur):
    assert oran(tur) == 0


def test_orta_hassasiyet_yumusak_dusmeyi_daha_cok_yakalar():
    from yaslidestek.db import AYARLAR, seviye_esikleri
    ayar = {ad: v[0] for ad, v in AYARLAR.items()}
    say = lambda tur, s: sum(tara(iz, **seviye_esikleri(ayar, s)) for t, _, iz in VERI if t == tur)
    assert say("yavas_dusme", "dusuk") < say("yavas_dusme", "orta") <= say("yavas_dusme", "yuksek")
    assert all(say(t, "orta") == 0 for t in ("ayakta", "yurume", "merdiven", "ziplama"))


def test_10_hz_veri_ile_cokmez():
    for *_, iz in VERI:
        tara(iz[::5])


def yaz(tmp_path):
    p = tmp_path / "v.json"
    p.write_text(json.dumps([iz for *_, iz in VERI]))
    return p


@pytest.mark.skipif(not shutil.which("node"), reason="node yok")
def test_js_ayni_karar(tmp_path):
    mod = (KOK / "yaslidestek/static/js/tespit.js").as_uri()
    kod = (f"import {{Tespit, ornekDusme}} from '{mod}'; import fs from 'fs';"
           "const tara=(iz)=>{const t=new Tespit();return iz.map((o)=>t.ekle(...o)).some(Boolean)};"
           "console.log(JSON.stringify([tara(ornekDusme()),JSON.parse(fs.readFileSync(process.argv[1])).map(tara)]))")
    c = subprocess.run(["node", "--input-type=module", "-e", kod, str(yaz(tmp_path))], capture_output=True, text=True, check=True)
    ornek, kararlar = json.loads(c.stdout)
    assert ornek is True and kararlar == KARAR


CXX = os.environ.get("CXX", "").split() or ([shutil.which("g++")] if shutil.which("g++") else [])


@pytest.mark.skipif(not CXX, reason="C++ derleyicisi yok (CXX ile verilebilir)")
def test_cpp_ayni_karar(tmp_path):
    (tmp_path / "m.cpp").write_text(
        '#include "tespit.h"\n#include <cstdio>\nint main(){int n;while(scanf("%d",&n)==1){Tespit t;bool a=false;'
        'for(int i=0;i<n;i++){unsigned ms;float x,y,z;if(scanf("%u %f %f %f",&ms,&x,&y,&z)!=4)return 1;a|=t.ekle(ms,x,y,z);}putchar(a?\'1\':\'0\');}}')
    cikti = tmp_path / "m.exe"
    subprocess.run([*CXX, "-O1", "-I", str(KOK / "firmware/yasli_destek"), str(tmp_path / "m.cpp"), "-o", str(cikti)], check=True)
    girdi = "\n".join(f"{len(iz)}\n" + "\n".join("%d %r %r %r" % o for o in iz) for *_, iz in VERI)
    c = subprocess.run([str(cikti)], input=girdi, capture_output=True, text=True, check=True)
    assert [k == "1" for k in c.stdout] == KARAR
