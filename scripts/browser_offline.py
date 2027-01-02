"""Check the exact packaged UI in airplane mode. Capture the manual's sample screens."""
import os
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
IOS = ROOT/'mobile/ios/StoreOrganizer'
ANDROID = ROOT/'mobile/android/app/src/main/assets'
SHOTS = ROOT/'docs/site/screens'


def expect_width(page):
    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth'), page.viewport_size


def exercise(browser, width, language):
    page = browser.new_page(viewport=dict(width=width,height=780), locale=language)
    page.set_default_timeout(4500)
    failures = []
    page.on('pageerror', lambda e: failures.append(str(e)))
    page.on('request', lambda r: failures.append(r.url[:100]) if r.url.startswith(('http:','https:')) else None)
    page.context.set_offline(True)
    page.goto((IOS/'StoreOffline.html').as_uri())
    page.evaluate("lang=>{ window.events=[]; native=(...args)=>events.push(args); boot({system:lang}); }",language)
    def photo(name):
        if width == 390 and language=='it':
            page.evaluate("document.fonts.ready")
            page.screenshot(path=str(SHOTS/(name+'.jpg')), quality=93,animations='disabled')
    def units(n):
        actual = page.locator('.stock-metrics strong').nth(1).inner_text()
        assert actual==str(n), (actual,n)
    expect_width(page)
    photo('start')
    for address in ('', 'http://example.org','https://user@site.org','https://site.org/path','https://site.org:0','https://site.org?q'):
        page.fill('#target',address)
        assert page.is_disabled('#connect')
    page.fill('#target','https://example.org:8443')
    assert page.is_enabled('#connect')
    page.select_option('#locale','fr')
    assert page.get_attribute('html','lang')=='fr' and page.input_value('#target')=='https://example.org:8443'
    page.select_option('#locale','auto')
    assert page.get_attribute('html','lang')==language
    page.click('#demo')
    assert page.evaluate('events')==[['language','fr'],['language','auto']]
    expect_width(page)
    units(16)
    photo('list')
    page.fill('#query','USB-C-2M')
    units(12)
    page.select_option('#site','1')
    units(3)
    page.click('.choose-item:visible')
    page.click('.sample-stepper button:visible >> nth=0')
    assert page.input_value('dialog[open] input')=='2'
    photo('lot')
    page.click('dialog[open] button[type=submit]')
    units(2)
    for term,count in [('L-101',0),('l-201',2),('  C08 ',20),('',22)]:
        page.fill('#query',term)
        units(count)
    page.click('a[href="#warehouse"]:visible >> nth=0')
    assert page.locator('.report-kpi strong').nth(1).inner_text()=='22'
    assert page.locator('.warehouse tbody tr:visible').count()==2
    expect_width(page)
    photo('report')
    page.click('.wordmark:visible')
    assert page.locator('.ov-kpis strong').nth(1).inner_text()=='22'
    photo('overview')
    expect_width(page)
    if width<=900:
        page.click('#nav-toggle')
    page.select_option('#sidebar #locale','de')
    assert page.locator('.ov-kpis strong').nth(1).inner_text()=='22'
    assert page.get_attribute('html','lang')=='de'
    page.click('#reset')
    units(16)
    page.select_option('#site','1')
    units(23)
    page.click('.choose-item:visible >> nth=0')
    for value,step,result in [('0',0,'0'),('999',1,'999')]:
        page.fill('dialog[open] input',value)
        page.locator('.sample-stepper button:visible').nth(step).click()
        assert page.input_value('dialog[open] input')==result
    page.click('dialog[open] button[type=submit]')
    units(1019)
    page.click('#exit')
    assert not page.input_value('#target')
    page.click('#demo')
    page.select_option('#site','1')
    units(23)
    page.click('#exit')
    page.click('#about')
    assert page.evaluate('events.at(-1)')==['about']
    page.fill('#target','https://example.org')
    page.click('#connect')
    assert page.evaluate('events.at(-1)')==['connect','https://example.org']
    assert not failures, failures
    page.close()
    print(width, language, 'offline navigation, search, stock, languages and reset OK')


if __name__ == '__main__':
    for name in ['StoreOffline.html','StoreFontLicenses.txt']:
        data = (IOS/name).read_bytes()
        assert data and data == (ANDROID/name).read_bytes()
    SHOTS.mkdir(exist_ok=True)
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.getenv('CHROMIUM'))
        for args in [(390,'it'),(360,'en'),(820,'fr'),(1280,'de'),(320,'it')]:
            exercise(browser,*args)
        browser.close()
