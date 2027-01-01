import os
import re
import io
import zipfile

from app import create_app
from app.backup import build_full_backup
from app.catalog import Article
from app.db import list_article_batches, set_config, upsert_article


def _login(client):
    page = client.get('/login').data.decode()
    token = re.search('name="csrf_token" value="([^"]+)"', page).group(1)
    client.post('/login', data={'username': 'admin', 'password': 'admin', 'csrf_token': token})
    home = client.get('/').data.decode()
    meta = re.search('name="csrf-token" content="([^"]+)"', home).group(1)
    return meta


def test_categories_drag_drop_api_and_delete_article(tmp_path, monkeypatch):
    monkeypatch.setenv('SO_DB_PATH', str(tmp_path / 'store-cats.sqlite3'))
    app = create_app()
    with app.app_context():
        upsert_article(Article(barcode='9990001112223', name='Switch test', brand='Lab', category='', provenance='test'), source='test')
    with app.test_client() as client:
        token = _login(client)
        headers = {'X-CSRFToken': token, 'Content-Type': 'application/json'}
        response = client.post('/api/categories', headers=headers, json={'name': 'Networking unique', 'description': 'Apparati di rete', 'color': '#47d6a9'})
        assert response.status_code == 200
        category_id = response.json['category_id']
        response = client.post('/api/articles/9990001112223/categories', headers=headers, json={'category_ids': [category_id]})
        assert response.status_code == 200
        assert response.json['article']['categories'][0]['name'] == 'Networking unique'
        deleted_with_associations = client.delete(f'/api/categories/{category_id}', headers={'X-CSRFToken': token})
        assert deleted_with_associations.status_code == 200
        assert 'Sottocategorie eliminate' in deleted_with_associations.json['message']
        empty_response = client.post('/api/articles/9990001112223/categories', headers=headers, json={'category_ids': []})
        assert empty_response.status_code == 400
        response = client.post('/api/categories', headers=headers, json={'name': 'Spare unique', 'description': 'Categoria alternativa', 'color': '#aaaaaa'})
        assert response.status_code == 200
        spare_id = response.json['category_id']
        response = client.post('/api/articles/9990001112223/categories', headers=headers, json={'category_ids': [spare_id]})
        assert response.status_code == 200
        assert client.delete('/api/articles/9990001112223', headers=headers).status_code == 409
        deleted_article = client.delete('/api/articles/9990001112223', headers={**headers, 'X-Confirm-Delete': '9990001112223'})
        assert deleted_article.status_code == 200
        assert deleted_article.json['deleted'] is True


def test_quantity_filter_and_google_name_search(tmp_path, monkeypatch):
    monkeypatch.setenv('SO_DB_PATH', str(tmp_path / 'store-filter.sqlite3'))
    app = create_app()
    with app.app_context():
        upsert_article(Article(barcode='1111111111111', name='Low item', brand='Lab', category='Lab', provenance='test'), source='test', quantity=1)
        upsert_article(Article(barcode='2222222222222', name='High item', brand='Lab', category='Lab', provenance='test'), source='test', quantity=7)
    with app.test_client() as client:
        token = _login(client)
        page = client.get('/?min_qty=5').data.decode()
        assert 'High item' in page
        assert 'Low item' not in page
        assert '<details class="category-group"' in page
        response = client.get('/api/google/search-url?q=High%20item')
        assert response.status_code == 200
        assert response.json['search_url'].startswith('https://www.google.com/search')
        assert 'High+item' in response.json['search_url']


def test_article_detail_brand_detail_and_quantity_date(tmp_path, monkeypatch):
    monkeypatch.setenv('SO_DB_PATH', str(tmp_path / 'store-detail.sqlite3'))
    app = create_app()
    with app.app_context():
        upsert_article(Article(barcode='3333333333333', name='Router detail', brand='NetBrand', category='Networking', provenance='test', image_url='https://example.invalid/router.png', brand_image_url='https://example.invalid/brand.png'), source='test', quantity=2)
    with app.test_client() as client:
        token = _login(client)
        headers = {'X-CSRFToken': token, 'Content-Type': 'application/json'}
        response = client.post('/api/articles/3333333333333/quantity', headers=headers, json={'quantity': 9, 'quantity_date': '2026-06-15'})
        assert response.status_code == 200
        assert response.json['quantity_date'] == '2026-06-15'
        home = client.get('/articles').data.decode()
        assert '/articles/3333333333333' in home
        assert '/brands/NetBrand' in home
        assert 'batch-summary-cell' in home
        assert 'article-category-search' in home
        assert 'data-image-src="https://example.invalid/router.png"' in home
        detail = client.get('/articles/3333333333333').data.decode()
        assert 'Router detail' in detail
        assert '2026-06-15' in detail
        brand = client.get('/brands/NetBrand').data.decode()
        assert 'Dettaglio produttore' in brand
        assert 'Router detail' in brand


