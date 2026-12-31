"""Controlled, inert snapshots. Counts test invariants, not field accuracy."""
import json
from pathlib import Path
from fastapi.testclient import TestClient
from server import app
hosts=['google.com','amazon.com','amazon.in','www.flipkart.com','myntra.com','apple.com','walmart.com','github.com','example.org','example.com']
clean='<main><h1>Library</h1><p>Opening hours and contact information.</p></main>'
results=[]
with TestClient(app) as client:
    for host in hosts:
        url='https://'+host+'/'
        def run(markup,baseline=None):
            body=dict(url=url,mode='snapshot',html=markup,baseline=baseline,expected=host)
            return client.post('/api/page',json=body).raise_for_status().json()
        a=run(clean)
        for field in ['type="password"','autocomplete="one-time-code"','autocomplete="cc-number"','autocomplete="current-password"','autocomplete="new-password"']:
            b=run(clean+'<form method="post" action="https://elsewhere.invalid/"><input disabled '+field+'></form>',clean)
            results.append(dict(host=host,field=field,sameScore=a['screeningScore']==b['screeningScore'],before=a['verdict'],after=b['verdict'],changed=bool(b['page'].get('changes')),receiverMismatch=b['destination'].get('sensitiveForms') is False))
Path('studies/paired-22.json').write_text(json.dumps(results,indent=1))
print(sum(r['sameScore'] and r['changed'] and r['receiverMismatch'] and r['after']=='High risk' for r in results),len(results))
