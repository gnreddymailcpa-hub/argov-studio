"""Isolated synthetic demo. Uses no hosted session or network service."""
import argparse,os,shutil
from pathlib import Path
from playwright.sync_api import sync_playwright
from engine import Planner

ROOT=Path(__file__).resolve().parents[1]
ORIGIN='https://triallens.invalid'
def open_demo(pw,model,headless=False):
    if os.getenv('TL67_KILL_SWITCH')!='on':
        raise RuntimeError('Offline synthetic demo requires TL67_KILL_SWITCH=on')
    browser=pw.chromium.launch(executable_path=shutil.which('chromium'),headless=headless)
    ctx=browser.new_context(service_workers='block',accept_downloads=False,viewport={'width':1440,'height':960})
    blocked=[]
    def route(r):
        req=r.request
        if req.method=='GET' and not req.post_data:
            if req.url==ORIGIN+'/study-tools':
                return r.fulfill(path=ROOT/'frontend/study-tools.html',content_type='text/html')
            if req.url==ORIGIN+'/api/me':
                return r.fulfill(json=dict(email='demo@example.invalid',org='Offline demo',role='Analyst'))
            if req.url==ORIGIN+'/api/triallens/config':
                return r.fulfill(json=dict(cloud=False,browser=True,examples=[]))
        blocked.append('request')
        r.abort()
    ctx.route('**/*',route)
    ctx.route_web_socket('**/*',lambda socket:(blocked.append('socket'),socket.close()))
    p=ctx.new_page()
    p.on('pageerror',lambda e:blocked.append(str(e)))
    def infer(source,prompt,n):
        if source['frame']!=p.main_frame or p.url!=ORIGIN+'/study-tools' or type(n)!=int or n not in (1,2,3):
            raise PermissionError('Invalid planner context')
        if os.getenv('TL67_KILL_SWITCH')!='on':raise PermissionError('Offline guard missing')
        return model(prompt,n)
    p.expose_binding('offline78',infer)
    p.goto(ORIGIN+'/study-tools')
    p.wait_for_selector('#orgName')
    return browser,p,blocked

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('gguf')
    args=parser.parse_args()
    with sync_playwright() as pw:
        browser,p,blocked=open_demo(pw,Planner(args.gguf))
        print('Synthetic demo only. Choose a workbook and opt in under Plan and verify. Close window to exit.')
        p.wait_for_event('close',timeout=0)
        browser.close()
