import re

from app import create_app
from app.db import set_config


def _login(client):
    page = client.get('/login').data.decode()
    token = re.search('name="csrf_token" value="([^"]+)"', page).group(1)
    return client.post('/login', data={'username': 'admin', 'password': 'admin', 'csrf_token': token})


def test_csrf_and_google_without_cse(tmp_path, monkeypatch):
    monkeypatch.setenv('SDR_DB_PATH', str(tmp_path / 'store.sqlite3'))
    app = create_app()
    with app.test_client() as client:
        assert _login(client).status_code in (302, 303)
        assert client.post('/api/reload').status_code == 400
        html = client.get('/admin/providers').data.decode()
        assert 'provider.google_web.enabled' in html
        assert 'provider.google.cx' not in html
        assert 'Custom Search JSON' not in html
        set_config('provider.wikidata.enabled', '0')
        set_config('provider.opengtindb.enabled', '0')
        set_config('provider.upcitemdb.enabled', '0')
        set_config('provider.openfoodfacts.enabled', '0')
        set_config('provider.duckduckgo.enabled', '0')
        set_config('provider.google_web.enabled', '1')
        response = client.get('/api/articles/1234567890123')
        assert response.status_code == 404
        assert response.json['lookups'][0]['raw_payload']['search_url'].startswith('https://www.google.com/search')


def test_duckduckgo_plugin_is_configurable(tmp_path, monkeypatch):
    monkeypatch.setenv('SDR_DB_PATH', str(tmp_path / 'store-ddg.sqlite3'))
    app = create_app()
    with app.test_client() as client:
        assert _login(client).status_code in (302, 303)
        html = client.get('/admin/providers').data.decode()
        assert 'provider.duckduckgo.enabled' in html
        assert 'DuckDuckGo Instant Answer' in html
        plugins = client.get('/admin/plugins').data.decode()
        assert 'duckduckgo_instant_answer' in plugins


def test_svg_logo_sanitizer_rejects_active_content(tmp_path, monkeypatch):
    monkeypatch.setenv('SDR_DB_PATH', str(tmp_path / 'store-svg-hardening.sqlite3'))
    monkeypatch.setenv('SDR_UPLOAD_DIR', str(tmp_path / 'uploads'))
    app = create_app()
    with app.test_request_context():
        from app.routes import _store_producer_logo_bytes
        safe_url = _store_producer_logo_bytes(b'<svg xmlns="http://www.w3.org/2000/svg"><rect width="1" height="1"/></svg>', 'SafeProducer', '.svg')
        assert safe_url.endswith('.svg')
        try:
            _store_producer_logo_bytes(b'<svg xmlns="http://www.w3.org/2000/svg"><script>alert(1)</script></svg>', 'BadProducer', '.svg')
        except ValueError as exc:
            assert 'contenuto attivo' in str(exc) or 'non ammesso' in str(exc)
        else:
            raise AssertionError('Active SVG content must be rejected')
