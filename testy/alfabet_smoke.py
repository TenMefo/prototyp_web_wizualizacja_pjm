"""Check the unified portal and real WebGL hand rendering in a clean browser."""
from playwright.sync_api import sync_playwright, expect
from smoke import BASE, CHROME

with sync_playwright() as pw:
    browser=pw.chromium.launch(executable_path=CHROME,headless=True,args=['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader'])
    page=browser.new_page(viewport={'width':1300,'height':950})
    errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
    page.goto(BASE)
    expect(page.get_by_role('heading',name='Laboratorium gestów PJM')).to_be_visible()
    page.get_by_role('link',name='Otwórz alfabet').click()
    expect(page.locator('#kafelki button')).to_have_count(39,timeout=30000)
    expect(page.locator('#odtworz')).to_be_enabled()
    expect(page.locator('#znaki button')).to_have_count(4)
    # Read the pixels from the actual rendered hand, not just the surrounding controls.
    pixel_count=page.locator('#gest').evaluate('''c=>{const d=c.getContext('2d').getImageData(0,0,c.width,c.height).data;let n=0;for(let i=3;i<d.length;i+=4)if(d[i]>0)n++;return n}''')
    assert pixel_count>1000,pixel_count
    initial=page.locator('#gest').evaluate('c=>c.toDataURL()')
    page.locator('#slowo').fill('CZ Ł')
    page.locator('#slowo').press('Enter')
    expect(page.locator('#znaki button')).to_have_count(2)
    expect(page.locator('#znaki button').first).to_have_text('CZ')
    expect(page.locator('#znaki button').last).to_have_text('Ł')
    page.locator('#czas').evaluate("el=>{el.value='1000';el.dispatchEvent(new Event('input'))}")
    expect(page.locator('#znak-wodny')).to_have_text('Ł')
    assert page.locator('#gest').evaluate('c=>c.toDataURL()')!=initial
    page.get_by_role('link',name='Szkielet',exact=True).click()
    expect(page.locator('#catalogInfo')).to_contain_text('Liczba słów i wyrażeń: 767')
    page.get_by_role('link',name='Przygotowanie').click()
    expect(page.get_by_role('heading',name='Przygotowanie animacji')).to_be_visible()
    assert not errors,errors
    print('Portal, 39 liter, WebGL, rzeczywiste piksele dłoni, litery w sekwencji, nawigacja gestów i przygotowania: OK')
    browser.close()