def test_inventory_pagination_controls_and_docker_persistence(tmp_path, monkeypatch):
    monkeypatch.setenv('SO_DB_PATH', str(tmp_path / 'store-pagination.sqlite3'))
    app = create_app()
    with app.app_context():
        for idx in range(12):
            upsert_article(Article(barcode=f'5555555555{idx:03d}', name=f'Paged item {idx}', brand='Pager', category=f'Cat {idx}', provenance='test'), source='test', quantity=idx)
    with app.test_client() as client:
        _login(client)
        page = client.get('/?category_page_size_mode=custom&category_page_size_custom=2&article_page_size_mode=custom&article_page_size_custom=1').data.decode()
        assert 'Categorie per pagina' in page
        assert 'Articoli per categoria' in page
        assert 'Pagina successiva' in page
        assert 'pagination-bar' in page
    compose = open('docker-compose.yml', encoding='utf-8').read()
    assert 'store-organizer-data:/app/data' in compose
    assert 'store-organizer-uploads:/app/uploads' in compose


def test_list_articles_query_is_postgresql_safe():
    """PostgreSQL rejects SELECT DISTINCT with ORDER BY expressions not in the select list."""
    sql_source = open('app/db.py', encoding='utf-8').read()
    assert 'SELECT DISTINCT a.*' not in sql_source
    assert 'EXISTS (' in sql_source
    assert 'SELECT 1 FROM article_categories ac' in sql_source


def test_google_name_lookup_extracts_ean_from_search_results(tmp_path, monkeypatch):
    monkeypatch.setenv('SO_DB_PATH', str(tmp_path / 'store-google-ean.sqlite3'))

    class FakeGoogleResponse:
        status_code = 200
        headers = {'content-type': 'text/html'}
        text = '<html><body>Risultato prodotto con codice EAN 8000500310427 disponibile</body></html>'
        def raise_for_status(self):
            return None

    def fake_get(*args, **kwargs):
        return FakeGoogleResponse()

    monkeypatch.setattr('app.routes.requests.get', fake_get)
    app = create_app()
    with app.app_context():
        upsert_article(Article(barcode='8000500310427', name='Biscotti classici', brand='Demo Food', category='Alimentari', provenance='test'), source='test')
    with app.test_client() as client:
        _login(client)
        response = client.get('/api/google/name-lookup?q=Biscotti%20classici')
        assert response.status_code == 200
        assert response.json['found'] is True
        assert response.json['article']['barcode'] == '8000500310427'
        assert response.json['ean_used']['source'] == 'google_results'



def test_batch_update_and_delete_zero_configuration(tmp_path, monkeypatch):
    monkeypatch.setenv('SO_DB_PATH', str(tmp_path / 'store-batch-update.sqlite3'))
    app = create_app()
    with app.app_context():
        upsert_article(Article(barcode='4444444444440', name='Batch editable', brand='BatchBrand', category='Lab', provenance='test'), source='test', quantity=5)
        batch_id = list_article_batches('4444444444440')[0]['id']
    with app.test_client() as client:
        token = _login(client)
        headers = {'X-CSRFToken': token, 'Content-Type': 'application/json'}
        response = client.post(f'/api/batches/{batch_id}', headers=headers, json={'quantity': 3, 'batch_date': '2026-06-16', 'batch_code': 'LOT-A', 'serial_numbers': 'SN1\nSN2', 'notes': 'Aggiornato'})
        assert response.status_code == 200
        assert response.json['batch']['quantity'] == 3
        assert response.json['batch']['batch_date'] == '2026-06-16'
        assert response.json['batch']['batch_code'] == 'LOT-A'
        assert response.json['article']['quantity'] == 3
        with app.app_context():
            set_config('articles.delete_zero_quantity_batches', '1')
        response = client.post(f'/api/batches/{batch_id}', headers=headers, json={'quantity': 0, 'batch_date': '2026-06-16', 'serial_numbers': 'SN1', 'notes': 'zero'})
        assert response.status_code == 200
        assert response.json['deleted'] is True
        assert response.json['article']['quantity'] == 0


