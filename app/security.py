from __future__ import annotations
import os, secrets
from datetime import timedelta
from .database import database_backend, database_url
from flask import Flask, abort, request, session
from .i18n import tr
UNSAFE={"POST","PUT","PATCH","DELETE"}
CSP="default-src 'self'; img-src 'self' data: https:; style-src 'self' 'unsafe-inline'; script-src 'self'; connect-src 'self'; frame-ancestors 'none'; base-uri 'self'; form-action 'self'"
def production_mode(): return os.getenv('SO_PRODUCTION','0')=='1'
def csrf_enabled(): return os.getenv('SO_DISABLE_CSRF','0')!='1'
def generate_csrf_token():
    token=session.get('csrf_token')
    if not token:
        token=secrets.token_urlsafe(32); session['csrf_token']=token
    return token
def validate_production_config(app: Flask):
    if not production_mode(): return
    bad={'','admin','password','change-me','change-me-in-production'}
    if not csrf_enabled() or not app.config['SESSION_COOKIE_SECURE']:
        raise RuntimeError(tr('In produzione servono CSRF attivo e cookie Secure.'))
    if (app.secret_key or '') in bad or len(str(app.secret_key or ''))<32 or app.secret_key.startswith('replace-with-'):
        raise RuntimeError(tr('Configurazione non sicura: impostare SECRET_KEY/SO_SECRET_KEY con almeno 32 caratteri casuali in produzione.'))
    if database_backend() == "postgresql":
        db_password = database_url().password or ""
        if db_password in {"store_organizer", "change-me"} or db_password.startswith(("replace-with-", "change-me")):
            raise RuntimeError(tr("Impostare una password PostgreSQL diversa dal valore di esempio."))
    pwd=os.getenv('ADMIN_INITIAL_PASSWORD','')
    if pwd in bad or len(pwd)<12 or pwd.startswith(('replace-with-', 'change-me')):
        raise RuntimeError(tr('Configurazione non sicura: impostare ADMIN_INITIAL_PASSWORD con almeno 12 caratteri e non usare il default in produzione.'))
def init_security(app: Flask):
    app.config.update(SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE=os.getenv('SO_SESSION_SAMESITE','Lax'), PERMANENT_SESSION_LIFETIME=timedelta(minutes=int(os.getenv('SO_SESSION_MINUTES','120'))), MAX_CONTENT_LENGTH=int(os.getenv('SO_MAX_CONTENT_LENGTH',str(16*1024*1024))))
    app.config['SESSION_COOKIE_SECURE']=os.getenv('SO_SESSION_COOKIE_SECURE','1' if production_mode() else '0')=='1'
    validate_production_config(app)
    @app.context_processor
    def sec_ctx(): return {'csrf_token': generate_csrf_token, 'csrf_enabled': csrf_enabled()}
    @app.before_request
    def csrf():
        if csrf_enabled() and request.method in UNSAFE and request.endpoint!='store_organizer.health':
            exp=session.get('csrf_token'); got=request.headers.get('X-CSRFToken') or request.headers.get('X-CSRF-Token') or request.form.get('csrf_token')
            if not (exp and got and secrets.compare_digest(str(exp), str(got))): abort(400, description=tr('CSRF token assente o non valido'))
    @app.after_request
    def headers(resp):
        if request.path.startswith(("/admin", "/login", "/auth/", "/bulk", "/api/bulk/")):
            resp.headers["Cache-Control"] = "no-store"
        resp.headers.setdefault('X-Content-Type-Options','nosniff'); resp.headers.setdefault('X-Frame-Options','DENY'); resp.headers.setdefault('Referrer-Policy','strict-origin-when-cross-origin'); resp.headers.setdefault('Permissions-Policy','camera=(), microphone=(), geolocation=()'); resp.headers.setdefault('Content-Security-Policy', os.getenv('SO_CONTENT_SECURITY_POLICY',CSP))
        if production_mode() and request.is_secure: resp.headers.setdefault('Strict-Transport-Security','max-age=31536000; includeSubDomains')
        return resp
