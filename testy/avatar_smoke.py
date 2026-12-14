"""Render the local VRM in front and side projections and exercise display modes."""
from playwright.sync_api import sync_playwright, expect
from smoke import BASE, CHROME
import os, tempfile
with sync_playwright() as pw:
    browser=pw.chromium.launch(executable_path=CHROME,headless=True,args=['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader'])
    page=browser.new_page(viewport={'width':1440,'height':960})
    errors=[];page.on('pageerror',lambda e:errors.append(str(e)));page.on('console',lambda m:print('CONSOLE',m.type,m.text) if m.type in ('error','warning') else None)
    page.goto(BASE+'odtwarzacz/')
    expect(page.locator('#catalogInfo')).to_contain_text('Liczba słów i wyrażeń: 767')
    assert page.locator('.top').evaluate("e=>getComputedStyle(e).backgroundColor")=='rgb(255, 255, 255)'
    page.locator('#search').fill('cześć');page.locator('.clip button').first.click()
    expect(page.locator('#now')).to_have_text('CZEŚĆ')
    page.locator('#seek').evaluate("el=>{el.value=Number(el.max)*.45;el.dispatchEvent(new Event('input'))}")
    front=page.locator('#canvas');side=page.locator('#sideCanvas')
    old=front.evaluate('c=>c.toDataURL()')
    page.locator('#avatarMode').select_option('model')
    expect(page.locator('#avatarStatus')).to_contain_text('Model przykładowy VRoid',timeout=60000)
    page.wait_for_timeout(500)
    assert front.evaluate('c=>c.toDataURL()')!=old
    assert front.evaluate('c=>{const d=c.getContext("2d").getImageData(0,0,c.width,c.height).data;let n=0;for(let i=0;i<d.length;i+=4)if(d[i]<180&&d[i+1]<170&&d[i+2]<160)n++;return n}')>1000
    page.screenshot(path=os.path.join(tempfile.gettempdir(),'migaj-vrm-model.png'))
    before=front.evaluate('c=>c.toDataURL()');priorSide=side.evaluate('c=>c.toDataURL()')
    page.locator('#seek').evaluate("el=>{el.value=Number(el.max)*.72;el.dispatchEvent(new Event('input'))}")
    assert front.evaluate('c=>c.toDataURL()')!=before and side.evaluate('c=>c.toDataURL()')!=priorSide
    page.locator('#play').click();page.wait_for_timeout(350);page.locator('#play').click();
    page.locator('#avatarMode').select_option('overlay');page.screenshot(path=os.path.join(tempfile.gettempdir(),'migaj-vrm-overlay.png'))
    page.locator('#angle').select_option('quarter');page.locator('#focus').select_option('body');page.screenshot(path=os.path.join(tempfile.gettempdir(),'migaj-vrm-full.png'))
    page.locator('#avatarMode').select_option('skeleton');expect(page.locator('#avatarStatus')).to_be_empty()
    page.locator('.clip a').first.click();expect(page.locator('#word')).to_have_value('CZEŚĆ')
    page.locator('#focus').select_option('upper')
    page.locator('#avatarMode').select_option('overlay');expect(page.locator('#avatarStatus')).to_contain_text('Model przykładowy VRoid',timeout=60000)
    page.locator('#frames button').first.click()
    expect(page.locator('#clock')).to_have_text('0,00 s')
    page.locator('#frames button').nth(2).click()
    assert page.locator('#clock').inner_text()!='0,00 s'
    page.screenshot(path=os.path.join(tempfile.gettempdir(),'migaj-vrm-editor.png'))
    assert not errors,errors
    print('Model VRM, ruch w dwóch projekcjach, model + szkielet, kadr 3/4 i edytor: OK')
    browser.close()