def test_brand_refresh_uses_google_candidate(tmp_path, monkeypatch):
    monkeypatch.setenv('SO_DB_PATH', str(tmp_path / 'store-brand-refresh.sqlite3'))
    class FakeBrandPage:
        status_code = 200
        headers = {'content-type': 'text/html'}
        text = '<html><head><meta property="og:image" content="https://example.invalid/logo.png"></head></html>'
        content = b'<html></html>'
        def raise_for_status(self):
            return None
    class FakeLogoPage:
        status_code = 200
        headers = {'content-type': 'image/png'}
        text = ''
        content = b'PNGDATA'
        def raise_for_status(self):
            return None
    def fake_candidates(name):
        return [{'title': 'example.invalid', 'url': 'https://example.invalid', 'logo_url': ''}]
    monkeypatch.setattr('app.routes._google_brand_candidates', fake_candidates)
    monkeypatch.setattr('app.company_web.fetch', lambda url, *args: (url, 'image/png', FakeLogoPage.content)
                        if url.endswith('logo.png') else (url, 'text/html', FakeBrandPage.text.encode()))
    app = create_app()
    with app.app_context():
        upsert_article(Article(barcode='4444444444457', name='Brand refresh item', brand='RefreshBrand', category='Lab', provenance='test'), source='test', quantity=1)
    with app.test_client() as client:
        token = _login(client)
        response = client.post('/brands/RefreshBrand/refresh', data={'csrf_token': token})
        assert response.status_code in (302, 303)
        page = client.get('/brands/RefreshBrand').data.decode()
        assert 'https://example.invalid' in page
        assert '/uploads/producer-logos/' in page


def test_article_detail_update_form_and_category_scroll_preservation(tmp_path, monkeypatch):
    monkeypatch.setenv('SO_DB_PATH', str(tmp_path / 'store-article-edit.sqlite3'))
    app = create_app()
    with app.app_context():
        upsert_article(Article(barcode='7777777777770', name='Old name', brand='EditBrand', category='Lab', provenance='test'), source='test', quantity=1)
    with app.test_client() as client:
        token = _login(client)
        response = client.post('/articles/7777777777770/update', data={
            'csrf_token': token,
            'name': 'New name',
            'description': 'Descrizione aggiornata',
            'image_url': 'https://example.invalid/photo.jpg',
        })
        assert response.status_code in (302, 303)
        page = client.get('/articles/7777777777770').data.decode()
        assert 'New name' in page
        assert 'Descrizione aggiornata' in page
        assert 'https://example.invalid/photo.jpg' in page
    js = open('app/static/js/app.js', encoding='utf-8').read()
    assert 'async function saveArticleCategories' in js
    assert 'rememberScroll();\n  location.reload();\n  return true;' in js


def test_producers_management_and_batch_delete(tmp_path, monkeypatch):
    monkeypatch.setenv('SO_DB_PATH', str(tmp_path / 'store-producers.sqlite3'))
    app = create_app()
    with app.app_context():
        upsert_article(Article(barcode='8888888888880', name='Producer item', brand='ProducerOne', category='Lab', provenance='test'), source='test', quantity=4)
        batch_id = list_article_batches('8888888888880')[0]['id']
    with app.test_client() as client:
        token = _login(client)
        page = client.get('/').data.decode()
        assert 'Operatori' in page
        assert 'Produttori' in page
        response = client.post('/operators/producers', data={
            'csrf_token': token,
            'name': 'ProducerTwo',
            'website_url': 'https://example.invalid',
            'logo_url': '',
            'source_url': 'https://example.invalid/source',
        })
        assert response.status_code in (302, 303)
        producers = client.get('/operators/producers').data.decode()
        assert 'ProducerTwo' in producers
        assert 'sito ufficiale' in producers
        response = client.post(f'/batches/{batch_id}/delete', data={'csrf_token': token, 'return_to': '/articles/8888888888880'})
        assert response.status_code in (302, 303)
        assert response.location == '/articles/8888888888880'
        assert list_article_batches('8888888888880') == []


def test_pagination_uses_single_numeric_inputs():
    page = open('app/templates/index.html', encoding='utf-8').read()
    assert 'name="category_page_size" type="number"' in page
    assert 'name="article_page_size" type="number"' in page
    assert 'category_page_size_custom' not in page
    assert 'article_page_size_custom' not in page
    assert '<datalist id="page-size-presets"' in page
    assert 'value="10"' in page and 'value="50"' in page and 'value="100"' in page


