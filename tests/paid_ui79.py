"""Offline transport test with synthetic studies."""
import sys,shutil
from playwright.sync_api import sync_playwright
calls=[]
def route(r):
    path=r.request.url.split('https://local.test/')[-1]
    if path=='study-tools':return r.fulfill(path='frontend/study-tools.html',content_type='text/html')
    if path=='api/me':return r.fulfill(json=dict(email='qa@example.invalid',role='Analyst',org='lab'))
    if path=='api/triallens/config':return r.fulfill(json=dict(browser=False,paid79=True,cloud=False,examples=[]))
    assert path=='api/triallens/plan79'
    calls.append(r.request.post_data_json)
    assert calls[-1]==dict(tasks=['safety'],ordered=False,consent=True)
    r.fulfill(json=dict(plan=['safety'],tokens=80))
with sync_playwright() as pw:
    b=pw.chromium.launch(executable_path=shutil.which('chromium'))
    p=b.new_page()
    p.route('**/*',route)
    for file,expected in [(sys.argv[1],'42 of 57'),(sys.argv[2],'42 of 57'),('tests/NewStudy.xlsx','3 of 12')]:
        p.goto('https://local.test/study-tools')
        p.wait_for_selector('#pick')
        p.set_input_files('#file',file)
        for objective in ['Approve report','Review safety']:
            p.fill('#ask76',objective)
            p.check('#paid79')
            p.click('#plan76')
            p.wait_for_selector('#plan76:enabled')
            assert not p.is_checked('#paid79')
        assert '80 tokens' in p.inner_text('#mode76')
        assert expected in p.inner_text('#report76')
    assert len(calls)==3
    print('PASS paid UI mock, original, revision, independent, blocked requests and one-run consent')
    b.close()
