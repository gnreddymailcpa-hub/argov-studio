"""Offline judge tests. Only the loopback frontend is reachable from the browser."""
from pathlib import Path
from io import BytesIO
from urllib.request import urlopen
import json, subprocess, hashlib, sys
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
assert extra in source and engine in source.replace(extra,'').replace('\n projectOriginal(ts)','')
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
        assert not page.locator('form,iframe').count()
        assert page.locator('input[type=file]').count()==1
        assert page.is_visible('#start') and not page.is_visible('#work')
        assert 'A governed digital employee for clinical research' in page.inner_text('#home')
        page.click('a[href="#governance"]')
        page.wait_for_selector('#governance')
        page.click('#inspect')
        assert 'INVALID_MODEL_PLAN' in page.inner_text('body')
        assert 'Release blocked' in page.inner_text('body')
        assert '564 tokens' in page.inner_text('body')
        page.keyboard.press('Escape')
        page.go_back()
        cards=page.locator('#how .steps a')
        assert cards.locator('h3').all_text_contents()==['Select the study','Watch TrialLens investigate','Verify the answer','Review governance and evidence']
        for index, target in enumerate(['investigate','plan','evidence','governance']):
            cards.nth(index).click()
            assert page.url.endswith('#'+target)
            assert page.is_disabled('#run') and not page.is_visible('#finding')
            if index in (1,2):
                assert 'Select a workbook' in page.inner_text('#fileStatus')
            page.click('.brand')
        page.click('#start')
        assert page.is_disabled('#run') and not page.is_visible('#finding')
        page.click('#sample')
        page.wait_for_selector('#run:enabled')
        for index in (1,2):
            page.click('.brand')
            cards.nth(index).click()
            assert page.locator('#chooseQuestion:focus').count()==1
            assert not page.is_visible('#finding') and not page.is_visible('#runtime')
            assert page.is_visible('#fileStatus.ready')
        page.click('#run')
        page.wait_for_selector('.metric')
        assert '42 / 57' in page.inner_text('#results')
        assert page.locator('#plan .rail li').count()==7
        assert not page.is_visible('#source table')
        assert not page.locator('.hyp details[open]').count()
        page.click('.brand')
        page.click('a[href="#plan"]')
        page.wait_for_selector('#plan .stepsList')
        assert page.locator('#plan .stepsList li').count()==7
        assert page.locator('#keys option').count()==96
        for status in ('Not treatment-emergent','Repeat report','Counted once'):
            val=page.locator('#keys option',has_text=status).first.get_attribute('value')
            page.select_option('#keys',val)
            assert status in page.inner_text('#path')
        assert '26 people with multiple reports' in page.inner_text('#reasoning')
        page.click('#deny')
        assert 'DENY' in page.inner_text('#decision')
        assert not page.locator('#study,#reuse,#comparison').count()
        assert page.evaluate('books.length')==1
        assert 'revised' not in source.lower()
        with page.expect_download() as trace:
            page.click('#saveTrace')
        log=json.loads(trace.value.path().read_text())
        assert set(log)=={'investigation'}
        assert log['investigation']['quality']=={'total':120,'invalid':8,'missing':0}
        record=log['investigation']
        node_keys={n['key'] for n in record['nodes']}
        assert len(node_keys)==len(record['nodes'])
        assert all(u in node_keys and v in node_keys for u,v in record['edges'])
        assert all(k.startswith(record['study']+'/') for k in node_keys)
        assert record['tasks'][0]['id']=='quality' and record['tasks'][-1]['id']=='verify'
        assert log['investigation']['protectedAction']=='DENY'
        assert page.evaluate("""async()=>{
          const r=await localSafety(file,'event','diarrhoea')
          const invalid=async patch=>{try{await investigate('CPVIA original','event',{...r,...patch});return false}catch{return true}}
          return guard('unrecognised')==='DENY' && await invalid({participants:8}) &&
            await invalid({roster:r.roster.slice(1)}) && await invalid({roster:[...r.roster,r.roster[0]]})
        }""")
        page.click('.brand')
        page.click('a[href="#evidence"]')
        page.wait_for_selector('#evidence')
        page.wait_for_selector('#source table')
        assert page.locator('tbody tr').count()==90
        with page.expect_download() as download:
            page.click('#book')
        assert download.value.suggested_filename == 'CPVIA-original-extract.xlsx'
        assert hashlib.sha256(download.value.path().read_bytes()).hexdigest()==record['extractSHA256']
        assert record['runtime']['elapsedMs']>0 and all(t['computeMs']>=0 for t in record['tasks'])
        page.set_input_files('#picker',{'name':'adam_test_cpvia.xlsx','mimeType':'application/octet-stream','buffer':b'wrong'})
        page.wait_for_selector('#fileStatus.error')
        assert page.is_disabled('#run') and not page.is_visible('#finding')
        page.set_input_files('#picker',{'name':download.value.suggested_filename,'mimeType':'application/octet-stream','buffer':download.value.path().read_bytes()})
        page.wait_for_selector('#fileStatus.ready')
        page.check('#manual')
        page.click('#run')
        page.wait_for_selector('#next')
        assert page.locator('#log li').count()==1 and not page.is_visible('#finding')
        page.click('#next')
        page.wait_for_selector('#log li:nth-child(2)')
        page.click('#cancel')
        assert not page.is_visible('#runtime') and not page.is_visible('#finding')
        page.click('#run')
        page.click('#finish')
        page.wait_for_selector('#elapsed')
        page.uncheck('#manual')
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
            assert page.is_visible('#plan')
            assert not page.is_visible('#source table')
            for s in page.locator('#work summary').all():
                s.click()
            assert page.is_visible('#source table')
            if mode=='serious':
                text=page.inner_text('#reasoning')
                assert 'Serious only — none' in text and 'Severe only — none' in text
            assert not page.inner_text('#decision')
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
            for s in page.locator('#work summary').all():
                s.click()
            assert not page.locator('#work details[open]').count()
            page.evaluate("window.dispatchEvent(new Event('beforeprint'))")
            assert page.is_visible('#source table')
            page.evaluate("window.dispatchEvent(new Event('afterprint'))")
            assert not page.is_visible('#source table')
            print("CPVIA", mode, len(people), len(hits))
        if len(sys.argv)>1:
            from cpvia89_extract import PIN
            original=Path(sys.argv[1])
            assert hashlib.sha256(original.read_bytes()).hexdigest()==PIN
            page.set_input_files('#picker',original)
            page.wait_for_selector('#fileStatus.ready')
            page.click('[data-key=overview]')
            page.click('#run')
            page.wait_for_selector('.metric')
            with page.expect_download() as downloaded:
                page.click('#saveTrace')
            checked=json.loads(downloaded.value.path().read_text())['investigation']
            assert checked['inputSHA256']==PIN and checked['inputType']=='original'
            for key in ('nodes','edges','paths','people','total','quality','tests','extractSHA256'):
                assert checked[key]==record[key],key
            print('PASS original workbook and downloaded extract yield identical aliased evidence')
        page.evaluate('window.print=()=>window.printed=true')
        page.click('#print')
        assert page.evaluate('window.printed')
        assert calls == [origin+'/judges'] and not errors, (calls,errors)
        assert not page.context.cookies()
        browser.close()
        print('PASS 1 XLSX, 4 investigations, 24 layout checks, historical evidence, print, one document request')
finally:
    proc.terminate()
    proc.wait()
