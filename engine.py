import json,re
import spacy
from rank import ROOT,split,select,words,rouge,np

nlp=spacy.load(ROOT/'models/ner',disable=['parser'])
weights=np.load(ROOT/'models/rank.npy')
topics=json.loads((ROOT/'data/topics.json').read_text(encoding='utf8'))
topics['chemotherapy']=topics['cancer chemotherapy']
for phrase,definition in {
    'randomized controlled trial':'A study that assigns participants to groups by chance to compare their outcomes.',
    'confidence interval':'A range of estimates compatible with the data under the statistical method used.',
    'placebo':'An inactive comparison treatment.',
    'mortality':'Deaths in the group being studied.',
    'adverse event':'An unwanted event during a study. It may be unrelated to treatment.',
    'relative risk':'The risk in one group divided by the risk in another.',
    'risk of bias':'The chance that the way a study was conducted or reported distorted its findings.',
    'meta-analysis':'A statistical method of combining results from several studies.',
    'lung':'One of the two organs that take oxygen from the air into your blood.',
    'exacerbation':'A flare-up, when symptoms get worse.',
    'morbidity':'Illness or health problems in a person or group.',
    'acute':'Starting suddenly or lasting a short time.',
    'chronic':'Lasting a long time.',
    'insulin':'A hormone that helps blood sugar enter cells.',
    'inflammation':'A response of the body to injury or infection.',
    'malignant':'Cancerous, in the context of a tumor.',
    'benign':'Noncancerous, in the context of a tumor.',
    'analgesic':'A medicine that relieves pain.',
    'edema':'Swelling caused by fluid collecting in tissues.',
    'dyspnea':'Shortness of breath.',
    'tachycardia':'A faster than usual heart rate.',
    'renal':'Related to the kidneys.',
    'hepatic':'Related to the liver.',
    'pulmonary':'Related to the lungs.',
    'cardiovascular':'Related to the heart and blood vessels.'
}.items():
    topics[phrase]=[phrase.capitalize(),definition,'',phrase]
for alias,key in [('randomised controlled trial','randomized controlled trial'),('rct','randomized controlled trial'),('ci','confidence interval'),('rr','relative risk'),('oedema','edema'),('dyspnoea','dyspnea')]:
    topics[alias]=topics[key]
pattern=re.compile(r'(?<!\w)(?:'+'|'.join(map(re.escape,sorted(topics,key=len,reverse=True)))+r')s?(?!\w)',re.I)

def terms(lines,source):
    entries={}
    spans=[]
    for doc in nlp.pipe(lines,batch_size=8):
        candidates=[]
        for ent in doc.ents:
            key=ent.lemma_.lower()
            if key in topics and (len(key)>3 or ent.text.rstrip('s').isupper()):
                candidates.append((ent.start_char,ent.end_char,key,ent.label_))
            elif ent.text.lower() not in topics and ent.label_ in ('CANCER','GENE_OR_GENE_PRODUCT','SIMPLE_CHEMICAL','ORGAN','TISSUE','CELL','AMINO_ACID'):
                candidates.append((ent.start_char,ent.end_char,None,ent.label_))
        for m in pattern.finditer(doc.text):
            k=m[0].lower()
            if k not in topics:k=k[:-1]
            if (len(k)<=3 or topics[k][3].isupper()) and not m[0].rstrip('s').isupper():continue
            if k in ('rr','ci') and not re.search(r'[%0-9]',doc.text[max(0,m.start()-6):m.end()+8]):continue
            candidates.append((m.start(),m.end(),k,'Topic'))
        row=[]
        for a,b,k,label in sorted(candidates,key=lambda v:(v[2] is None,v[0],-v[1])):
            if any(a<y and b>x for x,y,_ in row):continue
            term=doc.text[a:b]
            if len(term)<2:continue
            title,info,url,_=topics[k] if k else [label.replace('_',' ').title(),'','',term]
            key=term.lower()
            if key not in entries:
                support=next((i for i,s in enumerate(source) if info and info in s),None)
                entries[key]=dict(term=term,title=title,info=info,url=url,support=support,id=len(entries))
            row.append((a,b,entries[key]['id']))
        # Character offsets for JavaScript strings are UTF-16 code units.
        def offset(i):return len(doc.text[:i].encode('utf-16-le'))//2
        spans.append([(offset(a),offset(b),i) for a,b,i in sorted(row)])
    return list(entries.values()),spans

markers={
 'Numbers':r'[−+-]?\d+(?:[.,]\d+)*',
 'Units':r'%|(?<![a-z])(?:mg/dl|mmol/l|mmhg|kg|mg|mcg|µg|μg|ng|ml|dl|cm|mm|g|l|hours?|days?|weeks?|months?|years?|minutes?|doses?)\b',
 'Negation':r"\b(?:no|not|never|neither|nor|none|without|lack(?:s|ed)?|failed|absent|negative|\w+n['’]t)\b",
 'Uncertainty':r'\b(?:may|might|could|possible|possibly|uncertain(?:ty)?|unclear|suggests?|likely|probably|perhaps|inconclusive|appears?|insufficient)\b'
}
def verify(claim,s):
    def extract(t,p):return re.findall(p,t,re.I)
    changes={k:[extract(s,p),extract(claim,p)] for k,p in markers.items() if extract(s,p)!=extract(claim,p)}
    return dict(exact=' '.join(claim.split())==' '.join(s.split()),changes=changes)

def audit(text,draft):
    source,claims=split(text),split(draft)
    if not source or not claims or len(text)>30000 or len(draft)>30000 or max(len(source),len(claims))>300:
        raise ValueError('Use 1–300 sentences and up to 30,000 characters per text.')
    tokens=[set(words(s)) for s in source]
    results=[]
    for claim in claims:
        key=set(words(claim))
        normalized=' '.join(claim.split())
        i=next((j for j,s in enumerate(source) if ' '.join(s.split())==normalized),None)
        if i is None:
            scores=[2*len(key & t)/max(1,len(key)+len(t)) for t in tokens]
            if max(scores)<0.30:
                results.append(dict(claim=claim,index=None,exact=False,changes={}))
                continue
            i=scores.index(max(scores))
        results.append(dict(claim=claim,index=i,**verify(claim,source[i])))
    return dict(results=results)

def ease(lines):
    ws=re.findall('[a-z]+',' '.join(lines).lower())
    syllables=sum(max(1,len(re.findall('[aeiouy]+',w.removesuffix('e')))) for w in ws)
    return round(206.835-1.015*len(ws)/len(lines)-84.6*syllables/max(1,len(ws)),1)

def analyze(text,pct=40,ref=''):
    ss=split(text)
    if len(text)>30000 or not ss or len(ss)>300 or not re.search('[A-Za-z]',text):
        raise ValueError('Enter English text up to 30,000 characters and 300 sentences.')
    if pct not in (25,40,60) or len(ref)>6000:raise ValueError('Invalid length or reference.')
    ids=select(ss,pct,weights)
    lines=[ss[i] for i in ids]
    summary=' '.join(lines)
    glossary,spans=terms(lines,ss)
    return dict(source=ss,ids=ids,terms=glossary,spans=spans,
        checks=[verify(line,ss[i]) for line,i in zip(lines,ids)],
        counts=[len(text.split()),len(summary.split())],ease=[ease(ss),ease(lines)],
        rouge=rouge(summary,ref) if ref.strip() else None)
