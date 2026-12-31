"""Official-publisher path augmentation, tested on the original domain-disjoint split.
No results from the audit's official examples influence model selection.
"""
import sys,time,json,hashlib,collections,argparse
from pathlib import Path
import numpy as np
from sklearn.metrics import confusion_matrix,f1_score,roc_auc_score
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
project=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(project))
ap=argparse.ArgumentParser(description=__doc__)
ap.add_argument('data',type=Path)
ap.add_argument('manifest',type=Path)
ap.add_argument('out',type=Path)
args=ap.parse_args()
root=args.out.resolve(); root.mkdir(parents=True,exist_ok=True)
from dataset import prepare,sha,identity
from features import extract,parse
from patterns import cross_fit,bins,score
import predictor
from train import export
start=time.time()
folds,audit,sources=prepare(args.data)
hashes=[sha(''.join(r[3] for r in f).encode()) for f in folds]
assert hashes==json.load(open(project/'artifacts/evaluation.json'))['splitHashes']
print('Original split hashes match',flush=True)
original_n=len(folds[0])
rows=json.load(open(args.manifest))
existing={identity(parse(r[5])):r[1] for f in folds for r in f}
new_train=[];pub_val=[];pub_groups=collections.Counter()
for row in rows:
    if row['bucket']>6:continue
    for u in row['urls']:
        p=parse(u);key=identity(p)
        if key in existing:continue
        existing[key]=0
        item=(extract(p),0,p[2],sha(u.encode()),'publisher-listed',u)
        if row['bucket']<6:
            new_train.append(item)
        else:
            pub_val.append(item)
        pub_groups[(row['bucket'],row['domain'])]+=1
print('Augmented rows',len(new_train),'publisher validation',len(pub_val),'groups',dict(pub_groups),flush=True)
assert not set(x[2] for x in new_train)&set(x[2] for x in pub_val)
folds[0]+=new_train
def arr(f):return np.asarray([r[0] for r in f]),np.asarray([r[1] for r in f])
(X,y),(V,vy),(C,cy),(T,ty)=map(arr,folds)
pattern,cols=cross_fit(folds,y,2311)
X,V,C,T=[np.column_stack([x,c]) for x,c in zip([X,V,C,T],cols)]
PV,_=arr(pub_val)
PV=np.column_stack([PV,np.array([score(bins(parse(r[5])),pattern) for r in pub_val])])
# The original model must see its own original pattern weights, not augmented ones.
oldV=np.array([predictor.predict(r[5])['probability'] for r in folds[1]])
oldT=np.array([predictor.predict(r[5])['probability'] for r in folds[3]])
oldPV=np.array([predictor.predict(r[5])['probability'] for r in pub_val])
def stats(y,p):
    z=p>=.5;tn,fp,fn,tp=confusion_matrix(y,z,labels=[0,1]).ravel()
    return dict(matrix=[int(tn),int(fp),int(fn),int(tp)],macro_f1=float(f1_score(y,z,average='macro')),phishing_recall=float(tp/(tp+fn)),false_positive_rate=float(fp/(tn+fp)),auc=float(roc_auc_score(y,p)))
old=stats(vy,oldV); pv0=float((oldPV>=.5).mean()); print('ORIGINAL',old,'publisher-val FPR',pv0,flush=True)
all_candidates=[]
for w in [1.,3.]:
    weights=np.ones(len(y));weights[original_n:]=w;weights[y==0]*=sum(y==1)/weights[y==0].sum()
    rf=RandomForestClassifier(n_estimators=140,max_depth=19,min_samples_leaf=4,random_state=2311,n_jobs=4)
    rf.fit(X,y,sample_weight=weights)
    cal=LogisticRegression().fit(rf.predict_proba(C)[:,1].reshape(-1,1),cy)
    def pred(X):return cal.predict_proba(rf.predict_proba(X)[:,1].reshape(-1,1))[:,1]
    vals=stats(vy,pred(V));pvr=float((pred(PV)>=.5).mean())
    eligible=(vals['macro_f1']>=old['macro_f1']-.005 and vals['phishing_recall']>=old['phishing_recall']-.01 and vals['false_positive_rate']<=old['false_positive_rate']+.01 and pvr<=pv0-.05)
    print('CANDIDATE',w,vals,'publisher validation FPR',pvr,'eligible',eligible,flush=True)
    all_candidates.append((w,rf,cal,vals,pvr,eligible))
result=dict(method='Publisher-listed document paths, selected by original validation and publisher-domain validation',split_hashes=hashes,training_publisher_urls=len(new_train),publisher_validation_urls=len(pub_val),publisher_training_domains=len(set(r[2] for r in new_train)),publisher_validation_domains=len(set(r[2] for r in pub_val)),source_manifest=[{k:v for k,v in r.items() if k!='urls'}|{'selectedCount':len(r['urls'])} for r in rows],original_validation=old,original_publisher_validation_fpr=pv0,original_test=stats(ty,oldT),candidates=[dict(weight=w,validation=s,publisher_validation_fpr=pv,eligible=e) for w,_,_,s,pv,e in all_candidates],selected=None)
eligible=[c for c in all_candidates if c[5]]
if eligible:
    w,rf,cal,s,pv,_=min(eligible,key=lambda c:c[4])
    t=stats(ty,cal.predict_proba(rf.predict_proba(T)[:,1].reshape(-1,1))[:,1])
    result['selected']=dict(weight=w,test=t,publisher_validation_fpr=pv)
    model={**export(rf,cal),'pattern':pattern}
    (root/'publisher-model.json').write_text(json.dumps(model,separators=(',',':')))
    print('SELECTED',result['selected'],flush=True)
    # Diagnostic only: previously discovered official cases are not used in
    # the selection criteria above and not included in the publisher collection.
    urls=['https://docs.python.org/3/','https://developer.mozilla.org/en-US/docs/Web/HTML','https://www.microsoft.com/','https://www.apple.com/','https://www.google.com/','https://www.github.com/','https://www.python.org/']
    old_prob=[predictor.predict(u)['probability'] for u in urls]
    predictor.MODEL=model
    result['official_diagnostic']=[dict(url=u,old=oldp,new=predictor.predict(u)['probability']) for u,oldp in zip(urls,old_prob)]
    print('OFFICIAL',result['official_diagnostic'],flush=True)
else: print('No candidate accepted',flush=True)
(root/'publisher-experiment-results.json').write_text(json.dumps(result,indent=2))
print('DONE',time.time()-start,flush=True)