def test_classification_page_tree_search_and_cascade_delete(tmp_path, monkeypatch):
    monkeypatch.setenv('SO_DB_PATH', str(tmp_path / 'store-class-tree.sqlite3'))
    app = create_app()
    with app.app_context():
        upsert_article(Article(barcode='3434343434343', name='Tree item', brand='TreeBrand', category='', provenance='test'), source='test', quantity=1)
    with app.test_client() as client:
        token = _login(client)
        headers = {'X-CSRFToken': token, 'Content-Type': 'application/json'}
        parent = client.post('/api/categories', headers=headers, json={'name': 'Padre test', 'description': 'Root', 'color': '#47d6a9'}).json['category_id']
        child = client.post('/api/categories', headers=headers, json={'name': 'Figlio test', 'parent_id': parent, 'description': 'Leaf', 'color': '#47d6a9'}).json['category_id']
        client.post('/api/articles/3434343434343/categories', headers=headers, json={'category_ids': [child]})
        page = client.get('/classifications').data.decode()
        assert 'classification-tree' in page
        assert 'classification-search' in page
        assert 'Padre test' in page and 'Figlio test' in page
        assert '1 articoli totali' in page
        response = client.delete(f'/api/categories/{parent}', headers={'X-CSRFToken': token})
        assert response.status_code == 200
        page = client.get('/?q=Tree%20item').data.decode()
        assert 'Senza categoria' in page


def test_home_menu_import_admin_and_no_sample_seed(tmp_path, monkeypatch):
    monkeypatch.setenv('SO_DB_PATH', str(tmp_path / 'store-menu-seed.sqlite3'))
    monkeypatch.delenv('SO_SEED_SAMPLE_ARTICLES', raising=False)
    app = create_app()
    with app.test_client() as client:
        _login(client)
        page = client.get('/').data.decode()
        assert '🏠 Home' in page
        assert 'Nuovo articolo' in page
        assert 'Ricerca/Nuovo' not in page
        assert 'Pannello Admin' in page and 'Import InvenTree' in page
        assert '8000500310427' not in page
        admin = client.get('/admin').data.decode()
        assert 'Import InvenTree' in admin
        response = client.get('/admin/import/inventree')
        assert response.status_code == 200


def test_search_finds_articles_by_category_description_and_parent(tmp_path, monkeypatch):
    monkeypatch.setenv('SO_DB_PATH', str(tmp_path / 'store-category-search.sqlite3'))
    app = create_app()
    with app.app_context():
        upsert_article(Article(barcode='1212121212121', name='Nested category item', brand='SearchBrand', category='', provenance='test'), source='test', quantity=1)
    with app.test_client() as client:
        token = _login(client)
        headers = {'X-CSRFToken': token, 'Content-Type': 'application/json'}
        parent = client.post('/api/categories', headers=headers, json={'name': 'Tecnologia', 'description': 'Categoria padre dispositivi', 'color': '#47d6a9'}).json['category_id']
        child = client.post('/api/categories', headers=headers, json={'name': 'Router', 'description': 'Apparati di rete', 'parent_id': parent, 'color': '#47d6a9'}).json['category_id']
        client.post('/api/articles/1212121212121/categories', headers=headers, json={'category_ids': [child]})
        page = client.get('/?q=Tecnologia').data.decode()
        assert 'Nested category item' in page
        page = client.get('/?q=Apparati').data.decode()
        assert 'Nested category item' in page


def test_batch_quantity_update_preserves_scroll_and_open_category():
    template = open('app/templates/index.html', encoding='utf-8').read()
    js = open('app/static/js/app.js', encoding='utf-8').read()
    assert 'preserve-open-category' in template
    assert 'storeOrganizerOpenCategoryId' in js
    assert 'rememberOpenCategoryFrom(formEl)' in js
    assert 'group.open = true' in js


