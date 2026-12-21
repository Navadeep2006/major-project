import base64
from pathlib import Path
from threading import Lock
import streamlit as st
from streamlit.components.v1 import declare_component

st.set_page_config(page_title='Major Project',layout='wide',initial_sidebar_state='collapsed')
root=Path(__file__).parent
component=declare_component('lens',path=str(root/'web'))

@st.cache_resource
def shared_lock():
    return Lock()

def respond(req):
    route=req['path']
    data=req['body']
    if route=='/example':
        return {k:(root/'data'/('test.'+v)).read_text(encoding='utf8').splitlines()[0] for k,v in [('text','source'),('ref','target')]}
    if route=='/scan':
        from scanner import scan
        if len(data)>20971520:raise ValueError('File too large.')
        if req['mode'] in ('hand','rx') and not (root/'models/handwriting/pytorch_model.bin').exists():
            from setup_handwriting import snapshot_download
            snapshot_download('microsoft/trocr-small-handwritten',local_dir=root/'models/handwriting',
                              allow_patterns=['*.json','*.model','pytorch_model.bin'])
        return scan(base64.b64decode(data,validate=True),int(req['page']),req['mode'])
    from engine import analyze,audit,verify
    if route=='/analyze':return analyze(data['text'],data['pct'],data.get('ref',''))
    if route=='/audit':return audit(data['text'],data['draft'])
    if route=='/check':return verify(data['claim'],data['source'])
    raise ValueError('Unknown request.')

reply=st.session_state.get('reply',{})
req=component(reply=reply,key='lens')
if req and req['id']!=reply.get('id'):
    try:
        with shared_lock():
            result=respond(req)
    except ValueError as e:
        result={'error':str(e)}
    except Exception:
        result={'error':'Processing failed. Try a smaller sample or check the server logs.'}
    st.session_state.reply={'id':req['id'],'data':result}
    st.rerun()
