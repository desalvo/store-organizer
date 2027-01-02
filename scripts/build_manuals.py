"""Generate a self-contained, allowlisted Pages tree from the four public manuals."""
from html import escape
from pathlib import Path
import argparse
import re
import runpy
import shutil
import subprocess
from public_figures import COVERS, FIGURES, SCREENS, illustration

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / 'docs'
PROJECT = 'https://github.com/desalvo/store-organizer'
META = runpy.run_path(str(ROOT / 'app/metadata.py'))
VERSION = META['APP_VERSION']
BUILD = META['APP_BUILD']
MANUALS = [
    ('app', 'mobile_guide', 'App Android, iPhone e iPad', 'Prova la demo, collega il server e leggi un codice con la fotocamera.'),
    ('utente', 'user_guide', 'Manuale utente', 'Cerca un articolo, registra i lotti e organizza le ubicazioni.'),
    ('amministratore', 'admin_guide', 'Manuale amministratore', 'Configura il server, assegna gli accessi e proteggi i dati.'),
    ('agid', 'agid_production_guide', 'Guida alla produzione AgID', 'Pianifica le verifiche di sicurezza, ripristino e continuità operativa.'),
]
LOGO = """<svg width="35" height="35" viewBox="0 0 36 36" fill="none" stroke="currentColor"
 stroke-width="2.3" stroke-linecap="round" aria-hidden="true"><rect x="4" y="3" width="28" height="30" rx="4"/>
 <path d="M5 18h26M14 11h8m-8 14h8"/></svg>"""


def page(title, content, depth, reader=False):
    base = '../' * depth or './'
    assets = '../' if reader else base + 'manuali/'
    script = f'<script src="{assets}reader.js" defer></script>' if reader else ''
    return f"""<!doctype html>
<html lang="it"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="theme-color" content="#10382e"><meta name="referrer" content="no-referrer">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self'; base-uri 'none'; form-action 'none'">
<title>{escape(title)} · Store Organizer</title><link rel="stylesheet" href="{assets}style.css">{script}</head>
<body><a class="skip" href="#contenuto">Vai al contenuto</a>
<header><nav aria-label="Progetto"><a class="brand" href="{assets}">{LOGO}Store Organizer</a>
<a class="repo" href="{PROJECT}">GitHub ↗</a></nav></header>
<main id="contenuto">{content}</main>
<footer><span>Store Organizer {VERSION} · Build {BUILD}</span><span>{META['APP_CREATOR']} · EUPL-1.2</span></footer>
</body></html>"""


def chapters(source):
    text = source.read_text(encoding="utf-8")
    if f'Versione {VERSION} · Build {BUILD}' not in text[:240]:
        raise ValueError(f'Stale manual: {source}')
    parts = re.split(r'^## (?=(?:\d{2}|Appendice) · )', text, flags=re.MULTILINE)
    if len(parts) < 3 or '## Indice' not in parts[0]:
        raise ValueError(f'Chapter index missing: {source}')
    for i, block in enumerate(parts[1:], 1):
        heading, body = block.split('\n', 1)
        title = re.sub(r'^\d{2} · ', '', heading)
        body = re.sub(r'^## ', '### ', body, flags=re.MULTILINE)
        html = subprocess.run(['pandoc', '--from=gfm-raw_html', '--to=html5', '--wrap=none',
                               '--no-highlight', f'--id-prefix=cap-{i}-'],
                              input=body, text=True, capture_output=True, check=True).stdout
        if not html.strip() or re.search(r'href="(?!https://|#)', html):
            raise ValueError(f'Invalid public content in {source}, chapter {i}')
        yield escape(title), html


def generate(dest):
    if dest.exists() and any(dest.iterdir()):
        raise ValueError('Choose a new or empty output directory')
    site = dest / 'manuali'
    site.mkdir(parents=True)
    for name in ['style.css', 'reader.js']:
        shutil.copyfile(DOCS / 'site' / name, site / name)
    assets = site / 'figures'
    assets.mkdir()
    for name in FIGURES:
        shutil.copyfile(DOCS/'site'/'figures'/name, assets/name)
    shutil.copyfile(ROOT/'app/static/img/archivio.webp',assets/'drawers.webp')
    for name in SCREENS:
        shutil.copyfile(DOCS/'site'/'screens'/name, assets/name)
    cards = []
    for order, (slug, stem, title, lead) in enumerate(MANUALS, 1):
        path = site / slug
        path.mkdir()
        pdf = stem + '.pdf'
        shutil.copyfile(DOCS / pdf, path / pdf)
        toc, sections = [], []
        for i, (heading, body) in enumerate(chapters(DOCS / (stem + '.md')), 1):
            toc.append(f'<a href="#cap-{i}"><span>{i:02}</span>{heading}</a>')
            sections.append(f'<section id="cap-{i}"><small>CAPITOLO {i:02}</small><h2>{heading}</h2>{illustration(slug, i)}{body}</section>')
        content = f"""<div class="guide-head"><a href="../">← Tutti i manuali</a>
<a class="pdf" href="{pdf}">Scarica PDF ↓</a></div>
<h1>{title}</h1><p class="meta">Versione {VERSION} · Build {BUILD} · {len(toc)} capitoli</p>
<div class="layout"><aside><div class="find" hidden>
<label for="query">Cerca nel manuale</label><input id="query" type="search" placeholder="Parola o frase" autocomplete="off">
<div role="status" id="results"></div></div>
<details open><summary>Indice</summary><nav aria-label="Capitoli">{''.join(toc)}</nav></details></aside>
<article>{''.join(sections)}<p id="empty" hidden>Nessun capitolo trovato. Prova con un altro termine.</p>
<a class="top" href="#contenuto">Torna in alto ↑</a></article></div>"""
        (path / 'index.html').write_text(page(title, content, 2, True), encoding='utf-8')
        cards.append(f"""<a class="card" href="{{root}}{slug}/"><img alt="" src="{{root}}figures/{COVERS[slug]}"><small>0{order} &nbsp; / &nbsp; {len(toc)} CAPITOLI</small>
<h2>{title}</h2><p>{lead}</p><strong>Apri manuale <span>→</span></strong></a>""")
        print(slug, len(toc), 'chapters')
    for folder, depth in ((dest, 0), (site, 1)):
        content = f"""<div class="intro"><small>DOCUMENTAZIONE &nbsp; / &nbsp; {VERSION}</small>
<h1>Manuali di Store Organizer</h1><p>Scegli una guida, cerca un’operazione o apri le immagini per vedere i dettagli. Puoi scaricare i PDF per leggerli anche senza rete.</p></div>
<div class="cards">{''.join(cards).replace('{root}', '' if depth else 'manuali/')}</div>
<p class="project"><a href="{PROJECT}">github.com/desalvo/store-organizer ↗</a></p>"""
        (folder / 'index.html').write_text(page('Manuali', content, depth), encoding='utf-8')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('destination', type=Path)
    generate(parser.parse_args().destination)
