"""Small public, benign HTML integration check. No scripts or submitted forms."""
from fastapi.testclient import TestClient
from server import app
import json,os
from pathlib import Path
hosts='example.com www.python.org docs.python.org www.w3.org www.iana.org www.wikipedia.org www.gnu.org www.kernel.org www.debian.org www.mozilla.org'.split()
results={}
with TestClient(app) as c:
    for host in hosts:
        u='https://'+host+'/'
        r=c.post('/api/page',json=dict(url=u,mode='live')).json()
        p=r.get('page',{})
        results[host]=[p.get('status'),p.get('reason'),p.get('counts',{}).get('HTML elements'),bool(p.get('preview'))]
        print(host,results[host],flush=True)
Path('studies/live-22.json').write_text(json.dumps(results,indent=2))
