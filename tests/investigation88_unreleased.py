"""Real static server/browser test; no identity, provider, or receipt mocks."""
import subprocess, os, sys, tempfile, time
from pathlib import Path
from playwright.sync_api import sync_playwright
root=Path(__file__).resolve().parents[1]
with tempfile.TemporaryDirectory() as tmp:
    server=subprocess.Popen(["node",str(root/"frontend/server.js")],env={**os.environ,"PORT":"18788"},stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    try:
        time.sleep(.5)
        with sync_playwright() as p:
            browser=p.chromium.launch(executable_path=os.environ.get("CHROME_PATH","/usr/bin/chromium"),args=["--no-sandbox"])
            page=browser.new_page(viewport={"width":1440,"height":900})
            requests=[]
            page.on("request",lambda r:requests.append((r.method,r.url)))
            response=page.goto("http://127.0.0.1:18788/investigation")
            assert response and response.status==200
            page.wait_for_function("document.getElementById('ready').textContent==='Not ready'")
            assert page.locator("#run").is_disabled()
            if len(sys.argv)>1:
                page.locator("#workbook").set_input_files(sys.argv[1])
                page.locator("#synthetic").check();page.locator("#model").check()
                assert page.locator("#run").is_disabled()
            for name in ("Execution timeline","Evidence graph","Hypotheses","Governance","Knowledge"):
                page.get_by_role("tab",name=name).click()
                assert page.locator("#receipts").inner_text()=="Not run"
            assert not any(m=="POST" for m,_ in requests)
            page.set_viewport_size({"width":390,"height":844});page.get_by_role("tab",name="Investigations").click()
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
            if os.getenv("STAGE88_SCREENSHOT"):page.screenshot(path=os.environ["STAGE88_SCREENSHOT"],full_page=True)
            browser.close()
    finally:
        server.terminate();server.wait(timeout=10)
print("PASS: actual unreleased page, no fabricated results, run disabled, no POST, mobile layout.")
