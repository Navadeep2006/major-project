from pathlib import Path
import re, os
from collections import Counter
os.environ['TOKENIZERS_PARALLELISM']='false'
import numpy as np
import torch
from transformers import AlbertModel, AlbertTokenizerFast
torch.set_num_threads(4)
ROOT=Path(__file__).resolve().parent
P=str(ROOT/'models/albert')
tok=AlbertTokenizerFast.from_pretrained(P,local_files_only=True)
encoder=AlbertModel.from_pretrained(P,local_files_only=True).eval()

def split(text):
    parts=[]
    start=0
    for m in re.finditer(r'''[.!?]["'”)\]]*\s+|\n\s*\n''',text):
        s=text[start:m.end()].strip()
        if re.search(r'\b(?:Dr|Mr|Ms|Mrs|Prof|Fig|vs|al|e\.g|i\.e)\.$',s):
            continue
        if re.search(r'(?:^|\s)[A-Z]\.$',s) and not re.search(r'\b(?:Group|Type|Vitamin|Grade|Stage|Class|Part|Phase|Arm|Cohort)\s+[A-Z]\.$',s,re.I):
            continue
        if s: parts.append(s)
        start=m.end()
    if text[start:].strip(): parts.append(text[start:].strip())
    return parts

def words(s):
    return re.findall('[a-z0-9]+',s.lower())

def rouge(a,b):
    x,y=words(a),words(b)
    n=max(1,len(x)+len(y))
    overlap=sum((Counter(x)&Counter(y)).values())
    row=[0]*(len(y)+1)
    for t in x:
        prev=0
        for j,u in enumerate(y,1):
            old=row[j]
            row[j]=prev+1 if t==u else max(old,row[j-1])
            prev=old
    return [2*overlap/n,2*row[-1]/n]

@torch.inference_mode()
def features(ss):
    ids=sorted(range(len(ss)),key=lambda i:len(ss[i]))
    out=np.empty((len(ss),768),np.float32)
    for k in range(0,len(ss),12):
        batch=ids[k:k+12]
        x=tok([ss[i] for i in batch],padding=True,truncation=True,max_length=128,return_tensors='pt')
        mask=x.attention_mask.unsqueeze(-1)
        out[batch]=((encoder(**x).last_hidden_state*mask).sum(1)/mask.sum(1)).numpy()
    return out

def select(ss,pct,weights):
    X=features(ss)
    scores=X@weights
    lengths=np.array([len(s.split()) for s in ss])
    budget=lengths.sum()*pct/100
    sets=[set(words(s)) for s in ss]
    chosen=[]
    while len(chosen)<len(ss):
        candidates=[i for i in range(len(ss)) if i not in chosen and (not chosen or lengths[i]<2*budget)]
        if not candidates:break
        def score(i):
            sim=max((len(sets[i]&sets[j])/max(1,len(sets[i]|sets[j])) for j in chosen),default=0)
            return scores[i]-.35*sim-.12*max(0,lengths[i]-budget)/max(1,budget)-.15*(lengths[i]<5)
        i=max(candidates,key=score)
        chosen.append(i)
        budget-=lengths[i]
        if budget<=0:break
    return sorted(chosen)

def dataset(name):
    return list(zip(*[(ROOT/f'data/{name}.{f}').read_text(encoding='utf8').splitlines() for f in ('source','target')],strict=True))

if __name__=='__main__':
    X,Y=[],[]
    for i,(article,ref) in enumerate(dataset('train')):
        ss=split(article)
        y=np.array([sum((Counter(words(s))&Counter(words(ref))).values())/max(1,len(words(s))) for s in ss])
        x=features(ss)
        X.extend(x-x.mean(0))
        Y.extend(y-y.mean())
        if i%10==0:print('Training',i,flush=True)
    x=np.array(X,dtype=float)
    w=np.linalg.solve(x.T@x+10*np.eye(x.shape[1]),x.T@Y)
    np.save(ROOT/'models/rank.npy',w)
    scores=[]
    for article,ref in dataset('test'):
        ss=split(article)
        scores.append(rouge(' '.join(ss[i] for i in select(ss,40,w)),ref))
    print('Held-out ROUGE-1/L F1',len(scores),np.mean(scores,axis=0))
