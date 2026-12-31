"""Isolated false-positive mitigation study. Does not modify release artifacts."""
import sys,json,time,hashlib,argparse
from pathlib import Path
import numpy as np
from sklearn.metrics import confusion_matrix, f1_score, roc_auc_score
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
project=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(project))
from dataset import prepare,sha
from patterns import cross_fit
from predictor import evaluate,MODEL
from train import export
from features import NAMES
ap=argparse.ArgumentParser(description=__doc__)
ap.add_argument('data',type=Path)
ap.add_argument('out',type=Path)
args=ap.parse_args()
root=args.out.resolve(); root.mkdir(parents=True,exist_ok=True)
start=time.time()
folds,audit,sources=prepare(args.data)
print('PREPARED',time.time()-start,flush=True)
hashes=[sha(''.join(r[3] for r in f).encode()) for f in folds]
expected=json.load(open(project/'artifacts/evaluation.json'))
assert hashes==expected['splitHashes'], (hashes,expected['splitHashes'])
print('SPLIT HASHES MATCH',flush=True)
def arr(f): return np.asarray([r[0] for r in f]),np.asarray([r[1] for r in f])
(X,y),(V,vy),(C,cy),(T,ty)=map(arr,folds)
pattern,cols=cross_fit(folds,y,2311)
X,V,C,T=[np.column_stack([x,c]) for x,c in zip([X,V,C,T],cols)]
print('PATTERN FIT',time.time()-start,flush=True)
# Predefined challenging benign cohort: nontrivial path or credential-related text.
def hard(x): return (x[:,16]>=10)|(x[:,25]>=1)|(x[:,18]>0)
def stats(y,p,x):
    z=p>=.5;tn,fp,fn,tp=confusion_matrix(y,z,labels=[0,1]).ravel()
    mask=(y==0)&hard(x)
    return dict(matrix=[int(tn),int(fp),int(fn),int(tp)],macro_f1=float(f1_score(y,z,average='macro')),phishing_recall=float(tp/(tp+fn)),false_positive_rate=float(fp/(tn+fp)),hard_benign_n=int(mask.sum()),hard_benign_fpr=float(z[mask].mean()),auc=float(roc_auc_score(y,p)))
oldV=np.array([evaluate(r)[0] for r in V]);oldT=np.array([evaluate(r)[0] for r in T])
oldvs=stats(vy,oldV,V)
print('ORIGINAL VAL',oldvs,flush=True)
print('ORIGINAL TEST',stats(ty,oldT,T),flush=True)
# Pre-registered selection: reduce hard-benign FPR by >= 1 percentage point,
# do not lose >1 pp phishing recall or >0.5 pp macro F1 on validation.
candidates=[]
for weight in [1.5,2.0]:
    weights=np.where((y==0)&hard(X),weight,1.)
    # Equal total weight for each class; emphasize challenging examples within benign.
    weights[y==0]*=sum(y==0)/weights[y==0].sum()
    rf=RandomForestClassifier(n_estimators=140,max_depth=19,min_samples_leaf=4,random_state=2311,n_jobs=4)
    rf.fit(X,y,sample_weight=weights)
    cal=LogisticRegression().fit(rf.predict_proba(C)[:,1].reshape(-1,1),cy)
    p=cal.predict_proba(rf.predict_proba(V)[:,1].reshape(-1,1))[:,1]
    s=stats(vy,p,V)
    eligible=(s['hard_benign_fpr']<=oldvs['hard_benign_fpr']-.01 and s['phishing_recall']>=oldvs['phishing_recall']-.01 and s['macro_f1']>=oldvs['macro_f1']-.005)
    print('CANDIDATE',weight,s,'eligible',eligible,flush=True)
    candidates.append((weight,rf,cal,s,eligible))
eligible=[c for c in candidates if c[4]]
winner=min(eligible,key=lambda c:c[3]['hard_benign_fpr']) if eligible else None
out=dict(method='Weighted hard-benign within-class training; validation-only selection; frozen test',definition='path length>=10 or sensitive terms>=1 or nonempty query',selection_rule='>=1pp hard benign FPR reduction; <=1pp recall loss; <=0.5pp macro F1 loss on validation',split_hashes=hashes,original_validation=oldvs,original_test=stats(ty,oldT,T),candidates=[dict(weight=c[0],validation=c[3],eligible=c[4]) for c in candidates],winner=None)
if winner:
    w,rf,cal,s,_=winner
    p=cal.predict_proba(rf.predict_proba(T)[:,1].reshape(-1,1))[:,1]
    out['winner']=dict(weight=w,test=stats(ty,p,T))
    # Experimental artifact not served. Keep original archived.
    (root/'experimental-model.json').write_text(json.dumps({**export(rf,cal),'pattern':pattern},separators=(',',':')))
    print('SELECTED CANDIDATE TEST',out['winner'],flush=True)
else: print('NO CANDIDATE met validation acceptance criteria',flush=True)
(root/'experiment-results.json').write_text(json.dumps(out,indent=2))
print('DONE',time.time()-start,flush=True)
