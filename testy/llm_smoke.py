"""End-to-end local inference and real fingerspelling on the VRM avatar."""
from playwright.sync_api import sync_playwright, expect
from smoke import BASE, CHROME
from pathlib import Path
import tempfile
with sync_playwright() as pw:
    browser=pw.chromium.launch(executable_path=CHROME,headless=True,args=['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader'])
    page=browser.new_page(viewport={'width':1440,'height':950})
    errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
    page.goto(BASE+'odtwarzacz/')
    expect(page.locator('#catalogInfo')).to_contain_text('767')
    # Actual local inference, not just a fixture: a slang word and a proper name.
    page.locator('#phrase').fill('siema Mateusz')
    page.locator('#sequence').click()
    expect(page.locator('#plannerInfo')).to_contain_text('Qwen3',timeout=60000)
    expect(page.locator('#tokens li')).to_have_text(['DZIEŃ DOBRY','Mateusz'],timeout=60000)
    expect(page.locator('#subtitle strong')).to_have_text('DZIEŃ DOBRY',timeout=60000)
    expect(page.locator('#subtitle small')).to_have_text('Tekst: siema')
    assert page.locator('#tokens li.spelling').count()==1
    page.locator('#seek').evaluate("e=>{e.value=Number(e.max)*.68;e.dispatchEvent(new Event('input'))}")
    expect(page.locator('#subtitle strong')).to_have_text('Literowanie: Mateusz')
    expect(page.locator('#subtitle small')).to_contain_text('Litera:')
    expect(page.locator('#views')).to_have_attribute('data-focus','signingR')
    expect(page.locator('#views')).to_have_attribute('data-mode','model')
    page.screenshot(path=str(Path(tempfile.gettempdir())/'migaj-llm-spelling.png'))
    before=page.locator('#canvas').evaluate('c=>c.toDataURL()')
    page.locator('#seek').evaluate("e=>{e.value=Number(e.max)*.85;e.dispatchEvent(new Event('input'))}")
    assert page.locator('#canvas').evaluate('c=>c.toDataURL()')!=before
    page.locator('#seek').evaluate("e=>{e.value='0';e.dispatchEvent(new Event('input'))}")
    expect(page.locator('#views')).to_have_attribute('data-focus','upper')
    expect(page.locator('#views')).to_have_attribute('data-mode','skeleton')
    # Real inflections and simple PJM-oriented ordering (time first; JUTRO unavailable).
    page.locator('#phrase').fill('czytam książkę jutro')
    page.locator('#sequence').click()
    expect(page.locator('#plannerInfo')).to_contain_text('Qwen3',timeout=60000)
    expect(page.locator('#tokens li')).to_have_text(['jutro','CZYTAĆ','KSIĄŻKA'],timeout=60000)
    page.locator('#phrase').fill('lubię kawę')
    page.locator('#sequence').click()
    expect(page.locator('#plannerInfo')).to_contain_text('Qwen3',timeout=60000)
    expect(page.locator('#tokens li')).to_have_text(['LUBIĆ','Kawa'],timeout=60000)
    page.locator('#phrase').fill('przeczytam książkę')
    page.locator('#sequence').click()
    expect(page.locator('#plannerInfo')).to_contain_text('Qwen3',timeout=60000)
    expect(page.locator('#tokens li')).to_have_text(['CZYTAĆ','KSIĄŻKA'],timeout=60000)
    expect(page.locator('#subtitle strong')).to_have_text('CZYTAĆ',timeout=60000)
    expect(page.locator('#subtitle small')).to_have_text('Tekst: przeczytam')
    page.locator('#phrase').fill('boli głowa')
    page.locator('#sequence').click()
    expect(page.locator('#tokens li')).to_have_text(['BÓL GŁOWY'],timeout=60000)
    expect(page.locator('#subtitle strong')).to_have_text('BÓL GŁOWY')
    expect(page.locator('#subtitle small')).to_have_text('Tekst: boli głowa')
    assert not errors,errors
    print('Lokalny Qwen3, siema → DZIEŃ DOBRY, fleksja, kolejność z czasem, literowanie na VRM, przybliżenie, napisy i powrót kadru: OK')
    browser.close()
