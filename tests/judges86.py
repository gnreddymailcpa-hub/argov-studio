"""Offline judge tests. Only the loopback frontend is reachable from the browser."""
from pathlib import Path
from io import BytesIO
from urllib.request import urlopen
import json, subprocess
from openpyxl import load_workbook
from playwright.sync_api import sync_playwright

front = Path(__file__).resolve().parents[1] / 'frontend'
subprocess.run(['node', 'build.js'], cwd=front, check=True)
source = (front / 'judges.html').read_text()
workspace = (front / 'workspace.html').read_text()
engine = workspace[workspace.index('const localSafety='):workspace.index('function localPanel')].strip()
extra = """tte:ts.find(t=>t.name==='ADTTE').rows.map(({n,v})=>({row:n,id:v[0],value:v[1]??''})),
  digest:ts.digest,
  roster:a.rows.map(({n,v})=>({row:n,id:v[c[0]],safe:v[c[1]],arm:v[c[2]]})),
  events:b.rows.map(({n,v})=>({row:n,id:v[c[3]],emergent:v[c[4]],term:v[code],serious:v[yes],severity:v[severity]})),
  // Expose only the matching synthetic worksheet fields for the judge table.
  evidence:hits.map(r=>[r.n,r.v[c[3]],r.v[code],r.v[yes],r.v[severity]]),
  """
assert extra in source and engine in source.replace(extra,'')
for name in ('judges/index.html', 'judges.html'):
    assert (front / 'build' / name).read_text() == source
for forbidden in ('fetch(', '/api/', 'localStorage', 'sessionStorage', 'document.cookie', 'XMLHttpRequest'):
    assert forbidden not in source
