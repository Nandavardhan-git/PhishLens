"""Collect publisher-listed HTTPS docs URLs from well-known official origins.
Only sitemap files are requested, no URL targets from them are visited.
"""
import requests,concurrent.futures,hashlib,sys,random,json,argparse,xml.etree.ElementTree as ET
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
ap=argparse.ArgumentParser(description=__doc__)
ap.add_argument('output',type=Path)
args=ap.parse_args()
from features import parse
urls=[
'https://kubernetes.io/sitemap.xml','https://docs.djangoproject.com/sitemap.xml','https://fastapi.tiangolo.com/sitemap.xml',
'https://www.postgresql.org/sitemap.xml','https://doc.rust-lang.org/sitemap.xml','https://docs.gitlab.com/sitemap.xml',
'https://docs.docker.com/sitemap.xml','https://docs.aws.amazon.com/sitemap.xml','https://www.redhat.com/sitemap.xml',
'https://www.ibm.com/sitemap.xml','https://www.oracle.com/sitemap.xml','https://www.digitalocean.com/sitemap.xml',
'https://developers.cloudflare.com/sitemap.xml','https://docs.npmjs.com/sitemap.xml','https://www.elastic.co/sitemap.xml',
'https://svelte.dev/sitemap.xml','https://react.dev/sitemap.xml','https://vuejs.org/sitemap.xml','https://angular.dev/sitemap.xml',
'https://nextjs.org/sitemap.xml','https://nuxt.com/sitemap.xml','https://www.typescriptlang.org/sitemap.xml',
'https://flask.palletsprojects.com/sitemap.xml','https://pandas.pydata.org/sitemap.xml','https://numpy.org/sitemap.xml',
'https://www.mongodb.com/sitemap.xml','https://redis.io/sitemap.xml','https://docs.ansible.com/sitemap.xml',
'https://docs.astro.build/sitemap.xml','https://vite.dev/sitemap.xml','https://www.ruby-lang.org/sitemap.xml',
'https://www.php.net/sitemap.xml','https://go.dev/sitemap.xml','https://www.jenkins.io/sitemap.xml',
'https://www.cisco.com/sitemap.xml','https://www.salesforce.com/sitemap.xml','https://www.atlassian.com/sitemap.xml',
'https://developer.hashicorp.com/sitemap.xml','https://www.sqlite.org/sitemap.xml','https://www.scipy.org/sitemap.xml',
'https://scikit-learn.org/sitemap.xml','https://www.r-project.org/sitemap.xml','https://www.figma.com/sitemap.xml',
'https://www.notion.so/sitemap.xml','https://docs.stripe.com/sitemap.xml','https://www.shopify.com/sitemap.xml',
'https://developer.squareup.com/sitemap.xml','https://www.w3schools.com/sitemap.xml','https://www.freecodecamp.org/sitemap.xml',
'https://www.educative.io/sitemap.xml','https://www.coursera.org/sitemap.xml','https://www.edx.org/sitemap.xml',
'https://www.khanacademy.org/sitemap.xml','https://www.codecademy.com/sitemap.xml',
'https://docs.pydantic.dev/sitemap.xml','https://www.selenium.dev/sitemap.xml','https://playwright.dev/sitemap.xml',
'https://docs.celeryq.dev/sitemap.xml','https://docs.metabrainz.org/sitemap.xml','https://docs.posit.co/sitemap.xml',
'https://www.rust-lang.org/sitemap.xml','https://www.debian.org/sitemap.xml','https://ubuntu.com/sitemap.xml'
]
def bucket(d): return int(hashlib.sha256(('2311:'+d).encode()).hexdigest(),16)%10
def grab(u):
    domain=parse(u)[2]; b=bucket(domain)
    if b>=8: return dict(origin=u,domain=domain,bucket=b,reason='test bucket untouched',urls=[])
    try:
        session=requests.Session()
        r=session.get(u,timeout=(6,10),stream=True,allow_redirects=True)
        if r.status_code!=200: return dict(origin=u,domain=domain,bucket=b,reason=f'HTTP {r.status_code}',urls=[])
        if parse(r.url)[2]!=domain: return dict(origin=u,domain=domain,bucket=b,reason='cross-domain redirect',urls=[])
        chunks=[]; size=0
        for c in r.iter_content(65536):
            size+=len(c)
            if size>5*1024*1024: raise ValueError('size limit')
            chunks.append(c)
        body=b''.join(chunks)
        root=ET.fromstring(body)
        if root.tag.split('}')[-1]=='sitemapindex':
            return dict(origin=u,domain=domain,bucket=b,reason='index only',urls=[])
        entries=[]
        for el in root.iter():
            if el.tag.split('}')[-1]!='loc' or not el.text: continue
            a=el.text.strip()
            try:
                p=parse(a)
                if p[2]==domain and p[0].scheme=='https' and len(p[0].path)>=10 and not p[0].query and not p[0].fragment: entries.append(a)
            except ValueError: pass
        entries=sorted(set(entries));random.Random(2421).shuffle(entries)
        return dict(origin=u,domain=domain,bucket=b,reason='ok',sha256=hashlib.sha256(body).hexdigest(),urls=entries[:150])
    except Exception as e: return dict(origin=u,domain=domain,bucket=b,reason=type(e).__name__,urls=[])
with concurrent.futures.ThreadPoolExecutor(max_workers=8) as ex:
    rows=list(ex.map(grab,urls))
for row in rows: print(row['domain'],row['bucket'],row['reason'],len(row['urls']),flush=True)
args.output.write_text(json.dumps(rows))
print('TOTALS',[(b,sum(len(r['urls']) for r in rows if r['bucket']==b)) for b in range(8)],flush=True)
