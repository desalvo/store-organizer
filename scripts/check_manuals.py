"""Check static manuals and all relative targets without contacting the public site."""
from html.parser import HTMLParser
from pathlib import Path
import sys
from urllib.parse import unquote, urlsplit

from public_figures import PUBLIC
from build_manuals import DOCS, MANUALS, ROOT, VERSION


class Links(HTMLParser):
    def __init__(self):
        super().__init__()
        self.refs = []
        self.ids = set()

    def handle_starttag(self, tag, attrs):
        info = dict(attrs)
        if 'id' in info:
            assert info['id'] not in self.ids
            self.ids.add(info['id'])
        for key in ('href','src'):
            if key in info:
                self.refs.append(info[key])
        assert all(not name.startswith('on') for name in info)
        if tag == 'script':
            assert info.get('src') == '../reader.js'


def verify(folder):
    expected = {'index.html','manuali/index.html','manuali/reader.js','manuali/style.css'}
    expected.update('manuali/figures/' + name for name in PUBLIC)
    for slug, stem, title, _ in MANUALS:
        prefix = 'manuali/' + slug + '/'
        expected.update([prefix + 'index.html', prefix + stem + '.pdf'])
        assert (folder / prefix / (stem + '.pdf')).read_bytes() == (DOCS / (stem + '.pdf')).read_bytes()
        content = (folder / prefix / 'index.html').read_text()
        assert title in content and VERSION in content and 'Alessandro De Salvo' in content
        assert all(tag in content for tag in ('<figure','<figcaption>', '<table>', 'class="flow"', 'class="screen"'))
        if slug == 'app':
            for word in ('Prova la demo','Android','TestFlight','Scanner del dispositivo','RoomPlan','ARCore','Revoca accesso'):
                assert word in content, word
        if slug in ('utente','amministratore'):
            assert 'InvenTree' in content and 'Prova la demo' in content
        for path in ('ios/StoreOrganizer/About.swift','android/app/src/main/java/eu/desalvo/store/Welcome.java'):
            src = (ROOT / 'mobile' / path).read_text()
            assert 'https://desalvo.github.io/store-organizer/manuali/' in src and f'"{slug}/"' in src
    assert {str(p.relative_to(folder)) for p in folder.rglob('*') if p.is_file()} == expected
    for page in folder.rglob('*.html'):
        parser = Links()
        parser.feed(page.read_text())
        for ref in parser.refs:
            target = urlsplit(ref)
            if target.scheme == 'https' and target.hostname:
                continue
            assert not target.scheme and not target.netloc
            path = (page.parent / unquote(target.path)).resolve() if target.path else page
            if path.is_dir():
                path /= 'index.html'
            assert path.is_relative_to(folder) and path.is_file(), (page, ref)
            if target.fragment:
                assert path == page and target.fragment in parser.ids
    print('All public files, headings, offline PDFs and native link targets verified.')


if __name__ == '__main__':
    verify(Path(sys.argv[1]).resolve())
