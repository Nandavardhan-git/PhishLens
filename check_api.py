"""Replay 500 held-out strings over loopback. Never open the input links."""
import json,httpx,random,hashlib,collections
from pathlib import Path
from rank_context import predict
data=json.loads(Path('data/3.json').read_text())
rng=random.Random(2200)
rows=[r for src in ('uci','kaggle') for label in (0,1) for r in rng.sample([r for r in data if r[1:]==[label,src]],125)]
rng.shuffle(rows)
matrix=[0]*4
records=[]
hosts='google.com amazon.com amazon.in apple.com flipkart.com walmart.com ebay.com myntra.com microsoft.com github.com docs.python.org/3/ developer.mozilla.org/en-US/'.split()
with httpx.Client(base_url='http://127.0.0.1:3000',trust_env=False,timeout=30) as c:
    def scan(urls):
        results=c.post('/api/scan',json={'urls':urls}).raise_for_status().json()
        assert len(results)==len(urls)
        return results
    for i in range(0,len(rows),50):
        batch=rows[i:i+50]
        for (s,y,source),r in zip(batch,scan([u for u,_,_ in batch])):
            ref=predict(s)
            assert len(r['features'])==55 and all(r[k]==ref[k] for k in ('features','classification','probability','level','screeningScore','screeningLabel'))
            matrix[2*y+int(r['screeningScore']>=.5)]+=1
            records.append([hashlib.sha256(s.encode()).hexdigest(),source,y,r['probability'],r['screeningScore'],r['level']])
    examples={s:[r['probability'],r['screeningScore'],r['level']] for s,r in zip(hosts,scan(hosts))}
    print(matrix,examples)
    Path('studies/api-500.json').write_text(json.dumps(dict(matrix=matrix,examples=examples,columns=['sha256','source','label','raw','screening','guidance'],records=records),indent=1))
