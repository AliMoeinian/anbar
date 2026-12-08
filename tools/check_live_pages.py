"""Verify the real published Pages site, including the browser Python engine."""
import json
from pathlib import Path
import runpy
import sys
import time

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from inventory import InputError,solve
from playwright.sync_api import sync_playwright,expect

URL='https://alimoeinian.github.io/anbar/'
inputs=runpy.run_path(str(ROOT/'tests/test_pages_browser.py'))['cases']()
expected=[]
for item in inputs:
    try:expected.append(solve(item))
    except InputError as error:expected.append({'error':str(error)})

with sync_playwright() as p:
    browser=p.chromium.launch(headless=True)
    context=browser.new_context(viewport={'width':1280,'height':960})
    page=context.new_page();page.set_default_timeout(150000)
    errors=[];bad=[]
    page.on('pageerror',lambda error:errors.append(str(error)))
    page.on('response',lambda response:bad.append([response.status,response.url]) if response.status>=400 else None)
    response=page.goto(URL,wait_until='networkidle')
    assert response.status==200,response.status
    expect(page.locator('#enter')).to_be_visible()
    page.evaluate('document.fonts.ready')
    assert page.evaluate("document.fonts.check('16px Vazir','انبار')")
    started=time.monotonic()
    initial=page.evaluate('input=>window.inventoryCalculator.calculate(input)',inputs[0])
    assert initial==expected[0],initial
    actual=page.evaluate('''async inputs=>{
      const result=[];
      for(const input of inputs)result.push(await window.inventoryCalculator.calculate(input));
      return result;
    }''',inputs)
    assert actual==expected,next(((i,a,e) for i,(a,e) in enumerate(zip(actual,expected)) if a!=e),'length mismatch')
    elapsed=time.monotonic()-started
    page.locator('#enter').click()
    for model,r,ss in [('1','۷','۲٫۴'),('2','۵','۲٫۲۷'),('3','۹۰','۱۵')]:
        page.locator(f'[data-model="{model}"]').click()
        page.locator('#calculate').click()
        expect(page.locator('#results')).to_be_visible()
        expect(page.locator('#r-result')).to_have_text(r)
        expect(page.locator('#ss-result')).to_have_text(ss)
    page.set_viewport_size({'width':375,'height':812})
    assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
    page.locator('#home').click()
    assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
    assert not errors,errors
    assert not bad,bad
    (ROOT/'tmp').mkdir(exist_ok=True)
    page.screenshot(path=str(ROOT/'tmp'/'live-pages-mobile.png'),full_page=True)
    browser.close()
print(json.dumps({'url':URL,'cases_matched':len(inputs),'seconds_including_cold_python_start':round(elapsed,2),'ui_models':3,'mobile_width':375,'javascript_errors':errors,'failed_http_responses':bad},ensure_ascii=False,indent=2))
