"""Extra calibration evidence from the same bucket, one record per domain.
Reject conflicts. Input archives are historical URL labels, not site visits.
"""
from rank_context import parse, fingerprint, frozen, eligible
from dataset import sha, SEED
import csv,io,zipfile
def cohort(root,ranked):
    labels={}
    for name,digest in [('uci','0a639fd03aea6308c5b1c10c92aa23c2ce1505447a9137271865cd0badc9a59a'),('kaggle','8d085ce1fb4e462111e233a6a302970f699264ae129e3f6e5ac0496f5b69ca79')]:
        file=root/(name+'.zip')
        assert sha(file.read_bytes())==digest
        with zipfile.ZipFile(file) as z,z.open(z.namelist()[0]) as raw:
            for row in csv.DictReader(io.TextIOWrapper(raw,encoding='utf-8-sig')):
                if name=='uci':
                    s,y=row['URL'],1-int(row['label'])
                else:
                    if row['type'] not in ('phishing','benign'): continue
                    s,y=row['url'],int(row['type']=='phishing')
                key=s.strip().lower().removeprefix('https://').removeprefix('www.').removesuffix('/')
                if fingerprint(key) not in ranked or int(sha(f'{SEED}:{key}'.encode()),16)%10!=7: continue
                try:
                    if parse(s)[2]!=key or not eligible(s,frozen(s),ranked): continue
                except ValueError: continue
                labels.setdefault(key,set()).add(y)
    return [(frozen(key)['probability'],next(iter(values))) for key,values in labels.items() if len(values)==1]