start = """const http=require('http'),listen=http.Server.prototype.listen
http.Server.prototype.listen=function(){return listen.call(this,0,'127.0.0.1',()=>console.log(this.address().port))}
require('./server.js')"""
proc = subprocess.Popen(['node','-e',start], cwd=front, stdout=subprocess.PIPE, text=True)
try:
    origin = 'http://127.0.0.1:' + proc.stdout.readline().strip()
    for path in ('/judges','/judges/','/judges?account=owner'):
        with urlopen(origin + path, timeout=5) as response:
            assert response.url == origin + path and response.read().decode() == source
            assert "connect-src 'none'" in response.headers['Content-Security-Policy']
            assert "frame-ancestors 'none'" in response.headers['Content-Security-Policy']
            assert not response.headers.get('Set-Cookie')
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path='/usr/bin/chromium', args=['--no-sandbox'])
        page = browser.new_page()
        page.set_default_timeout(3500)
        errors, calls = [], []
        page.on('pageerror', lambda e: errors.append(str(e)))
        def allow_document(route):
            url = route.request.url
            calls.append(url)
            if url == origin + '/judges':
                return route.continue_()
            return route.abort()
        page.route('**/*', allow_document)
        page.goto(origin + '/judges')
        assert not page.locator('input,form,iframe').count()
        assert page.is_visible('#start') and not page.is_visible('#work')
        page.click('a[href="#governance"]')
        page.wait_for_selector('#governance')
        page.click('#inspect')
        assert 'INVALID_MODEL_PLAN' in page.inner_text('body')
        assert 'Release blocked' in page.inner_text('body')
        assert '564 tokens' in page.inner_text('body')
        page.keyboard.press('Escape')
        page.go_back()
        page.click('#start')
        page.wait_for_selector('.metric')
        assert '42 / 57' in page.inner_text('#results')
        assert page.locator('#keys option').count()==96
        for status in ('Not treatment-emergent','Repeat report','Counted once'):
            val=page.locator('#keys option',has_text=status).first.get_attribute('value')
            page.select_option('#keys',val)
            assert status in page.inner_text('#path')
        assert '26 people with multiple reports' in page.inner_text('#reasoning')
        page.click('#deny')
        assert 'DENY' in page.inner_text('#decision')
        page.click('#reuse')
        page.wait_for_selector('#comparison p')
        assert 'CPVIA revised · 42 of 57' in page.inner_text('#comparison')
        assert '8 invalid, 0 missing' in page.inner_text('#comparison')
        assert '5 invalid, 3 missing' in page.inner_text('#comparison')
        with page.expect_download() as trace:
            page.click('#saveTrace')
        log=json.loads(trace.value.path().read_text())
        for key in ('investigation','comparison'):
            record=log[key]
            node_keys={n['key'] for n in record['nodes']}
            assert len(node_keys)==len(record['nodes'])
            assert all(u in node_keys and v in node_keys for u,v in record['edges'])
            assert all(k.startswith(record['study']+'/') for k in node_keys)
            assert record['tasks'][0]['id']=='quality' and record['tasks'][-1]['id']=='verify'
        assert log['investigation']['protectedAction']=='DENY'
        assert page.evaluate("""async()=>{
          const r=await localSafety(file,'event','diarrhoea')
          const invalid=patch=>{try{investigate('CPVIA original','event',{...r,...patch});return false}catch{return true}}
          return guard('unrecognised')==='DENY' && invalid({participants:8}) &&
            invalid({roster:r.roster.slice(1)}) && invalid({roster:[...r.roster,r.roster[0]]})
        }""")
        page.click('.brand')
        page.click('a[href="#evidence"]')
        page.wait_for_selector('#evidence')
        assert page.locator('tbody tr').count()==90
        for i, name in enumerate(('CPVIA original', 'CPVIA revised')):
            page.select_option('#study', str(i))
            assert not page.locator('.metric').count() and not page.inner_text('#source')
            with page.expect_download() as download:
                page.click('#book')
            assert download.value.suggested_filename == name+'.xlsx'
            wb = load_workbook(BytesIO(download.value.path().read_bytes()), data_only=True)
            eligible = {r[0]:r[2] for r in list(wb['ADSL'].values)[1:] if r[1]=='Y'}
            assert len(eligible) == 57
            for mode, matches in [('event', lambda r:r[2]=='DIARRHOEA'), ('overview', lambda r:True),
                                  ('serious', lambda r:r[3]=='Y'), ('severe', lambda r:r[4]=='SEVERE')]:
                hits = {j:r[0] for j,r in enumerate(list(wb['ADAE'].values)[1:],2)
                        if r[0] in eligible and r[1]=='Y' and matches(r)}
                people = set(hits.values())
                assert len(people)=={'overview':42,'event':14,'serious':21,'severe':21}[mode]
                assert len(hits)=={'overview':90,'event':20,'serious':23,'severe':23}[mode]
                page.click('[data-key='+mode+']')
                assert not page.locator('.metric').count() and not page.inner_text('#source')
                page.click('#run')
                page.wait_for_selector('.metric')
                if not i and mode=='serious':
                    text=page.inner_text('#reasoning')
                    assert 'Serious only — none' in text and 'Severe only — none' in text
                assert not page.inner_text('#comparison') and not page.inner_text('#decision')
                result = page.inner_text('#results')
                assert f'{len(people)} / {len(eligible)}' in result
                assert f'{len(hits)} qualifying reports · {len(hits)-len(people)} additional' in result
                for arm in set(eligible.values()):
                    assert f'{arm} · {sum(eligible[p]==arm for p in people)} of {list(eligible.values()).count(arm)}' in result
                assert page.locator('tbody td:first-child').all_text_contents()==list(map(str,hits))
                assert page.locator('tbody td:nth-child(2)').all_text_contents()==list(hits.values())
                assert page.locator('tbody .repeat').count()==len(hits)-len(people)
                for width in (1440,1024,820,768,390,320):
                    page.set_viewport_size({'width':width,'height':900})
                    assert page.evaluate('document.documentElement.scrollWidth<=innerWidth'), width
                print(name, mode, len(people), len(hits))
        page.evaluate('window.print=()=>window.printed=true')
        page.click('#print')
        assert page.evaluate('window.printed')
        assert calls == [origin+'/judges'] and not errors, (calls,errors)
        assert not page.context.cookies()
        browser.close()
        print('PASS 2 XLSX, 8 investigations, 48 layout checks, historical evidence, print, one document request')
finally:
    proc.terminate()
    proc.wait()
