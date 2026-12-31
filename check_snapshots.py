"""Collect only predefined benign pages and send bounded markup to the local scanner."""
from fastapi.testclient import TestClient
from server import app
import json,httpx,hashlib,ssl,os
from pathlib import Path
from lxml import html
hosts='example.com www.python.org docs.python.org www.w3.org www.iana.org www.wikipedia.org www.gnu.org www.kernel.org www.debian.org www.mozilla.org'.split()
results={}
with TestClient(app) as c:
    for host in hosts:
        u='https://'+host+'/'
        try:
            res=httpx.get(u,timeout=7,follow_redirects=False,verify=ssl.create_default_context(),proxy=os.getenv("HTTPS_PROXY"),trust_env=False)
            if res.status_code!=200 or 'text/html' not in res.headers.get('content-type','') or len(res.content)>250000:
                results[host]=dict(skipped=res.status_code,size=len(res.content))
                continue
            markup=res.text
            p=c.post('/api/page',json=dict(url=u,mode='snapshot',html=markup)).raise_for_status().json()['page']
            doc=html.fromstring(markup.encode(),parser=html.HTMLParser(encoding='utf-8'))
            checks={name:len(doc.xpath('//'+tag))==p['counts'][name] for tag,name in [('form','Forms'),('input','Input fields'),('script','Scripts'),('img','Images')]} if 'counts' in p else {}
            results[host]=dict(status=p['status'],preview=bool(p.get('preview')),counts=p.get('counts'),checks=checks,sha256=hashlib.sha256(res.content).hexdigest())
        except Exception as exc:
            results[host]=dict(error=type(exc).__name__)
        print(host,results[host].get('status'),results[host].get('checks'),flush=True)
Path('studies/snapshot-22.json').write_text(json.dumps(results,indent=2))
