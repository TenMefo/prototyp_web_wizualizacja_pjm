"""Browser integration check. Run with Playwright, Chrome and the local server."""
import json
import os
from pathlib import Path
import tempfile
from playwright.sync_api import sync_playwright, expect

BASE=os.environ.get("MIGAJ_URL","http://127.0.0.1:5180/")
CHROME="/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"


def check(capture, screenshot_dir=None):
    with sync_playwright() as playwright, tempfile.TemporaryDirectory() as tmp:
        browser=playwright.chromium.launch(executable_path=CHROME,headless=True)
        page=browser.new_page(viewport={"width":1380,"height":960})
        errors=[]
        page.on("pageerror",lambda error:errors.append(str(error)))
        page.goto(BASE+"edytor/")
        expect(page.locator("#frames button")).to_have_count(3)
        assert page.locator("#front").is_visible() and page.locator("#side").is_visible()
        page.locator("#import").set_input_files(capture)
        frames=json.loads(Path(capture).read_text())["frames"]
        wrapped=frames[0].get("boundary")==frames[-1].get("boundary")=="arms-down"
        num_frames=len(frames)+(0 if wrapped else 2)
        expect(page.locator("#frames button")).to_have_count(num_frames)
        page.locator("#frames button").first.click()
        expect(page.locator("#y")).to_be_disabled()
        expect(page.locator("#remove")).to_be_disabled()
        page.locator("#frames button").nth(1).click()
        page.locator("#joint").select_option("wristR")
        y_before=page.locator("#y").input_value()
        page.locator("#y").fill(str(float(y_before)+.08))
        page.locator("#y").press("Tab")
        assert page.locator("#y").input_value()!=y_before
        page.locator("#undo").click()
        expect(page.locator("#y")).to_have_value(y_before)
        page.locator("#redo").click()
        page.locator("#part").select_option("handR")
        page.locator('[data-rotate="2,1"]').click()
        page.locator("#focus").select_option("wristR")
        midpoint=page.locator("#front").bounding_box()
        x=midpoint["x"]+midpoint["width"]/2
        y=midpoint["y"]+midpoint["height"]/2
        page.mouse.move(x,y);page.mouse.down();page.mouse.move(x+18,y-24,steps=6);page.mouse.up()
        assert page.locator("#y").input_value()!=y_before
        page.locator("#focus").select_option("body")
        page.locator("#frames button").nth(1).click()
        page.locator("#seek").evaluate("(el)=>{el.value='0.1';el.dispatchEvent(new Event('input'))}")
        page.locator("#add").click()
        expect(page.locator("#frames button")).to_have_count(num_frames+1)
        if screenshot_dir:
            page.locator("#frames button").nth(2).click()
            page.screenshot(path=str(Path(screenshot_dir)/"edytor.png"))
        page.locator("#word").fill("Cześć")
        page.locator("#word").press("Tab")
        page.locator("#save").click()
        expect(page.locator("#status")).to_contain_text("dostępny w odtwarzaczu")
        with page.expect_download() as downloaded:
            page.locator("#download").click()
        exported=Path(tmp)/"edited.json"
        downloaded.value.save_as(exported)
        data=json.loads(exported.read_text())
        assert len(data["frames"])==num_frames+1 and data["word"]=="Cześć"
        left,right=data["frames"][0],data["frames"][-1]
        assert left["boundary"]==right["boundary"]=="arms-down"
        assert {k:v for k,v in left.items() if k!="t"}=={k:v for k,v in right.items() if k!="t"}
        geometry=page.evaluate("""async (data)=>{
            const core=await import('/wspolne/core.mjs');core.validate(data);
            let max=0;
            for(let t=0;t<=data.frames.at(-1).t;t+=.008){
              const p=core.joints(core.sample(data.frames,t));
              for(const b of [...core.bones,...core.digits])
                max=Math.max(max,Math.abs(Math.hypot(...core.sub(p[b.id],p[b.parent]))-Math.hypot(...b.rest)));
            }
            return max;
        }""",data)
        assert geometry<1e-10
        second={**data,"id":"dzien-dobry-fixture","word":"Dzień dobry"}
        second_file=Path(tmp)/"second.json";second_file.write_text(json.dumps(second))
        page.get_by_role("link",name="Szkielet").click()
        page.locator("#showLibrary").click()
        expect(page.locator("#library")).to_contain_text("Cześć")
        page.locator("#import").set_input_files(second_file)
        expect(page.locator("#library")).to_contain_text("Dzień dobry")
        transition=page.evaluate("""async ()=>{
            const core=await import('/wspolne/core.mjs');
            const [a,b]=core.library();
            const end=a.frames.at(-1),start=b.frames[0];
            const last=core.joints(end),first=core.joints(start);
            return Math.max(...Object.keys(last).map(id=>Math.hypot(...core.sub(last[id],first[id]))));
        }""")
        assert transition<1e-10
        page.locator("#phrase").fill("Dzień dobry, cześć!")
        page.locator("#sequence").click()
        expect(page.locator("#tokens li")).to_have_count(2, timeout=60000)
        expect(page.locator("#now")).to_have_text("Dzień dobry")
        expect(page.locator("#now")).to_have_text("Cześć",timeout=6000)
        page.locator("#angle").select_option("side")
        if screenshot_dir:
            page.screenshot(path=str(Path(screenshot_dir)/"odtwarzacz.png"))
        page.locator("#phrase").fill("Dzień dobry, Mateusz")
        page.locator("#sequence").click()
        expect(page.locator("#tokens li.spelling")).to_have_text("Mateusz",timeout=60000)
        expect(page.locator("#play")).to_be_enabled(timeout=60000)
        page.get_by_role("link",name="Edytuj").first.click()
        expect(page.locator("#word")).to_have_value("Cześć")
        assert not errors,errors
        print(f"Import, zmiana stawu, cofnięcie, ponowienie, oś czasu, eksport, biblioteka i sekwencja: OK. Błąd długości {geometry:.2e}.")
        browser.close()


if __name__=="__main__":
    import argparse
    parser=argparse.ArgumentParser()
    parser.add_argument("capture")
    parser.add_argument("--screenshots")
    args=parser.parse_args()
    check(args.capture,args.screenshots)
