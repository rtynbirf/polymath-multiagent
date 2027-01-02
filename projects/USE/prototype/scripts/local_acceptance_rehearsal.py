#!/usr/bin/env python3
"""Local rehearsal of USE-056 acceptance: real Singulyar server, real Discipline and
Nemoy peers, self-signed TLS on localhost. Not a staging or UI acceptance.

Env: SINGULYAR_REPO, DISCIPLINE_REPO, NEMOY_REPO (checkouts). Needs node>=22, cryptography.
"""
import os,sys,json,time,ssl,base64,subprocess,threading,shutil,urllib.request,http.client,hashlib
from pathlib import Path
from datetime import datetime,timedelta,timezone
from http.server import ThreadingHTTPServer,BaseHTTPRequestHandler
from cryptography import x509
from cryptography.x509.oid import NameOID
from cryptography.hazmat.primitives import hashes,serialization as S
from cryptography.hazmat.primitives.asymmetric import ec,utils
import tempfile
R=Path(tempfile.mkdtemp(prefix='use056-'))
proto=Path(__file__).resolve().parents[1]
k=ec.generate_private_key(ec.SECP256R1()); n=x509.Name([x509.NameAttribute(NameOID.COMMON_NAME,'localhost')]); now=datetime.now(timezone.utc)
crt=x509.CertificateBuilder().subject_name(n).issuer_name(n).public_key(k.public_key()).serial_number(x509.random_serial_number()).not_valid_before(now-timedelta(minutes=5)).not_valid_after(now+timedelta(days=1)).add_extension(x509.SubjectAlternativeName([x509.DNSName('localhost')]),False).add_extension(x509.BasicConstraints(ca=True,path_length=None),True).sign(k,hashes.SHA256())
(R/'c.pem').write_bytes(crt.public_bytes(S.Encoding.PEM)); (R/'k.pem').write_bytes(k.private_bytes(S.Encoding.PEM,S.PrivateFormat.PKCS8,S.NoEncryption()))
def proxy(listen,target):
    class H(BaseHTTPRequestHandler):
        def log_message(self,*a): pass
        def go(self):
            body=self.rfile.read(int(self.headers.get('Content-Length') or 0))
            c=http.client.HTTPConnection('127.0.0.1',target,timeout=10); c.request(self.command,self.path,body or None,{k:v for k,v in self.headers.items() if k.lower() in('authorization','content-type','accept','content-length')})
            r=c.getresponse(); d=r.read(); ct=(r.getheader('content-type') or 'application/json').replace('\n','').replace('\r','') or 'application/json'; self.send_response(r.status); self.send_header('Content-Type',ct); self.send_header('Content-Length',str(len(d))); self.end_headers(); self.wfile.write(d)
        do_GET=do_POST=go
    s=ThreadingHTTPServer(('localhost',listen),H); ctx=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER); ctx.minimum_version=ssl.TLSVersion.TLSv1_2; ctx.load_cert_chain(R/'c.pem',R/'k.pem'); s.socket=ctx.wrap_socket(s.socket,server_side=True); threading.Thread(target=s.serve_forever,daemon=True).start()
proxy(9443,8787); proxy(9444,8080)
os.environ['SSL_CERT_FILE']=str(R/'c.pem')
node=subprocess.Popen(['node','server.mjs'],cwd=Path(os.environ['SINGULYAR_REPO'])/'server',env={**os.environ,'PORT':'8787','DATA_DIR':str(R/'singulyar')},stdout=subprocess.DEVNULL,stderr=subprocess.STDOUT)
def api(path,d=None,tok=None):
    h={'Content-Type':'application/json'}
    if tok: h['Authorization']='Bearer '+tok
    return json.load(urllib.request.urlopen(urllib.request.Request('http://127.0.0.1:8787'+path,data=json.dumps(d).encode() if d is not None else None,headers=h),timeout=5))