def test_brand_detail_manual_url_and_logo_update(tmp_path, monkeypatch):
    monkeypatch.setenv('SO_DB_PATH', str(tmp_path / 'store-brand-manual.sqlite3'))
    class FakeLogoResponse:
        status_code = 200
        headers = {'content-type': 'image/svg+xml'}
        content = b'<svg xmlns="http://www.w3.org/2000/svg"></svg>'
        text = ''
        def raise_for_status(self):
            return None
    monkeypatch.setattr('app.company_web.fetch', lambda url, *args: (url, FakeLogoResponse.headers['content-type'], FakeLogoResponse.content))
    app = create_app()
    with app.app_context():
        upsert_article(Article(barcode='9898989898980', name='Manual producer item', brand='ManualProducer', category='Lab', provenance='test'), source='test', quantity=1)
    with app.test_client() as client:
        token = _login(client)
        detail = client.get('/brands/ManualProducer').data.decode()
        assert 'Salva scheda' in detail
        response = client.post('/brands/ManualProducer/update', data={
            'csrf_token': token,
            'website_url': 'https://producer.example.invalid',
            'logo_url': 'https://producer.example.invalid/logo.svg',
            'source_url': 'https://producer.example.invalid/about',
        })
        assert response.status_code in (302, 303)
        detail = client.get('/brands/ManualProducer').data.decode()
        assert 'https://producer.example.invalid' in detail
        assert 'class="detail-image brand-detail-image" src="/uploads/producer-logos/' in detail
        home = client.get('/?q=ManualProducer').data.decode()
        assert '/uploads/producer-logos/' in home


def test_batch_tag_label_and_compact_vertical_actions(tmp_path, monkeypatch):
    monkeypatch.setenv('SO_DB_PATH', str(tmp_path / 'store-batch-tag.sqlite3'))
    app = create_app()
    with app.app_context():
        upsert_article(Article(barcode='5656565656560', name='Tagged batch item', brand='TagBrand', category='Lab', provenance='test'), source='test', quantity=0)
    with app.test_client() as client:
        token = _login(client)
        response = client.post('/articles/5656565656560/batches', data={
            'csrf_token': token,
            'quantity': 2,
            'batch_date': '2026-06-16',
            'batch_code': 'Scaffale A3',
            'serial_numbers': '',
            'notes': '',
        })
        assert response.status_code in (302, 303)
        page = client.get('/?q=Tagged').data.decode()
        assert 'Data: 2026-06-16' in page
        assert 'Tag: Scaffale A3' in page
        assert 'batch-actions-vertical' in page
        detail = client.get('/articles/5656565656560').data.decode()
        assert 'Tag (opzionale)' in detail
        assert 'ID batch opzionale' not in detail
    css = open('app/static/css/style.css', encoding='utf-8').read()
    assert '.batch-actions-vertical' in css


def test_producer_logo_is_copied_to_uploads_and_included_in_backup(tmp_path, monkeypatch):
    monkeypatch.setenv('SO_DB_PATH', str(tmp_path / 'store-local-logo.sqlite3'))
    monkeypatch.setenv('SO_UPLOAD_DIR', str(tmp_path / 'uploads'))

    class FakeLogoResponse:
        status_code = 200
        headers = {'content-type': 'image/png'}
        content = b'\x89PNG\r\n\x1a\nlocal-logo'
        text = ''
        def raise_for_status(self):
            return None

    monkeypatch.setattr('app.company_web.fetch', lambda url, *args: (url, FakeLogoResponse.headers['content-type'], FakeLogoResponse.content))
    app = create_app()
    with app.app_context():
        upsert_article(Article(barcode='6767676767670', name='Logo producer item', brand='LogoProducer', category='Lab', provenance='test'), source='test', quantity=1)
    with app.test_client() as client:
        token = _login(client)
        response = client.post('/brands/LogoProducer/update', data={
            'csrf_token': token,
            'website_url': 'https://producer.example.invalid',
            'logo_url': 'https://cdn.example.invalid/logo.png',
            'source_url': 'https://producer.example.invalid',
        })
        assert response.status_code in (302, 303)
        detail = client.get('/brands/LogoProducer').data.decode()
        assert '/uploads/producer-logos/' in detail
        home = client.get('/?q=LogoProducer').data.decode()
        assert '/uploads/producer-logos/' in home
        backup = build_full_backup()
        with zipfile.ZipFile(backup) as zf:
            names = zf.namelist()
        assert any(name.startswith('uploads/producer_logos/') and name.endswith('.png') for name in names)


def test_docker_entrypoint_prepares_sqlite_file_permissions():
    entrypoint = open('docker-entrypoint.py', encoding='utf-8').read()
    assert 'DB_PATH' in entrypoint
    assert '_ensure_file(DB_PATH)' in entrypoint
    assert 'os.chmod' in entrypoint
    assert 'SQLite database file is not writable' in entrypoint


