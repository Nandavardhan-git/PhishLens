"""Use only local archives. Never visit input URLs."""
from rank_context import *
from pathlib import Path
from dataset import sha,prepare
import zipfile, itertools, sys
from sklearn.metrics import confusion_matrix, f1_score, roc_auc_score, brier_score_loss
from scipy.optimize import brentq
root=Path("data")
if "--prepare" in sys.argv:
    folds,_,_=prepare(root)
    for j,f in enumerate(folds):
        (root/f"{j}.json").write_text(json.dumps([(r[5],r[1],r[4]) for r in f]))
archive=root/"top.zip"
if "--bundled" in sys.argv:
    ranked=set(json.loads((ARTIFACTS/"rank.json").read_text())["domains"])
else:
    assert sha(archive.read_bytes())=="e0df6c86a2e18884e84ba643716370035bf3944850bd96c64d2933bfe5665f54"
    with zipfile.ZipFile(archive) as z,z.open("top-1m.csv") as f:
        ranked={fingerprint(line.decode().strip().split(",")[1]) for line in itertools.islice(f,10000)}
def rows(j):
    data=json.loads((root/f"{j}.json").read_text())
    assert sha("".join(sha(s.encode()) for s,y,source in data).encode())==json.loads((ARTIFACTS/"evaluation.json").read_text())["splitHashes"][j]
    for s,y,source in data:
        r=frozen(s)
        yield r["probability"],y,eligible(s,r,ranked),source
from cohort import cohort
cal=cohort(root,ranked)
# L2 regularized offset, unit penalty. Preserve 2.0 when there's no evidence.
offset=brentq(lambda b:b+sum(adjust(p,b)-y for p,y in cal),-25,25)
print(len(cal),sum(y for p,y in cal),offset,flush=True)
(ARTIFACTS/"rank.json").write_text(json.dumps(dict(offset=offset,domains=sorted(ranked))))
test=list(rows(3))
def metrics(data,b):
    preds=[adjust(p,b) if e else p for p,y,e,s in data]
    truth=[y for p,y,e,s in data]
    labels=[p>=.5 for p in preds]
    tn,fp,fn,tp=map(int,confusion_matrix(truth,labels,labels=[0,1]).ravel())
    return dict(matrix=[tn,fp,fn,tp],accuracy=(tn+tp)/len(data),macroF1=float(f1_score(truth,labels,average='macro')),recall=tp/(tp+fn),fpr=fp/(fp+tn),auc=float(roc_auc_score(truth,preds)),brier=float(brier_score_loss(truth,preds)))
out=dict(calibrationMatches=len(cal),calibrationPhishing=sum(y for p,y in cal),offset=offset)
for name,group in [('overall',test)]+[(src,[r for r in test if r[-1]==src]) for src in ('uci','kaggle')]:
    out[name]=dict(matches=sum(e for p,y,e,s in group),matchedPhishing=sum(y for p,y,e,s in group if e),before=metrics(group,0),after=metrics(group,offset))
print(out)
(ARTIFACTS/'rank-study.json').write_text(json.dumps(out,indent=2))
