from __future__ import annotations
import os, secrets
from datetime import timedelta
from flask import Flask, abort, request, session
UNSAFE={"POST","PUT","PATCH","DELETE"}
CSP="default-src 'self'; img-src 'self' data: https:; style-src 'self' 'unsafe-inline'; script-src 'self'; connect-src 'self'; frame-ancestors 'none'; base-uri 'self'; form-action 'self'"
def production_mode(): return os.getenv('SDR_PRODUCTION','0')=='1'
def csrf_enabled(): return os.getenv('SDR_DISABLE_CSRF','0')!='1'
def generate_csrf_token():
    token=session.get('csrf_token')
    if not token:
        token=secrets.token_urlsafe(32); session['csrf_token']=token
    return token
def validate_production_config(app: Flask):
    if not production_mode(): return
    bad={'','admin','password','change-me','change-me-in-production'}
    if (app.secret_key or '') in bad or len(str(app.secret_key or ''))<32:
        raise RuntimeError('Configurazione non sicura: impostare SECRET_KEY/SDR_SECRET_KEY con almeno 32 caratteri casuali in produzione.')
    pwd=os.getenv('ADMIN_INITIAL_PASSWORD','')
    if pwd in bad or len(pwd)<12:
        raise RuntimeError('Configurazione non sicura: impostare ADMIN_INITIAL_PASSWORD con almeno 12 caratteri e non usare il default in produzione.')
def init_security(app: Flask):
    app.config.update(SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE=os.getenv('SDR_SESSION_SAMESITE','Lax'), PERMANENT_SESSION_LIFETIME=timedelta(minutes=int(os.getenv('SDR_SESSION_MINUTES','120'))), MAX_CONTENT_LENGTH=int(os.getenv('SDR_MAX_CONTENT_LENGTH',str(16*1024*1024))))
    app.config['SESSION_COOKIE_SECURE']=os.getenv('SDR_SESSION_COOKIE_SECURE','1' if production_mode() else '0')=='1'
    validate_production_config(app)
    @app.context_processor
    def sec_ctx(): return {'csrf_token': generate_csrf_token, 'csrf_enabled': csrf_enabled()}
    @app.before_request
    def csrf():
        if csrf_enabled() and request.method in UNSAFE and request.endpoint!='store_organizer.health':
            exp=session.get('csrf_token'); got=request.headers.get('X-CSRFToken') or request.headers.get('X-CSRF-Token') or request.form.get('csrf_token')
            if not (exp and got and secrets.compare_digest(str(exp), str(got))): abort(400, description='CSRF token assente o non valido')
    @app.after_request
    def headers(resp):
        resp.headers.setdefault('X-Content-Type-Options','nosniff'); resp.headers.setdefault('X-Frame-Options','DENY'); resp.headers.setdefault('Referrer-Policy','strict-origin-when-cross-origin'); resp.headers.setdefault('Permissions-Policy','camera=(), microphone=(), geolocation=()'); resp.headers.setdefault('Content-Security-Policy', os.getenv('SDR_CONTENT_SECURITY_POLICY',CSP))
        if production_mode() and request.is_secure: resp.headers.setdefault('Strict-Transport-Security','max-age=31536000; includeSubDomains')
        return resp