def test_producer_logo_can_be_uploaded_and_deleted(tmp_path, monkeypatch):
    monkeypatch.setenv('SO_DB_PATH', str(tmp_path / 'store-upload-logo.sqlite3'))
    monkeypatch.setenv('SO_UPLOAD_DIR', str(tmp_path / 'uploads'))
    app = create_app()
    with app.app_context():
        upsert_article(Article(barcode='7878787878780', name='Upload logo item', brand='UploadProducer', category='Lab', provenance='test'), source='test', quantity=1)
    with app.test_client() as client:
        token = _login(client)
        detail = client.get('/brands/UploadProducer').data.decode()
        assert 'Carica logo/immagine' in detail
        response = client.post('/brands/UploadProducer/update', data={
            'csrf_token': token,
            'website_url': 'https://upload.example.invalid',
            'source_url': 'https://upload.example.invalid',
            'logo_file': (io.BytesIO(b'GIF89a-logo'), 'producer.gif'),
        }, content_type='multipart/form-data')
        assert response.status_code in (302, 303)
        detail = client.get('/brands/UploadProducer').data.decode()
        assert '/uploads/producer-logos/' in detail
        assert 'Elimina logo' in detail
        token = re.search('name="csrf_token" value="([^"]+)"', detail).group(1)
        response = client.post('/brands/UploadProducer/logo/delete', data={'csrf_token': token})
        assert response.status_code in (302, 303)
        detail = client.get('/brands/UploadProducer').data.decode()
        assert '/uploads/producer-logos/' not in detail


def test_batch_tag_can_be_cleared(tmp_path, monkeypatch):
    monkeypatch.setenv('SO_DB_PATH', str(tmp_path / 'store-clear-batch-tag.sqlite3'))
    app = create_app()
    with app.app_context():
        upsert_article(Article(barcode='2323232323230', name='Clear tag item', brand='TagBrand', category='Lab', provenance='test'), source='test', quantity=0)
    with app.test_client() as client:
        token = _login(client)
        response = client.post('/articles/2323232323230/batches', data={
            'csrf_token': token,
            'quantity': 5,
            'batch_date': '2026-06-16',
            'batch_code': 'Da eliminare',
            'serial_numbers': '',
            'notes': '',
        })
        assert response.status_code in (302, 303)
        batch_id = list_article_batches('2323232323230')[-1]['id']
        detail = client.get(f'/batches/{batch_id}').data.decode()
        token = re.search('name="csrf_token" value="([^"]+)"', detail).group(1)
        response = client.post(f'/batches/{batch_id}/update', data={
            'csrf_token': token,
            'quantity': 5,
            'batch_date': '2026-06-16',
            'batch_code': '',
            'serial_numbers': '',
            'notes': '',
        })
        assert response.status_code in (302, 303)
        page = client.get('/?q=Clear%20tag').data.decode()
        assert 'Da eliminare' not in page
        assert 'Data: 2026-06-16' in page


def test_batch_purchase_unit_price_can_be_set_and_cleared(tmp_path, monkeypatch):
    monkeypatch.setenv('SO_DB_PATH', str(tmp_path / 'store-batch-price.sqlite3'))
    app = create_app()
    with app.app_context():
        upsert_article(Article(barcode='2424242424240', name='Price batch item', brand='PriceBrand', category='Lab', provenance='test'), source='test', quantity=0)
    with app.test_client() as client:
        token = _login(client)
        response = client.post('/articles/2424242424240/batches', data={
            'csrf_token': token,
            'quantity': 4,
            'batch_date': '2026-06-16',
            'batch_code': '',
            'purchase_unit_price': '12.50',
            'serial_numbers': '',
            'notes': '',
        })
        assert response.status_code in (302, 303)
        batch_id = list_article_batches('2424242424240')[-1]['id']
        page = client.get('/?q=Price%20batch').data.decode()
        assert 'Prezzo acquisto: 12.50' in page
        detail = client.get(f'/batches/{batch_id}').data.decode()
        assert 'Prezzo unitario di acquisto' in detail
        assert '12.50' in detail
        token = re.search('name="csrf_token" value="([^"]+)"', detail).group(1)
        response = client.post(f'/batches/{batch_id}/update', data={
            'csrf_token': token,
            'quantity': 4,
            'batch_date': '2026-06-16',
            'batch_code': '',
            'purchase_unit_price': '',
            'serial_numbers': '',
            'notes': '',
        })
        assert response.status_code in (302, 303)
        page = client.get('/?q=Price%20batch').data.decode()
        assert 'Prezzo acquisto: 12.50' not in page


