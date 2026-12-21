"""Rebuild the local MedlinePlus index from NLM's daily XML."""
import sys, html, json, re, urllib.request as net
import xml.etree.ElementTree as ET
from pathlib import Path

def build(raw):
    root=ET.fromstring(raw)
    index={}
    for t in root.findall('health-topic'):
        if t.get('language')!='English':continue
        p=re.search('<p[^>]*>(.*?)</p>',t.findtext('full-summary') or '',re.S)
        if not p: continue
        info=' '.join(html.unescape(re.sub('<[^>]+>','',p[1])).split())
        if not info or info.endswith(':'):continue
        title=t.get('title')
        for term in [title]+[a.text for a in t.findall('also-called')]:
            if len(term)<3 or term.lower() in ('can','all','aid','add','will','was','men','women','children','painful','cold','ice','red','pet','sad','use','age','care','new','test','heart','back','diet','fat','eye','skin','blood','water','food','lead'):continue
            index[term.lower()]=[title,info,t.get('url'),term]
    return index

if __name__=='__main__':
    if len(sys.argv)>1:raw=Path(sys.argv[1]).read_bytes()
    else:
        page=net.urlopen('https://medlineplus.gov/xml.html',timeout=30).read().decode()
        url=re.search(r'https://medlineplus.gov/xml/mplus_topics_[\d-]+\.xml',page)[0]
        raw=net.urlopen(url,timeout=60).read()
    index=build(raw)
    if len(index)<500:raise ValueError('Incomplete topic file')
    Path(__file__).with_name('data').joinpath('topics.json').write_text(json.dumps(index),encoding='utf8')
    print(len(index))
