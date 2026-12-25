import os
from datetime import timedelta

from flask import Flask, jsonify, render_template, request, send_from_directory
from werkzeug.exceptions import HTTPException
from werkzeug.middleware.proxy_fix import ProxyFix

from . import goc, guvenlik, motor, vt
from .api import api_bp
from .cihaz_api import cihaz_bp
from .yedek import yedek_bp
from .yonetim import yonetim_bp

KOK = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _varlik_surumu():
    en_yeni = 0
    for klasor, _, dosyalar in os.walk(os.path.join(KOK, 'static')):
        for d in dosyalar:
            en_yeni = max(en_yeni, int(os.path.getmtime(os.path.join(klasor, d))))
    return str(en_yeni)


def create_app():
    goc.kur()
    app = Flask(__name__, root_path=KOK)
    app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1)
    with vt.yaz() as c:
        gizli = os.environ.get('SECRET_KEY') or vt.deger(c, "SELECT deger FROM v2_ayarlar WHERE anahtar='gizli_anahtar'")
        motor.eski_kayitlari_sil(c)
    app.config.update(
        SECRET_KEY=gizli, PERMANENT_SESSION_LIFETIME=timedelta(days=14), SESSION_COOKIE_NAME='oventech',
        SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE='Lax', SESSION_COOKIE_SECURE=bool(os.environ.get('RENDER')),
        MAX_CONTENT_LENGTH=256 * 1024 * 1024)
    app.json.ensure_ascii = False
    surum = _varlik_surumu()

    app.before_request(guvenlik.csrf_denetle)
    app.register_error_handler(guvenlik.Hata, guvenlik.hata_yaniti)
    for bp in (cihaz_bp, api_bp, yonetim_bp, yedek_bp):
        app.register_blueprint(bp)

    @app.errorhandler(HTTPException)
    def http_hatasi(e):
        if request.path.startswith(('/api/', '/esp32/', '/yedek/')):
            return jsonify({'hata': e.description, 'error': e.description}), e.code
        return e

    @app.after_request
    def basliklar(r):
        r.headers['X-Content-Type-Options'] = 'nosniff'
        if request.path.startswith('/esp32/'):
            return r
        r.headers['X-Frame-Options'] = 'DENY'
        r.headers['Referrer-Policy'] = 'same-origin'
        r.headers.setdefault('Content-Security-Policy',
                             "default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; "
                             "object-src 'none'; base-uri 'none'; frame-ancestors 'none'")
        if request.path.startswith('/static/'):
            r.headers['Cache-Control'] = 'no-cache'
        else:
            r.headers['Cache-Control'] = 'no-store'
        return r

    @app.get('/ping')
    def ping():
        return {'ok': True}

    @app.get('/sw.js')
    def sw():
        r = app.response_class(render_template('sw.js', surum=surum), mimetype='application/javascript')
        r.headers['Service-Worker-Allowed'] = '/'
        return r

    @app.get('/favicon.ico')
    def favicon():
        return send_from_directory(os.path.join(KOK, 'static', 'ikon'), 'logo.svg')

    @app.get('/')
    @app.get('/<path:yol>')
    def kabuk(yol=''):
        if yol.startswith(('api/', 'esp32/', 'yedek/', 'static/')):
            return jsonify({'hata': 'Bulunamadı', 'error': 'Bulunamadı'}), 404
        return render_template('kabuk.html', surum=surum)

    return app