def test_additional_free_upc_providers_are_configurable(tmp_path, monkeypatch):
    monkeypatch.setenv('SO_DB_PATH', str(tmp_path / 'store-upc-providers.sqlite3'))
    app = create_app()
    with app.test_client() as client:
        _login(client)
        providers = client.get('/admin/providers').data.decode()
        assert 'BarcodeFinder API' in providers
        assert 'ShoppingScraper GTIN Free' in providers
        assert 'Dynamsoft UPC/EAN Lookup' in providers
        assert 'Barcode Lookup' in providers
        assert 'EAN-Search.org' in providers
        assert 'Scanbot EAN/UPC Lookup' in providers
        assert 'Verified by GS1' in providers
        assert 'Go-UPC Web' in providers
        page = client.get('/').data.decode()
        assert 'Articoli' in page


def test_barcodefinder_api_provider_maps_json(monkeypatch, tmp_path):
    monkeypatch.setenv('SO_DB_PATH', str(tmp_path / 'store-barcodefinder-map.sqlite3'))
    app = create_app()
    class FakeResponse:
        def raise_for_status(self):
            return None
        def json(self):
            return {'product': {'title': 'UPC test product', 'brand': 'UPCBrand', 'category': 'Electronics', 'image_url': 'https://example.invalid/upc.png'}}
    with app.app_context():
        from app.external_services import ExternalLookupService
        service = ExternalLookupService()
        service.session.get = lambda *args, **kwargs: FakeResponse()
        result = service._lookup_barcodefinder_api({'type': 'barcode', 'value': '012345678905', 'raw': '012345678905'})
        assert result.found is True
        assert result.article.name == 'UPC test product'
        assert result.article.brand == 'UPCBrand'


def test_lookup_failure_offers_manual_article_form(tmp_path, monkeypatch):
    monkeypatch.setenv('SO_DB_PATH', str(tmp_path / 'store-manual-lookup-fallback.sqlite3'))
    app = create_app()
    from app import routes
    from app.external_services import LookupResult

    class FakePluginManager:
        def lookup(self, value):
            return {'type': 'barcode', 'value': value, 'raw': value}, [LookupResult(False, 'fake-provider', error='non trovato')]
        def list_plugins(self):
            return []

    monkeypatch.setattr(routes, 'plugin_manager', FakePluginManager())
    with app.test_client() as client:
        _login(client)
        response = client.get('/api/articles/012345678905')
        assert response.status_code == 404
        data = response.get_json()
        assert data['manual_required'] is True
        assert data['parsed']['value'] == '012345678905'
        assert 'Compila manualmente' in data['error']


def test_lookup_page_can_render_manual_form_on_barcode_failure():
    script = open('app/static/js/app.js', encoding='utf-8').read()
    assert 'payload.manual_required' in script
    assert 'renderManualArticleForm({' in script
    assert '}, result);' in script


def test_new_ean_manual_providers_return_links(tmp_path, monkeypatch):
    monkeypatch.setenv('SO_DB_PATH', str(tmp_path / 'store-ean-manual-links.sqlite3'))
    app = create_app()
    with app.app_context():
        from app.external_services import ExternalLookupService
        service = ExternalLookupService()
        parsed = {'type': 'barcode', 'value': '4006381333931', 'raw': '4006381333931'}
        results = [
            service._lookup_ean_search_web_link(parsed),
            service._lookup_scanbot_ean_link(parsed),
            service._lookup_gs1_verified_link(parsed),
            service._lookup_go_upc_link(parsed),
        ]
        assert all(not result.found for result in results)
        assert all(isinstance(result.raw_payload, dict) and result.raw_payload.get('search_url') for result in results)
        assert {result.source for result in results} == {'EAN-Search.org', 'Scanbot EAN/UPC Lookup', 'Verified by GS1', 'Go-UPC Web'}


def test_mobile_styles_for_inventory_cards_are_present():
    css = open('app/static/css/style.css', encoding='utf-8').read()
    assert '@media (max-width: 760px)' in css
    assert '.article-row-card td::before' in css
    assert '.nav-home, .nav-menu summary' in css


