"""Yaşlı Destek sunucusu."""
import logging
import os
import threading
import time
from pathlib import Path

from flask import Flask, jsonify, request
from werkzeug.exceptions import HTTPException
from werkzeug.middleware.proxy_fix import ProxyFix

from . import db, olaylar, push

KOK = Path(__file__).resolve().parent.parent


def create_app(**ayar):
    app = Flask(__name__, static_folder="static", static_url_path="/")
    veri = Path(os.environ.get("VERI_DIZINI", KOK / "instance"))
    app.config.update(
        VERITABANI=str(veri / "yaslidestek.db"),
        VAPID_DOSYASI=str(veri / "vapid.pem"),
        VAPID_ILETISIM=os.environ.get("VAPID_ILETISIM", "https://github.com"),
        GUVENLI_CEREZ=os.environ.get("GUVENLI_CEREZ", "1") == "1",
        MAX_CONTENT_LENGTH=64 * 1024,
        PUSH_GONDER=push.gercek_gonder,
        ARKA_PLAN=os.environ.get("ARKA_PLAN", "1") == "1",
        SUPURME_ARALIGI=1.0,
    )
    app.config.update(ayar)
    app.json.ensure_ascii = False
    if os.environ.get("VEKIL_ARKASI") == "1":  # yalnızca güvenilir bir ters vekil arkasında açılır
        app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1)

    db.kur(app)
    push.anahtar_kur(app)

    from .api import api
    app.register_blueprint(api)

    son = {"supurme": 0.0, "temizlik": 0.0}

    def bakim():
        """Geri sayım kontrolü. Hem isteklerde hem arka plan iş parçacığında çalışır."""
        an = time.monotonic()
        if an - son["supurme"] < app.config["SUPURME_ARALIGI"]:
            return
        son["supurme"] = an
        try:
            olaylar.supur(db.al())
            if an - son["temizlik"] > 3600 or not son["temizlik"]:
                son["temizlik"] = an
                olaylar.temizle(db.al())
        except Exception as e:
            app.logger.exception("bakım hatası")
            db.hata_yaz(db.al(), "bakim", repr(e))

    @app.before_request
    def istekte_bakim():
        if request.path.startswith("/api/"):
            bakim()

    @app.after_request
    def basliklar(yanit):
        yanit.headers.update({
            "Content-Security-Policy": "default-src 'self'; img-src 'self' data:; object-src 'none'; "
                                       "base-uri 'none'; form-action 'self'; frame-ancestors 'none'",
            "X-Content-Type-Options": "nosniff",
            "Referrer-Policy": "no-referrer",
            "Permissions-Policy": "camera=(), accelerometer=(self), gyroscope=(self), geolocation=(self), "
                                  "microphone=(self), screen-wake-lock=(self)",
        })
        if app.config["GUVENLI_CEREZ"]:
            yanit.headers["Strict-Transport-Security"] = "max-age=31536000"
        yanit.headers["Cache-Control"] = "no-store" if request.path.startswith("/api/") else "no-cache"
        return yanit

    @app.get("/")
    def ana():
        return app.send_static_file("index.html")

    @app.errorhandler(HTTPException)
    def http_hatasi(e):
        if not request.path.startswith("/api/"):
            return e
        return jsonify(hata=e.description), e.code

    @app.errorhandler(Exception)
    def beklenmeyen(e):
        app.logger.exception("beklenmeyen hata")
        try:
            db.hata_yaz(db.al(), request.path, repr(e))
        except Exception:
            logging.exception("hata kaydedilemedi")
        return jsonify(hata="Sunucuda bir sorun oluştu. Tekrar deneyin."), 500

    if app.config["ARKA_PLAN"]:
        def dongu():
            while True:
                time.sleep(2)
                with app.app_context():
                    try:
                        bakim()
                    except Exception:
                        app.logger.exception("arka plan hatası")
        threading.Thread(target=dongu, daemon=True, name="bakim").start()
    return app
