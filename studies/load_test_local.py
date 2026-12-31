import asyncio, math, time, statistics, collections,json,argparse
from urllib.parse import urlsplit
from pathlib import Path
import httpx
ap=argparse.ArgumentParser(description='Loopback-only synthetic load test. Run the local PhishLens server first.')
ap.add_argument('--base',default='http://127.0.0.1:3000')
ap.add_argument('--output',type=Path,required=True)
args=ap.parse_args()
parts=urlsplit(args.base)
if parts.scheme!='http' or parts.hostname not in ('127.0.0.1','localhost','::1') or parts.username or parts.password or parts.path not in ('','/') or parts.query or parts.fragment: ap.error('Only a local loopback HTTP server is supported.')
BASE=args.base
PAGE='https://example.org/community/library/opening-hours.html'
async def burst(n,mode):
    async with httpx.AsyncClient(base_url=BASE,limits=httpx.Limits(max_connections=n,max_keepalive_connections=n),timeout=30,trust_env=False) as c:
        start=time.perf_counter()
        async def run(i):
            t=time.perf_counter()
            try:
                if mode=='url': r=await c.post('/api/scan',json={'urls':[PAGE+'?test='+str(i)]}); d=r.json(); state='scored' if r.status_code==200 and 'probability' in d[0] else 'failed'
                else: r=await c.post('/api/page',json={'url':PAGE,'mode':'snapshot','html':'<main><h1>Library</h1><p>Open weekdays.</p></main>'});d=r.json();state=d.get('page',{}).get('status','failed')
                return (time.perf_counter()-t,state)
            except Exception as e: return (time.perf_counter()-t,type(e).__name__)
        out=await asyncio.gather(*(run(i) for i in range(n)))
        duration=time.perf_counter()-start
        ts=sorted(x[0]*1000 for x in out)
        result=dict(mode=mode,concurrency=n,results=dict(collections.Counter(x[1] for x in out)),wall_s=round(duration,4),p50_ms=round(statistics.median(ts),2),p95_ms=round(ts[math.ceil(n*.95)-1],2),max_ms=round(max(ts),2),throughput=round(n/duration,2))
        print(result,flush=True)
        return result
async def main():
    results=[]
    for n,mode in [(20,'page'),(40,'page'),(121,'url'),(200,'url')]:
        results.append(await burst(n,mode))
    args.output.write_text(json.dumps(results,indent=2))
asyncio.run(main())
