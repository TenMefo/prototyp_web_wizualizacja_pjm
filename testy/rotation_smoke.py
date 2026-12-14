"""Regression: problematic recorded gestures render and update in both views."""
import json
import tempfile
from pathlib import Path
from playwright.sync_api import sync_playwright, expect
from smoke import BASE, CHROME

ROOT=Path(__file__).resolve().parents[1]
IDS=('l05-008-01-migac','l10-004-01-radosny','l26-005-02-wolne-pokoje','l16-008-01-wyjsc-z-domu')
with sync_playwright() as pw:
    browser=pw.chromium.launch(executable_path=CHROME,headless=True,args=['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader'])
    page=browser.new_page(viewport={'width':1440,'height':950})
    errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
    for id in IDS:
        clip=json.loads((ROOT/'dane'/'biblioteka'/'korekta-obrotow-v3'/(id+'.json')).read_text())
        page.goto(BASE+'edytor/?clip='+id)
        expect(page.locator('#word')).to_have_value(clip['word'])
        expect(page.locator('#frames button')).to_have_count(len(clip['frames']))
        page.locator('#focus').select_option('upper')
        page.locator('#avatarMode').select_option('overlay')
        expect(page.locator('#avatarStatus')).to_contain_text('Model przykładowy VRoid',timeout=60000)
        page.locator('#frames button').first.click()
        expect(page.locator('#clock')).to_have_text('0,00 s')
        before=page.locator('.pair').screenshot()
        i=next((i for i,f in enumerate(clip['frames']) if f.get('synthetic')),len(clip['frames'])//2)
        page.locator('#frames button').nth(i).click()
        expect(page.locator('#clock')).not_to_have_text('0,00 s')
        after=page.locator('.pair').screenshot(path=str(Path(tempfile.gettempdir())/('migaj-rotation-'+id+'.png')))
        assert before!=after,id
        print(clip['word'],'- przód/bok, zmiana pozy OK',flush=True)
    assert not errors,errors
    browser.close()
