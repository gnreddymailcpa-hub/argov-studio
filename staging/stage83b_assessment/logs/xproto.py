import sys,importlib.util,os,base64,json,time
def load(n,p):
    s=importlib.util.spec_from_file_location(n,p);m=importlib.util.module_from_spec(s);s.loader.exec_module(m);return m
tl=load('tlp','/tmp/s83b/trial/backend/stage82_protocol.py');st=load('stp','/tmp/s83b/studio/backend/triallens82/protocol.py')
req=os.urandom(32);res=os.urandom(32);ok=0;tot=0
def t(name,cond):
    global ok,tot;tot+=1;ok+=bool(cond);print(('PASS' if cond else 'FAIL'),name)
path='/api/internal/triallens82/run';body=tl.encode({'trial_org':'x','scenario':'safety'})
h=tl.headers(req,path,body)
t('TL-signed request verifies in Studio',st.verify(req,path,h,body)==h['X-TL82-Nonce'])
for name,fn in [('tampered body',lambda:st.verify(req,path,h,body+b' ')),('wrong key',lambda:st.verify(res,path,h,body)),('wrong path',lambda:st.verify(req,'/api/internal/triallens82/status',h,body)),
                ('stale timestamp',lambda:st.verify(req,path,{**h,'X-TL82-Time':str(int(time.time())-500),'X-TL82-Signature':st.signature(req,'POST',path,h['X-TL82-Nonce'],str(int(time.time())-500),body)},body)),
                ('malformed nonce',lambda:st.verify(req,path,{**h,'X-TL82-Nonce':'abc'},body))]:
    try: fn(); t('reject '+name,False)
    except ValueError: t('reject '+name,True)
rb=st.encode({'state':'HOLD'});sig=st.response_sig(res,path,h['X-TL82-Nonce'],rb)
t('Studio response signature equals TL expectation',sig==tl.response_sig(res,path,h['X-TL82-Nonce'],rb))
t('response sig differs from request sig',sig!=h['X-TL82-Signature'])
t('response sig bound to nonce',sig!=tl.response_sig(res,path,'00000000-0000-0000-0000-000000000000',rb))
t('encode/digest identical',tl.encode({'b':1,'a':[1]})==st.encode({'b':1,'a':[1]}) and tl.MAX_BODY==st.MAX_BODY and tl.MAX_RESULT==st.MAX_RESULT)
os.environ['K']=base64.b64encode(b'x'*16).decode()
try: tl.secret('K');t('short secret rejected (TL)',False)
except ValueError: t('short secret rejected (TL)',True)
print(f'TOTAL {ok} / {tot}')