time.sleep(1.5)
b64=lambda b: base64.urlsafe_b64encode(b).decode().rstrip('=')
def user(name):
    key=ec.generate_private_key(ec.SECP256R1()); p=key.public_key().public_numbers()
    u=api('/api/register',{'name':name,'publicKey':{'kty':'EC','crv':'P-256','x':b64(p.x.to_bytes(32,'big')),'y':b64(p.y.to_bytes(32,'big'))}})['user']['id']
    ch=api('/api/auth/challenge',{'userId':u})['challenge']
    r,s=utils.decode_dss_signature(key.sign(ch.encode(),ec.ECDSA(hashes.SHA256())))
    return u,api('/api/auth/verify',{'userId':u,'signature':b64(r.to_bytes(32,'big')+s.to_bytes(32,'big'))})['token']
a,ta=user('reviewer'); bb,tb=user('outsider')
h=lambda s: hashlib.sha256(s.encode()).hexdigest()
env={**os.environ,'PYTHONPATH':str(proto),'USE_DISCIPLINE_PATH':os.environ['DISCIPLINE_REPO'],'USE_NEMOY_PATH':os.environ['NEMOY_REPO'],'USE_DISCIPLINE_DB':str(R/'d.db'),'USE_NEMOY_LEDGER':str(R/'n.jsonl'),'USE_REVIEW_DB':str(R/'r.db'),'SINGULYAR_BASE_URL':'https://localhost:9443'}
sys.path.insert(0,str(proto))
from use.review_package import ReviewPackage
pk={"schema":"singulyar.review.request/1","review_id":"rehearsal-1","review_revision":1,"run_id":"run-rehearsal","source":{"evidence_id":"src-1","sha256":h('src')},
 "candidates":[{"candidate_id":"c1","evidence_id":"cand-1","sha256":h("cand"),"target_language":"en","processor_id":"rehearsal","processor_version":"1","evaluation_refs":[]}],"allowed_actions":["DEFER","REJECT_CANDIDATE"],"authorization":{"schema":"singulyar.review.authorization/1","reviewer_subjects":[a]}}
(R/'pkg.json').write_text(json.dumps(pk))
reg=subprocess.run([sys.executable,'-m','use.review_package_cli',str(R/'pkg.json')],cwd=proto,env=env,capture_output=True,text=True); print('register:',reg.stdout.strip()[:200] or reg.stderr[-900:])
sha=json.loads(reg.stdout)['package_sha256']
def service():
    p=subprocess.Popen([sys.executable,'-c',"from wsgiref.simple_server import make_server,WSGIRequestHandler as H\nH.log_message=lambda *a:None\nfrom use.review_service import app\nmake_server('127.0.0.1',8080,app).serve_forever()"],cwd=proto,env=env,stderr=open(R/'svc.log','a'))
    time.sleep(1.5); return p
def probe(*args,extra={}):
    e={**env,'USE_REVIEW_BASE_URL':'https://localhost:9444','SINGULYAR_REVIEWER_TOKEN':ta,'SINGULYAR_UNASSIGNED_TOKEN':tb,'SINGULYAR_EXPECTED_USER_ID':a,'USE_REVIEW_PACKAGE_SHA256':sha,**extra}
    r=subprocess.run([sys.executable,'scripts/singulyar_live_acceptance.py',*args],cwd=proto,env=e,capture_output=True,text=True,timeout=60); print(r.stdout+r.stderr,'rc=',r.returncode); return r.returncode
svc=service()
choice={"schema":"singulyar.review.choice/1","choice_id":"choice-rehearsal-1","review_id":"rehearsal-1","review_revision":1,"run_id":"run-rehearsal","source_evidence_id":"src-1","source_sha256":h('src'),"candidate_id":"c1","candidate_sha256":h('cand'),"action":"DEFER","actor_ref":"person:"+a,"context_refs":[],"rationale":None,"edited_text_evidence_id":None,"occurred_at":datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'),"idempotency_key":"rehearsal-key-1"}
(R/'ch.json').write_text(json.dumps(choice))
try:
    rc1=probe('--submit-envelope',str(R/'ch.json'),extra={'USE_REVIEW_ALLOW_WRITE':'YES','SINGULYAR_ENVIRONMENT':'staging','USE_REVIEW_ENVIRONMENT':'staging'})
    svc.terminate(); svc.wait(); svc=service(); print('--- after restart')
    rc2=probe("--choice-id","choice-rehearsal-1")
finally:
    svc.terminate(); node.terminate()
    if (R/'svc.log').exists(): print((R/'svc.log').read_text()[-1500:])
sys.exit(rc1 or rc2)
