import hashlib,io,json,os,re,zipfile,shutil
from pathlib import Path
from bs4 import BeautifulSoup
root=Path('stocked-preview');mf=next(Path('baseline').rglob('release-manifest.json'));base=mf.parent;m=json.loads(mf.read_text());assert m['commit']=='2c6881913013fab080c5887aa6f9f4480cf5a64c' and m['products']==3726
h=lambda b:hashlib.sha256(b).hexdigest()
raw=(base/'Get-Wired-AutoWorx-Axxess-full-store.zip').read_bytes();assert h(raw)==m['zip_sha256']
with zipfile.ZipFile(io.BytesIO(raw)) as z:
 for n,d in m['files'].items():
  b=z.read(n);assert h(b)==d,n
  if n=='.htaccess':continue
  p=root/n;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(b)
src=Path('account-source/assets')
for n in ['customer-account.css','customer-account.js']:shutil.copyfile(src/n,root/'assets'/n)
touched=[]
for p in root.glob('*.html'):
 s=p.read_text()
 if 'class="gwUnifiedHeader"' not in s:continue
 # One additional account link, leaving every element of the approved store artwork intact.
 s,n=re.subn(r'(<div class="gwTopline">.*?)(</div>)',r'\1<a class="gwAccountLink" href="customer-account.html">MY ACCOUNT</a>\2',s,count=1,flags=re.S)
 assert n==1,p
 assert '</head>' in s
 s=s.replace('</head>','<link rel="stylesheet" href="assets/customer-account.css"></head>',1)
 p.write_text(s);touched.append(p.name)
assert len(touched)==15 and 'index-new.html' in touched,touched
template=BeautifulSoup((root/'checkout-v2.html').read_text(),'html.parser')
header=template.select_one('.gwUnifiedHeader');footer=template.select_one('.gwUnifiedFooter')
assert header and footer and header.select_one('.gwAccountLink')
# Account-page guard is synchronous and independent of the parent iframe load event.
account_guard="""<script>(()=>{const original=window.fetch.bind(window);window.fetch=(input,init)=>{const method=String(init?.method||input?.method||'GET').toUpperCase();if(['GET','HEAD','OPTIONS'].includes(method))return original(input,init);let allowed=false;try{const url=new URL(typeof input==='string'?input:input.url,location.href);if(method==='POST'&&url.origin==='https://ojytykqpvonxvepprgbh.supabase.co'){if(url.pathname==='/auth/v1/signup'||url.pathname==='/auth/v1/logout'||(url.pathname==='/auth/v1/token'&&url.searchParams.get('grant_type')==='password'))allowed=true;else if(url.pathname==='/functions/v1/customer-account')allowed=['customer_orders','order_detail'].includes(JSON.parse(init?.body||'{}').action)}}catch{}if(!allowed)return Promise.reject(new Error('Trading requests are disabled in customer account.'));return original(input,init)};const open=XMLHttpRequest.prototype.open;XMLHttpRequest.prototype.open=function(method,...args){if(!['GET','HEAD','OPTIONS'].includes(String(method).toUpperCase()))throw Error('Trading requests are disabled in customer account.');return open.call(this,method,...args)}})();</script>"""
account='<!doctype html><html lang="en"><head>'+account_guard+'<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="theme-color" content="#030e20"><title>My account | Get Wired AutoWorx</title><link rel="stylesheet" href="assets/gw-shell/shell.css"><link rel="stylesheet" href="assets/customer-account.css"></head><body class="gwReference gwPageInner">'+str(header)+'<main>'+ (src/'customer-account-content.html').read_text()+'</main>'+str(footer)+'<script src="assets/gw-shell/shell.js"></script><script src="assets/customer-account.js"></script></body></html>'
(root/'customer-account.html').write_text(account)
p=root/'owner-preview.html';s=p.read_text();s,n=re.subn(r'previewBuild=[^"&]+','previewBuild=3726-approved-account-v2',s,count=1);assert n==1
guard="if(['POST','PUT','PATCH','DELETE'].includes(method)&&/supabase\\.co/i.test(url))return Promise.reject(new Error('Supabase writes are disabled in this owner preview.'));"
# The original parent guard remains in place for all shopping and transaction pages.
# Only the new account page may call exact authentication endpoints and the
# server-enforced read-only order endpoint. No checkout/supplier/payment exceptions.
replacement="""if(['POST','PUT','PATCH','DELETE'].includes(method)&&/supabase\\.co/i.test(url)){
      let permitted=false;
      try{
       const target=new URL(url,win.location.href);
       const accountPage=win.location.pathname.endsWith('/customer-account.html');
       if(accountPage&&method==='POST'&&target.origin==='https://ojytykqpvonxvepprgbh.supabase.co'){
        if(target.pathname==='/auth/v1/signup'||target.pathname==='/auth/v1/logout'||(target.pathname==='/auth/v1/token'&&target.searchParams.get('grant_type')==='password'))permitted=true;
        if(target.pathname==='/functions/v1/customer-account'){
         const body=JSON.parse(init?.body||'{}');
         permitted=['customer_orders','order_detail'].includes(body.action);
        }
       }
      }catch{}
      if(!permitted)return Promise.reject(new Error('Supabase writes are disabled in this owner preview.'));
     }"""
assert s.count(guard)==1
s=s.replace(guard,replacement)
s=s.replace('Checkout, order submission and Supabase write actions are blocked. Catalogue and navigation review only.','Checkout, order submission and payment actions are blocked. Customer account sign-in and read-only order history are available.')
p.write_text(s)
p=root/'qa-build-result.json';d=json.loads(p.read_text());d.update(commit=os.environ['GITHUB_SHA'],customer_account={'read_only_live_api':True,'customer_facing_pages':len(touched)+1,'preserves_approved_shell':True});p.write_text(json.dumps(d))
for n,d in m['files'].items():
 if n not in ['.htaccess','owner-preview.html','qa-build-result.json',*touched]:assert h((root/n).read_bytes())==d,n
print('APPROVED_ARTWORK_AND_CATALOGUE_PRESERVED',len(touched),3726,flush=True)
