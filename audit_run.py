"""Run after rank_study.py --prepare --bundled. Save aggregate statistics only."""
from audit_features import reference,NAMES,MODEL
from rank_context import predict
from pathlib import Path
from dataset import sha
import json,math,collections,sys
import numpy as np
import sklearn.metrics as m
def measures(y,p):
    y=np.array(y);p=np.array(p);z=p>=.5
    a,b,c,d=map(int,m.confusion_matrix(y,z,labels=[0,1]).ravel())
    bins=np.minimum((10*p).astype(int),9)
    ece=sum(abs((p-y)[bins==i].sum()) for i in range(10))/len(y)
    return dict(matrix=[a,b,c,d],metrics=dict(zip(
    ['Accuracy','Precision','Recall','Specificity','F1','NPV','FPR','FNR','FDR','FOR','Balanced accuracy','Macro precision','Macro recall','Macro F1','MCC','ROC AUC','Average precision','Brier score','Log loss','ECE (10 bins)'],
    [float(x) for x in [m.accuracy_score(y,z),m.precision_score(y,z),m.recall_score(y,z),a/(a+b),m.f1_score(y,z),a/(a+c),b/(a+b),c/(c+d),b/(b+d),c/(a+c),m.balanced_accuracy_score(y,z),m.precision_score(y,z,average='macro'),m.recall_score(y,z,average='macro'),m.f1_score(y,z,average='macro'),m.matthews_corrcoef(y,z),m.roc_auc_score(y,p),m.average_precision_score(y,p),m.brier_score_loss(y,p),m.log_loss(y,p),ece]])))
def run():
    root=Path('artifacts')
    d=json.loads((root/'evaluation.json').read_text())
    rows=json.loads(Path('data/3.json').read_text())
    assert sha(''.join(sha(u.encode()) for u,_,_ in rows).encode())==d['splitHashes'][3]
    assert NAMES==d['features']==MODEL['features'] and len(set(NAMES))==55
    splits=collections.Counter(n[0] for tree in MODEL['trees'] for n in tree if n[0]>=0)
    vals=[];diff=[];pred=[];coverage=collections.Counter();levels=collections.Counter()
    for i,(u,y,src) in enumerate(rows):
        r=predict(u)
        assert list(r['features'])==NAMES and list(r['contributions'])==NAMES
        v=np.array(list(r['features'].values()))
        assert np.isfinite(v).all()
        vals.append(v);diff.append(abs(v-reference(u)))
        p=r['probability'];s=r['screeningScore']
        assert math.isclose(p,1/(1+math.exp(-r['base']-math.fsum(r['contributions'].values()))),abs_tol=1e-10)
        assert (s>=.5)==(r['screeningLabel']=='Phishing')
        pred.append((y,p,s,src))
        levels[f"{y} {r['level']}"]+=1
        if r['homepageContext']:coverage[str(y)]+=1
        if i%2500==0:print(i,flush=True)
    vals=np.array(vals);diff=np.array(diff)
    report=dict(n=len(rows),testHash=d['splitHashes'][3],context=coverage,levels=levels,features=[
        dict(name=k,errors=int(sum(diff[:,i]>1e-9)),maxError=float(diff[:,i].max()),nonzero=int(np.count_nonzero(vals[:,i])),unique=len(np.unique(vals[:,i])),splits=splits[i])
        for i,k in enumerate(NAMES)])
    for key in ('all','uci','kaggle'):
        y,p,s,_=zip(*(v for v in pred if key=='all' or v[-1]==key))
        report[key]=dict(original=measures(y,p),screening=measures(y,s))
    assert report['all']['original']['matrix']==d['models'][0]['matrix']
    assert not any(f["errors"] for f in report["features"])
    (root/'audit.json').write_text(json.dumps(report,indent=2))
    print(report['all'])
if __name__=='__main__':run()
