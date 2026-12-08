"""Optional end-to-end checks of the actual Python engine running in Chromium."""
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import importlib.util
from pathlib import Path
import random
from threading import Thread
import unittest

from inventory import InputError, solve

ROOT = Path(__file__).resolve().parents[1]

def rows(values, probabilities):
    return [{"value":str(x),"probability":str(p)} for x,p in zip(values,probabilities)]

def cases():
    first={"model":"1","demand":rows([1,2,3,4],[20,40,30,10]),"lead_time":"2","service_level":"94"}
    second={"model":"2","demand":rows([0,1,2,3],[20,40,30,10]),"lead":rows([1,2,3],[20,50,30]),"service_level":"90"}
    third={"model":"3","demand":rows([60,65,70,75,80,85,90],[6,12,19,26,20,10,7]),"annual_demand":"10000","order_quantity":"2000","holding_cost":"1000","shortage_cost":"5000"}
    result=[first,second,third]
    for target in ["93","93.000001","100","0","NaN"]:
        result.append({**first,"service_level":target})
    result.extend([
        {**first,"lead_time":"0"},
        {**first,"lead_time":"1.5"},
        {**first,"demand":rows([1,2],[40,50])},
        {**first,"demand":rows(["۰٫۱","۰٫۲"],["۵۰","۵۰"]),"goods":"divisible","service_level":"75"},
        {**first,"demand":rows([0,1],["99.999999","0.000001"]),"lead_time":"100","service_level":"100"},
        {**first,"demand":rows([0,10],[90,10]),"lead_time":"1","service_level":"10"},
        {**third,"annual_demand":"10","order_quantity":"3"},
        {**third,"holding_cost":"0","shortage_cost":"0"},
        {**third,"order_quantity":"0"},
    ])
    rng=random.Random(84722)
    for _ in range(25):
        values=sorted(rng.sample(range(25),4))
        a,b,c=sorted(rng.sample(range(1,100),3))
        result.append({**third,"demand":rows(values,[a,b-a,c-b,100-c]),"annual_demand":str(rng.randint(1,100)),"order_quantity":str(rng.randint(1,20)),"holding_cost":str(rng.randint(0,40)),"shortage_cost":str(rng.randint(0,40))})
    for _ in range(12):
        result.append({**second,"demand":rows(sorted(rng.sample(range(9),3)),[20,35,45]),"service_level":str(rng.randint(1,100))})
    return result

class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self,*args): pass

@unittest.skipUnless(importlib.util.find_spec("playwright"),"Optional Playwright dependency is not installed")
class PagesBrowserTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from playwright.sync_api import sync_playwright
        cls.server=ThreadingHTTPServer(("127.0.0.1",0),partial(QuietHandler,directory=str(ROOT)))
        cls.thread=Thread(target=cls.server.serve_forever,daemon=True);cls.thread.start()
        cls.playwright=sync_playwright().start()
        cls.browser=cls.playwright.chromium.launch(headless=True)
        cls.context=cls.browser.new_context(viewport={"width":1200,"height":900})
        cls.page=cls.context.new_page()
        cls.requests=[];cls.errors=[]
        cls.page.on("request",lambda request:cls.requests.append((request.method,request.url)))
        cls.page.on("pageerror",lambda error:cls.errors.append(str(error)))
        cls.base=f"http://127.0.0.1:{cls.server.server_port}"
        # /docs/ is a non-root path, just like /anbar/ on project Pages.
        cls.page.goto(cls.base+"/docs/")

    @classmethod
    def tearDownClass(cls):
        cls.browser.close();cls.playwright.stop();cls.server.shutdown();cls.server.server_close();cls.thread.join()

    def test_browser_python_matches_local_python_and_ui(self):
        from playwright.sync_api import expect
        self.assertEqual((ROOT/'docs'/'inventory.py').read_bytes(),(ROOT/'inventory.py').read_bytes())
        payloads=cases()
        expected=[]
        for data in payloads:
            try: expected.append(solve(data))
            except InputError as error:expected.append({"error":str(error)})
        self.page.set_default_timeout(120000)
        actual=self.page.evaluate("""async inputs => {
            const answers=[];
            for(const input of inputs) answers.push(await window.inventoryCalculator.calculate(input));
            return answers;
        }""",payloads)
        for i,(want,got) in enumerate(zip(expected,actual)):
            with self.subTest(case=i):self.assertEqual(got,want)
        self.assertEqual(len(actual),len(expected))
        self.page.locator('#enter').click()
        for model,r,ss in [('1','۷','۲٫۴'),('2','۵','۲٫۲۷'),('3','۹۰','۱۵')]:
            self.page.locator(f'[data-model="{model}"]').click()
            self.page.locator('#calculate').click()
            expect(self.page.locator('#results')).to_be_visible()
            expect(self.page.locator('#r-result')).to_have_text(r)
            expect(self.page.locator('#ss-result')).to_have_text(ss)
        self.page.set_viewport_size({"width":375,"height":812})
        self.assertTrue(self.page.evaluate("document.documentElement.scrollWidth<=innerWidth"))
        # Once loaded, calculations require neither the API nor the network.
        self.context.set_offline(True)
        offline=self.page.evaluate("data=>window.inventoryCalculator.calculate(data)",payloads[1])
        self.assertEqual(offline,expected[1])
        self.context.set_offline(False)
        self.assertFalse(self.errors,self.errors)
        self.assertTrue(all(method=='GET' for method,url in self.requests),self.requests)
        self.assertTrue(all(url.startswith(self.base+'/docs/') for method,url in self.requests),self.requests)
        self.assertFalse(any('/api/' in url for method,url in self.requests))
        self.assertTrue(any(url.endswith('/pyodide.asm.wasm.gz') for method,url in self.requests))
        self.assertFalse(any(url.endswith('/pyodide.asm.wasm') for method,url in self.requests))
        # The root entry point must also work for main / (root) Pages settings.
        self.page.goto(self.base+'/')
        self.assertEqual(self.page.evaluate('document.baseURI'),self.base+'/docs/')
        self.page.locator('#enter').click()
        for model,r in [('1','۷'),('2','۵'),('3','۹۰')]:
            self.page.locator(f'[data-model="{model}"]').click()
            self.page.locator('#calculate').click()
            expect(self.page.locator('#results')).to_be_visible()
            expect(self.page.locator('#r-result')).to_have_text(r)
        print(f"\nCompared {len(payloads)} input sets in browser Python and local Python; all equal. Static UI, mobile, and offline calculation passed.")

if __name__=="__main__":
    unittest.main()
