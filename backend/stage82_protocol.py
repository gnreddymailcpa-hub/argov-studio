"""Stage 82 authenticated private service transport. No user-supplied endpoint."""
import base64, hashlib, hmac, json, os, time, uuid

MAX_BODY=5_500_000
MAX_RESULT=4_000_000

def encode(x):
    return json.dumps(x,sort_keys=True,separators=(',',':'),allow_nan=False).encode()

def digest(b):
    return hashlib.sha256(b).hexdigest()

def secret(name):
    key=base64.b64decode(os.environ[name],validate=True)
    if len(key)<32: raise ValueError('STAGE82_SECRET_REQUIRED')
    return key

def signature(key,method,path,nonce,stamp,body):
    return hmac.new(key,encode([method,path,nonce,stamp,digest(body)]),hashlib.sha256).hexdigest()

def headers(key,path,body):
    n=str(uuid.uuid4());t=str(int(time.time()))
    return {'X-TL82-Nonce':n,'X-TL82-Time':t,'X-TL82-Signature':signature(key,'POST',path,n,t,body),'Content-Type':'application/json'}

def verify(key,path,headers,body):
    n=headers.get('X-TL82-Nonce','');t=headers.get('X-TL82-Time','')
    if str(uuid.UUID(n))!=n or not t.isdigit() or abs(time.time()-int(t))>120: raise ValueError('EXPIRED_REQUEST')
    if not hmac.compare_digest(headers.get('X-TL82-Signature',''),signature(key,'POST',path,n,t,body)):
        raise ValueError('INVALID_SIGNATURE')
    return n

def response_sig(key,path,nonce,body):
    return signature(key,'RESPONSE',path,nonce,'',body)
