"""Consistent white/nav theme and viewport fit on all public pages."""
from playwright.sync_api import sync_playwright,expect
from smoke import BASE,CHROME
with sync_playwright() as pw:
    browser=pw.chromium.launch(executable_path=CHROME,headless=True,args=['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader'])
    page=browser.new_page(viewport={'width':1440,'height':900})
    for url in ['', 'odtwarzacz/', 'edytor/', 'alfabet/', 'przygotowanie/']:
        page.goto(BASE+url)
        expect(page.locator('.top .brand')).to_have_text('migaj.')
        expect(page.locator('.top nav a')).to_have_text(['Start','Alfabet','Szkielet','Edytor','Przygotowanie'])
        if not url: expect(page.locator('.portal-grid h2')).to_have_text(['Literowanie 3D','Odtwarzacz gestów PJM','Edytor animacji','Przygotowanie animacji'])
        expect(page.locator('.top nav a[aria-current]')).to_have_count(1)
        assert page.locator('body').evaluate('e=>getComputedStyle(e).backgroundColor')=='rgb(255, 255, 255)', url
        assert page.locator('.top nav a[aria-current]').evaluate('e=>getComputedStyle(e).color')=='rgb(100, 75, 164)',url
        for name, expected in {'--stage':'#eae4f3','--line':'#ded6e8','--muted':'#62566f'}.items():
            assert page.evaluate('(name)=>getComputedStyle(document.documentElement).getPropertyValue(name).trim()',name)==expected,(url,name)
        page.set_viewport_size({'width':390,'height':844})
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth'), url
        page.set_viewport_size({'width':1440,'height':900})
    browser.close()
    print('Pięć widoków: wspólny navbar, biały motyw, fioletowy aktywny link i brak poziomego przepełnienia mobilnego: OK')
