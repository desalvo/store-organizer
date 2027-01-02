"""Render both native clients from this checkout's public templates and assets."""
from base64 import b64encode
import json
from pathlib import Path
import re
from urllib.parse import urlencode

from bs4 import BeautifulSoup
from jinja2 import Environment, FileSystemLoader

HERE = Path(__file__).resolve().parent
MOBILE = HERE.parent
APP = MOBILE.parent / 'app'
STATIC = APP / 'static'
LANGS = ['it', 'en', 'fr', 'de']
NAMES = {lang: json.loads((APP/'plugins/locales'/f'{lang}.json').read_text())['name'] for lang in LANGS}
WORDS = {
    'title': ['Apri il magazzino', 'Open your warehouse', 'Ouvrir l’entrepôt', 'Lager öffnen'],
    'addr': ['Indirizzo del server', 'Server address', 'Adresse du serveur', 'Serveradresse'],
    'local': ['Due magazzini, senza rete', 'Two warehouses, offline', 'Deux entrepôts hors ligne', 'Zwei Lager, offline'],
    'guides': ['Guide, versione e progetto', 'Guides, version and project', 'Guides, version et projet', 'Anleitungen, Version und Projekt'],
    'serverOnly': ['Collegati al server per usare questa funzione.', 'Connect to your server to use this feature.', 'Connectez-vous au serveur pour utiliser cette fonction.', 'Für diese Funktion mit dem Server verbinden.'],
    'accessories': ['Accessori', 'Accessories', 'Accessoires', 'Zubehör'],
    'network': ['Rete', 'Network', 'Réseau', 'Netzwerk'],
    'supplies': ['Materiali', 'Supplies', 'Fournitures', 'Material'],
    'offline': ['Demo offline','Offline demo','Démo hors ligne','Offline-Demo'],
    'back': ['Torna al server','Back to server','Retour au serveur','Zurück zum Server'],
}
def data(path):
    kind = {'.woff':'font/woff','.webp':'image/webp','.svg':'image/svg+xml'}[path.suffix]
    return 'data:'+kind+';base64,'+b64encode(path.read_bytes()).decode()

def route(name, **args):
    if name == 'static':
        return args['filename']
    return '#'+name.split('.')[-1]+('?' + urlencode(args) if args else '')