def test_container_configs_default_to_docker_hub_and_support_local_build():
    from app.metadata import APP_VERSION

    compose = open('docker-compose.yml', encoding='utf-8').read()
    compose_build = open('docker-compose.build.yml', encoding='utf-8').read()
    deployment = open('k8s/base/deployment.yaml', encoding='utf-8').read()
    kustomization = open('k8s/kustomization.yaml', encoding='utf-8').read()
    local_overlay = open('k8s/overlays/local-build/kustomization.yaml', encoding='utf-8').read()
    assert 'image: ${STORE_ORGANIZER_IMAGE:-desalvo/store-organizer:latest}' in compose
    assert 'build:' not in compose
    assert 'build:' in compose_build
    # IfNotPresent must not select a cached 'latest' pod when upgrading the release.
    assert f'image: desalvo/store-organizer:{APP_VERSION}\n' in deployment
    assert f'newTag: "{APP_VERSION}"' in kustomization
    chart = open('charts/store-organizer/values.yaml', encoding='utf-8').read()
    assert f'image: desalvo/store-organizer:{APP_VERSION}\n' in chart
    assert 'newName: desalvo/store-organizer' in kustomization
    assert 'newName: store-organizer' in local_overlay
    assert 'imagePullPolicy' in local_overlay and 'Never' in local_overlay
    assert not os.path.exists('k8s/configmap-postgresql.example.yaml')


def test_google_name_failure_includes_search_link_for_manual_verification(tmp_path, monkeypatch):
    monkeypatch.setenv('SO_DB_PATH', str(tmp_path / 'store-name-manual-link.sqlite3'))
    app = create_app()
    from app import routes
    monkeypatch.setattr(routes, '_google_find_ean_candidates', lambda name: [])
    with app.test_client() as client:
        _login(client)
        response = client.get('/api/google/name-lookup?q=Nome%20articolo%20senza%20dati')
        assert response.status_code == 200
        data = response.get_json()
        assert data['found'] is False
        assert data['manual_required'] is True
        assert data['google']['search_url'].startswith('https://www.google.com/search')
        assert 'Nome+articolo+senza+dati' in data['google']['search_url']
        assert data['search_links']
        sources = {item['source'] for item in data['search_links']}
        assert 'Google Web Search' in sources
        assert 'DuckDuckGo Instant Answer' in sources
        assert 'BarcodeFinder Web' in sources
        assert 'EAN-Search.org' in sources
        assert all(item['search_url'].startswith('http') for item in data['search_links'])


def test_manual_article_image_url_is_copied_to_local_storage(tmp_path, monkeypatch):
    monkeypatch.setenv('SO_DB_PATH', str(tmp_path / 'store-manual-image-url.sqlite3'))
    monkeypatch.setenv('SO_UPLOAD_DIR', str(tmp_path / 'uploads'))

    class FakeImageResponse:
        status_code = 200
        headers = {'content-type': 'image/png'}
        content = b'\x89PNG\r\n\x1a\narticle-image'
        text = ''
        def raise_for_status(self):
            return None

    monkeypatch.setattr('app.routes.requests.get', lambda *args, **kwargs: FakeImageResponse())
    app = create_app()
    with app.test_client() as client:
        token = _login(client)
        response = client.post('/api/articles/manual', data={
            'csrf_token': token,
            'barcode': '9090909090900',
            'name': 'Manual image URL item',
            'image_url': 'https://example.invalid/product.png',
            'category': 'Lab',
        })
        assert response.status_code == 200
        data = response.get_json()
        assert data['article']['image_url'].startswith('/uploads/article-images/')
        assert (tmp_path / 'uploads' / 'article_images').is_dir()


def test_manual_article_uploaded_image_is_copied_to_local_storage(tmp_path, monkeypatch):
    monkeypatch.setenv('SO_DB_PATH', str(tmp_path / 'store-manual-image-upload.sqlite3'))
    monkeypatch.setenv('SO_UPLOAD_DIR', str(tmp_path / 'uploads'))
    app = create_app()
    with app.test_client() as client:
        token = _login(client)
        response = client.post('/api/articles/manual', data={
            'csrf_token': token,
            'barcode': '9191919191910',
            'name': 'Manual uploaded image item',
            'category': 'Lab',
            'image_file': (io.BytesIO(b'GIF89a-article-image'), 'article.gif'),
        }, content_type='multipart/form-data')
        assert response.status_code == 200
        data = response.get_json()
        assert data['article']['image_url'].startswith('/uploads/article-images/')
        assert data['article']['image_url'].endswith('.gif')
        assert (tmp_path / 'uploads' / 'article_images').is_dir()
