"""Run after npm run build. Pass original and revised synthetic XLSX paths in order."""
import sys, shutil, io
from pathlib import Path
from playwright.sync_api import sync_playwright
from openpyxl import load_workbook, Workbook
orig, revised = sys.argv[1:]
root = Path(__file__).resolve().parents[1]
books = [load_workbook(x, data_only=True) for x in (orig,revised)]
assert [c.coordinate for s in books[0] for row in s for c in row if c.value != books[1][s.title][c.coordinate].value] == ['R38','R48','R57']
with sync_playwright() as pw:
    browser = pw.chromium.launch(executable_path=shutil.which('chromium'))
    p = browser.new_page()
    errors, external = [], []
    p.on('pageerror', lambda e: errors.append(str(e)))
    def route(r):
        u = r.request.url
        if u=='https://test.invalid/study-tools':
            return r.fulfill(path=root/'frontend/build/study-tools/index.html',content_type='text/html')
        if u=='https://test.invalid/api/me':
            return r.fulfill(json=dict(role='Analyst',org='test',email='tester@example.invalid'))
        if u.startswith('https://test.invalid/api/'):
            return r.fulfill(json=dict(cloud=False, enabled=False))
        external.append(u)
        r.abort()
    p.route('**/*',route)
    p.set_default_timeout(4000)
    p.goto('https://test.invalid/study-tools')
    def ask(q, expected):
        p.fill('#goal',q)
        p.click('#run')
        out=p.inner_text('#answer')
        assert expected in out,(q,expected,out[:160],p.inner_text('#status'),errors)
        return out
    p.set_input_files('#file',orig)
    p.locator('#version73').wait_for()
    assert not errors,errors
    q='How many CNSR records contain COMPLETED?'
    for i,n in enumerate([8,5]):
        if i:
            with p.expect_file_chooser() as fc:
                p.click('#revision73')
            fc.value.set_files(revised)
            p.locator('#version73').filter(has_text='Previous').wait_for()
            assert '5 of 120' in p.inner_text('#answer')
        out=ask(q,f'{n} of 120')
        print(out[:160])
        if i:
            assert '8 of 120' in out
            delta=ask('What changed?', '3 changed cells')
            assert delta.count('COMPLETED → blank')==3,delta
            rows=[r.locator('th,td').all_text_contents() for r in p.locator('#delta73 tbody tr').all()]
            assert rows==[['Matching rows','8','5','-3'],['Missing','0','3','+3'],['Invalid nonblank','8','5','-3'],['Needs review','8','8','0']],rows
            assert all('ADTTE!R'+str(j) in delta for j in (38,48,57))
        for query,count in [('CNSR COMPLETED ROWS?',n),('How many CNSR records are missing?',8-n),('CNSR invalid',n),('CNSR invalid or missing',8),('How many CNSR records equal 1?',86),('CNSR = 0',26)]:
            ask(query,f'{count} of 120')
        for s in books[i]:
            for h in s[1]:
                ask(s.title+'.'+h.value+' missing',str(sum(c.value is None or not str(c.value).strip() for c in list(s.columns)[h.column-1][1:]))+' of '+str(s.max_row-1)+' rows')
        for query in ['USUBJID missing','How many BOGUS records contain COMPLETED?','CNSR = 0 and AGE > 30']:
            p.fill('#goal',query)
            p.click('#run')
            assert not p.inner_text('#answer') and p.inner_text('#status'),query
        p.click('#suggestions button:last-child')
        p.click('#run')
        p.locator('#answer').filter(has_text='73.7%').wait_for()
        assert '73.7%' in p.inner_text('#answer'),(p.inner_text('#status'),errors,p.inner_text('#answer')[:150])
        p.click('summary:text("Explore fields")')
        p.select_option('#sheet73',label='ADTTE')
        p.select_option('#field73',label='CNSR')
        p.select_option('#op73','=')
        p.fill('#value73','COMPLETED')
        p.click('#check73')
        assert f'{n} of 120' in p.inner_text('#answer')
        assert '[object' not in p.input_value('#goal')
        p.click('#run')
        assert f'{n} of 120' in p.inner_text('#answer')
        ask(q,f'{n} of 120')
    for w in [390,768,1440]:
        p.set_viewport_size(dict(width=w,height=820))
        assert p.evaluate('document.documentElement.scrollWidth<=innerWidth'),w
    p.click('#clear')
    p.click('#finish')
    p.set_input_files('#file',root/'tests/NewStudy.xlsx')
    p.fill('#goal','ADSL.AGE mean')
    p.click('#run')
    assert 'Worksheet not found' in p.inner_text('#status') and not p.inner_text('#answer')
    p.click('#clear')
    p.click('#finish')
    # One unfamiliar worksheet, no safety mapping, no dependency on a filename.
    custom=Workbook()
    custom.active.title='Visits'
    custom.active.append(['Visit label','Score','Code'])
    custom.active.append(['Day One',4,'A'])
    custom.active.append(['Day Two',8,'AA'])
    custom.active.append(['Day Three',None,'AA'])
    stream=io.BytesIO()
    custom.save(stream)
    def upload(button):
        with p.expect_file_chooser() as fc:
            p.click(button)
        fc.value.set_files(dict(name='single.xlsx',mimeType='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',buffer=stream.getvalue()))
    p.fill('#composer textarea','Score = 4')
    upload('#pick')
    p.locator('#answer').filter(has_text='1 of 3 rows').wait_for()
    custom.active['B2']=2
    stream=io.BytesIO()
    custom.save(stream)
    upload('#revision73')
    p.locator('#answer').filter(has_text='0 of 3 rows').wait_for()
    p.click('summary:text("Explore fields")')
    p.select_option('#field73',label='Score')
    p.select_option('#op73','=')
    p.fill('#value73','2')
    p.click('#check73')
    assert p.input_value('#goal')=='Visits.Score = "2"'
    p.click('#run')
    assert '1 of 3 rows' in p.inner_text('#answer')
    ask('Visits.Visit label = "Day One"','1 of 3 rows')
    ask('mean Score','5 across 2 numeric rows')
    ask('Score > 5','1 of 3 rows')
    ask('Code = A','1 of 3 rows')
    ask('Code contains A','3 of 3 rows')
    p.click('#clear')
    p.click('#finish')
    assert p.evaluate('book===null && baseline===null')
    assert not errors and not external,(errors,external)
    print('PASS')
    browser.close()