def render(lang, strings):
    i = LANGS.index(lang)
    text = {k:v[i] for k,v in {**strings, **WORDS}.items()}
    catalogue = json.loads((APP/'plugins/locales'/f'{lang}.json').read_text())['messages']
    def tr(key): return catalogue.get(key, key)
    env = Environment(loader=FileSystemLoader([APP/'templates', HERE]), autoescape=True)
    env.globals.update(location_options=lambda:[],tr=tr, url_for=route, csrf_token=lambda:'', get_flashed_messages=lambda **kw:[],
                       stock_revision_for=lambda item:'', batch_revision=lambda item:'')
    sites = [dict(id='0', name='Default'),dict(id='1', name=text['demo_lab'])]
    items = []
    for num, (key,code,qty,shelf,cat) in enumerate([
            ('cable','USB-C-2M',12,'A12','accessories'), ('switch','SW-8',4,'B03','network'),
            ('cable','USB-C-2M',3,'C07','accessories'), ('label','LBL-50-30',20,'C08','supplies')]):
        lot = f'L-{num//2+1}0{num%2+1}'
        batch = dict(id=num+1, batch_code=lot, location=shelf, quantity=qty)
        items.append(dict(name=text['demo_'+key], barcode=lot, product_code=code, code=code, quantity=qty,
                          batches=[batch], lots=[batch], stock_places=[[shelf,qty]], categories=[dict(path=text[cat])],
                          image_url=data(HERE/(key+'.svg')), qty=qty, state='ok' if qty>3 else 'low'))
    ctx = dict(ui_lang=lang, language_catalog={}, ui_languages=NAMES, language_default='auto',
               g=dict(warehouse=sites[0],warehouse_id='0', warehouse_choices=sites),
               current_user=dict(is_authenticated=True,can_write=True,display_name='Demo',id='sample'),
               modules={}, inventory_url=lambda **kw:route('index',**kw), page_url=lambda **kw:route('warehouse',**kw),
               selected='', query='', view='list', filters=[], articles=items, entries=items, count=2,
               threshold=3, total=2, total_found=2, in_service={}, page=1, pages=1, categories=[],
               pagination=dict(category_page_size=10,article_page_size=10,category_page=1,total_category_pages=1),
               totals=dict(available=2,ok=2,low=0,empty=0,units=16,lots=2,unpriced=16),
               observed=text['offline'], states=dict(ok='Disponibile',low='Scorta bassa',empty='Esaurito'),
               days={f'2027-01-0{n+1}':v for n,v in enumerate([(4,2),(1,3),(3,1),(4,1),(1,1),(5,3),(8,2)])},
               received=26,issued=13,peak=8,alerts=[])
    def page(file,endpoint,**args):
        req = dict(endpoint=endpoint,args={},path='/')
        html = env.get_template(file+'.html').render(**{**ctx,**args}, request=req)
        soup = BeautifulSoup(html,'html.parser')
        for el in soup.select('script,template:not([id^=preview-stock]),#management,#scan,#manual-place,'
                              '#new-category,#new-location, #profile, #image-modal, .bulk-bar, .bulk-choice, '
                              '.op-tools, #filter-panel label:has([name$=_page_size]), noscript, input[type=hidden]'):
            el.decompose()
        for form in soup.select('form'):
            form.attrs.pop('action',None)
        return soup
    home = page('index','store_organizer.index')
    assets = [x['href'] for x in home.select('link[rel=stylesheet]')]
    tools = home.select_one('#sidebar')
    for el in tools.select('.side-categories,.language-switch,.user-toggle'):el.decompose()
    tools.select_one('.depot-picker').decompose()
    for el in home.select('dialog[id^=stock-]'):
        for link in el.select('a.button-link,a.full-detail'):link.decompose()
    for sel in ('.stock-line','.choose-item','template[id^=preview-stock-]','dialog[id^=stock-]'):
        assert len(home.select(sel))==len(items), sel
    overview = page('overview','store_organizer.overview',places=[(('1','A12'),12),(('2','B03'),4)])
    warehouse = page('warehouse','ops.warehouse',by_place=[(('1','A12'),12),(('2','B03'),4)])
    for el in warehouse.select('main details'):el.decompose()
    chrome=''.join(str(home.select_one(sel)) for sel in ('.phone-bar','.phone-tabs','#sidebar'))
    body=env.get_template('welcome.html').render(t=text, languages=NAMES, lang=lang, sites=sites)
    fragments=dict(catalog=str(home.main),overview=str(overview.main),warehouse=str(warehouse.main),chrome=chrome,welcome=body)
    for k,v in fragments.items():
        assert '<script' not in v and ' src="http' not in v
        fragments[k]=re.sub(r'\n[ \t]+','\n',v)
    strings_local={k:tr(k) for k in ['Disponibile','Scorta bassa','Esaurito','Scorta bassa','Giacenza','Lingua','Tutte','Magazzino','Salva giacenza']}
    return assets,dict(views=fragments, t={**strings_local,**text},
                       lots=[dict(id=row['barcode'],site=n//2,qty=row['quantity'],name=row['name'],
                                  place=row['batches'][0]['location'],code=row['code'],cat=row['categories'][0]['path'])
                             for n,row in enumerate(items)])
def build(strings):
    locales={}
    for lang in LANGS:
        files, locales[lang]=render(lang,strings)
    css='\n'.join((STATIC/name).read_text() for name in files)
    def replace(m):
        path=(STATIC/'css'/m[1]).resolve()
        assert path.is_relative_to(STATIC)
        return 'var(--archive-photo)' if path.name=='archivio.webp' else 'url('+data(path)+')'
    css=re.sub(r'url\([\'"]?([^)"\']+)[\'"]?\)',replace,css)
    css=':root{--archive-photo:url('+data(STATIC/'img/archivio.webp')+')}\n'+css
    doc='''<!doctype html><html><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; img-src data:; font-src data:; connect-src 'none'; form-action 'none'; base-uri 'none'">
<title>Store Organizer</title><style>'''+css+'\n'+(HERE/'welcome.css').read_text()+'''</style></head>
<body class="guest"><script>const packs='''+json.dumps(locales,ensure_ascii=False,separators=(',',':')).replace('</','<\\/')+';\n'+(HERE/'offline.js').read_text()+'</script></body></html>'
    assert len(doc.encode()) < 2_000_000, len(doc)
    for dest in (MOBILE/'ios/StoreOrganizer',MOBILE/'android/app/src/main/assets'):
        dest.mkdir(exist_ok=True,parents=True)
        (dest/'StoreOffline.html').write_text(doc)
        (dest/'StoreFontLicenses.txt').write_text('\n'.join(p.read_text() for p in sorted((STATIC/'fonts').glob('*OFL*'))))
    print('Bundled server templates in four languages:',len(doc.encode()),'bytes')
